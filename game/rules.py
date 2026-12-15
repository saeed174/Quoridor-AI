"""Authoritative Quoridor Game Engine & Rules (Owner: Ziad).

Single source of truth for game state initialization, legal action generation,
action validation, immutable state transitions, turn management, and win detection
per docs/TEAM_CONTRACT.md and Quoridor Team Shared Standards (Sections 8-10).

Wall legality and path preservation are delegated to Mohamed's
``pathfinding.wall_validation`` module; pawn movement rules live in
``game.movement``.
"""

from __future__ import annotations

from core.board_geometry import is_in_bounds
from core.constants import (
    ACTION_MOVE,
    ACTION_WALL,
    GOAL_ROWS,
    INITIAL_WALLS_PER_PLAYER,
    PLAYER_0,
    PLAYER_1,
    START_POSITIONS,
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
    """Validate and return ``state.current_player`` (must be 0 or 1)."""
    if state.current_player not in (PLAYER_0, PLAYER_1):
        raise ValueError(
            f"Invalid current_player {state.current_player!r}: expected {PLAYER_0} or {PLAYER_1}."
        )
    return state.current_player


def initial_state() -> GameState:
    """Create and return the canonical starting Quoridor GameState.

    Player 0 starts at ``(8, 4)`` aiming for row ``0``; Player 1 starts at
    ``(0, 4)`` aiming for row ``8``. Both players start with 10 walls and
    Player 0 moves first.
    """
    return GameState(
        pawns=START_POSITIONS,
        walls=frozenset(),
        walls_left=(INITIAL_WALLS_PER_PLAYER, INITIAL_WALLS_PER_PLAYER),
        current_player=PLAYER_0,
        winner=None,
    )


def get_winner(state: GameState) -> int | None:
    """Return the winning player (``0`` or ``1``), or ``None`` if no winner yet."""
    if state.winner is not None:
        return state.winner
    if state.pawns[PLAYER_0][0] == GOAL_ROWS[PLAYER_0]:
        return PLAYER_0
    if state.pawns[PLAYER_1][0] == GOAL_ROWS[PLAYER_1]:
        return PLAYER_1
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
        if not is_in_bounds(dest[0], dest[1]):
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
    turns after an ordinary action; if the action reaches the active player's
    goal row, sets ``winner`` to that player and keeps ``current_player`` as
    the winning player (Section 10 of Team Shared Standards).

    Raises:
        ValueError: If the game is already over or ``action`` is illegal.
    """
    reason = action_rejection_reason(state, action)
    if reason is not None:
        raise ValueError(f"Illegal action {action!r}: {reason}")

    player = state.current_player
    next_player = PLAYER_1 if player == PLAYER_0 else PLAYER_0

    if action[0] == ACTION_MOVE:
        dest: Position = (action[1], action[2])  # type: ignore[assignment]
        pawns = (
            (dest, state.pawns[PLAYER_1])
            if player == PLAYER_0
            else (state.pawns[PLAYER_0], dest)
        )
        if dest[0] == GOAL_ROWS[player]:
            # Winning move ends the match immediately; current_player stays winner.
            return GameState(
                pawns=pawns,
                walls=frozenset(state.walls),
                walls_left=state.walls_left,
                current_player=player,
                winner=player,
            )
        return GameState(
            pawns=pawns,
            walls=frozenset(state.walls),
            walls_left=state.walls_left,
            current_player=next_player,
            winner=None,
        )

    wall: Wall = (action[1], action[2], action[3])  # type: ignore[assignment]
    walls_left = (
        (state.walls_left[PLAYER_0] - 1, state.walls_left[PLAYER_1])
        if player == PLAYER_0
        else (state.walls_left[PLAYER_0], state.walls_left[PLAYER_1] - 1)
    )
    return GameState(
        pawns=state.pawns,
        walls=frozenset(state.walls) | {wall},
        walls_left=walls_left,
        current_player=next_player,
        winner=None,
    )
