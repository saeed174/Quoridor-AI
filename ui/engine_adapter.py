"""Single entry point the GUI uses to talk to the Game Engine and AI.

Prefers the real modules (game.rules / ai.levels) and falls back to the
mock engine while they are not merged yet. The GUI never implements rules.
"""
from __future__ import annotations

try:
    from game.rules import (apply_action, get_legal_actions, get_winner,
                            initial_state, is_terminal)
    ENGINE_SOURCE = "game.rules"
except ImportError:
    from ui.mock_engine import (apply_action, get_legal_actions, get_winner,
                                initial_state, is_terminal)
    ENGINE_SOURCE = "mock"

try:
    from ai.levels import choose_move as _choose_move
    AI_SOURCE = "ai.levels"
except ImportError:
    from ui.mock_engine import choose_move as _choose_move
    AI_SOURCE = "mock"


def new_game():
    # Contract lists initial_state as a function; accept a constant too.
    return initial_state() if callable(initial_state) else initial_state


def choose_action(state, difficulty):
    """Returns (action, search_result). Accepts SearchResult or raw Action."""
    result = _choose_move(state, difficulty)
    action = getattr(result, "action", result)
    return action, result


__all__ = ["apply_action", "get_legal_actions", "get_winner", "is_terminal",
           "new_game", "choose_action", "ENGINE_SOURCE", "AI_SOURCE"]
