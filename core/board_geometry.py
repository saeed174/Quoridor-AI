"""Shared board geometry helpers matching Section 6 of Team Shared Standards.

Wall orientation and anchor convention (on an N x N board with (N-1) x (N-1) anchors):
- ("H", r, c): horizontal wall on the boundary between row r and row r + 1,
  extending across columns c and c + 1. It blocks vertical movement between
  (r, c) <-> (r + 1, c) and between (r, c + 1) <-> (r + 1, c + 1).
- ("V", r, c): vertical wall on the boundary between column c and column c + 1,
  extending across rows r and r + 1. It blocks horizontal movement between
  (r, c) <-> (r, c + 1) and between (r + 1, c) <-> (r + 1, c + 1).

Supports both standard 2-player 9x9 Quoridor and bonus custom board sizes / 4-player mode.
"""

from __future__ import annotations

from typing import AbstractSet

from core.constants import (
    BOARD_SIZE,
    PLAYER_0,
    PLAYER_1,
    PLAYER_2,
    PLAYER_3,
    WALL_HORIZONTAL,
    WALL_VERTICAL,
)
from core.models import Position, Wall


def is_in_bounds(row: int, col: int, board_size: int = BOARD_SIZE) -> bool:
    """Return True if (row, col) is a valid cell on the ``board_size x board_size`` board."""
    return 0 <= row < board_size and 0 <= col < board_size


def is_wall_anchor_valid(wall: Wall, board_size: int = BOARD_SIZE) -> bool:
    """Return True if the wall has a valid orientation and anchor in ``0 .. board_size - 2``."""
    orientation, row, col = wall
    wall_grid_size = board_size - 1
    return (
        orientation in (WALL_HORIZONTAL, WALL_VERTICAL)
        and 0 <= row < wall_grid_size
        and 0 <= col < wall_grid_size
    )


def start_positions(
    num_players: int = 2,
    board_size: int = BOARD_SIZE,
) -> tuple[Position, ...]:
    """Return canonical starting pawn coordinates for 2-player or 4-player Quoridor."""
    mid = board_size // 2
    if num_players == 2:
        return ((board_size - 1, mid), (0, mid))
    if num_players == 4:
        return (
            (board_size - 1, mid),  # Player 0: bottom -> aims for row 0
            (0, mid),               # Player 1: top    -> aims for row board_size - 1
            (mid, 0),               # Player 2: left   -> aims for col board_size - 1
            (mid, board_size - 1),  # Player 3: right  -> aims for col 0
        )
    raise ValueError(f"Unsupported player count {num_players!r}: expected 2 or 4.")


def is_goal_cell(pos: Position, player: int, board_size: int = BOARD_SIZE) -> bool:
    """Return True if ``pos`` lies on ``player``'s target edge."""
    r, c = pos
    if player == PLAYER_0:
        return r == 0
    if player == PLAYER_1:
        return r == board_size - 1
    if player == PLAYER_2:
        return c == board_size - 1
    if player == PLAYER_3:
        return c == 0
    raise ValueError(f"Invalid player index {player!r}.")


def goal_direction(player: int) -> tuple[int, int]:
    """Return the unit orthogonal vector pointing directly toward ``player``'s goal edge."""
    if player == PLAYER_0:
        return (-1, 0)
    if player == PLAYER_1:
        return (1, 0)
    if player == PLAYER_2:
        return (0, 1)
    if player == PLAYER_3:
        return (0, -1)
    raise ValueError(f"Invalid player index {player!r}.")


def goal_distance_estimate(pos: Position, player: int, board_size: int = BOARD_SIZE) -> int:
    """Return straight-line grid distance from ``pos`` to ``player``'s goal edge (ignoring walls)."""
    r, c = pos
    if player == PLAYER_0:
        return r
    if player == PLAYER_1:
        return (board_size - 1) - r
    if player == PLAYER_2:
        return (board_size - 1) - c
    if player == PLAYER_3:
        return c
    raise ValueError(f"Invalid player index {player!r}.")


