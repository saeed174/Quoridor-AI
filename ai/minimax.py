"""Fixed-depth plain Minimax search and shared candidate-action selection.

This module implements:
- ``select_candidate_actions``: filters legal wall placements returned by the
  authoritative ``get_legal_actions(state)`` API down to the most tactically
  relevant walls (always keeping every legal pawn move), while never mutating
  or inventing legal actions.
- ``minimax_search``: plain fixed-depth Minimax (no alpha-beta pruning) used
  by Medium AI and as the baseline for the pruning experiment in Section 3.5.

Node count definition (Section 19 of Team Shared Standards):
    Every entry into the recursive search function to process a state increments
    the node counter by 1. The exact same definition is used in ``ai/alpha_beta.py``.
"""

from __future__ import annotations

import math
import time

from core.board_geometry import walls_for_edge
from core.constants import (
    ACTION_MOVE,
    ACTION_WALL,
    MEDIUM_SEARCH_DEPTH,
    TERMINAL_WIN_SCORE,
)
from core.models import Action, GameState, Position, SearchResult, Wall
from ai.evaluation import (
    CachedGameAPI,
    EvaluationWeights,
    GameAPI,
    evaluate,
    resolve_game_api,
)

# Default candidate wall cap for fixed-depth search. Keeping all legal pawn moves
# plus the top tactically relevant walls keeps branching factor tractable (~10-14)
# so plain depth-3 Minimax finishes well under a second while staying strategically strong.
DEFAULT_MINIMAX_WALL_CANDIDATES: int = 8


def score_wall_relevance(
    state: GameState,
    wall_actions: list[Action],
    api: GameAPI,
) -> dict[Action, float]:
    """Assign a lightweight heuristic relevance score to each legal wall action.

    Higher scores indicate walls that directly disrupt the opponent's shortest path,
    sit adjacent to the opponent pawn, or extend existing wall barriers, while
    penalizing walls that obstruct the active player's own shortest path.
    """
    mover = state.current_player
    board_size = state.board_size
    if state.num_players == 2:
        opponent = 1 - mover
    else:
        # In 4-player mode, prioritize disrupting the rival closest to winning.
        opponents = [p for p in range(state.num_players) if p != mover]
        opponent = min(
            opponents,
            key=lambda p: (
                api.shortest_path_length(state, p)
                if api.shortest_path_length(state, p) is not None
                else 999
            ),
        )
    my_pos = state.pawns[mover]
    opp_pos = state.pawns[opponent]

    opp_path = api.shortest_path(state, opponent) or []
    my_path = api.shortest_path(state, mover) or []

    # Map walls that cut an edge along the opponent's shortest path.
    # Earlier edges (closer to the opponent's pawn) receive higher priority.
    opp_path_bonus: dict[Wall, float] = {}
    for idx in range(len(opp_path) - 1):
        edge_bonus = max(25.0, 120.0 - idx * 6.0)
        for wall in walls_for_edge(opp_path[idx], opp_path[idx + 1], board_size):
            opp_path_bonus[wall] = opp_path_bonus.get(wall, 0.0) + edge_bonus

    # Track walls that cut our own shortest path so we avoid self-sabotage.
    my_path_walls: set[Wall] = set()
    for idx in range(len(my_path) - 1):
        for wall in walls_for_edge(my_path[idx], my_path[idx + 1], board_size):
            my_path_walls.add(wall)

    # Precompute anchor coordinates near existing walls to reward barrier extensions.
    existing_anchors: list[tuple[int, int]] = [(w[1], w[2]) for w in state.walls]

    scores: dict[Action, float] = {}
    for action in wall_actions:
        wall: Wall = (action[1], action[2], action[3])  # type: ignore[index]
        r, c = wall[1], wall[2]
        score = opp_path_bonus.get(wall, 0.0)

        if wall in my_path_walls:
            score -= 30.0

        # Distance from wall anchor to opponent pawn (wall spans r..r+1, c..c+1)
        opp_dist_cheb = max(abs(r - opp_pos[0]), abs(c - opp_pos[1]))
        if opp_dist_cheb <= 1:
            score += 24.0
        elif opp_dist_cheb == 2:
            score += 10.0

        # Slight relevance for defensive walls close to our own pawn
        my_dist_cheb = max(abs(r - my_pos[0]), abs(c - my_pos[1]))
        if my_dist_cheb <= 1:
            score += 6.0

        # Reward extending or connecting to existing walls (maze/barrier building)
        if existing_anchors:
            min_wall_dist = min(
                max(abs(r - er), abs(c - ec)) for er, ec in existing_anchors
            )
            if min_wall_dist <= 2:
                score += 18.0

        scores[action] = score

    return scores


