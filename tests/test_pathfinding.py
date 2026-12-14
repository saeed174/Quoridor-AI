import random
import unittest

from core.constants import INITIAL_WALLS_PER_PLAYER, START_POSITIONS
from core.models import GameState
from pathfinding.bfs import shortest_path, shortest_path_length
from pathfinding.wall_validation import get_valid_walls, is_wall_valid, wall_rejection_reason

ALL_WALLS = [(o, r, c) for o in "HV" for r in range(8) for c in range(8)]


def make_state(walls=(), pawns=START_POSITIONS, walls_left=None, winner=None):
    left = walls_left or (INITIAL_WALLS_PER_PLAYER,) * 2
    return GameState(pawns, frozenset(walls), left, 0, winner)


class BfsTests(unittest.TestCase):
    def test_empty_board(self):
        state = make_state()
        for player in (0, 1):
            self.assertEqual(shortest_path_length(state, player), 8)
            self.assertEqual(shortest_path(state, player)[0], state.pawns[player])

    def test_detour_around_wall(self):
        self.assertEqual(shortest_path_length(make_state([("H", 7, 4)]), 0), 9)

    def test_already_on_goal(self):
        state = make_state(pawns=((0, 3), (4, 4)))
        self.assertEqual(shortest_path(state, 0), [(0, 3)])

    def test_opponent_is_not_an_obstacle(self):
        state = make_state(pawns=((5, 4), (4, 4)))
        self.assertEqual(shortest_path_length(state, 0), 5)

    def test_enclosed_pawn_has_no_path(self):
        state = make_state([("V", 0, 0), ("H", 1, 0)], pawns=((8, 4), (0, 0)))
        self.assertIsNone(shortest_path(state, 1))
        self.assertIsNone(shortest_path_length(state, 1))


class WallTests(unittest.TestCase):
    def test_overlap_and_crossing(self):
        state = make_state([("H", 3, 3)])
        for wall in (("H", 3, 3), ("H", 3, 2), ("H", 3, 4), ("V", 3, 3)):
            self.assertFalse(is_wall_valid(state, wall), wall)
        self.assertTrue(is_wall_valid(state, ("H", 3, 5)))

    def test_bounds_count_and_game_over(self):
        self.assertFalse(is_wall_valid(make_state(), ("H", 8, 0)))
        self.assertFalse(is_wall_valid(make_state(walls_left=(0, 10)), ("H", 0, 0)))
        self.assertFalse(is_wall_valid(make_state(winner=0), ("H", 0, 0)))

    def test_cannot_block_last_path(self):
        state = make_state([("V", 0, 0)], pawns=((8, 4), (0, 0)))
        self.assertIn("Player 1", wall_rejection_reason(state, ("H", 1, 0)))

    def test_fast_list_matches_single_checks(self):
        rng = random.Random(0)
        for _ in range(100):
            state = make_state(pawns=((rng.randint(1, 8), rng.randrange(9)),
                                      (rng.randint(0, 7), rng.randrange(9))))
            for wall in rng.sample(ALL_WALLS, 30):
                if is_wall_valid(state, wall):
                    state = make_state(state.walls | {wall}, state.pawns)
            expected = [w for w in ALL_WALLS if is_wall_valid(state, w)]
            self.assertEqual(get_valid_walls(state), expected)


if __name__ == "__main__":
    unittest.main()
