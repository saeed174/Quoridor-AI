"""Reproducible AI experiments and benchmarks for CSE472s Quoridor Term Project.

Covers all AI-side experimental requirements in Section 3.4, 3.5, and 5 (Bonus):
1. Pruning comparison across >= 20 diverse positions at depth 3 (same node definition):
   - Plain Minimax (no Alpha-Beta)
   - Plain Alpha-Beta (no Move Ordering, no Transposition Table)
   - Alpha-Beta + Improved Move Ordering (Bonus)
   - Alpha-Beta + Improved Move Ordering + Transposition Table (Bonus)
2. Iterative Deepening depth and strict <= 2.0s time compliance across >= 20 positions.
3. Evaluation weight-sensitivity demonstration (changing a weight flips the AI's move).
4. Alternating-side AI-vs-AI tournaments (default 50 games per matchup):
   - Hard vs Random (target >= 90%)
   - Hard vs Greedy (target >= 70%)
   - Easy vs Medium
   - Easy vs Hard
   - Medium vs Hard

Usage (from Quoridor-AI/):
    python -m experiments.ai_benchmark --mock --games 50 --hard-time 2.0 --output experiments/ai_benchmark_results.json
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import time
from dataclasses import asdict
from pathlib import Path

from core.constants import ACTION_MOVE, ACTION_WALL, HARD_TIME_LIMIT_SECONDS, PLAYER_0, PLAYER_1
from core.models import GameState
from ai.alpha_beta import alpha_beta_search_with_score, iterative_deepening_search
from ai.evaluation import (
    DEFAULT_WEIGHTS,
    EvaluationWeights,
    GameAPI,
    evaluate,
    evaluate_features,
    resolve_game_api,
)
from ai.levels import choose_move
from ai.minimax import DEFAULT_MINIMAX_WALL_CANDIDATES, minimax_search_with_score


def _load_api(use_mock: bool) -> tuple[GameAPI, GameState, str]:
    """Require the integrated engine unless the caller explicitly requests a mock."""
    if not use_mock:
        from game import rules as game_rules

        return resolve_game_api(), game_rules.initial_state(), "game.rules + pathfinding.bfs"

    from tests.mock_engine import create_mock_api, initial_state

    return create_mock_api(), initial_state(), "tests.mock_engine (parallel-dev mock)"


def generate_benchmark_positions(api: GameAPI, start_state: GameState, count: int = 24) -> list[GameState]:
    """Build ``count`` diverse, reproducible non-terminal positions across game phases."""
    positions: list[GameState] = [start_state]
    seen: set[GameState] = {start_state}

    # Include curated tactical mid-game and endgame positions
    curated = [
        GameState(((4, 4), (3, 4)), frozenset({("H", 2, 3)}), (9, 10), PLAYER_0),
        GameState(((5, 1), (2, 4)), frozenset({("H", 2, 2)}), (9, 10), PLAYER_0),
        GameState(((3, 4), (5, 4)), frozenset({("H", 2, 3), ("H", 5, 4)}), (9, 9), PLAYER_1),
        GameState(((2, 2), (6, 6)), frozenset({("H", 1, 1), ("V", 1, 2), ("H", 6, 5)}), (8, 9), PLAYER_0),
        GameState(((4, 4), (4, 5)), frozenset({("V", 3, 4), ("H", 4, 4)}), (9, 9), PLAYER_1),
        GameState(((2, 4), (6, 4)), frozenset({("H", 1, 3), ("H", 1, 5), ("H", 6, 3)}), (9, 8), PLAYER_0),
    ]
    for st in curated:
        if not api.is_terminal(st) and st not in seen:
            positions.append(st)
            seen.add(st)

    # Generate additional diverse states via seeded semi-guided playouts
    seed = 100
    while len(positions) < count:
        seed += 1
        rng = random.Random(seed)
        st = start_state
        target_plies = rng.randint(4, 24)
        for ply in range(target_plies):
            legal = api.get_legal_actions(st)
            if not legal:
                break
            pawn_moves = [a for a in legal if a[0] == ACTION_MOVE]
            wall_moves = [a for a in legal if a[0] == ACTION_WALL]
            if wall_moves and rng.random() < 0.35:
                action = rng.choice(wall_moves)
            else:
                # Bias toward forward progress so states look like real games
                best_pawn = min(
                    pawn_moves,
                    key=lambda a: (
                        api.shortest_path_length(api.apply_action(st, a), st.current_player) or 99
                    ),
                )
                action = best_pawn if rng.random() < 0.75 else rng.choice(pawn_moves)
            st = api.apply_action(st, action)
            if st.winner is not None:
                break
        if (
            st.winner is None
            and st.pawns[PLAYER_0][0] >= 2
            and st.pawns[PLAYER_1][0] <= 6
            and st not in seen
        ):
            positions.append(st)
            seen.add(st)

    return positions[:count]


def run_pruning_benchmark(
    api: GameAPI,
    positions: list[GameState],
    depth: int = 3,
    max_wall_candidates: int = DEFAULT_MINIMAX_WALL_CANDIDATES,
) -> dict:
    """Compare Plain Minimax vs Plain Alpha-Beta vs Ordered AB vs Ordered AB + TT."""
    mm_nodes, mm_times = [], []
    ab_plain_nodes, ab_plain_cutoffs, ab_plain_times = [], [], []
    ab_ord_nodes, ab_ord_cutoffs, ab_ord_times = [], [], []
    ab_tt_nodes, ab_tt_cutoffs, ab_tt_times = [], [], []
    exact_matches = 0

    for idx, state in enumerate(positions):
        mm_res, mm_score = minimax_search_with_score(
            state, depth=depth, api=api, max_wall_candidates=max_wall_candidates
        )
        ab_plain_res, ab_plain_score = alpha_beta_search_with_score(
            state,
            depth=depth,
            api=api,
            use_move_ordering=False,
            use_transposition_table=False,
            max_wall_candidates=max_wall_candidates,
        )
        ab_ord_res, ab_ord_score = alpha_beta_search_with_score(
            state,
            depth=depth,
            api=api,
            use_move_ordering=True,
            use_transposition_table=False,
            max_wall_candidates=max_wall_candidates,
        )
        ab_tt_res, ab_tt_score = alpha_beta_search_with_score(
            state,
            depth=depth,
            api=api,
            use_move_ordering=True,
            use_transposition_table=True,
            max_wall_candidates=max_wall_candidates,
        )

        if (
            abs(mm_score - ab_plain_score) < 1e-6
            and abs(mm_score - ab_ord_score) < 1e-6
            and abs(mm_score - ab_tt_score) < 1e-6
        ):
            exact_matches += 1
        else:
            raise AssertionError(
                f"Score mismatch on position {idx}: MM={mm_score}, AB={ab_plain_score}, "
                f"AB+Ord={ab_ord_score}, AB+Ord+TT={ab_tt_score}"
            )

        mm_nodes.append(mm_res.nodes)
        mm_times.append(mm_res.elapsed_seconds)
        ab_plain_nodes.append(ab_plain_res.nodes)
        ab_plain_cutoffs.append(ab_plain_res.cutoffs)
        ab_plain_times.append(ab_plain_res.elapsed_seconds)
        ab_ord_nodes.append(ab_ord_res.nodes)
        ab_ord_cutoffs.append(ab_ord_res.cutoffs)
        ab_ord_times.append(ab_ord_res.elapsed_seconds)
        ab_tt_nodes.append(ab_tt_res.nodes)
        ab_tt_cutoffs.append(ab_tt_res.cutoffs)
        ab_tt_times.append(ab_tt_res.elapsed_seconds)

    avg_mm = statistics.mean(mm_nodes)
    avg_ab_plain = statistics.mean(ab_plain_nodes)
    avg_ab_ord = statistics.mean(ab_ord_nodes)
    avg_ab_tt = statistics.mean(ab_tt_nodes)

    return {
        "positions_tested": len(positions),
        "depth": depth,
        "max_wall_candidates": max_wall_candidates,
        "exact_score_matches": exact_matches,
        "plain_minimax": {
            "avg_nodes": round(avg_mm, 2),
            "avg_elapsed_seconds": round(statistics.mean(mm_times), 4),
        },
        "plain_alpha_beta": {
            "avg_nodes": round(avg_ab_plain, 2),
            "avg_cutoffs": round(statistics.mean(ab_plain_cutoffs), 2),
            "avg_elapsed_seconds": round(statistics.mean(ab_plain_times), 4),
            "reduction_vs_minimax_pct": round((1.0 - avg_ab_plain / avg_mm) * 100.0, 2),
        },
        "alpha_beta_move_ordering": {
            "avg_nodes": round(avg_ab_ord, 2),
            "avg_cutoffs": round(statistics.mean(ab_ord_cutoffs), 2),
            "avg_elapsed_seconds": round(statistics.mean(ab_ord_times), 4),
            "reduction_vs_minimax_pct": round((1.0 - avg_ab_ord / avg_mm) * 100.0, 2),
            "reduction_vs_plain_ab_pct": round((1.0 - avg_ab_ord / avg_ab_plain) * 100.0, 2),
        },
        "alpha_beta_ordering_and_tt": {
            "avg_nodes": round(avg_ab_tt, 2),
            "avg_cutoffs": round(statistics.mean(ab_tt_cutoffs), 2),
            "avg_elapsed_seconds": round(statistics.mean(ab_tt_times), 4),
            "reduction_vs_minimax_pct": round((1.0 - avg_ab_tt / avg_mm) * 100.0, 2),
            "reduction_vs_plain_ab_pct": round((1.0 - avg_ab_tt / avg_ab_plain) * 100.0, 2),
        },
    }


def run_iterative_deepening_benchmark(
    api: GameAPI,
    positions: list[GameState],
    time_limit: float = HARD_TIME_LIMIT_SECONDS,
) -> dict:
    """Measure Hard AI (ID + AB + Move Ordering + TT) vs Plain AB Iterative Deepening."""
    def _measure(use_ordering: bool, use_tt: bool) -> dict:
        depths, nodes_list, cutoffs_list, times = [], [], [], []
        violations = 0
        for state in positions:
            res = iterative_deepening_search(
                state,
                time_limit=time_limit,
                api=api,
                use_move_ordering=use_ordering,
                use_transposition_table=use_tt,
            )
            depths.append(res.completed_depth)
            nodes_list.append(res.nodes)
            cutoffs_list.append(res.cutoffs)
            times.append(res.elapsed_seconds)
            if res.elapsed_seconds > time_limit:
                violations += 1
        return {
            "positions_tested": len(positions),
            "time_limit_seconds": time_limit,
            "avg_completed_depth": round(statistics.mean(depths), 2),
            "min_completed_depth": min(depths),
            "max_completed_depth": max(depths),
            "avg_nodes": round(statistics.mean(nodes_list), 2),
            "avg_cutoffs": round(statistics.mean(cutoffs_list), 2),
            "avg_elapsed_seconds": round(statistics.mean(times), 4),
            "max_elapsed_seconds": round(max(times), 4),
            "time_limit_violations": violations,
        }

    enhanced = _measure(use_ordering=True, use_tt=True)
    plain_ab_id = _measure(use_ordering=False, use_tt=False)
    return {
        "hard_ai_enhanced": enhanced,
        "plain_alpha_beta_id": plain_ab_id,
        "depth_gain_from_innovations": round(
            enhanced["avg_completed_depth"] - plain_ab_id["avg_completed_depth"], 2
        ),
    }


def run_weight_sensitivity_demo(api: GameAPI) -> dict:
    """Demonstrate a concrete position where changing a single weight alters the AI's move."""
    state = GameState(
        pawns=((5, 1), (2, 4)),
        walls=frozenset({("H", 2, 2)}),
        walls_left=(9, 10),
        current_player=PLAYER_0,
    )
    alt_weights = EvaluationWeights(
        path_diff=DEFAULT_WEIGHTS.path_diff,
        wall_diff=25.0,
        closeness_diff=DEFAULT_WEIGHTS.closeness_diff,
        mobility_diff=DEFAULT_WEIGHTS.mobility_diff,
        center_diff=DEFAULT_WEIGHTS.center_diff,
        jump_advantage=DEFAULT_WEIGHTS.jump_advantage,
        tempo=DEFAULT_WEIGHTS.tempo,
    )

    res_default, score_default = alpha_beta_search_with_score(
        state, depth=3, weights=DEFAULT_WEIGHTS, api=api, max_wall_candidates=12
    )
    res_alt, score_alt = alpha_beta_search_with_score(
        state, depth=3, weights=alt_weights, api=api, max_wall_candidates=12
    )

    wall_state = api.apply_action(state, ("WALL", "H", 2, 4))
    move_state = api.apply_action(state, ("MOVE", 4, 1))

    return {
        "state": {
            "pawns": state.pawns,
            "walls": sorted(state.walls),
            "walls_left": state.walls_left,
            "current_player": state.current_player,
        },
        "default_weights": asdict(DEFAULT_WEIGHTS),
        "default_choice": {
            "action": list(res_default.action),
            "depth3_score": round(score_default, 2),
        },
        "modified_weights": asdict(alt_weights),
        "modified_choice": {
            "action": list(res_alt.action),
            "depth3_score": round(score_alt, 2),
        },
        "post_wall_features": evaluate_features(wall_state, PLAYER_0, api=api),
        "post_move_features": evaluate_features(move_state, PLAYER_0, api=api),
        "static_eval_default_after_wall": round(evaluate(wall_state, PLAYER_0, weights=DEFAULT_WEIGHTS, api=api), 2),
        "static_eval_default_after_move": round(evaluate(move_state, PLAYER_0, weights=DEFAULT_WEIGHTS, api=api), 2),
        "static_eval_modified_after_wall": round(evaluate(wall_state, PLAYER_0, weights=alt_weights, api=api), 2),
        "static_eval_modified_after_move": round(evaluate(move_state, PLAYER_0, weights=alt_weights, api=api), 2),
    }


