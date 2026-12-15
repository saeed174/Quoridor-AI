"""Comprehensive unit and integration tests for Ziad's Game Engine (game/).

Covers all Game Engine requirements from Section 18 of Team Shared Standards:
- Board / State initialization and immutability
- Orthogonal movement, board boundaries, and wall blocking
- Straight jumps and diagonal detours (and rejection of ordinary diagonals)
- Wall validation & path rule delegation to Mohamed's pathfinding module
- Turn switching, win detection, terminal state handling, and error validation
- Complete Human vs Human matches through code and live AI/GUI integration

Run from the ``Quoridor-AI`` root directory:
    python -m unittest discover -s tests -v
"""

from __future__ import annotations

import random
import unittest

from ai.evaluation import resolve_game_api, set_default_game_api
from ai.levels import choose_move
from core.constants import (
    ACTION_MOVE,
    ACTION_WALL,
    BOARD_SIZE,
    INITIAL_WALLS_PER_PLAYER,
    PLAYER_0,
    PLAYER_1,
    START_POSITIONS,
    WALL_GRID_SIZE,
    WALL_HORIZONTAL,
    WALL_VERTICAL,
)
from core.models import GameState
from game.movement import get_legal_pawn_destinations, get_legal_pawn_moves
from game.rules import (
    action_rejection_reason,
    apply_action,
    get_legal_actions,
    get_winner,
    initial_state,
    is_legal_action,
    is_terminal,
)
from tests import mock_engine


def _make_state(
    pawns=((8, 4), (0, 4)),
    walls=(),
    walls_left=(10, 10),
    current_player=PLAYER_0,
    winner=None,
) -> GameState:
    return GameState(
        pawns=pawns,
        walls=frozenset(walls),
        walls_left=walls_left,
        current_player=current_player,
        winner=winner,
    )


class TestInitialStateAndImmutability(unittest.TestCase):
    """Board / State contract tests."""

    def test_initial_state_canonical_values(self) -> None:
        state = initial_state()
        self.assertEqual(state.pawns, START_POSITIONS)
        self.assertEqual(state.pawns, ((8, 4), (0, 4)))
        self.assertEqual(state.walls, frozenset())
        self.assertIsInstance(state.walls, frozenset)
        self.assertEqual(
            state.walls_left,
            (INITIAL_WALLS_PER_PLAYER, INITIAL_WALLS_PER_PLAYER),
        )
        self.assertEqual(state.current_player, PLAYER_0)
        self.assertIsNone(state.winner)
        self.assertFalse(is_terminal(state))
        self.assertIsNone(get_winner(state))

        # Both pawns start inside the 9x9 board.
        for r, c in state.pawns:
            self.assertTrue(0 <= r < BOARD_SIZE and 0 <= c < BOARD_SIZE)

    def test_initial_legal_actions_count(self) -> None:
        state = initial_state()
        legal = get_legal_actions(state)
        pawn_moves = [a for a in legal if a[0] == ACTION_MOVE]
        wall_moves = [a for a in legal if a[0] == ACTION_WALL]

        # From (8, 4), Player 0 can move up, left, or right (down is off-board).
        self.assertEqual(
            set(pawn_moves),
            {(ACTION_MOVE, 7, 4), (ACTION_MOVE, 8, 3), (ACTION_MOVE, 8, 5)},
        )
        # On an empty board, all 2 * 8 * 8 = 128 walls are legal.
        self.assertEqual(len(wall_moves), 2 * WALL_GRID_SIZE * WALL_GRID_SIZE)
        self.assertEqual(len(legal), len(set(legal)))

    def test_apply_action_does_not_mutate_original_state(self) -> None:
        original = initial_state()
        snapshot = (
            original.pawns,
            frozenset(original.walls),
            original.walls_left,
            original.current_player,
            original.winner,
        )

        after_move = apply_action(original, (ACTION_MOVE, 7, 4))
        after_wall = apply_action(original, (ACTION_WALL, WALL_HORIZONTAL, 3, 3))

        self.assertEqual(
            snapshot,
            (
                original.pawns,
                original.walls,
                original.walls_left,
                original.current_player,
                original.winner,
            ),
        )
        self.assertEqual(after_move.pawns, ((7, 4), (0, 4)))
        self.assertEqual(after_move.current_player, PLAYER_1)
        self.assertEqual(after_wall.pawns, ((8, 4), (0, 4)))
        self.assertIn((WALL_HORIZONTAL, 3, 3), after_wall.walls)
        self.assertEqual(after_wall.walls_left, (9, 10))
        self.assertEqual(after_wall.current_player, PLAYER_1)


