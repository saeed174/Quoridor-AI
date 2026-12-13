"""Shared immutable data models for Quoridor AI.

Definitions match Sections 4, 5, and 11 of Quoridor_Team_Shared_Standards_EN.pdf.
"""

from dataclasses import dataclass

Position = tuple[int, int]  # (row, col), each in 0..8
Wall = tuple[str, int, int]  # ("H" or "V", row, col), anchor each in 0..7
MoveAction = tuple[str, int, int]  # ("MOVE", row, col)
WallAction = tuple[str, str, int, int]  # ("WALL", "H" or "V", row, col)
Action = MoveAction | WallAction


@dataclass(frozen=True)
class GameState:
    """Immutable snapshot of a two-player Quoridor game state.

    pawns[0] and walls_left[0] always correspond to Player 0;
    pawns[1] and walls_left[1] always correspond to Player 1.
    """

    pawns: tuple[Position, Position]
    walls: frozenset[Wall]
    walls_left: tuple[int, int]
    current_player: int  # 0 or 1
    winner: int | None = None  # None, 0, or 1


@dataclass(frozen=True)
class SearchResult:
    """Standard return contract for ai.levels.choose_move and search algorithms."""

    action: Action
    completed_depth: int
    nodes: int
    cutoffs: int
    elapsed_seconds: float
