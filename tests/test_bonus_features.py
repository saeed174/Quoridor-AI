"""Comprehensive tests for all Section 5 bonus features:

1. Custom board sizes (5x5, 7x7, 9x9, 11x11) and custom wall counts (0..20)
2. 4-player mode (4 goal edges, cyclic turns, 3-pawn jump blocking, BFS path rule, AI)
3. Undo & Redo (GameHistory + GUI HvH / HvC / 4P undo/redo)
4. Game state Saving & Loading (JSON schema, validation, Undo/Redo preservation, GUI round-trip)
"""

from __future__ import annotations

import json
import random
import tempfile
import unittest
from pathlib import Path

from ai.evaluation import evaluate, set_default_game_api
from ai.levels import choose_move
from core.constants import (
    ACTION_MOVE,
    ACTION_WALL,
    PLAYER_0,
    PLAYER_1,
    PLAYER_2,
    PLAYER_3,
    SUPPORTED_BOARD_SIZES,
    WALL_HORIZONTAL,
    WALL_VERTICAL,
)
from core.models import GameState
from game.movement import get_legal_pawn_destinations
from game.rules import (
    apply_action,
    get_legal_actions,
    get_winner,
    initial_state,
    is_legal_action,
    is_terminal,
)
from game.serialization import GameHistory, load_game, save_game
from pathfinding.bfs import shortest_path, shortest_path_length
from pathfinding.wall_validation import get_valid_walls, is_wall_valid
from ui.main import QuoridorApp


class TestCustomBoardSizesAndWalls(unittest.TestCase):
    """Bonus: custom board sizes (5, 7, 9, 11) and custom wall counts (0..20)."""

    def setUp(self) -> None:
        set_default_game_api(None)

    def test_supported_board_sizes_and_wall_counts(self) -> None:
        for size in SUPPORTED_BOARD_SIZES:
            st = initial_state(num_players=2, board_size=size, walls_per_player=6)
            mid = size // 2
            self.assertEqual(st.board_size, size)
            self.assertEqual(st.wall_grid_size, size - 1)
            self.assertEqual(st.pawns, ((size - 1, mid), (0, mid)))
            self.assertEqual(st.walls_left, (6, 6))
            self.assertEqual(shortest_path_length(st, PLAYER_0), size - 1)
            self.assertEqual(shortest_path_length(st, PLAYER_1), size - 1)

            # All 2 * (size-1)^2 walls are valid on an empty board
            valid_walls = get_valid_walls(st)
            self.assertEqual(len(valid_walls), 2 * (size - 1) * (size - 1))
            # Wall at anchor == size - 1 is out of bounds
            self.assertFalse(is_wall_valid(st, (WALL_HORIZONTAL, size - 1, 0)))
            self.assertTrue(is_wall_valid(st, (WALL_HORIZONTAL, size - 2, size - 2)))

    def test_zero_walls_and_invalid_configuration_rejected(self) -> None:
        st = initial_state(num_players=2, board_size=5, walls_per_player=0)
        legal = get_legal_actions(st)
        self.assertTrue(all(a[0] == ACTION_MOVE for a in legal))
        self.assertFalse(is_legal_action(st, (ACTION_WALL, WALL_HORIZONTAL, 0, 0)))

        for bad_size in (3, 6, 8, 12, 13):
            with self.assertRaises(ValueError):
                initial_state(board_size=bad_size)
        for bad_walls in (-1, 21):
            with self.assertRaises(ValueError):
                initial_state(walls_per_player=bad_walls)
        with self.assertRaises(ValueError):
            initial_state(num_players=3)

    def test_ai_plays_legally_on_custom_board_sizes(self) -> None:
        for size in (5, 7, 11):
            st = initial_state(num_players=2, board_size=size, walls_per_player=4)
            for level in ("easy", "medium", "hard"):
                res = choose_move(st, level, time_limit=0.35, rng=random.Random(11))
                self.assertTrue(
                    is_legal_action(st, res.action),
                    f"{level} returned illegal move {res.action} on {size}x{size}",
                )


