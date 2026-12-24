"""Shared constants following the Quoridor AI Team Shared Standards.

All board dimensions, coordinates, action tags, and AI search limits are kept
here as the single source of truth so no module scatters magic literals.
"""

# Board dimensions (9x9 cells, 8x8 wall anchor grid)
BOARD_SIZE: int = 9
WALL_GRID_SIZE: int = 8  # Valid wall anchors satisfy 0 <= row, col <= 7

# Player identifiers and starting/goal layout
PLAYER_0: int = 0
PLAYER_1: int = 1
PLAYER_2: int = 2
PLAYER_3: int = 3
INITIAL_WALLS_PER_PLAYER: int = 10

# Bonus configuration limits (custom board sizes, wall counts, and 4-player mode)
SUPPORTED_BOARD_SIZES: tuple[int, ...] = (5, 7, 9, 11)
MIN_BOARD_SIZE: int = 5
MAX_BOARD_SIZE: int = 11
MIN_WALLS_PER_PLAYER: int = 0
MAX_WALLS_PER_PLAYER: int = 20
SUPPORTED_PLAYER_COUNTS: tuple[int, ...] = (2, 4)
DEFAULT_WALLS_BY_PLAYERS: dict[int, int] = {2: 10, 4: 5}

# Canonical (row, col) positions: Player 0 starts bottom center and moves toward row 0;
# Player 1 starts top center and moves toward row 8.
START_POSITIONS: tuple[tuple[int, int], tuple[int, int]] = ((8, 4), (0, 4))
GOAL_ROWS: tuple[int, int] = (0, 8)

# Canonical action tags and wall orientations
ACTION_MOVE: str = "MOVE"
ACTION_WALL: str = "WALL"
WALL_HORIZONTAL: str = "H"
WALL_VERTICAL: str = "V"

# Difficulty names supported by ai.levels.choose_move
DIFFICULTY_EASY: str = "easy"
DIFFICULTY_RANDOM: str = "random"
DIFFICULTY_GREEDY: str = "greedy"
DIFFICULTY_MEDIUM: str = "medium"
DIFFICULTY_HARD: str = "hard"

# Default Easy mode implementation ("greedy" follows shortest path; "random" picks uniformly)
DEFAULT_EASY_STRATEGY: str = DIFFICULTY_GREEDY

# AI search limits and terminal scoring constants
MEDIUM_SEARCH_DEPTH: int = 3
HARD_TIME_LIMIT_SECONDS: float = 2.0
HARD_TIME_SAFETY_MARGIN: float = 0.08
HARD_MAX_ITERATIVE_DEPTH: int = 20

# Terminal win/loss magnitude is strictly larger than any non-terminal heuristic score
TERMINAL_WIN_SCORE: float = 100_000.0
MATE_SCORE_THRESHOLD: float = 90_000.0

# Names used by the GUI, defined from the values above
WALL_ANCHOR_MAX: int = WALL_GRID_SIZE - 1
WALLS_PER_PLAYER: int = INITIAL_WALLS_PER_PLAYER
HARD_TIME_LIMIT: float = HARD_TIME_LIMIT_SECONDS
PLAYER_START: tuple[tuple[int, int], tuple[int, int]] = START_POSITIONS
PLAYER_GOAL_ROW: tuple[int, int] = GOAL_ROWS
DIFFICULTIES: tuple[str, str, str] = (DIFFICULTY_EASY, DIFFICULTY_MEDIUM, DIFFICULTY_HARD)
