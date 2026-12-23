"""Play the five official series and preserve replayable, seeded game logs."""
import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from core.constants import HARD_TIME_LIMIT_SECONDS
from experiments.ai_benchmark import _load_api, play_match

SERIES = [("hard", "medium"), ("hard", "random"), ("hard", "greedy"),
          ("hard", "easy"), ("medium", "easy")]
RESULTS = Path(__file__).resolve().parent / "results"
MAX_PLIES = 200
GAMES = 50
SEED = 2026


def run_game(job: tuple[str, str, int]) -> dict:
    a, b, index = job
    api, state, _ = _load_api(False)
    p0, p1 = (b, a) if index % 2 else (a, b)
    log = []
    play_match(api, state, p0, p1, 1, seed=SEED + index,
               max_plies=MAX_PLIES, game_log=log)
    return {"series": f"{a} vs {b}", **log[0]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be positive")
    _, _, engine = _load_api(False)
    RESULTS.mkdir(exist_ok=True)
    jobs = [(a, b, i) for i in range(GAMES) for a, b in SERIES]
    metadata = dict(engine=engine, workers=args.workers, python=sys.version,
                    hard_seconds=HARD_TIME_LIMIT_SECONDS, max_plies=MAX_PLIES)
    pending = RESULTS / "games.jsonl.part"
    with ProcessPoolExecutor(args.workers) as pool:
        with pending.open("w", encoding="utf8") as output:
            for n, game in enumerate(pool.map(run_game, jobs), 1):
                print(json.dumps(game, separators=(",", ":")), file=output, flush=True)
                if n % 10 == 0:
                    print(f"{n}/{len(jobs)} games saved", flush=True)
    pending.replace(RESULTS / "games.jsonl")
    (RESULTS / "run.json").write_text(json.dumps(metadata, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
