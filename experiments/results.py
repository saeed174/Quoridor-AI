"""Verify official tournament replays and combine them with the search benchmarks."""
import json
from statistics import mean

from experiments.tournament import GAMES, MAX_PLIES, RESULTS, SEED, SERIES
from game import rules
from pathfinding.bfs import shortest_path_length


def replay(game: dict) -> None:
    """Reject illegal actions, disconnected positions and incorrect outcomes."""
    state = rules.initial_state()
    for action, depth, seconds in game["moves"]:
        if depth < 0 or seconds < 0:
            raise ValueError("Negative search measurement")
        state = rules.apply_action(state, tuple(action))
        if action[0] == "WALL":
            for side in (0, 1):
                if shortest_path_length(state, side) is None:
                    raise ValueError(f"Player {side} lost their path")
    if state.winner != game["winner"]:
        raise ValueError("Recorded winner differs from replay")
    plies = len(game["moves"])
    if plies > MAX_PLIES or (state.winner is None and plies != MAX_PLIES):
        raise ValueError("Unexpected game length")


def summarize(a: str, b: str, games: list[dict]) -> dict:
    matchup = f"{a} vs {b}"
    if len(games) != GAMES:
        raise ValueError(f"Expected {GAMES} games for {matchup}")
    wins = [0, 0]
    draws = 0
    depths = []
    times = []
    sequences = set()
    for index, game in enumerate(games):
        sides = (game["p0"], game["p1"])
        expected = (b, a) if index % 2 else (a, b)
        if sides != expected or game["seed"] != SEED + index:
            raise ValueError(f"Wrong pairing or seed for {matchup}, game {index}")
        replay(game)
        sequences.add(tuple(tuple(move[0]) for move in game["moves"]))
        winner = game["winner"]
        if winner is None:
            draws += 1
        elif sides[winner] == a:
            wins[winner] += 1
        hard_times = []
        for ply, (_, depth, seconds) in enumerate(game["moves"]):
            if sides[ply % 2] == "hard":
                depths.append(depth)
                hard_times.append(seconds)
        # Records store six decimal places. Exact 2.000000 may round either way.
        minimum = sum(t > 2 for t in hard_times)
        if not minimum <= game["violations"] <= minimum + hard_times.count(2):
            raise ValueError(f"Inconsistent timing for {matchup}, game {index}")
        times.extend(hard_times)
    n = len(games)
    losses = n - draws - sum(wins)
    summary = dict(
        matchup=matchup, games=n, wins_a=sum(wins), wins_b=losses, draws=draws,
        win_rate_a_pct=100 * sum(wins) / n, win_rate_b_pct=100 * losses / n,
        a_wins_as_p0=wins[0], a_wins_as_p1=wins[1],
        avg_plies=mean(len(g["moves"]) for g in games),
        distinct_move_sequences=len(sequences),
        avg_game_seconds=round(mean(g["elapsed"] for g in games), 3),
    )
    if times:
        summary.update(
            hard_moves=len(times), hard_avg_depth=round(mean(depths), 3),
            hard_max_move_seconds=max(times),
            hard_time_violations=sum(g["violations"] for g in games),
        )
    return summary


def main() -> None:
    data = json.loads((RESULTS / "pruning_and_id_integrated.json").read_text())
    run = json.loads((RESULTS / "run.json").read_text())
    if run["engine"] != "game.rules + pathfinding.bfs" or data["engine_source"] != run["engine"]:
        raise ValueError("Expected integrated results")
    if run["hard_seconds"] != 2 or run["max_plies"] != MAX_PLIES:
        raise ValueError("Unexpected tournament settings")
    search = data["pruning_benchmark"]
    if (search["positions_tested"], search["exact_score_matches"],
            search["depth"], search["max_wall_candidates"]) != (24, 24, 3, 8):
        raise ValueError("Expected agreement on 24 depth-three searches with eight walls")
    for key in ("hard_ai_enhanced", "plain_alpha_beta_id"):
        stats = data["iterative_deepening_benchmark"][key]
        if stats["positions_tested"] != 24 or stats["time_limit_seconds"] != 2:
            raise ValueError("Expected 24 positions at two seconds per move")
    with (RESULTS / "games.jsonl").open(encoding="utf8") as stream:
        games = [json.loads(line) for line in stream]
    if len(games) != GAMES * len(SERIES):
        raise ValueError("Incomplete tournament log or extra records")
    data["tournament_settings"] = run
    data["search_benchmark_seconds"] = data.pop("total_benchmark_seconds")
    data["tournaments"] = [
        summarize(a, b, [g for g in games if g["series"] == f"{a} vs {b}"])
        for a, b in SERIES
    ]
    output = RESULTS / "final_report_results.json"
    output.write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")
    print(f"Verified {len(games)} games and wrote {output}")


if __name__ == "__main__":
    main()