def select_candidate_actions_with_scores(
    state: GameState,
    api: GameAPI,
    max_wall_candidates: int | None = DEFAULT_MINIMAX_WALL_CANDIDATES,
) -> tuple[list[Action], dict[Action, float]]:
    """Return ``(candidates, wall_scores)`` strictly from ``api.get_legal_actions(state)``.

    All legal pawn moves are always preserved. When ``max_wall_candidates`` is set,
    only the top-ranked tactically relevant legal wall placements are retained.
    The returned action list is placed in a deterministic canonical order (pawn moves
    first, then selected walls sorted by tuple) so that plain Minimax and unordered
    Alpha-Beta examine the exact same action sequence.
    """
    legal_actions = api.get_legal_actions(state)
    if not legal_actions:
        return [], {}

    pawn_moves: list[Action] = []
    wall_actions: list[Action] = []
    for action in legal_actions:
        if action[0] == ACTION_MOVE:
            pawn_moves.append(action)
        elif action[0] == ACTION_WALL:
            wall_actions.append(action)
        else:
            pawn_moves.append(action)

    pawn_moves.sort()

    if not wall_actions or (max_wall_candidates is not None and max_wall_candidates <= 0):
        return pawn_moves, {}

    if max_wall_candidates is None or len(wall_actions) <= max_wall_candidates:
        wall_actions.sort()
        return pawn_moves + wall_actions, {}

    wall_scores = score_wall_relevance(state, wall_actions, api)
    # Deterministic selection: highest relevance score, tie-broken by canonical tuple.
    selected_walls = sorted(
        wall_actions,
        key=lambda act: (-wall_scores[act], act),
    )[:max_wall_candidates]
    # Canonicalize order so plain Minimax vs plain Alpha-Beta is unaffected by move ordering.
    selected_walls.sort()
    selected_scores = {act: wall_scores[act] for act in selected_walls}
    return pawn_moves + selected_walls, selected_scores


def select_candidate_actions(
    state: GameState,
    api: GameAPI,
    max_wall_candidates: int | None = DEFAULT_MINIMAX_WALL_CANDIDATES,
) -> list[Action]:
    """Return legal candidate actions strictly from ``api.get_legal_actions(state)``."""
    candidates, _ = select_candidate_actions_with_scores(
        state,
        api,
        max_wall_candidates=max_wall_candidates,
    )
    return candidates


def _terminal_score(winner: int, root_player: int, ply: int) -> float:
    """Return terminal win/loss score preferring faster wins and delayed losses."""
    magnitude = TERMINAL_WIN_SCORE - float(ply)
    return magnitude if winner == root_player else -magnitude


def minimax_search_with_score(
    state: GameState,
    depth: int = MEDIUM_SEARCH_DEPTH,
    *,
    weights: EvaluationWeights | None = None,
    api: GameAPI | None = None,
    max_wall_candidates: int | None = DEFAULT_MINIMAX_WALL_CANDIDATES,
) -> tuple[SearchResult, float]:
    """Run plain fixed-depth Minimax and return ``(SearchResult, root_score)``."""
    if depth < 1:
        raise ValueError(f"Minimax search depth must be >= 1, got {depth}")

    start_time = time.perf_counter()
    base_api = resolve_game_api(api)
    cached_api = base_api if isinstance(base_api, CachedGameAPI) else CachedGameAPI(base_api)

    if state.winner is not None or cached_api.is_terminal(state):
        raise ValueError("Cannot search from a terminal GameState.")

    root_legal = cached_api.get_legal_actions(state)
    if not root_legal:
        raise ValueError("No legal actions available from the given GameState.")

    root_player = state.current_player
    nodes = 0

    def _minimax(
        current_state: GameState,
        remaining_depth: int,
        ply: int,
    ) -> tuple[float, Action | None]:
        nonlocal nodes
        nodes += 1

        # Terminal check before leaf evaluation
        winner = current_state.winner
        if winner is None and cached_api.is_terminal(current_state):
            winner = cached_api.get_winner(current_state)
        if winner is not None:
            return _terminal_score(winner, root_player, ply), None

        if remaining_depth == 0:
            return evaluate(current_state, root_player, weights=weights, api=cached_api), None

        candidates = select_candidate_actions(
            current_state,
            cached_api,
            max_wall_candidates=max_wall_candidates,
        )
        if not candidates:
            return evaluate(current_state, root_player, weights=weights, api=cached_api), None

        maximizing = current_state.current_player == root_player
        best_action: Action = candidates[0]

        if maximizing:
            best_score = -math.inf
            for action in candidates:
                next_state = cached_api.apply_action(current_state, action)
                child_score, _ = _minimax(next_state, remaining_depth - 1, ply + 1)
                if child_score > best_score:
                    best_score = child_score
                    best_action = action
            return best_score, best_action

        best_score = math.inf
        for action in candidates:
            next_state = cached_api.apply_action(current_state, action)
            child_score, _ = _minimax(next_state, remaining_depth - 1, ply + 1)
            if child_score < best_score:
                best_score = child_score
                best_action = action
        return best_score, best_action

    root_score, chosen_action = _minimax(state, depth, 0)
    if chosen_action is None:
        chosen_action = root_legal[0]

    elapsed = time.perf_counter() - start_time
    result = SearchResult(
        action=chosen_action,
        completed_depth=depth,
        nodes=nodes,
        cutoffs=0,
        elapsed_seconds=elapsed,
    )
    return result, root_score


def minimax_search(
    state: GameState,
    depth: int = MEDIUM_SEARCH_DEPTH,
    *,
    weights: EvaluationWeights | None = None,
    api: GameAPI | None = None,
    max_wall_candidates: int | None = DEFAULT_MINIMAX_WALL_CANDIDATES,
) -> SearchResult:
    """Run plain fixed-depth Minimax without alpha-beta pruning."""
    result, _ = minimax_search_with_score(
        state,
        depth=depth,
        weights=weights,
        api=api,
        max_wall_candidates=max_wall_candidates,
    )
    return result