class TestFourPlayerMode(unittest.TestCase):
    """Bonus: 4-player Quoridor rules, pathfinding, jumping, and AI."""

    def setUp(self) -> None:
        set_default_game_api(None)

    def test_four_player_initial_state_and_turn_rotation(self) -> None:
        st = initial_state(num_players=4, board_size=9)
        self.assertEqual(st.num_players, 4)
        self.assertEqual(st.pawns, ((8, 4), (0, 4), (4, 0), (4, 8)))
        self.assertEqual(st.walls_left, (5, 5, 5, 5))
        for p in range(4):
            self.assertEqual(shortest_path_length(st, p), 8)
            path = shortest_path(st, p)
            self.assertIsNotNone(path)
            self.assertEqual(path[0], st.pawns[p])

        # Verify cyclic turn order: 0 -> 1 -> 2 -> 3 -> 0
        moves = [
            (ACTION_MOVE, 7, 4),  # P0 up
            (ACTION_MOVE, 1, 4),  # P1 down
            (ACTION_MOVE, 4, 1),  # P2 right
            (ACTION_MOVE, 4, 7),  # P3 left
        ]
        for expected_player, act in enumerate(moves):
            self.assertEqual(st.current_player, expected_player)
            st = apply_action(st, act)
        self.assertEqual(st.current_player, PLAYER_0)

    def test_four_player_goal_detection_for_p2_and_p3(self) -> None:
        # P2 aims for col board_size - 1
        st2 = GameState(
            pawns=((4, 2), (0, 2), (2, 3), (2, 1)),
            walls=frozenset(),
            walls_left=(3, 3, 3, 3),
            current_player=PLAYER_2,
            board_size=5,
        )
        win2 = apply_action(st2, (ACTION_MOVE, 2, 4))
        self.assertTrue(is_terminal(win2))
        self.assertEqual(get_winner(win2), PLAYER_2)
        self.assertEqual(win2.current_player, PLAYER_2)

        # P3 aims for col 0
        st3 = GameState(
            pawns=((4, 2), (0, 2), (2, 3), (2, 1)),
            walls=frozenset(),
            walls_left=(3, 3, 3, 3),
            current_player=PLAYER_3,
            board_size=5,
        )
        win3 = apply_action(st3, (ACTION_MOVE, 2, 0))
        self.assertTrue(is_terminal(win3))
        self.assertEqual(get_winner(win3), PLAYER_3)
        self.assertEqual(win3.current_player, PLAYER_3)

    def test_four_player_third_pawn_blocks_straight_jump_and_allows_diagonal(self) -> None:
        # P0 at (4, 4), P1 directly above at (3, 4), P2 directly behind P1 at (2, 4),
        # and P3 on P1's left at (3, 3). P0 cannot jump onto P2 (2, 4) nor detour onto P3 (3, 3),
        # so only the open right diagonal detour (3, 5) is allowed around P1!
        st = GameState(
            pawns=((4, 4), (3, 4), (2, 4), (3, 3)),
            walls=frozenset(),
            walls_left=(5, 5, 5, 5),
            current_player=PLAYER_0,
            board_size=9,
        )
        dests = set(get_legal_pawn_destinations(st))
        self.assertIn((3, 5), dests)
        self.assertNotIn((2, 4), dests)
        self.assertNotIn((3, 3), dests)
        self.assertNotIn((3, 4), dests)

    def test_four_player_bfs_path_rule_protects_all_four_players(self) -> None:
        # Box P2 in at top-left corner (0, 0) aiming for col 4 on a 5x5 board:
        # ("V", 0, 0) blocks (0,0)-(0,1) and (1,0)-(1,1); adding ("H", 1, 0) seals P2 completely!
        st = GameState(
            pawns=((4, 2), (0, 2), (0, 0), (2, 4)),
            walls=frozenset({(WALL_VERTICAL, 0, 0)}),
            walls_left=(3, 3, 3, 3),
            current_player=PLAYER_0,
            board_size=5,
        )
        self.assertFalse(is_wall_valid(st, (WALL_HORIZONTAL, 1, 0)))
        self.assertNotIn((ACTION_WALL, WALL_HORIZONTAL, 1, 0), get_legal_actions(st))
        with self.assertRaisesRegex(ValueError, "Player 2"):
            apply_action(st, (ACTION_WALL, WALL_HORIZONTAL, 1, 0))

    def test_four_player_ai_moves_are_legal(self) -> None:
        st = initial_state(num_players=4, board_size=7, walls_per_player=4)
        for p in range(4):
            score = evaluate(st, p)
            self.assertIsInstance(score, float)
        for level in ("easy", "medium", "hard"):
            res = choose_move(st, level, time_limit=0.35, rng=random.Random(9))
            self.assertTrue(is_legal_action(st, res.action))
            st = apply_action(st, res.action)