class TestPawnMovement(unittest.TestCase):
    """Orthogonal movement, board boundaries, and wall blocking tests."""

    def test_four_orthogonal_directions_in_center(self) -> None:
        state = _make_state(pawns=((4, 4), (0, 0)))
        self.assertEqual(
            set(get_legal_pawn_destinations(state)),
            {(3, 4), (5, 4), (4, 3), (4, 5)},
        )

    def test_board_boundaries_prevent_off_board_moves(self) -> None:
        # Top-left corner for P1 (row 0 is P1's start, not goal)
        top_left = _make_state(pawns=((8, 8), (0, 0)), current_player=PLAYER_1)
        self.assertEqual(set(get_legal_pawn_destinations(top_left)), {(1, 0), (0, 1)})
        self.assertFalse(is_legal_action(top_left, (ACTION_MOVE, -1, 0)))
        self.assertFalse(is_legal_action(top_left, (ACTION_MOVE, 0, -1)))

        # Bottom-right corner for P0 (row 8 is P0's start, not goal)
        bottom_right = _make_state(pawns=((8, 8), (0, 0)), current_player=PLAYER_0)
        self.assertEqual(set(get_legal_pawn_destinations(bottom_right)), {(7, 8), (8, 7)})
        self.assertFalse(is_legal_action(bottom_right, (ACTION_MOVE, 9, 8)))
        self.assertFalse(is_legal_action(bottom_right, (ACTION_MOVE, 8, 9)))

    def test_walls_block_both_covered_edges(self) -> None:
        # ("H", 3, 4) blocks (3,4)<->(4,4) and (3,5)<->(4,5).
        # ("V", 4, 3) blocks (4,3)<->(4,4) and (5,3)<->(5,4).
        walls = [(WALL_HORIZONTAL, 3, 4), (WALL_VERTICAL, 4, 3)]
        state_a = _make_state(pawns=((4, 4), (0, 0)), walls=walls)
        self.assertEqual(set(get_legal_pawn_destinations(state_a)), {(5, 4), (4, 5)})

        # Check the second segment of both walls too.
        state_b = _make_state(pawns=((4, 5), (0, 0)), walls=walls)
        self.assertNotIn((3, 5), get_legal_pawn_destinations(state_b))
        self.assertIn((5, 5), get_legal_pawn_destinations(state_b))

        state_c = _make_state(pawns=((5, 4), (0, 0)), walls=walls)
        self.assertNotIn((5, 3), get_legal_pawn_destinations(state_c))
        self.assertIn((5, 5), get_legal_pawn_destinations(state_c))

    def test_ordinary_diagonal_and_distant_moves_rejected(self) -> None:
        state = _make_state(pawns=((4, 4), (1, 1)))
        for bad_dest in ((3, 3), (3, 5), (5, 3), (5, 5), (4, 4), (2, 4), (4, 6)):
            self.assertFalse(is_legal_action(state, (ACTION_MOVE, *bad_dest)))


