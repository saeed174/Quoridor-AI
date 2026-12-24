"""Shortest routes to the goal edge (Breadth-First Search).

Only walls and the board edge block the search. Opponent pawns are ignored
because they move during the game (Team Shared Standards, section 7).
Supports both standard 2-player 9x9 boards and bonus custom board sizes / 4-player mode.
"""
from __future__ import annotations

from collections import deque
from typing import AbstractSet

from core.board_geometry import (
    goal_direction,
    is_edge_blocked,
    is_goal_cell,
    is_in_bounds,
)
from core.constants import BOARD_SIZE
from core.models import GameState, Position, Wall


def _goal_ordered_directions(player: int) -> tuple[tuple[int, int], ...]:
    """Order orthogonal directions with the player's goal direction first."""
    fdr, fdc = goal_direction(player)
    if fdr != 0:
        return ((fdr, 0), (0, -1), (0, 1), (-fdr, 0))
    return ((0, fdc), (-1, 0), (1, 0), (0, -fdc))


def find_path(
    start: Position,
    goal_row: int,
    walls: AbstractSet[Wall],
    board_size: int = BOARD_SIZE,
) -> list[Position] | None:
    """Return a shortest route ``[start, ..., goal_row cell]``, or None if none exists."""
    if start[0] == goal_row:
        return [start]

    # Trying the goal direction first gives predictable routes among equal lengths.
    forward = -1 if goal_row < start[0] else 1
    directions = ((forward, 0), (0, -1), (0, 1), (-forward, 0))

    parent: dict[Position, Position] = {}
    queue: deque[Position] = deque([start])
    while queue:
        current = queue.popleft()
        for dr, dc in directions:
            nxt = (current[0] + dr, current[1] + dc)
            if nxt == start or nxt in parent or not is_in_bounds(*nxt, board_size=board_size):
                continue
            if is_edge_blocked(walls, current, nxt):
                continue
            parent[nxt] = current
            if nxt[0] == goal_row:
                path = [nxt]
                while path[-1] != start:
                    path.append(parent[path[-1]])
                path.reverse()
                return path
            queue.append(nxt)
    return None


def find_path_to_goal(
    start: Position,
    player: int,
    walls: AbstractSet[Wall],
    board_size: int = BOARD_SIZE,
) -> list[Position] | None:
    """Return a shortest route from ``start`` to ``player``'s goal edge, or None.

    Works for Player 0 (row 0), Player 1 (row N-1), Player 2 (col N-1), and Player 3 (col 0).
    """
    if is_goal_cell(start, player, board_size):
        return [start]

    directions = _goal_ordered_directions(player)
    parent: dict[Position, Position] = {}
    queue: deque[Position] = deque([start])
    while queue:
        current = queue.popleft()
        for dr, dc in directions:
            nxt = (current[0] + dr, current[1] + dc)
            if nxt == start or nxt in parent or not is_in_bounds(*nxt, board_size=board_size):
                continue
            if is_edge_blocked(walls, current, nxt):
                continue
            parent[nxt] = current
            if is_goal_cell(nxt, player, board_size):
                path = [nxt]
                while path[-1] != start:
                    path.append(parent[path[-1]])
                path.reverse()
                return path
            queue.append(nxt)
    return None


def shortest_path(state: GameState, player: int) -> list[Position] | None:
    """Return ``player``'s shortest route, including the current cell, or None."""
    return find_path_to_goal(state.pawns[player], player, state.walls, state.board_size)


def shortest_path_length(state: GameState, player: int) -> int | None:
    """Return the number of steps in ``player``'s shortest route, or None."""
    path = shortest_path(state, player)
    return None if path is None else len(path) - 1
