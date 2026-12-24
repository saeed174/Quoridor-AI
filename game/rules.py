"""Authoritative Quoridor Game Engine & Rules (Owner: Ziad).

Single source of truth for game state initialization, legal action generation,
action validation, immutable state transitions, turn management, and win detection
per docs/TEAM_CONTRACT.md and Quoridor Team Shared Standards (Sections 8-10).

Supports standard 2-player 9x9 Quoridor (default) as well as bonus 4-player mode
and custom board sizes / wall counts. Wall legality and path preservation are
delegated to ``pathfinding.wall_validation``; pawn movement lives in ``game.movement``.
"""

from __future__ import annotations

from core.board_geometry import is_goal_cell, is_in_bounds, start_positions
from core.constants import (
    ACTION_MOVE,
    ACTION_WALL,
    BOARD_SIZE,
    DEFAULT_WALLS_BY_PLAYERS,
    MAX_BOARD_SIZE,
    MAX_WALLS_PER_PLAYER,
    MIN_BOARD_SIZE,
    MIN_WALLS_PER_PLAYER,
    PLAYER_0,
    SUPPORTED_PLAYER_COUNTS,
)
from core.models import Action, GameState, Position, Wall
from game.movement import get_legal_pawn_destinations, get_legal_pawn_moves
from pathfinding.wall_validation import (
    get_valid_walls,
    is_wall_valid,
    wall_rejection_reason,
)


def _is_strict_int(value: object) -> bool:
    """Return True for integers, excluding ``bool`` (which subclasses ``int``)."""
    return isinstance(value, int) and not isinstance(value, bool)


def _validate_current_player(state: GameState) -> int:
    """Validate and return ``state.current_player`` (must be in ``0..num_players-1``)."""
    if (
        not _is_strict_int(state.current_player)
        or not (0 <= state.current_player < state.num_players)
    ):
        raise ValueError(
            f"Invalid current_player {state.current_player!r}: "
            f"expected an integer in 0..{state.num_players - 1}."
        )
    return state.current_player


def initial_state(
    num_players: int = 2,
    board_size: int = BOARD_SIZE,
    walls_per_player: int | None = None,
) -> GameState:
    """Create and return the canonical starting Quoridor GameState.

    Defaults to standard 2-player 9x9 Quoridor with 10 walls per player.
    In 4-player mode, defaults to 5 walls per player (20 total) per official rules.
    """
    if not _is_strict_int(num_players) or num_players not in SUPPORTED_PLAYER_COUNTS:
        raise ValueError(
            f"Unsupported num_players {num_players!r}: expected one of {SUPPORTED_PLAYER_COUNTS}."
        )
    if (
        not _is_strict_int(board_size)
        or not (MIN_BOARD_SIZE <= board_size <= MAX_BOARD_SIZE)
        or board_size % 2 == 0
    ):
        raise ValueError(
            f"Unsupported board_size {board_size!r}: "
            f"expected an odd integer between {MIN_BOARD_SIZE} and {MAX_BOARD_SIZE}."
        )

    wall_count = (
        DEFAULT_WALLS_BY_PLAYERS[num_players]
        if walls_per_player is None
        else walls_per_player
    )
    if (
        not _is_strict_int(wall_count)
        or not (MIN_WALLS_PER_PLAYER <= wall_count <= MAX_WALLS_PER_PLAYER)
    ):
        raise ValueError(
            f"Unsupported walls_per_player {wall_count!r}: "
            f"expected an integer between {MIN_WALLS_PER_PLAYER} and {MAX_WALLS_PER_PLAYER}."
        )

    return GameState(
        pawns=start_positions(num_players=num_players, board_size=board_size),
        walls=frozenset(),
        walls_left=tuple(wall_count for _ in range(num_players)),
        current_player=PLAYER_0,
        winner=None,
        board_size=board_size,
    )


def get_winner(state: GameState) -> int | None:
    """Return the winning player index, or ``None`` if no winner exists yet."""
    if state.winner is not None:
        return state.winner
    for player, pos in enumerate(state.pawns):
        if is_goal_cell(pos, player, state.board_size):
            return player
    return None


def is_terminal(state: GameState) -> bool:
    """Return ``True`` when a winner exists and the match has ended."""
    return get_winner(state) is not None


def get_legal_actions(state: GameState) -> list[Action]:
    """Return all legal pawn moves and wall placements for ``state.current_player``.

    Returns an empty list if the game is over. This function is the single
    source of truth for legal actions consumed by both the GUI and the AI.
    """
    _validate_current_player(state)
    if is_terminal(state):
        return []

    actions: list[Action] = list(get_legal_pawn_moves(state))
    for orientation, row, col in get_valid_walls(state):
        actions.append((ACTION_WALL, orientation, row, col))
    return actions