def wall_blocked_edges(wall: Wall) -> tuple[tuple[Position, Position], tuple[Position, Position]]:
    """Return the two canonical cell-to-cell undirected edges blocked by a wall.

    Each edge is ordered as (lower_cell, higher_cell) in row-major order.
    """
    orientation, r, c = wall
    if orientation == WALL_HORIZONTAL:
        return (((r, c), (r + 1, c)), ((r, c + 1), (r + 1, c + 1)))
    if orientation == WALL_VERTICAL:
        return (((r, c), (r, c + 1)), ((r + 1, c), (r + 1, c + 1)))
    raise ValueError(f"Invalid wall orientation: {orientation!r}")


def is_edge_blocked(walls: AbstractSet[Wall], pos_a: Position, pos_b: Position) -> bool:
    """Return True if any wall in ``walls`` blocks orthogonal movement between pos_a and pos_b."""
    r1, c1 = pos_a
    r2, c2 = pos_b
    dr = r2 - r1
    dc = c2 - c1

    if abs(dr) + abs(dc) != 1:
        raise ValueError(f"Cells {pos_a} and {pos_b} are not orthogonally adjacent.")

    if dr != 0:
        # Vertical step across the horizontal boundary below min(r1, r2) at column c1.
        boundary_row = r1 if r1 < r2 else r2
        return (
            (WALL_HORIZONTAL, boundary_row, c1) in walls
            or (WALL_HORIZONTAL, boundary_row, c1 - 1) in walls
        )

    # Horizontal step across the vertical boundary to the right of min(c1, c2) at row r1.
    boundary_col = c1 if c1 < c2 else c2
    return (
        (WALL_VERTICAL, r1, boundary_col) in walls
        or (WALL_VERTICAL, r1 - 1, boundary_col) in walls
    )


def walls_for_edge(
    pos_a: Position,
    pos_b: Position,
    board_size: int = BOARD_SIZE,
) -> tuple[Wall, ...]:
    """Return the 1 or 2 valid wall records that would block the orthogonal edge pos_a <-> pos_b."""
    r1, c1 = pos_a
    r2, c2 = pos_b
    dr = r2 - r1
    dc = c2 - c1

    if abs(dr) + abs(dc) != 1:
        raise ValueError(f"Cells {pos_a} and {pos_b} are not orthogonally adjacent.")

    wall_grid_size = board_size - 1
    candidates: list[Wall] = []
    if dr != 0:
        boundary_row = r1 if r1 < r2 else r2
        if 0 <= boundary_row < wall_grid_size:
            for anchor_col in (c1 - 1, c1):
                if 0 <= anchor_col < wall_grid_size:
                    candidates.append((WALL_HORIZONTAL, boundary_row, anchor_col))
    else:
        boundary_col = c1 if c1 < c2 else c2
        if 0 <= boundary_col < wall_grid_size:
            for anchor_row in (r1 - 1, r1):
                if 0 <= anchor_row < wall_grid_size:
                    candidates.append((WALL_VERTICAL, anchor_row, boundary_col))
    return tuple(candidates)


def walls_overlap_or_cross(wall: Wall, existing_walls: AbstractSet[Wall]) -> bool:
    """Return True if ``wall`` overlaps or crosses any wall in ``existing_walls``."""
    orientation, r, c = wall
    if wall in existing_walls:
        return True
    if orientation == WALL_HORIZONTAL:
        # Crossing vertical wall at the same anchor, or parallel overlap at c-1 / c+1.
        return (
            (WALL_VERTICAL, r, c) in existing_walls
            or (WALL_HORIZONTAL, r, c - 1) in existing_walls
            or (WALL_HORIZONTAL, r, c + 1) in existing_walls
        )
    if orientation == WALL_VERTICAL:
        # Crossing horizontal wall at the same anchor, or parallel overlap at r-1 / r+1.
        return (
            (WALL_HORIZONTAL, r, c) in existing_walls
            or (WALL_VERTICAL, r - 1, c) in existing_walls
            or (WALL_VERTICAL, r + 1, c) in existing_walls
        )
    raise ValueError(f"Invalid wall orientation: {orientation!r}")
