"""Pawn movement rules for two-player Quoridor (Owner: Ziad).

Implements Section 8 of the Quoridor AI Team Shared Standards:
- Normal orthogonal movement (up, down, left, right) across unblocked edges.
- Straight jump over an orthogonally adjacent opponent when no wall or board
  boundary blocks the landing cell directly behind the opponent.
- Diagonal detour around the adjacent opponent into an open perpendicular side
  cell strictly when the straight jump is blocked by a wall or board edge.
- No movement through walls, off the 9x9 board, or onto the opponent's square.
"""

from __future__ import annotations

from core.board_geometry import is_edge_blocked, is_in_bounds
from core.constants import ACTION_MOVE, PLAYER_0, PLAYER_1
from core.models import GameState, MoveAction, Position

# Canonical orthogonal directions: up, down, left, right (row, col).
ORTHOGONAL_DIRECTIONS: tuple[tuple[int, int], ...] = (
    (-1, 0),
    (1, 0),
    (0, -1),
    (0, 1),
)


def _validate_player(player: int) -> None:
    """Ensure ``player`` is a valid player index (0 or 1)."""
    if player not in (PLAYER_0, PLAYER_1):
        raise ValueError(f"Invalid player index {player!r}: expected {PLAYER_0} or {PLAYER_1}.")


def get_legal_pawn_destinations(
    state: GameState,
    player: int | None = None,
) -> list[Position]:
    """Return all legal destination cells ``(row, col)`` for ``player``'s pawn.

    Defaults to ``state.current_player`` when ``player`` is omitted. Returns an
    empty list if ``state.winner`` is already set. Never mutates ``state``.
    """
    active_player = state.current_player if player is None else player
    _validate_player(active_player)

    if state.winner is not None:
        return []

    opponent = PLAYER_1 if active_player == PLAYER_0 else PLAYER_0
    cur_pos = state.pawns[active_player]
    opp_pos = state.pawns[opponent]
    cur_r, cur_c = cur_pos
    walls = state.walls

    destinations: list[Position] = []
    for dr, dc in ORTHOGONAL_DIRECTIONS:
        adj_r, adj_c = cur_r + dr, cur_c + dc
        if not is_in_bounds(adj_r, adj_c):
            continue

        adj_pos: Position = (adj_r, adj_c)
        # A wall between the active pawn and the adjacent cell blocks both normal
        # steps and any jump or diagonal detour over an opponent on that cell.
        if is_edge_blocked(walls, cur_pos, adj_pos):
            continue

        if adj_pos != opp_pos:
            destinations.append(adj_pos)
            continue

        # Pawns are orthogonally adjacent with no intervening wall: attempt a
        # straight jump to the cell directly behind the opponent first.
        jump_r, jump_c = adj_r + dr, adj_c + dc
        straight_blocked = (
            not is_in_bounds(jump_r, jump_c)
            or is_edge_blocked(walls, opp_pos, (jump_r, jump_c))
        )
        if not straight_blocked:
            destinations.append((jump_r, jump_c))
        else:
            # Straight jump is blocked by a wall or board edge: allow diagonal
            # detours around the opponent into unblocked perpendicular side cells.
            side_directions = ((0, -1), (0, 1)) if dr != 0 else ((-1, 0), (1, 0))
            for sdr, sdc in side_directions:
                side_r, side_c = adj_r + sdr, adj_c + sdc
                if is_in_bounds(side_r, side_c) and not is_edge_blocked(
                    walls, opp_pos, (side_r, side_c)
                ):
                    destinations.append((side_r, side_c))

    return destinations


def get_legal_pawn_moves(
    state: GameState,
    player: int | None = None,
) -> list[MoveAction]:
    """Return all legal pawn movement actions ``("MOVE", row, col)`` for ``player``."""
    return [
        (ACTION_MOVE, row, col)
        for row, col in get_legal_pawn_destinations(state, player=player)
    ]