def play_match(
    api: GameAPI,
    start_state: GameState,
    level_a: str,
    level_b: str,
    games: int,
    *,
    hard_time_limit: float = HARD_TIME_LIMIT_SECONDS,
    max_plies: int = 200,
    seed: int = 2026,
    game_log: list[dict] | None = None,
) -> dict:
    """Run ``games`` alternating-side matches between ``level_a`` and ``level_b``."""
    wins_a = 0
    wins_b = 0
    draws = 0
    a_as_p0_wins = 0
    a_as_p1_wins = 0
    plies_list: list[int] = []
    hard_depths: list[int] = []
    hard_times: list[float] = []
    hard_violations = 0

    for game_idx in range(games):
        started = time.perf_counter()
        previous_violations = hard_violations
        moves = []
        a_is_p0 = (game_idx % 2 == 0)
        p0_level = level_a if a_is_p0 else level_b
        p1_level = level_b if a_is_p0 else level_a
        rng = random.Random(seed + game_idx)

        state = start_state
        winner: int | None = None
        plies = 0

        for plies in range(1, max_plies + 1):
            cur_level = p0_level if state.current_player == PLAYER_0 else p1_level
            res = choose_move(
                state,
                cur_level,
                time_limit=hard_time_limit,
                api=api,
                rng=rng,
            )
            if cur_level == "hard":
                hard_depths.append(res.completed_depth)
                hard_times.append(res.elapsed_seconds)
                if res.elapsed_seconds > hard_time_limit:
                    hard_violations += 1
            state = api.apply_action(state, res.action)
            if game_log is not None:
                moves.append((res.action, res.completed_depth, round(res.elapsed_seconds, 6)))
            if state.winner is not None:
                winner = state.winner
                break

        plies_list.append(plies)
        if game_log is not None:
            game_log.append(dict(p0=p0_level, p1=p1_level, seed=seed + game_idx,
                                 winner=winner, moves=moves,
                                 elapsed=round(time.perf_counter() - started, 4),
                                 violations=hard_violations - previous_violations))
        if winner is None:
            draws += 1
        elif (winner == PLAYER_0 and a_is_p0) or (winner == PLAYER_1 and not a_is_p0):
            wins_a += 1
            if a_is_p0:
                a_as_p0_wins += 1
            else:
                a_as_p1_wins += 1
        else:
            wins_b += 1

    summary = {
        "matchup": f"{level_a} vs {level_b}",
        "games": games,
        "wins_a": wins_a,
        "wins_b": wins_b,
        "draws": draws,
        "win_rate_a_pct": round((wins_a / games) * 100.0, 2) if games else 0.0,
        "win_rate_b_pct": round((wins_b / games) * 100.0, 2) if games else 0.0,
        "a_wins_as_p0": a_as_p0_wins,
        "a_wins_as_p1": a_as_p1_wins,
        "avg_plies": round(statistics.mean(plies_list), 2) if plies_list else 0.0,
    }
    if hard_depths:
        summary["hard_avg_depth"] = round(statistics.mean(hard_depths), 2)
        summary["hard_max_move_seconds"] = round(max(hard_times), 4)
        summary["hard_time_violations"] = hard_violations
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Quoridor AI experiments and benchmarks.")
    parser.add_argument("--mock", action="store_true", help="Force using tests.mock_engine.")
    parser.add_argument("--positions", type=int, default=24, help="Number of positions for pruning/ID tests.")
    parser.add_argument("--games", type=int, default=50, help="Number of games per tournament matchup.")
    parser.add_argument(
        "--hard-time",
        type=float,
        default=HARD_TIME_LIMIT_SECONDS,
        help="Time limit per move for Hard AI in seconds (official = 2.0).",
    )
    parser.add_argument(
        "--tournament-hard-time",
        type=float,
        default=None,
        help="Optional separate time limit for Hard AI during long tournament runs.",
    )
    parser.add_argument(
        "--skip-tournaments",
        action="store_true",
        help="Run only pruning, Iterative Deepening, and weight sensitivity benchmarks.",
    )
    parser.add_argument(
        "--only-tournaments",
        action="store_true",
        help="Skip pruning/ID benchmarks and run only the requested AI tournaments.",
    )
    parser.add_argument(
        "--matchups",
        nargs="+",
        default=["hard:random", "hard:greedy", "medium:easy", "hard:easy", "hard:medium"],
        help="Matchups formatted as levelA:levelB.",
    )
    parser.add_argument("--output", type=str, default="", help="Optional JSON output file path.")
    args = parser.parse_args()

    t0 = time.perf_counter()
    api, start_state, engine_source = _load_api(args.mock)
    print(f"Engine source: {engine_source}")

    pruning = None
    id_stats = None
    weight_demo = None

    if not args.only_tournaments:
        positions = generate_benchmark_positions(api, start_state, count=args.positions)
        print(f"\n[1/4] Running depth-3 pruning comparison on {len(positions)} positions...")
        pruning = run_pruning_benchmark(api, positions, depth=3)
        print(json.dumps(pruning, indent=2))

        print(f"\n[2/4] Running Iterative Deepening ({args.hard_time}s limit) on {len(positions)} positions...")
        id_stats = run_iterative_deepening_benchmark(api, positions, time_limit=args.hard_time)
        print(json.dumps(id_stats, indent=2))

        print("\n[3/4] Running evaluation weight-sensitivity demonstration...")
        weight_demo = run_weight_sensitivity_demo(api)
        print(
            f"  Default (wall_diff=5.5)  -> {tuple(weight_demo['default_choice']['action'])} "
            f"(score {weight_demo['default_choice']['depth3_score']})"
        )
        print(
            f"  Modified (wall_diff=25.0) -> {tuple(weight_demo['modified_choice']['action'])} "
            f"(score {weight_demo['modified_choice']['depth3_score']})"
        )

    tournaments = []
    if not args.skip_tournaments:
        t_hard = args.tournament_hard_time if args.tournament_hard_time is not None else args.hard_time
        print(f"\n[4/4] Running {args.games}-game alternating tournaments (hard_time={t_hard}s)...")
        for spec in args.matchups:
            level_a, level_b = spec.split(":")
            res = play_match(
                api,
                start_state,
                level_a.strip(),
                level_b.strip(),
                games=args.games,
                hard_time_limit=t_hard,
            )
            tournaments.append(res)
            print(
                f"  {res['matchup']:18s} -> {level_a}: {res['wins_a']}/{res['games']} ({res['win_rate_a_pct']}% | P0:{res['a_wins_as_p0']} P1:{res['a_wins_as_p1']}), "
                f"{level_b}: {res['wins_b']}/{res['games']} ({res['win_rate_b_pct']}%), "
                f"draws: {res['draws']}, avg_plies: {res['avg_plies']}",
                flush=True,
            )

    payload = {
        "engine_source": engine_source,
        "total_benchmark_seconds": round(time.perf_counter() - t0, 2),
        "pruning_benchmark": pruning,
        "iterative_deepening_benchmark": id_stats,
        "weight_sensitivity_demo": weight_demo,
        "tournaments": tournaments,
    }

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(f"\nSaved benchmark results to {out_path}")


if __name__ == "__main__":
    main()