class TestJumpingAndDiagonalDetours(unittest.TestCase):
    """Straight jump and blocked-jump diagonal detour rules."""

    def test_straight_jumps_all_four_directions_without_diagonals(self) -> None:
        cases = [
            ((4, 4), (3, 4), (2, 4), {(3, 3), (3, 5)}),  # jump up
            ((4, 4), (5, 4), (6, 4), {(5, 3), (5, 5)}),  # jump down
            ((4, 4), (4, 3), (4, 2), {(3, 3), (5, 3)}),  # jump left
            ((4, 4), (4, 5), (4, 6), {(3, 5), (5, 5)}),  # jump right
        ]
        for p0, p1, expected_jump, forbidden_diags in cases:
            state = _make_state(pawns=(p0, p1), current_player=PLAYER_0)
            dests = set(get_legal_pawn_destinations(state))
            self.assertIn(expected_jump, dests)
            self.assertNotIn(p1, dests)
            for diag in forbidden_diags:
                self.assertNotIn(diag, dests)

    def test_wall_between_pawns_blocks_both_jump_and_diagonals(self) -> None:
        # Horizontal wall between P0 at (4, 4) and P1 at (3, 4).
        state = _make_state(
            pawns=((4, 4), (3, 4)),
            walls=[(WALL_HORIZONTAL, 3, 4)],
            current_player=PLAYER_0,
        )
        dests = set(get_legal_pawn_destinations(state))
        self.assertEqual(dests, {(5, 4), (4, 3), (4, 5)})

    def test_wall_behind_opponent_allows_diagonal_detours(self) -> None:
        # Vertical adjacency: P0 at (4, 4), P1 at (3, 4), wall behind P1 at ("H", 2, 4).
        v_state = _make_state(
            pawns=((4, 4), (3, 4)),
            walls=[(WALL_HORIZONTAL, 2, 4)],
            current_player=PLAYER_0,
        )
        self.assertEqual(
            set(get_legal_pawn_destinations(v_state)),
            {(5, 4), (4, 3), (4, 5), (3, 3), (3, 5)},
        )

        # Horizontal adjacency: P0 at (4, 4), P1 at (4, 5), wall behind P1 at ("V", 4, 5).
        h_state = _make_state(
            pawns=((4, 4), (4, 5)),
            walls=[(WALL_VERTICAL, 4, 5)],
            current_player=PLAYER_0,
        )
        self.assertEqual(
            set(get_legal_pawn_destinations(h_state)),
            {(3, 4), (5, 4), (4, 3), (3, 5), (5, 5)},
        )

    def test_board_edge_behind_opponent_allows_diagonal_detours(self) -> None:
        # P1 still on starting row (0, 4), P0 directly below at (1, 4).
        # Straight jump (-1, 4) is off-board -> P0 can detour to (0, 3) or (0, 5) to win!
        state = _make_state(pawns=((1, 4), (0, 4)), current_player=PLAYER_0)
        dests = set(get_legal_pawn_destinations(state))
        self.assertIn((0, 3), dests)
        self.assertIn((0, 5), dests)
        self.assertNotIn((0, 4), dests)

        # Left edge: P1 at (4, 0), P0 at (4, 1) -> detours to (3, 0) and (5, 0).
        left_edge = _make_state(pawns=((4, 1), (4, 0)), current_player=PLAYER_0)
        self.assertEqual(
            set(get_legal_pawn_destinations(left_edge)),
            {(3, 1), (5, 1), (4, 2), (3, 0), (5, 0)},
        )

        # Corner opponent: P1 at (0, 0), P0 at (1, 0) -> only in-bounds detour (0, 1).
        corner = _make_state(pawns=((1, 0), (0, 0)), current_player=PLAYER_0)
        self.assertEqual(set(get_legal_pawn_destinations(corner)), {(2, 0), (1, 1), (0, 1)})

    def test_diagonal_detour_blocked_by_side_wall(self) -> None:
        # P0 at (4, 4), P1 at (3, 4); straight jump blocked by ("H", 2, 4),
        # right diagonal blocked by ("V", 3, 4) -> only left diagonal (3, 3) is legal.
        one_side = _make_state(
            pawns=((4, 4), (3, 4)),
            walls=[(WALL_HORIZONTAL, 2, 4), (WALL_VERTICAL, 3, 4)],
            current_player=PLAYER_0,
        )
        dests = set(get_legal_pawn_destinations(one_side))
        self.assertIn((3, 3), dests)
        self.assertNotIn((3, 5), dests)
        self.assertNotIn((2, 4), dests)

        # Both sides of (3, 4) blocked by ("V", 3, 4) and ("V", 3, 3): those vertical
        # walls also block (4, 4)<->(4, 5) and (4, 4)<->(4, 3), leaving only (5, 4).
        u_trap = _make_state(
            pawns=((4, 4), (3, 4)),
            walls=[(WALL_HORIZONTAL, 2, 4), (WALL_VERTICAL, 3, 4), (WALL_VERTICAL, 3, 3)],
            current_player=PLAYER_0,
        )
        self.assertEqual(set(get_legal_pawn_destinations(u_trap)), {(5, 4)})


