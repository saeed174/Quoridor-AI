"""Alpha-Beta Pruning, Move Ordering, Transposition Table, and Iterative Deepening.

This module implements:
- ``alpha_beta_search``: fixed-depth Minimax with Alpha-Beta pruning, optional
  improved Move Ordering (PV/TT move, winning moves, killer moves, history heuristic,
  shortest-path pawn progress, and tactical wall scoring), and optional Transposition
  Table (bonus AI innovation).
- ``iterative_deepening_search``: Hard AI search combining Alpha-Beta, Move Ordering,
  Transposition Table, and Iterative Deepening under a strict 2.0-second monotonic-clock
  time limit with a legal fallback guarantee (Section 13 of Team Shared Standards).

Node count definition (Section 19 of Team Shared Standards):
    Every entry into the recursive search function to process a state increments
    the node counter by 1, matching ``ai/minimax.py`` identically.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass

from core.board_geometry import goal_distance_estimate, is_goal_cell
from core.constants import (
    ACTION_MOVE,
    HARD_MAX_ITERATIVE_DEPTH,
    HARD_TIME_LIMIT_SECONDS,
    HARD_TIME_SAFETY_MARGIN,
    MATE_SCORE_THRESHOLD,
    MEDIUM_SEARCH_DEPTH,
    PLAYER_0,
    PLAYER_1,
    TERMINAL_WIN_SCORE,
)
from core.models import Action, GameState, SearchResult
from ai.evaluation import (
    CachedGameAPI,
    EvaluationWeights,
    GameAPI,
    evaluate,
    resolve_game_api,
)
from ai.minimax import (
    DEFAULT_MINIMAX_WALL_CANDIDATES,
    score_wall_relevance,
    select_candidate_actions_with_scores,
)

# Default candidate wall caps for Hard AI (slightly broader at root/shallow plies
# while keeping deep Iterative Deepening iterations fast).
DEFAULT_HARD_WALL_CANDIDATES: int = 12

# Transposition table entry bound flags
TT_EXACT: int = 0
TT_LOWERBOUND: int = 1
TT_UPPERBOUND: int = 2
MAX_TT_ENTRIES: int = 100_000


class _SearchTimeout(Exception):
    """Internal control-flow signal raised when the monotonic deadline expires."""


@dataclass(frozen=True)
class TTEntry:
    """Single Transposition Table record for a visited immutable GameState."""

    depth: int
    flag: int
    score: float
    best_action: Action | None


def _terminal_score(winner: int, root_player: int, ply: int) -> float:
    """Return terminal score matching ai/minimax.py (prefers faster wins, delayed losses)."""
    magnitude = TERMINAL_WIN_SCORE - float(ply)
    return magnitude if winner == root_player else -magnitude


def _score_to_tt(score: float, ply: int) -> float:
    """Normalize terminal mate scores to distance-from-node before storing in the TT."""
    if score >= MATE_SCORE_THRESHOLD:
        return score + float(ply)
    if score <= -MATE_SCORE_THRESHOLD:
        return score - float(ply)
    return score


def _score_from_tt(score: float, ply: int) -> float:
    """Restore terminal mate scores to distance-from-root when reading from the TT."""
    if score >= MATE_SCORE_THRESHOLD:
        return score - float(ply)
    if score <= -MATE_SCORE_THRESHOLD:
        return score + float(ply)
    return score


def order_actions(
    state: GameState,
    candidates: list[Action],
    api: GameAPI,
    *,
    pv_action: Action | None = None,
    killers: list[Action] | None = None,
    history: dict[Action, int] | None = None,
    precomputed_wall_scores: dict[Action, float] | None = None,
) -> list[Action]:
    """Order candidate legal actions from most promising to least promising.

    Does not mutate ``candidates`` and never alters the set of legal actions.
    Priority tiers:
    1. Principal Variation / Transposition Table best move (highest cutoff rate).
    2. Immediate winning pawn moves reaching the active player's goal row.
    3. Pawn move following the active player's current shortest path.
    4. Killer moves that caused beta cutoffs at the same ply.
    5. Remaining pawn moves sorted by progress toward goal row (rewarding jumps).
    6. Candidate walls ranked by tactical disruption score + history heuristic.
    """
    if len(candidates) <= 1:
        return list(candidates)

    mover = state.current_player
    board_size = state.board_size
    center = board_size // 2
    my_pos = state.pawns[mover]
    cur_goal_dist = goal_distance_estimate(my_pos, mover, board_size)
    my_path = api.shortest_path(state, mover) or []
    next_path_cell = my_path[1] if len(my_path) >= 2 else None

    if precomputed_wall_scores is not None and precomputed_wall_scores:
        wall_scores = precomputed_wall_scores
    else:
        wall_candidates = [a for a in candidates if a[0] != ACTION_MOVE]
        wall_scores = score_wall_relevance(state, wall_candidates, api) if wall_candidates else {}

    killer_set = set(killers) if killers else set()

    def _priority(action: Action) -> tuple[float, Action]:
        score = 0.0

        # 1. Principal Variation / Hash move from previous iteration or TT
        if pv_action is not None and action == pv_action:
            score += 100_000.0

        # 2. History heuristic bonus for actions that previously triggered cutoffs
        if history is not None:
            hist_val = history.get(action, 0)
            if hist_val:
                score += min(4_000.0, float(hist_val))

        # 3. Killer move bonus for sibling cutoff moves at the same ply
        if action in killer_set:
            score += 5_000.0

        if action[0] == ACTION_MOVE:
            dest_r, dest_c = action[1], action[2]  # type: ignore[index]
            if is_goal_cell((dest_r, dest_c), mover, board_size):
                score += 50_000.0
            if next_path_cell is not None and (dest_r, dest_c) == next_path_cell:
                score += 1_200.0

            # Measure step progress toward goal edge (positive = closer; jumps give +2)
            new_goal_dist = goal_distance_estimate((dest_r, dest_c), mover, board_size)
            progress = cur_goal_dist - new_goal_dist
            score += 600.0 + progress * 250.0
            # Slight preference for staying closer to the central lane
            lane_coord = dest_c if mover in (PLAYER_0, PLAYER_1) else dest_r
            score -= abs(lane_coord - center) * 5.0
        else:
            # Tactical wall score (walls blocking opp shortest path start around +120..+180)
            score += wall_scores.get(action, 0.0) * 6.0

        # Negative score for descending sort; canonical action tuple breaks ties deterministically
        return (-score, action)

    return sorted(candidates, key=_priority)


def _record_killer(
    killer_table: dict[int, list[Action]],
    ply: int,
    action: Action,
) -> None:
    """Keep up to two distinct killer actions per search ply."""
    slot = killer_table.setdefault(ply, [])
    if action in slot:
        return
    slot.insert(0, action)
    if len(slot) > 2:
        slot.pop()


def alpha_beta_search_with_score(
    state: GameState,
    depth: int = MEDIUM_SEARCH_DEPTH,
    *,
    weights: EvaluationWeights | None = None,
    api: GameAPI | None = None,
    use_move_ordering: bool = True,
    use_transposition_table: bool = False,
    max_wall_candidates: int | None = DEFAULT_MINIMAX_WALL_CANDIDATES,
    deadline: float | None = None,
    transposition_table: dict[GameState, TTEntry] | None = None,
    killer_table: dict[int, list[Action]] | None = None,
    history_table: dict[Action, int] | None = None,
    candidate_cache: dict[GameState, tuple[list[Action], dict[Action, float]]] | None = None,
    root_pv_action: Action | None = None,
) -> tuple[SearchResult, float]:
    """Run fixed-depth Alpha-Beta search and return ``(SearchResult, root_score)``."""
    if depth < 1:
        raise ValueError(f"Alpha-Beta search depth must be >= 1, got {depth}")

    start_time = time.perf_counter()
    base_api = resolve_game_api(api)
    cached_api = base_api if isinstance(base_api, CachedGameAPI) else CachedGameAPI(base_api)

    if state.winner is not None or cached_api.is_terminal(state):
        raise ValueError("Cannot search from a terminal GameState.")

    root_legal = cached_api.get_legal_actions(state)
    if not root_legal:
        raise ValueError("No legal actions available from the given GameState.")

    root_player = state.current_player
    tt: dict[GameState, TTEntry] | None = (
        transposition_table
        if transposition_table is not None
        else ({} if use_transposition_table else None)
    )
    killers: dict[int, list[Action]] = killer_table if killer_table is not None else {}
    history: dict[Action, int] = history_table if history_table is not None else {}
    cand_cache: dict[GameState, tuple[list[Action], dict[Action, float]]] = (
        candidate_cache if candidate_cache is not None else {}
    )

    nodes = 0
    cutoffs = 0

    def _check_deadline() -> None:
        if deadline is not None and time.perf_counter() >= deadline:
            raise _SearchTimeout()

    def _alpha_beta(
        current_state: GameState,
        remaining_depth: int,
        alpha: float,
        beta: float,
        ply: int,
    ) -> tuple[float, Action | None]:
        nonlocal nodes, cutoffs
        _check_deadline()
        nodes += 1

        # Terminal check first (never read terminal states from TT)
        winner = current_state.winner
        if winner is None and cached_api.is_terminal(current_state):
            winner = cached_api.get_winner(current_state)
        if winner is not None:
            return _terminal_score(winner, root_player, ply), None

        orig_alpha = alpha
        orig_beta = beta
        tt_move: Action | None = root_pv_action if ply == 0 else None

        # Transposition Table lookup (when enabled)
        if tt is not None:
            entry = tt.get(current_state)
            if entry is not None:
                if entry.best_action is not None:
                    tt_move = entry.best_action
                if entry.depth >= remaining_depth and ply > 0:
                    tt_score = _score_from_tt(entry.score, ply)
                    if entry.flag == TT_EXACT:
                        return tt_score, entry.best_action
                    if entry.flag == TT_LOWERBOUND:
                        if tt_score > alpha:
                            alpha = tt_score
                    elif entry.flag == TT_UPPERBOUND:
                        if tt_score < beta:
                            beta = tt_score
                    if alpha >= beta:
                        cutoffs += 1
                        return tt_score, entry.best_action

        if remaining_depth == 0:
            score = evaluate(current_state, root_player, weights=weights, api=cached_api)
            return score, None

        cached_entry = cand_cache.get(current_state)
        if cached_entry is None:
            cached_entry = select_candidate_actions_with_scores(
                current_state,
                cached_api,
                max_wall_candidates=max_wall_candidates,
            )
            if len(cand_cache) < 25_000:
                cand_cache[current_state] = cached_entry
        candidates, wall_scores = cached_entry
        if not candidates:
            score = evaluate(current_state, root_player, weights=weights, api=cached_api)
            return score, None

        if use_move_ordering:
            ordered = order_actions(
                current_state,
                candidates,
                cached_api,
                pv_action=tt_move,
                killers=killers.get(ply),
                history=history,
                precomputed_wall_scores=wall_scores,
            )
        else:
            ordered = candidates

        maximizing = current_state.current_player == root_player
        best_action: Action = ordered[0]

        if maximizing:
            best_score = -math.inf
            for action in ordered:
                _check_deadline()
                next_state = cached_api.apply_action(current_state, action)
                child_score, _ = _alpha_beta(
                    next_state,
                    remaining_depth - 1,
                    alpha,
                    beta,
                    ply + 1,
                )
                if child_score > best_score:
                    best_score = child_score
                    best_action = action
                if best_score > alpha:
                    alpha = best_score
                if beta <= alpha:
                    cutoffs += 1
                    if use_move_ordering:
                        _record_killer(killers, ply, action)
                        history[action] = history.get(action, 0) + remaining_depth * remaining_depth
                    break
        else:
            best_score = math.inf
            for action in ordered:
                _check_deadline()
                next_state = cached_api.apply_action(current_state, action)
                child_score, _ = _alpha_beta(
                    next_state,
                    remaining_depth - 1,
                    alpha,
                    beta,
                    ply + 1,
                )
                if child_score < best_score:
                    best_score = child_score
                    best_action = action
                if best_score < beta:
                    beta = best_score
                if beta <= alpha:
                    cutoffs += 1
                    if use_move_ordering:
                        _record_killer(killers, ply, action)
                        history[action] = history.get(action, 0) + remaining_depth * remaining_depth
                    break

        # Store result in Transposition Table
        if tt is not None:
            if len(tt) >= MAX_TT_ENTRIES:
                tt.clear()
            if best_score <= orig_alpha:
                flag = TT_UPPERBOUND
            elif best_score >= orig_beta:
                flag = TT_LOWERBOUND
            else:
                flag = TT_EXACT
            tt[current_state] = TTEntry(
                depth=remaining_depth,
                flag=flag,
                score=_score_to_tt(best_score, ply),
                best_action=best_action,
            )

        return best_score, best_action

    try:
        root_score, chosen_action = _alpha_beta(state, depth, -math.inf, math.inf, 0)
    except _SearchTimeout as exc:
        # Attach partial search statistics so Iterative Deepening can report accurate totals.
        exc.nodes = nodes  # type: ignore[attr-defined]
        exc.cutoffs = cutoffs  # type: ignore[attr-defined]
        raise

    if chosen_action is None:
        chosen_action = root_legal[0]

    elapsed = time.perf_counter() - start_time
    result = SearchResult(
        action=chosen_action,
        completed_depth=depth,
        nodes=nodes,
        cutoffs=cutoffs,
        elapsed_seconds=elapsed,
    )
    return result, root_score


def alpha_beta_search(
    state: GameState,
    depth: int = MEDIUM_SEARCH_DEPTH,
    *,
    weights: EvaluationWeights | None = None,
    api: GameAPI | None = None,
    use_move_ordering: bool = True,
    use_transposition_table: bool = False,
    max_wall_candidates: int | None = DEFAULT_MINIMAX_WALL_CANDIDATES,
) -> SearchResult:
    """Run fixed-depth Minimax with Alpha-Beta pruning."""
    result, _ = alpha_beta_search_with_score(
        state,
        depth=depth,
        weights=weights,
        api=api,
        use_move_ordering=use_move_ordering,
        use_transposition_table=use_transposition_table,
        max_wall_candidates=max_wall_candidates,
    )
    return result


def iterative_deepening_search(
    state: GameState,
    time_limit: float = HARD_TIME_LIMIT_SECONDS,
    *,
    max_depth: int = HARD_MAX_ITERATIVE_DEPTH,
    weights: EvaluationWeights | None = None,
    api: GameAPI | None = None,
    use_move_ordering: bool = True,
    use_transposition_table: bool = True,
    max_wall_candidates: int | None = DEFAULT_HARD_WALL_CANDIDATES,
) -> SearchResult:
    """Run Alpha-Beta search with Iterative Deepening under a strict monotonic time limit.

    Guarantees (Section 13 of Team Shared Standards):
    1. Always starts the monotonic clock before any work.
    2. Computes a legal fallback action before depth 1 begins.
    3. Never uses a partial/incomplete depth result when time expires; always returns
       the best action from the last fully completed depth (or the legal fallback if
       time expires before depth 1 finishes).
    4. Stays strictly within ``time_limit`` seconds (default 2.0s).
    """
    if time_limit <= 0:
        raise ValueError(f"time_limit must be > 0, got {time_limit}")
    if max_depth < 1:
        raise ValueError(f"max_depth must be >= 1, got {max_depth}")

    start_time = time.perf_counter()
    # Keep a safety buffer so unwinding and return overhead stay strictly <= time_limit.
    safety_margin = min(HARD_TIME_SAFETY_MARGIN, time_limit * 0.15)
    deadline = start_time + max(0.0, time_limit - safety_margin)

    base_api = resolve_game_api(api)
    cached_api = base_api if isinstance(base_api, CachedGameAPI) else CachedGameAPI(base_api)

    if state.winner is not None or cached_api.is_terminal(state):
        raise ValueError("Cannot search from a terminal GameState.")

    legal_actions = cached_api.get_legal_actions(state)
    if not legal_actions:
        raise ValueError("No legal actions available from the given GameState.")

    # Mandatory legal fallback before depth 1 starts (Section 13).
    best_action: Action = legal_actions[0]
    completed_depth: int = 0
    total_nodes: int = 0
    total_cutoffs: int = 0

    # Trivial single-move shortcut (no search needed).
    if len(legal_actions) == 1:
        return SearchResult(
            action=best_action,
            completed_depth=1,
            nodes=1,
            cutoffs=0,
            elapsed_seconds=time.perf_counter() - start_time,
        )

    # Shared tables persist across depths so deeper iterations benefit from earlier PV/cutoffs.
    tt: dict[GameState, TTEntry] | None = {} if use_transposition_table else None
    killers: dict[int, list[Action]] = {}
    history: dict[Action, int] = {}
    cand_cache: dict[GameState, tuple[list[Action], dict[Action, float]]] = {}

    for depth in range(1, max_depth + 1):
        if time.perf_counter() >= deadline:
            break

        try:
            iter_result, iter_score = alpha_beta_search_with_score(
                state,
                depth=depth,
                weights=weights,
                api=cached_api,
                use_move_ordering=use_move_ordering,
                use_transposition_table=use_transposition_table,
                max_wall_candidates=max_wall_candidates,
                deadline=deadline,
                transposition_table=tt,
                killer_table=killers,
                history_table=history,
                candidate_cache=cand_cache,
                root_pv_action=best_action if completed_depth > 0 else None,
            )
        except _SearchTimeout as exc:
            # Discard incomplete depth result; keep best_action from last completed depth.
            total_nodes += int(getattr(exc, "nodes", 0))
            total_cutoffs += int(getattr(exc, "cutoffs", 0))
            break

        best_action = iter_result.action
        completed_depth = depth
        total_nodes += iter_result.nodes
        total_cutoffs += iter_result.cutoffs

        # Stop immediately if a forced winning line has been proven.
        if iter_score >= MATE_SCORE_THRESHOLD:
            break

    elapsed_seconds = time.perf_counter() - start_time
    return SearchResult(
        action=best_action,
        completed_depth=completed_depth,
        nodes=total_nodes,
        cutoffs=total_cutoffs,
        elapsed_seconds=elapsed_seconds,
    )
