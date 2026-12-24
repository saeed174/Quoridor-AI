"""Pawn movement rules for 2-player and 4-player Quoridor (Owner: Ziad).

Implements Section 8 of the Quoridor AI Team Shared Standards plus official
4-player jumping rules and arbitrary board sizes:
- Normal orthogonal movement (up, down, left, right) across unblocked edges.
- Straight jump over an orthogonally adjacent opponent when no wall, board
  boundary, or third pawn blocks the landing cell directly behind them.
- Diagonal detour around the adjacent opponent into an open, unoccupied
  perpendicular side cell strictly when the straight jump is blocked.
- No movement through walls, off the board, or onto an occupied square.
"""

from __future__ import annotations

from core.board_geometry import is_edge_blocked, is_in_bounds
from core.constants import ACTION_MOVE
from core.models import GameState, MoveAction, Position

# Canonical orthogonal directions: up, down, left, right (row, col).
ORTHOGONAL_DIRECTIONS: tuple[tuple[int, int], ...] = (
    (-1, 0),
    (1, 0),
    (0, -1),
    (0, 1),
)


def _validate_player(player: int, num_players: int) -> None:
    """Ensure ``player`` is a valid player index in ``0 .. num_players - 1``."""
    if not isinstance(player, int) or isinstance(player, bool) or not (0 <= player < num_players):
        raise ValueError(
            f"Invalid player index {player!r}: expected an integer in 0..{num_players - 1}."
        )


def get_legal_pawn_destinations(
    state: GameState,
    player: int | None = None,
) -> list[Position]:
    """Return all legal destination cells ``(row, col)`` for ``player``'s pawn.

    Defaults to ``state.current_player`` when ``player`` is omitted. Returns an
    empty list if ``state.winner`` is already set. Never mutates ``state``.
    """
    active_player = state.current_player if player is None else player
    _validate_player(active_player, state.num_players)

    if state.winner is not None:
        return []

    board_size = state.board_size
    cur_pos = state.pawns[active_player]
    other_pawns = {pos for idx, pos in enumerate(state.pawns) if idx != active_player}
    cur_r, cur_c = cur_pos
    walls = state.walls

    destinations: list[Position] = []
    seen: set[Position] = set()

    def _add(pos: Position) -> None:
        if pos not in seen:
            seen.add(pos)
            destinations.append(pos)

    for dr, dc in ORTHOGONAL_DIRECTIONS:
        adj_r, adj_c = cur_r + dr, cur_c + dc
        if not is_in_bounds(adj_r, adj_c, board_size):
            continue

        adj_pos: Position = (adj_r, adj_c)
        # A wall between the active pawn and the adjacent cell blocks both normal
        # steps and any jump or diagonal detour over an opponent on that cell.
        if is_edge_blocked(walls, cur_pos, adj_pos):
            continue

        if adj_pos not in other_pawns:
            _add(adj_pos)
            continue

        # Pawns are orthogonally adjacent with no intervening wall: attempt a
        # straight jump to the cell directly behind the adjacent opponent first.
        # In 4-player mode, a third pawn directly behind also blocks the straight jump.
        jump_pos: Position = (adj_r + dr, adj_c + dc)
        straight_blocked = (
            not is_in_bounds(jump_pos[0], jump_pos[1], board_size)
            or is_edge_blocked(walls, adj_pos, jump_pos)
            or jump_pos in other_pawns
        )
        if not straight_blocked:
            _add(jump_pos)
        else:
            # Straight jump is blocked by a wall, board edge, or third pawn: allow
            # diagonal detours around the adjacent opponent into unoccupied open side cells.
            side_directions = ((0, -1), (0, 1)) if dr != 0 else ((-1, 0), (1, 0))
            for sdr, sdc in side_directions:
                side_pos: Position = (adj_r + sdr, adj_c + sdc)
                if (
                    is_in_bounds(side_pos[0], side_pos[1], board_size)
                    and side_pos not in other_pawns
                    and not is_edge_blocked(walls, adj_pos, side_pos)
                ):
                    _add(side_pos)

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
