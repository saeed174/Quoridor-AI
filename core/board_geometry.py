"""Shared board geometry helpers matching Section 6 of Team Shared Standards.

Wall orientation and anchor convention:
- ("H", r, c): horizontal wall on the boundary between row r and row r + 1,
  extending across columns c and c + 1. It blocks vertical movement between
  (r, c) <-> (r + 1, c) and between (r, c + 1) <-> (r + 1, c + 1).
- ("V", r, c): vertical wall on the boundary between column c and column c + 1,
  extending across rows r and r + 1. It blocks horizontal movement between
  (r, c) <-> (r, c + 1) and between (r + 1, c) <-> (r + 1, c + 1).
"""

from typing import AbstractSet

from core.constants import BOARD_SIZE, WALL_GRID_SIZE, WALL_HORIZONTAL, WALL_VERTICAL
from core.models import Position, Wall


def is_in_bounds(row: int, col: int) -> bool:
    """Return True if (row, col) is a valid cell on the 9x9 board."""
    return 0 <= row < BOARD_SIZE and 0 <= col < BOARD_SIZE


def is_wall_anchor_valid(wall: Wall) -> bool:
    """Return True if the wall has a valid orientation and anchor in 0..7."""
    orientation, row, col = wall
    return (
        orientation in (WALL_HORIZONTAL, WALL_VERTICAL)
        and 0 <= row < WALL_GRID_SIZE
        and 0 <= col < WALL_GRID_SIZE
    )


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


def walls_for_edge(pos_a: Position, pos_b: Position) -> tuple[Wall, ...]:
    """Return the 1 or 2 valid wall records that would block the orthogonal edge pos_a <-> pos_b."""
    r1, c1 = pos_a
    r2, c2 = pos_b
    dr = r2 - r1
    dc = c2 - c1

    if abs(dr) + abs(dc) != 1:
        raise ValueError(f"Cells {pos_a} and {pos_b} are not orthogonally adjacent.")

    candidates: list[Wall] = []
    if dr != 0:
        boundary_row = r1 if r1 < r2 else r2
        if 0 <= boundary_row < WALL_GRID_SIZE:
            for anchor_col in (c1 - 1, c1):
                if 0 <= anchor_col < WALL_GRID_SIZE:
                    candidates.append((WALL_HORIZONTAL, boundary_row, anchor_col))
    else:
        boundary_col = c1 if c1 < c2 else c2
        if 0 <= boundary_col < WALL_GRID_SIZE:
            for anchor_row in (r1 - 1, r1):
                if 0 <= anchor_row < WALL_GRID_SIZE:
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
