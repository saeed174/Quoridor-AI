"""Game Engine package (Owner: Ziad).

Exposes the authoritative Quoridor rules and pawn movement API defined in
docs/TEAM_CONTRACT.md:
- ``game.rules``: initial_state, get_legal_actions, is_legal_action,
  apply_action, is_terminal, get_winner, action_rejection_reason.
- ``game.movement``: get_legal_pawn_destinations, get_legal_pawn_moves.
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

__all__ = [
    "action_rejection_reason",
    "apply_action",
    "get_legal_actions",
    "get_legal_pawn_destinations",
    "get_legal_pawn_moves",
    "get_winner",
    "initial_state",
    "is_legal_action",
    "is_terminal",
]
