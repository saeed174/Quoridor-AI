"""Comprehensive unit tests for Saeed's Quoridor AI module.

Run from the ``Quoridor-AI`` directory:
    python -m unittest discover -s tests -v
"""

from __future__ import annotations

import random
import unittest

from core.constants import (
    ACTION_MOVE,
    ACTION_WALL,
    HARD_TIME_LIMIT_SECONDS,
    PLAYER_0,
    PLAYER_1,
    TERMINAL_WIN_SCORE,
)
from core.models import GameState, SearchResult
from ai.alpha_beta import (
    alpha_beta_search,
    alpha_beta_search_with_score,
    iterative_deepening_search,
)
from ai.evaluation import (
    DEFAULT_WEIGHTS,
    EvaluationWeights,
    evaluate,
    evaluate_features,
    set_default_game_api,
)
from ai.levels import choose_move
from ai.minimax import minimax_search, minimax_search_with_score
from tests.mock_engine import (
    apply_action,
    create_mock_api,
    get_legal_actions,
    initial_state,
    is_legal_action,
    is_wall_valid,
    shortest_path_length,
)


def _build_diverse_test_states(api) -> list[GameState]:
    """Generate deterministic mid-game Quoridor states for equivalence and pruning tests."""
    states: list[GameState] = [initial_state()]

    # Hand-crafted tactical states
    states.append(
        GameState(
            pawns=((4, 4), (3, 4)),
            walls=frozenset({("H", 2, 3), ("V", 3, 5)}),
            walls_left=(9, 9),
            current_player=PLAYER_0,
            winner=None,
        )
    )
    states.append(
        GameState(
            pawns=((2, 4), (5, 4)),
            walls=frozenset({("H", 1, 3), ("H", 1, 5), ("H", 5, 3)}),
            walls_left=(7, 8),
            current_player=PLAYER_1,
            winner=None,
        )
    )
    states.append(
        GameState(
            pawns=((3, 1), (6, 7)),
            walls=frozenset({("H", 2, 0), ("V", 2, 1), ("H", 6, 6)}),
            walls_left=(0, 0),  # Pure pawn endgame (no walls left)
            current_player=PLAYER_0,
            winner=None,
        )
    )

    # Pseudo-random realistic game trajectories
    rng = random.Random(2026)
    state = initial_state()
    for step in range(18):
        legal = api.get_legal_actions(state)
        if not legal:
            break
        # Mix greedy-like pawn moves and random walls to build realistic positions
        pawn_moves = [a for a in legal if a[0] == ACTION_MOVE]
        wall_moves = [a for a in legal if a[0] == ACTION_WALL]
        if wall_moves and step % 3 == 1:
            action = rng.choice(wall_moves)
        else:
            action = rng.choice(pawn_moves)
        state = api.apply_action(state, action)
        if state.winner is not None:
            break
        if step in (3, 7, 11, 15):
            states.append(state)

    return states


class TestMockEngineSanity(unittest.TestCase):
    """Sanity tests ensuring the test-only mock engine obeys Quoridor rules."""

    def test_initial_state(self) -> None:
        state = initial_state()
        self.assertEqual(state.pawns, ((8, 4), (0, 4)))
        self.assertEqual(state.walls_left, (10, 10))
        self.assertEqual(state.current_player, PLAYER_0)
        self.assertIsNone(state.winner)
        self.assertEqual(shortest_path_length(state, PLAYER_0), 8)
        self.assertEqual(shortest_path_length(state, PLAYER_1), 8)

    def test_straight_and_diagonal_jumps(self) -> None:
        # Unblocked straight jump: P0 at (4, 4), P1 at (3, 4) -> P0 jumps to (2, 4)
        s_straight = GameState(
            pawns=((4, 4), (3, 4)),
            walls=frozenset(),
            walls_left=(10, 10),
            current_player=PLAYER_0,
        )
        moves = [a for a in get_legal_actions(s_straight) if a[0] == ACTION_MOVE]
        self.assertIn((ACTION_MOVE, 2, 4), moves)
        self.assertNotIn((ACTION_MOVE, 3, 3), moves)
        self.assertNotIn((ACTION_MOVE, 3, 5), moves)

        # Blocked straight jump by horizontal wall behind P1 -> diagonal moves allowed
        s_diag = GameState(
            pawns=((4, 4), (3, 4)),
            walls=frozenset({("H", 2, 4)}),
            walls_left=(9, 10),
            current_player=PLAYER_0,
        )
        diag_moves = [a for a in get_legal_actions(s_diag) if a[0] == ACTION_MOVE]
        self.assertNotIn((ACTION_MOVE, 2, 4), diag_moves)
        self.assertIn((ACTION_MOVE, 3, 3), diag_moves)
        self.assertIn((ACTION_MOVE, 3, 5), diag_moves)

    def test_wall_path_rule_rejects_complete_block(self) -> None:
        # Box P1 in at (0, 0) using ("H", 0, 0) which blocks (0,0)-(1,0) and (0,1)-(1,1).
        # Adding ("V", 0, 0) or ("V", 0, 1) completely traps P1 -> both must be rejected.
        # Adding ("V", 0, 2) still leaves (0,2)-(1,2) open -> must be accepted.
        walls = frozenset({("H", 0, 0)})
        state = GameState(
            pawns=((8, 4), (0, 0)),
            walls=walls,
            walls_left=(9, 10),
            current_player=PLAYER_0,
        )
        self.assertFalse(is_wall_valid(state, ("V", 0, 0)))
        self.assertFalse(is_wall_valid(state, ("V", 0, 1)))
        self.assertTrue(is_wall_valid(state, ("V", 0, 2)))


