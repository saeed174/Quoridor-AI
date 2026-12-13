"""Application entry point for Quoridor-AI.

Launches the GUI (``ui.main.main``) once integrated. Until ``ui/`` and ``game/``
are merged, supports ``python main.py --ai-demo`` to run a sample AI-vs-AI match
using Saeed's AI module against the test-only mock engine.
"""

from __future__ import annotations

import argparse
import random


def _run_ai_demo(level_p0: str, level_p1: str, hard_time: float) -> None:
    """Run a single console match showcasing Saeed's AI module."""
    from ai.levels import choose_move

    try:
        from ai.evaluation import resolve_game_api
        from game import rules as game_rules

        api = resolve_game_api()
        state = game_rules.initial_state()
        engine_label = "game.rules + pathfinding.bfs"
    except (ImportError, RuntimeError):
        from tests.mock_engine import create_mock_api, initial_state

        api = create_mock_api()
        state = initial_state()
        engine_label = "tests.mock_engine (parallel-dev mock)"

    print(f"Quoridor AI Demo | Engine: {engine_label}")
    print(f"Player 0: {level_p0}  vs  Player 1: {level_p1}\n")

    rng = random.Random(42)
    for ply in range(1, 201):
        player = state.current_player
        level = level_p0 if player == 0 else level_p1
        res = choose_move(state, level, time_limit=hard_time, api=api, rng=rng)
        state = api.apply_action(state, res.action)
        print(
            f"Ply {ply:3d} | P{player} ({level:6s}) -> {str(res.action):22s} | "
            f"depth={res.completed_depth:2d} nodes={res.nodes:5d} "
            f"cutoffs={res.cutoffs:4d} time={res.elapsed_seconds:.3f}s"
        )
        if state.winner is not None:
            print(f"\nWinner: Player {state.winner} ({level}) in {ply} plies!")
            return

    print("\nMatch stopped at 200 plies without a winner.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Quoridor with Classical AI")
    parser.add_argument(
        "--ai-demo",
        action="store_true",
        help="Run a console AI-vs-AI match showcasing Saeed's AI module.",
    )
    parser.add_argument("--p0", default="hard", help="Player 0 AI level for --ai-demo.")
    parser.add_argument("--p1", default="greedy", help="Player 1 AI level for --ai-demo.")
    parser.add_argument("--hard-time", type=float, default=0.5, help="Hard AI time limit for --ai-demo.")
    args = parser.parse_args()

    if args.ai_demo:
        _run_ai_demo(args.p0, args.p1, args.hard_time)
        return

    try:
        from ui import main as ui_main
    except ImportError:
        print(
            "GUI module (ui/main.py) is not yet merged.\n"
            "Run 'python main.py --ai-demo' for a live AI demo, or "
            "'python -m unittest discover -s tests -v' to run all AI tests."
        )
        return

    ui_main.main()


if __name__ == "__main__":
    main()
