"""Unified difficulty-level interface for Quoridor AI.

Public contract (Sections 9, 10, 11, and 13 of Team Shared Standards):
    choose_move(state: GameState, difficulty: str) -> SearchResult

Supported difficulty strings (case-insensitive):
- ``"easy"``: defaults to Greedy shortest-path AI (configurable via DEFAULT_EASY_STRATEGY).
- ``"random"``: uniform random legal action (required for the >=90% Hard vs Random target).
- ``"greedy"``: shortest-path pawn move (required for the >=70% Hard vs Greedy target).
- ``"medium"``: fixed-depth plain Minimax (depth >= 3) using the evaluation function.
- ``"hard"``: Alpha-Beta + Move Ordering + Transposition Table + Iterative Deepening
  strictly bounded by 2.0 seconds per move.
"""

from __future__ import annotations

import math
import random
import time

from core.constants import (
    ACTION_MOVE,
    DEFAULT_EASY_STRATEGY,
    DIFFICULTY_EASY,
    DIFFICULTY_GREEDY,
    DIFFICULTY_HARD,
    DIFFICULTY_MEDIUM,
    DIFFICULTY_RANDOM,
    HARD_MAX_ITERATIVE_DEPTH,
    HARD_TIME_LIMIT_SECONDS,
    MEDIUM_SEARCH_DEPTH,
)
from core.models import Action, GameState, SearchResult
from ai.alpha_beta import (
    DEFAULT_HARD_WALL_CANDIDATES,
    iterative_deepening_search,
)
from ai.evaluation import (
    EvaluationWeights,
    GameAPI,
    resolve_game_api,
)
from ai.minimax import (
    DEFAULT_MINIMAX_WALL_CANDIDATES,
    minimax_search,
)


def choose_random_move(
    state: GameState,
    *,
    api: GameAPI | None = None,
    rng: random.Random | None = None,
) -> SearchResult:
    """Select a uniformly random legal action from ``get_legal_actions(state)``."""
    start_time = time.perf_counter()
    resolved_api = resolve_game_api(api)

    if state.winner is not None or resolved_api.is_terminal(state):
        raise ValueError("Cannot choose a move from a terminal GameState.")

    legal_actions = resolved_api.get_legal_actions(state)
    if not legal_actions:
        raise ValueError("No legal actions available from the given GameState.")

    generator = rng if rng is not None else random
    chosen = generator.choice(legal_actions)
    elapsed = time.perf_counter() - start_time
    return SearchResult(
        action=chosen,
        completed_depth=0,
        nodes=1,
        cutoffs=0,
        elapsed_seconds=elapsed,
    )


def choose_greedy_move(
    state: GameState,
    *,
    api: GameAPI | None = None,
    rng: random.Random | None = None,
) -> SearchResult:
    """Select a legal pawn move that minimizes the shortest path to the goal row.

    Applies each legal pawn move via the authoritative ``apply_action`` API so
    straight jumps and diagonal detours are naturally accounted for. Breaks ties
    among equally short pawn moves uniformly at random (using ``rng`` if given).
    """
    start_time = time.perf_counter()
    resolved_api = resolve_game_api(api)

    if state.winner is not None or resolved_api.is_terminal(state):
        raise ValueError("Cannot choose a move from a terminal GameState.")

    legal_actions = resolved_api.get_legal_actions(state)
    if not legal_actions:
        raise ValueError("No legal actions available from the given GameState.")

    player = state.current_player
    pawn_moves = [action for action in legal_actions if action[0] == ACTION_MOVE]

    if not pawn_moves:
        elapsed = time.perf_counter() - start_time
        return SearchResult(
            action=legal_actions[0],
            completed_depth=1,
            nodes=1,
            cutoffs=0,
            elapsed_seconds=elapsed,
        )

    best_dist = math.inf
    best_moves: list[Action] = []
    nodes = 1  # Root entry

    for action in pawn_moves:
        nodes += 1
        next_state = resolved_api.apply_action(state, action)
        if next_state.winner == player or (
            resolved_api.is_terminal(next_state)
            and resolved_api.get_winner(next_state) == player
        ):
            elapsed = time.perf_counter() - start_time
            return SearchResult(
                action=action,
                completed_depth=1,
                nodes=nodes,
                cutoffs=0,
                elapsed_seconds=elapsed,
            )

        dist = resolved_api.shortest_path_length(next_state, player)
        numeric_dist = float(dist) if dist is not None else math.inf
        if numeric_dist < best_dist:
            best_dist = numeric_dist
            best_moves = [action]
        elif numeric_dist == best_dist:
            best_moves.append(action)

    generator = rng if rng is not None else random
    chosen = generator.choice(best_moves)
    elapsed = time.perf_counter() - start_time
    return SearchResult(
        action=chosen,
        completed_depth=1,
        nodes=nodes,
        cutoffs=0,
        elapsed_seconds=elapsed,
    )


def choose_move(
    state: GameState,
    difficulty: str,
    *,
    time_limit: float = HARD_TIME_LIMIT_SECONDS,
    medium_depth: int = MEDIUM_SEARCH_DEPTH,
    max_depth: int = HARD_MAX_ITERATIVE_DEPTH,
    weights: EvaluationWeights | None = None,
    api: GameAPI | None = None,
    rng: random.Random | None = None,
    use_move_ordering: bool = True,
    use_transposition_table: bool = True,
    max_wall_candidates: int | None = None,
) -> SearchResult:
    """Choose a legal action for ``state.current_player`` at the requested difficulty.

    Never mutates ``state``. Always returns a ``SearchResult`` whose ``action`` is
    guaranteed to be legal according to ``get_legal_actions(state)``.
    """
    if not isinstance(difficulty, str):
        raise ValueError(f"difficulty must be a string, got {type(difficulty).__name__}")

    level = difficulty.strip().lower()
    if level == DIFFICULTY_EASY:
        level = DEFAULT_EASY_STRATEGY

    if level == DIFFICULTY_RANDOM:
        return choose_random_move(state, api=api, rng=rng)

    if level == DIFFICULTY_GREEDY:
        return choose_greedy_move(state, api=api, rng=rng)

    if level == DIFFICULTY_MEDIUM:
        if medium_depth < MEDIUM_SEARCH_DEPTH:
            raise ValueError(
                f"Medium AI requires search depth >= {MEDIUM_SEARCH_DEPTH}, got {medium_depth}"
            )
        wall_cap = (
            DEFAULT_MINIMAX_WALL_CANDIDATES
            if max_wall_candidates is None
            else max_wall_candidates
        )
        return minimax_search(
            state,
            depth=medium_depth,
            weights=weights,
            api=api,
            max_wall_candidates=wall_cap,
        )

    if level == DIFFICULTY_HARD:
        wall_cap = (
            DEFAULT_HARD_WALL_CANDIDATES
            if max_wall_candidates is None
            else max_wall_candidates
        )
        return iterative_deepening_search(
            state,
            time_limit=time_limit,
            max_depth=max_depth,
            weights=weights,
            api=api,
            use_move_ordering=use_move_ordering,
            use_transposition_table=use_transposition_table,
            max_wall_candidates=wall_cap,
        )

    valid_levels = ", ".join(
        (
            DIFFICULTY_EASY,
            DIFFICULTY_RANDOM,
            DIFFICULTY_GREEDY,
            DIFFICULTY_MEDIUM,
            DIFFICULTY_HARD,
        )
    )
    raise ValueError(f"Unknown AI difficulty {difficulty!r}. Valid options: {valid_levels}.")
