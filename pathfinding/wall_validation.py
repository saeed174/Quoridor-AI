"""The single authoritative implementation of wall legality.

Supports both standard 2-player 9x9 Quoridor and bonus custom board sizes / 4-player mode.
"""
from __future__ import annotations

from core.board_geometry import is_wall_anchor_valid, wall_blocked_edges, walls_overlap_or_cross
from core.constants import WALL_HORIZONTAL, WALL_VERTICAL
from core.models import GameState, Position, Wall
from pathfinding.bfs import find_path_to_goal

Edge = tuple[Position, Position]


def wall_rejection_reason(state: GameState, wall: Wall) -> str | None:
    """Return why the current player cannot place ``wall``, or None if it is legal."""
    if state.winner is not None:
        return "The game is already over."
    if state.walls_left[state.current_player] <= 0:
        return "No walls left."
    if not is_wall_anchor_valid(wall, state.board_size):
        max_anchor = state.wall_grid_size - 1
        return f"Wall must be H or V with row and col from 0 to {max_anchor}."
    if walls_overlap_or_cross(wall, state.walls):
        return "Wall overlaps or crosses an existing wall."

    walls = state.walls | {wall}
    for player in range(state.num_players):
        if find_path_to_goal(state.pawns[player], player, walls, state.board_size) is None:
            return f"Wall would block Player {player}'s last path to the goal."
    return None


def is_wall_valid(state: GameState, wall: Wall) -> bool:
    """Return True if the current player may place ``wall``. Never mutates ``state``."""
    return wall_rejection_reason(state, wall) is None


def _path_edges(path: list[Position] | None) -> set[Edge]:
    """Edges along ``path``, ordered the same way as ``wall_blocked_edges``."""
    if path is None:
        return set()
    return {(min(a, b), max(a, b)) for a, b in zip(path, path[1:])}


def get_valid_walls(state: GameState) -> list[Wall]:
    """Return every legal wall for the current player.

    Gives the same result as calling ``is_wall_valid`` on all anchor slots, but much
    faster: a wall that cuts none of the players' current routes cannot remove them,
    so BFS only reruns for a player whose route the wall cuts.
    """
    if state.winner is not None or state.walls_left[state.current_player] <= 0:
        return []

    board_size = state.board_size
    wall_grid_size = state.wall_grid_size
    routes = [
        (
            player,
            state.pawns[player],
            _path_edges(find_path_to_goal(state.pawns[player], player, state.walls, board_size)),
        )
        for player in range(state.num_players)
    ]
    valid: list[Wall] = []
    for orientation in (WALL_HORIZONTAL, WALL_VERTICAL):
        for row in range(wall_grid_size):
            for col in range(wall_grid_size):
                wall = (orientation, row, col)
                if walls_overlap_or_cross(wall, state.walls):
                    continue
                blocked = wall_blocked_edges(wall)
                walls = state.walls | {wall}
                if all(
                    edges.isdisjoint(blocked)
                    or find_path_to_goal(pawn, player, walls, board_size) is not None
                    for player, pawn, edges in routes
                ):
                    valid.append(wall)
    return valid
