"""Shared data model (Team Shared Standards, sections 4, 5 and 11).

Extended backward-compatibly with optional ``board_size`` (default 9) and
variable-length ``pawns`` / ``walls_left`` tuples (length 2 for standard
2-player Quoridor, length 4 for 4-player bonus mode).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple, Union

from core.constants import BOARD_SIZE

Position = Tuple[int, int]              # (row, col)
Wall = Tuple[str, int, int]             # ("H" | "V", row, col)
MoveAction = Tuple[str, int, int]       # ("MOVE", row, col)
WallAction = Tuple[str, str, int, int]  # ("WALL", "H" | "V", row, col)
Action = Union[MoveAction, WallAction]


@dataclass(frozen=True)
class GameState:
    pawns: Tuple[Position, ...]
    walls: frozenset
    walls_left: Tuple[int, ...]
    current_player: int  # 0..num_players - 1
    winner: Optional[int] = None
    board_size: int = BOARD_SIZE

    @property
    def num_players(self) -> int:
        """Number of players in this match (2 or 4)."""
        return len(self.pawns)

    @property
    def wall_grid_size(self) -> int:
        """Number of valid wall anchor coordinates along each axis (board_size - 1)."""
        return self.board_size - 1


@dataclass(frozen=True)
class SearchResult:
    action: Action
    completed_depth: int
    nodes: int
    cutoffs: int
    elapsed_seconds: float
