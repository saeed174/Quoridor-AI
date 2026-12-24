"""Single entry point the GUI uses to talk to the Game Engine and AI.

Prefers the real modules (game.rules / ai.levels) and falls back to the
mock engine if unavailable. The GUI never implements game rules.
"""
from __future__ import annotations

from core.constants import BOARD_SIZE

try:
    from game.rules import (
        apply_action,
        get_legal_actions,
        get_winner,
        initial_state,
        is_terminal,
    )
    from game.serialization import GameHistory, SavedGame, load_game, save_game

    ENGINE_SOURCE = "game.rules"
except ImportError:
    from ui.mock_engine import (
        apply_action,
        get_legal_actions,
        get_winner,
        initial_state,
        is_terminal,
    )

    GameHistory = None  # type: ignore[assignment, misc]
    SavedGame = None  # type: ignore[assignment, misc]
    load_game = None  # type: ignore[assignment]
    save_game = None  # type: ignore[assignment]
    ENGINE_SOURCE = "mock"

try:
    from ai.levels import choose_move as _choose_move

    AI_SOURCE = "ai.levels"
except ImportError:
    from ui.mock_engine import choose_move as _choose_move

    AI_SOURCE = "mock"


def new_game(
    num_players: int = 2,
    board_size: int = BOARD_SIZE,
    walls_per_player: int | None = None,
):
    """Create a fresh GameState supporting 2P/4P and custom board size / wall count."""
    if not callable(initial_state):
        return initial_state
    if num_players == 2 and board_size == BOARD_SIZE and walls_per_player is None:
        return initial_state()
    return initial_state(
        num_players=num_players,
        board_size=board_size,
        walls_per_player=walls_per_player,
    )


def choose_action(state, difficulty):
    """Returns (action, search_result). Accepts SearchResult or raw Action."""
    result = _choose_move(state, difficulty)
    action = getattr(result, "action", result)
    return action, result


__all__ = [
    "AI_SOURCE",
    "ENGINE_SOURCE",
    "GameHistory",
    "SavedGame",
    "apply_action",
    "choose_action",
    "get_legal_actions",
    "get_winner",
    "is_terminal",
    "load_game",
    "new_game",
    "save_game",
]
