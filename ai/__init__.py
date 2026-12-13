"""Quoridor AI module (owned by Saeed).

Exposes the agreed public AI API:
- ``evaluate(state, player)``
- ``choose_move(state, difficulty)``
along with the underlying search algorithms and configuration types for testing
and experiments.
"""

from core.models import SearchResult
from ai.alpha_beta import (
    alpha_beta_search,
    alpha_beta_search_with_score,
    iterative_deepening_search,
    order_actions,
)
from ai.evaluation import (
    BoundGameAPI,
    CachedGameAPI,
    DEFAULT_WEIGHTS,
    EvaluationWeights,
    GameAPI,
    evaluate,
    evaluate_features,
    resolve_game_api,
    set_default_game_api,
)
from ai.levels import choose_greedy_move, choose_move, choose_random_move
from ai.minimax import minimax_search, minimax_search_with_score, select_candidate_actions

__all__ = [
    "BoundGameAPI",
    "CachedGameAPI",
    "DEFAULT_WEIGHTS",
    "EvaluationWeights",
    "GameAPI",
    "SearchResult",
    "alpha_beta_search",
    "alpha_beta_search_with_score",
    "choose_greedy_move",
    "choose_move",
    "choose_random_move",
    "evaluate",
    "evaluate_features",
    "iterative_deepening_search",
    "minimax_search",
    "minimax_search_with_score",
    "order_actions",
    "resolve_game_api",
    "select_candidate_actions",
    "set_default_game_api",
]