def action_rejection_reason(state: GameState, action: Action) -> str | None:
    """Return a human-readable rejection reason if ``action`` is illegal, else ``None``."""
    player = _validate_current_player(state)
    winner = get_winner(state)
    if winner is not None:
        return f"The game is already over (Player {winner} won)."

    if not isinstance(action, tuple) or not action:
        return f"Invalid action {action!r}: expected a MOVE or WALL tuple."

    kind = action[0]
    if kind == ACTION_MOVE:
        if len(action) != 3 or not (_is_strict_int(action[1]) and _is_strict_int(action[2])):
            return (
                f"Invalid MOVE action {action!r}: "
                f"expected ({ACTION_MOVE!r}, row, col) with integer coordinates."
            )
        dest: Position = (action[1], action[2])  # type: ignore[assignment]
        if not is_in_bounds(dest[0], dest[1], state.board_size):
            return f"Illegal move to {dest}: destination is outside the board."
        if dest in state.pawns:
            return f"Illegal move to {dest}: destination cell is occupied."
        if dest not in get_legal_pawn_destinations(state):
            return (
                f"Illegal move to {dest} for Player {player} "
                f"from {state.pawns[player]}."
            )
        return None

    if kind == ACTION_WALL:
        if (
            len(action) != 4
            or not isinstance(action[1], str)
            or not (_is_strict_int(action[2]) and _is_strict_int(action[3]))
        ):
            return (
                f"Invalid WALL action {action!r}: "
                f"expected ({ACTION_WALL!r}, 'H'|'V', row, col) with integer anchor coordinates."
            )
        wall: Wall = (action[1], action[2], action[3])  # type: ignore[assignment]
        return wall_rejection_reason(state, wall)

    return f"Unknown action type {kind!r}: expected {ACTION_MOVE!r} or {ACTION_WALL!r}."


def is_legal_action(state: GameState, action: Action) -> bool:
    """Return ``True`` iff ``action`` is legal for ``state.current_player``."""
    _validate_current_player(state)
    if is_terminal(state):
        return False
    if not isinstance(action, tuple) or not action:
        return False

    kind = action[0]
    if kind == ACTION_MOVE:
        if len(action) != 3 or not (_is_strict_int(action[1]) and _is_strict_int(action[2])):
            return False
        dest: Position = (action[1], action[2])  # type: ignore[assignment]
        return dest in get_legal_pawn_destinations(state)

    if kind == ACTION_WALL:
        if (
            len(action) != 4
            or not isinstance(action[1], str)
            or not (_is_strict_int(action[2]) and _is_strict_int(action[3]))
        ):
            return False
        wall: Wall = (action[1], action[2], action[3])  # type: ignore[assignment]
        return is_wall_valid(state, wall)

    return False


def apply_action(state: GameState, action: Action) -> GameState:
    """Validate ``action`` and return a new immutable ``GameState``.

    Never mutates ``state``. Deducts one wall when a wall is placed. Switches
    turns cyclically (``0->1->0`` in 2P, ``0->1->2->3->0`` in 4P) after an
    ordinary action; if the action reaches the active player's goal edge, sets
    ``winner`` to that player and keeps ``current_player`` as the winning player.

    Raises:
        ValueError: If the game is already over or ``action`` is illegal.
    """
    reason = action_rejection_reason(state, action)
    if reason is not None:
        raise ValueError(f"Illegal action {action!r}: {reason}")

    player = state.current_player
    next_player = (player + 1) % state.num_players

    if action[0] == ACTION_MOVE:
        dest: Position = (action[1], action[2])  # type: ignore[assignment]
        pawns = tuple(
            dest if idx == player else pos
            for idx, pos in enumerate(state.pawns)
        )
        if is_goal_cell(dest, player, state.board_size):
            # Winning move ends the match immediately; current_player stays winner.
            return GameState(
                pawns=pawns,
                walls=frozenset(state.walls),
                walls_left=state.walls_left,
                current_player=player,
                winner=player,
                board_size=state.board_size,
            )
        return GameState(
            pawns=pawns,
            walls=frozenset(state.walls),
            walls_left=state.walls_left,
            current_player=next_player,
            winner=None,
            board_size=state.board_size,
        )

    wall: Wall = (action[1], action[2], action[3])  # type: ignore[assignment]
    walls_left = tuple(
        count - 1 if idx == player else count
        for idx, count in enumerate(state.walls_left)
    )
    return GameState(
        pawns=state.pawns,
        walls=frozenset(state.walls) | {wall},
        walls_left=walls_left,
        current_player=next_player,
        winner=None,
        board_size=state.board_size,
    )