class TestWallRulesAndPathPreservation(unittest.TestCase):
    """Wall placement rules and delegation to Mohamed's pathfinding module."""

    def test_wall_bounds_overlap_crossing_and_count(self) -> None:
        state = _make_state(walls=[(WALL_HORIZONTAL, 3, 3)])
        # Out of bounds & bad orientation
        for bad_wall in (
            (ACTION_WALL, WALL_HORIZONTAL, -1, 3),
            (ACTION_WALL, WALL_HORIZONTAL, 8, 3),
            (ACTION_WALL, WALL_VERTICAL, 3, 8),
            (ACTION_WALL, "D", 3, 3),
        ):
            self.assertFalse(is_legal_action(state, bad_wall))
            with self.assertRaises(ValueError):
                apply_action(state, bad_wall)

        # Duplicate, parallel overlap (c-1, c+1), and crossing ("V", 3, 3)
        for conflict in (
            (ACTION_WALL, WALL_HORIZONTAL, 3, 3),
            (ACTION_WALL, WALL_HORIZONTAL, 3, 2),
            (ACTION_WALL, WALL_HORIZONTAL, 3, 4),
            (ACTION_WALL, WALL_VERTICAL, 3, 3),
        ):
            self.assertFalse(is_legal_action(state, conflict))
            with self.assertRaises(ValueError):
                apply_action(state, conflict)

        # Non-overlapping wall is valid and decrements walls_left
        ok_wall = (ACTION_WALL, WALL_HORIZONTAL, 3, 5)
        self.assertTrue(is_legal_action(state, ok_wall))
        nxt = apply_action(state, ok_wall)
        self.assertIn((WALL_HORIZONTAL, 3, 5), nxt.walls)
        self.assertEqual(nxt.walls_left, (9, 10))
        self.assertEqual(nxt.current_player, PLAYER_1)

        # Zero walls remaining rejects all wall placements
        no_walls = _make_state(walls_left=(0, 5), current_player=PLAYER_0)
        self.assertFalse(is_legal_action(no_walls, (ACTION_WALL, WALL_HORIZONTAL, 0, 0)))
        self.assertTrue(all(a[0] == ACTION_MOVE for a in get_legal_actions(no_walls)))
        with self.assertRaisesRegex(ValueError, "No walls left"):
            apply_action(no_walls, (ACTION_WALL, WALL_HORIZONTAL, 0, 0))

    def test_path_rule_rejects_complete_block_and_allows_detour(self) -> None:
        # P1 boxed into top-left by ("H", 0, 0):
        # - ("V", 0, 0) crosses ("H", 0, 0) at anchor (0, 0) -> rejected for crossing.
        # - ("V", 0, 1) does not cross, but seals P1's last route -> rejected by path rule.
        state = _make_state(pawns=((8, 4), (0, 0)), walls=[(WALL_HORIZONTAL, 0, 0)])
        legal = set(get_legal_actions(state))

        crossing_wall = (ACTION_WALL, WALL_VERTICAL, 0, 0)
        self.assertFalse(is_legal_action(state, crossing_wall))
        self.assertNotIn(crossing_wall, legal)
        with self.assertRaisesRegex(ValueError, "overlaps or crosses"):
            apply_action(state, crossing_wall)

        trapping_wall = (ACTION_WALL, WALL_VERTICAL, 0, 1)
        self.assertFalse(is_legal_action(state, trapping_wall))
        self.assertNotIn(trapping_wall, legal)
        with self.assertRaisesRegex(ValueError, "Player 1"):
            apply_action(state, trapping_wall)

        # Also verify path rule rejects completely blocking Player 0.
        state_p0 = _make_state(
            pawns=((8, 0), (0, 4)),
            walls=[(WALL_HORIZONTAL, 7, 0)],
            current_player=PLAYER_1,
        )
        trap_p0 = (ACTION_WALL, WALL_VERTICAL, 7, 1)
        self.assertFalse(is_legal_action(state_p0, trap_p0))
        with self.assertRaisesRegex(ValueError, "Player 0"):
            apply_action(state_p0, trap_p0)

        # ("V", 0, 2) leaves an escape route via (0,2)->(1,2).
        detour_wall = (ACTION_WALL, WALL_VERTICAL, 0, 2)
        self.assertTrue(is_legal_action(state, detour_wall))
        self.assertIn(detour_wall, legal)
        nxt = apply_action(state, detour_wall)
        self.assertIn((WALL_VERTICAL, 0, 2), nxt.walls)

    def test_legal_actions_match_is_legal_and_reference_mock_across_random_play(self) -> None:
        rng = random.Random(42)
        state = initial_state()
        for _ in range(30):
            if is_terminal(state):
                break
            legal = get_legal_actions(state)
            legal_set = set(legal)
            self.assertEqual(len(legal), len(legal_set))

            # Exact agreement with the contract-compliant reference mock engine.
            self.assertEqual(legal_set, set(mock_engine.get_legal_actions(state)))

            # Verify every pawn move and every wall agrees with is_legal_action.
            for action in legal:
                self.assertTrue(is_legal_action(state, action))
            for o in (WALL_HORIZONTAL, WALL_VERTICAL):
                for r in range(WALL_GRID_SIZE):
                    for c in range(WALL_GRID_SIZE):
                        act = (ACTION_WALL, o, r, c)
                        self.assertEqual(is_legal_action(state, act), act in legal_set)

            action = rng.choice(legal)
            state = apply_action(state, action)