class TestEvaluationFunction(unittest.TestCase):
    """Tests for ai/evaluation.py."""

    def setUp(self) -> None:
        self.api = create_mock_api()
        set_default_game_api(self.api)

    def tearDown(self) -> None:
        set_default_game_api(None)

    def test_terminal_win_and_loss_scores(self) -> None:
        p0_win = GameState(
            pawns=((0, 4), (4, 4)),
            walls=frozenset(),
            walls_left=(8, 8),
            current_player=PLAYER_0,
            winner=PLAYER_0,
        )
        self.assertEqual(evaluate(p0_win, PLAYER_0), TERMINAL_WIN_SCORE)
        self.assertEqual(evaluate(p0_win, PLAYER_1), -TERMINAL_WIN_SCORE)

    def test_zero_sum_anti_symmetry(self) -> None:
        for state in _build_diverse_test_states(self.api):
            s0 = evaluate(state, PLAYER_0, api=self.api)
            s1 = evaluate(state, PLAYER_1, api=self.api)
            self.assertAlmostEqual(s0, -s1, places=9)

    def test_shorter_path_and_more_walls_increase_score(self) -> None:
        base = GameState(
            pawns=((5, 4), (3, 4)),
            walls=frozenset(),
            walls_left=(8, 8),
            current_player=PLAYER_0,
        )
        closer = GameState(
            pawns=((3, 4), (3, 4)),  # conceptual comparison replaced with non-overlapping cell
            walls=frozenset(),
            walls_left=(8, 8),
            current_player=PLAYER_0,
        )
        closer = GameState(
            pawns=((3, 3), (3, 4)),
            walls=frozenset(),
            walls_left=(8, 8),
            current_player=PLAYER_0,
        )
        more_walls = GameState(
            pawns=((5, 4), (3, 4)),
            walls=frozenset(),
            walls_left=(10, 6),
            current_player=PLAYER_0,
        )
        self.assertGreater(evaluate(closer, PLAYER_0), evaluate(base, PLAYER_0))
        self.assertGreater(evaluate(more_walls, PLAYER_0), evaluate(base, PLAYER_0))

    def test_jump_advantage_feature(self) -> None:
        # P0 directly behind P1 facing up with clear landing cell (2, 4)
        state = GameState(
            pawns=((4, 4), (3, 4)),
            walls=frozenset(),
            walls_left=(10, 10),
            current_player=PLAYER_0,
        )
        feats_p0 = evaluate_features(state, PLAYER_0, api=self.api)
        feats_p1 = evaluate_features(state, PLAYER_1, api=self.api)
        self.assertEqual(feats_p0["jump_advantage"], 1.0)
        self.assertEqual(feats_p1["jump_advantage"], -1.0)

    def test_weight_change_alters_ai_decision(self) -> None:
        """Section 3.4 requirement: changing a weight changes the AI's chosen move."""
        # P0 is on column 1 (unobstructed straight up), while P1 is at (2, 4) with ("H", 2, 2)
        # blocking cols 2-3. Extending the fence with ("H", 2, 4) adds +2 steps to P1's path
        # without hurting P0.
        # - With DEFAULT_WEIGHTS (wall_diff=5.5), gaining +2 steps (+20) minus wall cost (5.5)
        #   beats a 1-step pawn advance (+10), so the AI chooses a blocking WALL.
        # - With high wall conservation (wall_diff=25.0), spending a wall is too costly, so
        #   the AI chooses a pawn MOVE instead.
        state = GameState(
            pawns=((5, 1), (2, 4)),
            walls=frozenset({("H", 2, 2)}),
            walls_left=(8, 8),
            current_player=PLAYER_0,
        )
        conserve_wall_weights = EvaluationWeights(
            path_diff=DEFAULT_WEIGHTS.path_diff,
            wall_diff=25.0,
            closeness_diff=DEFAULT_WEIGHTS.closeness_diff,
            mobility_diff=DEFAULT_WEIGHTS.mobility_diff,
            center_diff=DEFAULT_WEIGHTS.center_diff,
            jump_advantage=DEFAULT_WEIGHTS.jump_advantage,
            tempo=DEFAULT_WEIGHTS.tempo,
        )

        res_default = alpha_beta_search(
            state,
            depth=3,
            weights=DEFAULT_WEIGHTS,
            api=self.api,
            max_wall_candidates=12,
        )
        res_conserve = alpha_beta_search(
            state,
            depth=3,
            weights=conserve_wall_weights,
            api=self.api,
            max_wall_candidates=12,
        )
        self.assertEqual(res_default.action[0], ACTION_WALL)
        self.assertEqual(res_conserve.action[0], ACTION_MOVE)
        self.assertNotEqual(res_default.action, res_conserve.action)

    def test_invalid_player_raises(self) -> None:
        with self.assertRaises(ValueError):
            evaluate(initial_state(), 2, api=self.api)


