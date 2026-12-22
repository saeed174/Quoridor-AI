"""End-to-end checks using the production engine and pathfinder."""
import random
import unittest
from unittest.mock import patch

from ai.levels import choose_move
from experiments.ai_benchmark import (
    _load_api, generate_benchmark_positions, play_match, run_pruning_benchmark,
    run_weight_sensitivity_demo,
)
from experiments.results import replay, summarize
from game import rules
from pathfinding.bfs import shortest_path_length


class IntegratedExperiments(unittest.TestCase):
    def setUp(self) -> None:
        self.api, self.state, source = _load_api(False)
        self.assertEqual(source, "game.rules + pathfinding.bfs")

    def test_engine_error_cannot_silently_switch_to_mock(self) -> None:
        with patch("experiments.ai_benchmark.resolve_game_api", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                _load_api(False)

    def test_position_set_is_valid_and_reproducible(self) -> None:
        positions = generate_benchmark_positions(self.api, self.state)
        self.assertEqual(len(set(positions)), 24)
        self.assertEqual(positions, generate_benchmark_positions(self.api, self.state))
        for state in positions:
            with self.subTest(position=state):
                self.assertFalse(rules.is_terminal(state))
                self.assertEqual(len(state.walls) + sum(state.walls_left), 20)
                for player in (0, 1):
                    self.assertIsNotNone(shortest_path_length(state, player))

    def test_fixed_depth_equivalence(self) -> None:
        stats = run_pruning_benchmark(self.api, [self.state], depth=2)
        self.assertEqual(stats["exact_score_matches"], 1)
        self.assertLessEqual(stats["plain_alpha_beta"]["avg_nodes"],
                             stats["plain_minimax"]["avg_nodes"])

    def test_weight_change_switches_action(self) -> None:
        demo = run_weight_sensitivity_demo(self.api)
        self.assertEqual(demo["default_choice"]["action"], ["WALL", "H", 2, 4])
        self.assertEqual(demo["modified_choice"]["action"], ["MOVE", 4, 1])

    def test_hard_fallback_is_legal_when_deadline_expires(self) -> None:
        result = choose_move(self.state, "hard", time_limit=1e-9)
        self.assertEqual(result.completed_depth, 0)
        self.assertIn(result.action, rules.get_legal_actions(self.state))

    def test_easy_matches_greedy_with_same_seed(self) -> None:
        for state in generate_benchmark_positions(self.api, self.state, 5):
            easy = choose_move(state, "easy", rng=random.Random(32))
            greedy = choose_move(state, "greedy", rng=random.Random(32))
            self.assertEqual(easy.action, greedy.action)

    def test_replay_and_alternating_sides(self) -> None:
        games = []
        stats = play_match(self.api, self.state, "easy", "random", 2, game_log=games)
        self.assertEqual([g["p0"] for g in games], ["easy", "random"])
        self.assertEqual([g["seed"] for g in games], [2026, 2027])
        for game in games:
            replay(game)
        wins = sum(g["winner"] == i for i, g in enumerate(games))
        self.assertEqual(stats["wins_a"], wins)
        with self.assertRaises(ValueError):
            replay({**games[0], "winner": 99})
        with self.assertRaises(ValueError):
            summarize("easy", "random", games)

    def test_ply_cap_counts_as_draw(self) -> None:
        stats = play_match(self.api, self.state, "easy", "random", 2, max_plies=1)
        self.assertEqual((stats["wins_a"], stats["wins_b"], stats["draws"]), (0, 0, 2))
