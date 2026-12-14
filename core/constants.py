"""Shared board constants (see Team Shared Standards, section 16)."""

BOARD_SIZE = 9
WALL_ANCHOR_MAX = BOARD_SIZE - 2  # anchors range 0..7
WALLS_PER_PLAYER = 10
HARD_TIME_LIMIT = 2.0  # seconds per move

PLAYER_START = ((8, 4), (0, 4))
PLAYER_GOAL_ROW = (0, 8)

DIFFICULTIES = ("easy", "medium", "hard")
