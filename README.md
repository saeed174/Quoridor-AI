# Quoridor-AI — CSE472s Artificial Intelligence (Fall 2026)

A two-player implementation of the board game **Quoridor** (9×9 grid, 10 walls per player) with a classical AI opponent built on **Minimax**, **Alpha-Beta Pruning**, **Improved Move Ordering**, **Transposition Table**, and **Iterative Deepening** under a strict 2.0-second per-move time limit.

---

## Team Ownership

| Member | Module | Folder(s) | Status |
| --- | --- | --- | --- |
| **Saeed** | AI Algorithms & Shared Core | `ai/`, `core/`, `tests/test_ai.py`, `experiments/ai_benchmark.py`, `docs/AI_DESIGN_NOTES.md` | **Completed & Verified** |
| **Ziad** | Game Engine & Rules | `game/` (`rules.py`, `movement.py`) | In Progress |
| **Mohamed** | Pathfinding & Wall Validation | `pathfinding/` (`bfs.py`, `wall_validation.py`) | In Progress |
| **Marcelino** | GUI / User Experience | `ui/` (`board.py`, `controls.py`, `screens.py`, `main.py`) | In Progress |
| **Lotfy** | Integration Tests, Experiments & Docs | `tests/`, `experiments/`, `docs/report/`, `README.md`, Demo Video | In Progress |

---

## Repository Structure

```text
Quoridor-AI/
├── core/                         # Shared immutable models, constants & wall geometry
│   ├── constants.py
│   ├── models.py
│   └── board_geometry.py
├── game/                         # Ziad: Game rules, pawn movement, turns & win detection
├── pathfinding/                  # Mohamed: BFS shortest path & wall/path validation
├── ai/                           # Saeed: Evaluation function & classical search (DONE)
│   ├── evaluation.py             #   7-feature zero-sum evaluation + GameAPI resolver
│   ├── minimax.py                #   Fixed-depth plain Minimax & candidate wall selection
│   ├── alpha_beta.py             #   Alpha-Beta, Move Ordering, TT & 2.0s Iterative Deepening
│   └── levels.py                 #   Unified choose_move(state, difficulty) -> SearchResult
├── ui/                           # Marcelino: Graphical user interface
├── tests/                        # Unit & integration tests (+ parallel-dev mock engine)
│   ├── mock_engine.py            #   Test-only contract mock (zero conflict with game/pathfinding)
│   └── test_ai.py                #   17 AI unit & Minimax/Alpha-Beta equivalence tests
├── experiments/                  # Automated tournaments & pruning/ID benchmarks
│   ├── ai_benchmark.py
│   └── results/                  #   Saved JSON benchmark outputs
├── docs/
│   ├── TEAM_CONTRACT.md          # Frozen data model, coordinate system & public API
│   ├── AI_DESIGN_NOTES.md        # Saeed's AI design & benchmark notes for the report
│   ├── Saeed_AI_Completed_Work_Status.pdf
│   ├── report/                   # Final 6–10 page project report PDF
│   └── specs/                    # Course project brief & team planning documents
├── main.py                       # Application entry point
├── requirements.txt
└── .gitignore
```

---

## Setup & Requirements

- **Python 3.10+** (tested on Python 3.12.10).
- `core/` and `ai/` use only the Python standard library — **no external packages are required** to run AI search, tests, or benchmarks.
- As GUI or plotting libraries are added, install dependencies with:
  ```bash
  pip install -r requirements.txt
  ```

---

## Running Tests & Benchmarks

Run all commands from the `Quoridor-AI/` root directory:

```bash
# Run the AI unit & equivalence test suite (17 tests)
python -m unittest discover -s tests -v

# Run a quick AI vs AI CLI demonstration (using test mock until game/ & ui/ merge)
python main.py --ai-demo

# Run 24-position depth-3 pruning + 2.0s Iterative Deepening + weight-sensitivity demo
python -m experiments.ai_benchmark --mock --positions 24 --hard-time 2.0 --skip-tournaments --output experiments/results/pruning_and_id_results.json

# After game/rules.py and pathfinding/bfs.py merge into main, run the full 50-game official suite
python -m experiments.ai_benchmark --games 50 --hard-time 2.0 --output experiments/results/final_report_results.json
```

---

## AI Module Highlights (Completed by Saeed)

- **Difficulty Levels**: `easy` (Greedy shortest-path), `random`, `greedy`, `medium` (fixed depth-3 Minimax), and `hard` (Alpha-Beta + Improved Move Ordering + Transposition Table + Iterative Deepening strictly ≤ `2.0s`).
- **Evaluation Function**: Zero-sum anti-symmetric 7-feature heuristic (`path_diff`, `wall_diff`, `closeness_diff`, `mobility_diff`, `center_diff`, `jump_advantage`, `tempo`) with distance-to-mate terminal scoring (`±(100,000 - ply)`).
- **Pre-Integration Verified Results** (see [docs/AI_DESIGN_NOTES.md](docs/AI_DESIGN_NOTES.md) and [docs/Saeed_AI_Completed_Work_Status.pdf](docs/Saeed_AI_Completed_Work_Status.pdf)):
  - **24/24 exact score equivalence** between Plain Minimax, Plain Alpha-Beta, Ordered Alpha-Beta, and Ordered Alpha-Beta + Transposition Table.
  - **85.54% node reduction** at depth 3 vs Plain Minimax (**43.49%** reduction over Plain Alpha-Beta from Move Ordering).
  - **5.25 avg plies** within `2.0s` (**+1.00 ply** over Plain Alpha-Beta ID, `0` time-limit violations).
  - **100% win rate** (50/50 alternating) in `Hard vs Random` (≥90% target), `Hard vs Greedy` (≥70% target), and `Medium vs Easy`; **90% (9/10)** in `Hard vs Medium` sample.

---

## Git Workflow

- Keep `main` stable; each member works on a dedicated feature branch (`feature/game-engine`, `feature/pathfinding`, `feature/ai`, `feature/gui`, `feature/testing`) and merges via Pull Request.
- Never modify `core/models.py`, `core/constants.py`, or public function signatures without updating [docs/TEAM_CONTRACT.md](docs/TEAM_CONTRACT.md) and notifying the team.

---

## Demo Video & Screenshots

- **Demo Video Link**: _To be added by Lotfy upon final GUI + Game Engine integration (3–5 minutes)._
- **Screenshots**: _To be added in `docs/` once Marcelino completes `ui/`._
