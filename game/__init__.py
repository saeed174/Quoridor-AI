"""Game Engine package (Owner: Ziad).

Exposes the authoritative Quoridor rules, pawn movement, save/load serialization,
and undo/redo history APIs:
- ``game.rules``: initial_state, get_legal_actions, is_legal_action,
  apply_action, is_terminal, get_winner, action_rejection_reason.
- ``game.movement``: get_legal_pawn_destinations, get_legal_pawn_moves.
- ``game.serialization``: GameHistory, HistoryEntry, SavedGame, save_game,
  load_game, state_to_dict, state_from_dict.
"""

from game.movement import get_legal_pawn_destinations, get_legal_pawn_moves
from game.rules import (
    action_rejection_reason,
    apply_action,
    get_legal_actions,
    get_winner,
    initial_state,
    is_legal_action,
    is_terminal,
)
from game.serialization import (
    GameHistory,
    HistoryEntry,
    SavedGame,
    load_game,
    save_game,
    state_from_dict,
    state_to_dict,
)

__all__ = [
    "GameHistory",
    "HistoryEntry",
    "SavedGame",
    "action_rejection_reason",
    "apply_action",
    "get_legal_actions",
    "get_legal_pawn_destinations",
    "get_legal_pawn_moves",
    "get_winner",
    "initial_state",
    "is_legal_action",
    "is_terminal",
    "load_game",
    "save_game",
    "state_from_dict",
    "state_to_dict",
]