class TestDifficultyLevelsAndContracts(unittest.TestCase):
    """Tests for ai/levels.py, ai/minimax.py, and ai/alpha_beta.py contracts."""

    def setUp(self) -> None:
        self.api = create_mock_api()
        set_default_game_api(self.api)

    def tearDown(self) -> None:
        set_default_game_api(None)

    def test_all_levels_return_legal_action_and_search_result(self) -> None:
        state = initial_state()
        legal = set(get_legal_actions(state))

        for level in ("easy", "random", "greedy", "medium", "hard"):
            res = choose_move(
                state,
                level,
                time_limit=0.4 if level == "hard" else HARD_TIME_LIMIT_SECONDS,
                rng=random.Random(42),
            )
            self.assertIsInstance(res, SearchResult)
            self.assertIn(res.action, legal, f"Illegal action returned by {level}: {res.action}")
            self.assertGreaterEqual(res.elapsed_seconds, 0.0)
            self.assertGreaterEqual(res.nodes, 1)
            self.assertGreaterEqual(res.cutoffs, 0)
            if level == "medium":
                self.assertGreaterEqual(res.completed_depth, 3)
                self.assertEqual(res.cutoffs, 0)
            if level == "hard":
                self.assertLessEqual(res.elapsed_seconds, 0.45)

    def test_greedy_follows_shortest_path_including_jump(self) -> None:
        # P0 at (4, 4), P1 at (3, 4) -> jumping to (2, 4) drops distance from 4 to 2!
        state = GameState(
            pawns=((4, 4), (3, 4)),
            walls=frozenset(),
            walls_left=(10, 10),
            current_player=PLAYER_0,
        )
        res = choose_move(state, "greedy", rng=random.Random(1))
        self.assertEqual(res.action, (ACTION_MOVE, 2, 4))

    def test_medium_and_hard_take_immediate_win(self) -> None:
        winning_state = GameState(
            pawns=((1, 4), (7, 4)),
            walls=frozenset(),
            walls_left=(5, 5),
            current_player=PLAYER_0,
        )
        for level in ("greedy", "medium", "hard"):
            res = choose_move(winning_state, level, time_limit=0.5)
            self.assertEqual(res.action, (ACTION_MOVE, 0, 4), f"{level} missed immediate win")

    def test_medium_and_hard_block_opponent_one_move_win(self) -> None:
        # P1 is at (7, 4) about to win on row 8; P0 is at (4, 4) with walls available.
        # Blocking P1 with a horizontal wall ("H", 7, 3) or ("H", 7, 4) prevents immediate loss.
        danger_state = GameState(
            pawns=((4, 4), (7, 4)),
            walls=frozenset(),
            walls_left=(5, 0),
            current_player=PLAYER_0,
        )
        for level in ("medium", "hard"):
            res = choose_move(danger_state, level, time_limit=0.6)
            self.assertIn(
                res.action,
                {(ACTION_WALL, "H", 7, 3), (ACTION_WALL, "H", 7, 4)},
                f"{level} failed to block imminent opponent win: got {res.action}",
            )

    def test_hard_respects_strict_2s_limit_and_fallback_guarantee(self) -> None:
        state = GameState(
            pawns=((5, 4), (3, 4)),
            walls=frozenset({("H", 2, 3), ("V", 4, 4)}),
            walls_left=(8, 8),
            current_player=PLAYER_0,
        )
        # Standard 2-second limit check
        res_2s = choose_move(state, "hard", time_limit=HARD_TIME_LIMIT_SECONDS)
        self.assertTrue(is_legal_action(state, res_2s.action))
        self.assertLessEqual(res_2s.elapsed_seconds, HARD_TIME_LIMIT_SECONDS)
        self.assertGreaterEqual(res_2s.completed_depth, 3)

        # Extreme tiny budget forces fallback before depth 1 finishes
        res_tiny = iterative_deepening_search(state, time_limit=0.0001, api=self.api)
        self.assertTrue(is_legal_action(state, res_tiny.action))
        self.assertEqual(res_tiny.completed_depth, 0)

    def test_state_is_not_mutated(self) -> None:
        state = initial_state()
        snapshot = (state.pawns, set(state.walls), state.walls_left, state.current_player, state.winner)
        for level in ("easy", "medium", "hard"):
            choose_move(state, level, time_limit=0.25)
        self.assertEqual(
            snapshot,
            (state.pawns, set(state.walls), state.walls_left, state.current_player, state.winner),
        )

    def test_error_handling_for_invalid_inputs(self) -> None:
        term = GameState(
            pawns=((0, 4), (5, 4)),
            walls=frozenset(),
            walls_left=(10, 10),
            current_player=PLAYER_0,
            winner=PLAYER_0,
        )
        with self.assertRaises(ValueError):
            choose_move(term, "easy")
        with self.assertRaises(ValueError):
            choose_move(initial_state(), "impossible_level")
        with self.assertRaises(ValueError):
            choose_move(initial_state(), "medium", medium_depth=2)


