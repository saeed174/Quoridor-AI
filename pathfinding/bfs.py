"""Shortest routes to the goal row (Breadth-First Search).

Only walls and the board edge block the search. The opponent pawn is ignored
because it moves during the game (Team Shared Standards, section 7).
"""
from __future__ import annotations

from collections import deque
from typing import AbstractSet

from core.board_geometry import is_edge_blocked, is_in_bounds
from core.constants import GOAL_ROWS
from core.models import GameState, Position, Wall


def find_path(start: Position, goal_row: int, walls: AbstractSet[Wall]) -> list[Position] | None:
    """Return a shortest route ``[start, ..., goal cell]``, or None if none exists."""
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
            if nxt == start or nxt in parent or not is_in_bounds(*nxt):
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


def shortest_path(state: GameState, player: int) -> list[Position] | None:
    """Return ``player``'s shortest route, including the current cell, or None."""
    return find_path(state.pawns[player], GOAL_ROWS[player], state.walls)


def shortest_path_length(state: GameState, player: int) -> int | None:
    """Return the number of steps in ``player``'s shortest route, or None."""
    path = shortest_path(state, player)
    return None if path is None else len(path) - 1