class TestTurnsWinsAndValidation(unittest.TestCase):
    """Turn switching, win detection, terminal lock, and malformed input guards."""

    def test_win_on_any_goal_row_cell_for_both_players(self) -> None:
        for col in range(BOARD_SIZE):
            s0 = _make_state(pawns=((1, col), (4, 4)), current_player=PLAYER_0)
            win0 = apply_action(s0, (ACTION_MOVE, 0, col))
            self.assertTrue(is_terminal(win0))
            self.assertEqual(get_winner(win0), PLAYER_0)
            self.assertEqual(win0.winner, PLAYER_0)
            # Section 10: current_player remains the winning player.
            self.assertEqual(win0.current_player, PLAYER_0)
            self.assertEqual(get_legal_actions(win0), [])
            self.assertFalse(is_legal_action(win0, (ACTION_MOVE, 1, col)))
            with self.assertRaises(ValueError):
                apply_action(win0, (ACTION_MOVE, 1, col))

            s1 = _make_state(pawns=((4, 4), (7, col)), current_player=PLAYER_1)
            win1 = apply_action(s1, (ACTION_MOVE, 8, col))
            self.assertTrue(is_terminal(win1))
            self.assertEqual(get_winner(win1), PLAYER_1)
            self.assertEqual(win1.winner, PLAYER_1)
            self.assertEqual(win1.current_player, PLAYER_1)
            self.assertEqual(get_legal_actions(win1), [])

    def test_win_via_straight_jump_and_diagonal_detour(self) -> None:
        # P0 at (2, 4), P1 at (1, 4) -> P0 jumps straight onto (0, 4) and wins.
        s_jump = _make_state(pawns=((2, 4), (1, 4)), current_player=PLAYER_0)
        win_jump = apply_action(s_jump, (ACTION_MOVE, 0, 4))
        self.assertEqual(get_winner(win_jump), PLAYER_0)
        self.assertEqual(win_jump.current_player, PLAYER_0)

        # P0 at (1, 4), P1 at (0, 4) -> P0 detours diagonally to (0, 5) and wins.
        s_diag = _make_state(pawns=((1, 4), (0, 4)), current_player=PLAYER_0)
        win_diag = apply_action(s_diag, (ACTION_MOVE, 0, 5))
        self.assertEqual(get_winner(win_diag), PLAYER_0)
        self.assertEqual(win_diag.current_player, PLAYER_0)

    def test_malformed_actions_and_invalid_player_handled_cleanly(self) -> None:
        state = initial_state()
        malformed = [
            "MOVE",
            (),
            ("STEP", 7, 4),
            (ACTION_MOVE, 7),
            (ACTION_MOVE, 7, 4, 0),
            (ACTION_MOVE, True, False),
            (ACTION_MOVE, 7.0, 4.0),
            (ACTION_MOVE, "7", "4"),
            (ACTION_WALL, "H", 0),
            (ACTION_WALL, "H", True, 0),
            (ACTION_WALL, "H", "0", "0"),
            (ACTION_WALL, 123, 0, 0),
        ]
        for bad in malformed:
            self.assertFalse(is_legal_action(state, bad), bad)  # type: ignore[arg-type]
            self.assertIsNotNone(action_rejection_reason(state, bad))  # type: ignore[arg-type]
            with self.assertRaises(ValueError):
                apply_action(state, bad)  # type: ignore[arg-type]

        bad_player_state = _make_state(current_player=2)
        with self.assertRaises(ValueError):
            get_legal_actions(bad_player_state)
        with self.assertRaises(ValueError):
            get_legal_pawn_moves(bad_player_state)

    def test_synthetic_goal_row_state_without_winner_flag(self) -> None:
        synthetic = _make_state(pawns=((0, 2), (5, 5)), current_player=PLAYER_1, winner=None)
        self.assertTrue(is_terminal(synthetic))
        self.assertEqual(get_winner(synthetic), PLAYER_0)
        self.assertEqual(get_legal_actions(synthetic), [])


