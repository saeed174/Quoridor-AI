"""Shared data model (Team Shared Standards, sections 4, 5 and 11)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple, Union

Position = Tuple[int, int]            # (row, col)
Wall = Tuple[str, int, int]           # ("H" | "V", row, col)
MoveAction = Tuple[str, int, int]     # ("MOVE", row, col)
WallAction = Tuple[str, str, int, int]  # ("WALL", "H" | "V", row, col)
Action = Union[MoveAction, WallAction]


@dataclass(frozen=True)
class GameState:
    pawns: Tuple[Position, Position]
    walls: frozenset
    walls_left: Tuple[int, int]
    current_player: int  # 0 or 1
    winner: Optional[int] = None


@dataclass(frozen=True)
class SearchResult:
    action: Action
    completed_depth: int
    nodes: int
    cutoffs: int
    elapsed_seconds: float