class TestUndoRedoAndSaveLoad(unittest.TestCase):
    """Bonus: GameHistory Undo/Redo and JSON Save/Load round-trips & validation."""

    def test_game_history_undo_redo_and_branch_clear(self) -> None:
        s0 = initial_state(board_size=7, walls_per_player=5)
        hist = GameHistory(s0)
        self.assertFalse(hist.can_undo)
        self.assertFalse(hist.can_redo)

        a1 = (ACTION_MOVE, 5, 3)
        s1 = apply_action(s0, a1)
        hist.push(s1, a1)

        a2 = (ACTION_WALL, WALL_HORIZONTAL, 1, 2)
        s2 = apply_action(s1, a2)
        hist.push(s2, a2)

        self.assertTrue(hist.can_undo)
        self.assertEqual(hist.undo_count, 2)

        # Undo 1 -> s1
        e1 = hist.undo()
        self.assertEqual(e1.state, s1)
        self.assertEqual(e1.last_action, a1)
        self.assertTrue(hist.can_redo)

        # Redo 1 -> s2
        e2 = hist.redo()
        self.assertEqual(e2.state, s2)
        self.assertEqual(e2.last_action, a2)
        self.assertFalse(hist.can_redo)

        # Undo 1 then play a different move -> redo stack clears
        hist.undo()
        alt_action = (ACTION_MOVE, 1, 3)
        s_alt = apply_action(s1, alt_action)
        hist.push(s_alt, alt_action)
        self.assertFalse(hist.can_redo)
        self.assertEqual(hist.current.state, s_alt)

    def test_save_and_load_roundtrip_preserves_4p_custom_size_and_history(self) -> None:
        s0 = initial_state(num_players=4, board_size=7, walls_per_player=4)
        hist = GameHistory(s0)
        a1 = (ACTION_MOVE, 5, 3)
        s1 = apply_action(s0, a1)
        hist.push(s1, a1)
        a2 = (ACTION_WALL, WALL_VERTICAL, 2, 2)
        s2 = apply_action(s1, a2)
        hist.push(s2, a2)
        # Undo once so both undo and redo stacks are non-empty when saved!
        hist.undo()

        with tempfile.TemporaryDirectory() as tmp:
            save_path = Path(tmp) / "match.json"
            save_game(
                save_path,
                hist.current.state,
                mode="4p_ai",
                difficulty="hard",
                human_players=(0,),
                last_action=hist.current.last_action,
                history=hist,
            )
            loaded = load_game(save_path)

            self.assertEqual(loaded.state, s1)
            self.assertEqual(loaded.mode, "4p_ai")
            self.assertEqual(loaded.difficulty, "hard")
            self.assertEqual(loaded.human_players, (0,))
            self.assertEqual(loaded.last_action, a1)
            self.assertEqual(len(loaded.undo_entries), 2)
            self.assertEqual(len(loaded.redo_entries), 1)
            self.assertEqual(loaded.redo_entries[0].state, s2)

    def test_load_game_rejects_corrupted_or_illegal_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad_json = Path(tmp) / "bad.json"
            bad_json.write_text("{not valid json", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_game(bad_json)

            crossing = Path(tmp) / "crossing.json"
            crossing.write_text(
                json.dumps(
                    {
                        "version": 1,
                        "mode": "hvh",
                        "difficulty": "medium",
                        "state": {
                            "board_size": 9,
                            "pawns": [[8, 4], [0, 4]],
                            "walls": [["H", 3, 3], ["V", 3, 3]],
                            "walls_left": [9, 9],
                            "current_player": 0,
                            "winner": None,
                        },
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "Overlapping or crossing"):
                load_game(crossing)


class TestBonusFeaturesInGUI(unittest.TestCase):
    """End-to-end headless Tkinter GUI smoke test for all 4 bonus features."""

    def test_gui_custom_size_4p_undo_redo_and_save_load(self) -> None:
        app = QuoridorApp()
        app.withdraw()
        try:
            app.update()
            # Start a 4-player 7x7 match with 3 walls each
            app.start_game("4p_human", "easy", 0, board_size=7, walls_per_player=3)
            app.update()
            scr = app.screen
            self.assertEqual(scr.state.num_players, 4)
            self.assertEqual(scr.state.board_size, 7)
            self.assertEqual(scr.state.walls_left, (3, 3, 3, 3))

            # Make two legal moves (P0 up, P1 down)
            scr._cell_clicked(5, 3)
            scr._cell_clicked(1, 3)
            self.assertEqual(scr.state.current_player, PLAYER_2)
            self.assertTrue(scr.history.can_undo)

            # Undo back to P1's turn, then Redo back to P2's turn
            self.assertTrue(scr.undo())
            self.assertEqual(scr.state.current_player, PLAYER_1)
            self.assertTrue(scr.history.can_redo)
            self.assertTrue(scr.redo())
            self.assertEqual(scr.state.current_player, PLAYER_2)

            # Save to disk and reload via QuoridorApp.load_saved_game
            with tempfile.TemporaryDirectory() as tmp:
                path = str(Path(tmp) / "gui_save.json")
                scr.save_to_file(path)
                loaded = load_game(path)
                app.load_saved_game(loaded)
                app.update()
                reloaded_scr = app.screen
                self.assertEqual(reloaded_scr.state.pawns, ((5, 3), (1, 3), (3, 0), (3, 6)))
                self.assertEqual(reloaded_scr.state.current_player, PLAYER_2)
                self.assertTrue(reloaded_scr.history.can_undo)
        finally:
            app.destroy()


if __name__ == "__main__":
    unittest.main()