class TestHumanVsHumanAndIntegration(unittest.TestCase):
    """Deliverable verification: Human vs Human via code + live AI/GUI wiring."""

    def test_full_human_vs_human_match_through_code(self) -> None:
        """Run a full Human vs Human match exercising moves, walls, jumps, and victory."""
        scripted_actions = [
            (ACTION_MOVE, 7, 4),                   # P0 advances
            (ACTION_MOVE, 1, 4),                   # P1 advances
            (ACTION_WALL, WALL_HORIZONTAL, 1, 4),  # P0 blocks P1
            (ACTION_MOVE, 1, 3),                   # P1 sidesteps left
            (ACTION_MOVE, 6, 4),                   # P0 advances
            (ACTION_MOVE, 2, 3),                   # P1 goes around wall
            (ACTION_MOVE, 5, 4),                   # P0 advances
            (ACTION_MOVE, 3, 3),                   # P1 advances
            (ACTION_MOVE, 4, 4),                   # P0 advances
            (ACTION_MOVE, 3, 4),                   # P1 moves in front of P0
            (ACTION_MOVE, 2, 4),                   # P0 straight-jumps over P1!
            (ACTION_WALL, WALL_HORIZONTAL, 0, 3),  # P1 blocks (0,3)-(1,3) and (0,4)-(1,4)
            (ACTION_MOVE, 2, 3),                   # P0 steps left around ("H", 1, 4)
            (ACTION_MOVE, 4, 4),                   # P1 advances
            (ACTION_MOVE, 1, 3),                   # P0 steps up toward goal
            (ACTION_MOVE, 5, 4),                   # P1 advances
            (ACTION_MOVE, 1, 2),                   # P0 steps left around ("H", 0, 3)
            (ACTION_MOVE, 6, 4),                   # P1 advances
            (ACTION_MOVE, 0, 2),                   # P0 reaches goal row 0 and wins!
        ]

        state = initial_state()
        history: list[GameState] = [state]
        for idx, action in enumerate(scripted_actions):
            self.assertFalse(is_terminal(state), f"Ended early at ply {idx}")
            self.assertEqual(state.current_player, idx % 2)
            if idx == 12:
                # Edge (2,4)<->(1,4) is blocked by P0's earlier wall ("H", 1, 4).
                self.assertFalse(is_legal_action(state, (ACTION_MOVE, 1, 4)))
            if idx == 16:
                # Edge (1,3)<->(0,3) is blocked by P1's wall ("H", 0, 3).
                self.assertFalse(is_legal_action(state, (ACTION_MOVE, 0, 3)))
            self.assertTrue(is_legal_action(state, action), f"Expected legal action {action}")
            state = apply_action(state, action)
            history.append(state)

        self.assertTrue(is_terminal(state))
        self.assertEqual(get_winner(state), PLAYER_0)
        self.assertEqual(state.current_player, PLAYER_0)
        self.assertEqual(state.pawns[PLAYER_0], (0, 2))
        self.assertEqual(state.walls_left, (9, 9))
        # Earlier states in history remain untouched.
        self.assertEqual(history[0], initial_state())
        self.assertEqual(len(history[0].walls), 0)

    def test_gui_adapter_and_ai_use_authoritative_game_rules(self) -> None:
        from ui import engine_adapter

        self.assertEqual(engine_adapter.ENGINE_SOURCE, "game.rules")
        self.assertEqual(engine_adapter.AI_SOURCE, "ai.levels")
        self.assertEqual(engine_adapter.new_game(), initial_state())

        # Clear any test override so AI resolves the real game.rules + pathfinding.bfs.
        set_default_game_api(None)
        api = resolve_game_api()
        self.assertIs(api.get_legal_actions, get_legal_actions)
        self.assertIs(api.apply_action, apply_action)

        # Play one turn with each AI difficulty against the real engine.
        state = initial_state()
        for level in ("easy", "medium", "hard"):
            res = choose_move(
                state,
                level,
                time_limit=0.35,
                rng=random.Random(7),
            )
            self.assertTrue(is_legal_action(state, res.action))
            state = apply_action(state, res.action)


if __name__ == "__main__":
    unittest.main()