class TestMinimaxAlphaBetaEquivalence(unittest.TestCase):
    """Mathematical correctness tests: Alpha-Beta and TT must match plain Minimax scores."""

    def setUp(self) -> None:
        self.api = create_mock_api()
        self.states = _build_diverse_test_states(self.api)

    def test_exact_score_equivalence_and_pruning_savings_depth_2_and_3(self) -> None:
        total_mm_nodes = 0
        total_ab_plain_nodes = 0
        total_ab_ordered_nodes = 0
        total_ab_tt_nodes = 0

        for idx, state in enumerate(self.states):
            for depth in (2, 3):
                mm_res, mm_score = minimax_search_with_score(
                    state,
                    depth=depth,
                    api=self.api,
                    max_wall_candidates=6,
                )
                ab_plain_res, ab_plain_score = alpha_beta_search_with_score(
                    state,
                    depth=depth,
                    api=self.api,
                    use_move_ordering=False,
                    use_transposition_table=False,
                    max_wall_candidates=6,
                )
                ab_ord_res, ab_ord_score = alpha_beta_search_with_score(
                    state,
                    depth=depth,
                    api=self.api,
                    use_move_ordering=True,
                    use_transposition_table=False,
                    max_wall_candidates=6,
                )
                ab_tt_res, ab_tt_score = alpha_beta_search_with_score(
                    state,
                    depth=depth,
                    api=self.api,
                    use_move_ordering=True,
                    use_transposition_table=True,
                    max_wall_candidates=6,
                )

                self.assertAlmostEqual(
                    mm_score,
                    ab_plain_score,
                    places=6,
                    msg=f"Plain AB score mismatch on state #{idx} depth {depth}",
                )
                self.assertAlmostEqual(
                    mm_score,
                    ab_ord_score,
                    places=6,
                    msg=f"Ordered AB score mismatch on state #{idx} depth {depth}",
                )
                self.assertAlmostEqual(
                    mm_score,
                    ab_tt_score,
                    places=6,
                    msg=f"Ordered AB+TT score mismatch on state #{idx} depth {depth}",
                )

                self.assertLessEqual(ab_plain_res.nodes, mm_res.nodes)
                if depth == 3:
                    total_mm_nodes += mm_res.nodes
                    total_ab_plain_nodes += ab_plain_res.nodes
                    total_ab_ordered_nodes += ab_ord_res.nodes
                    total_ab_tt_nodes += ab_tt_res.nodes

        # Aggregate pruning must show substantial node reductions
        self.assertLess(total_ab_plain_nodes, total_mm_nodes)
        self.assertLess(total_ab_ordered_nodes, total_ab_plain_nodes)
        self.assertLessEqual(total_ab_tt_nodes, total_ab_ordered_nodes)


if __name__ == "__main__":
    unittest.main()
