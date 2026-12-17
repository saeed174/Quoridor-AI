# Quoridor-AI — CSE472s Artificial Intelligence (Fall 2026)

A complete two-player Python implementation of the strategy board game **Quoridor** with a Tkinter graphical interface, a rule-accurate Game Engine, BFS Pathfinding & Wall Validation, and a classical AI opponent built on **Minimax**, **Alpha-Beta Pruning**, **Improved Move Ordering**, **Transposition Table**, and **Iterative Deepening** under a strict 2.0-second per-move time limit.

- **Repository**: https://github.com/saeed174/Quoridor-AI
- **Demo Video**: _To be added upon final recording (3–5 minutes)._
- **Project Report**: _To be added in `docs/report/` (6–10 page PDF)._

---

## Game Description & Rules

**Quoridor** is a two-player abstract strategy game played on a **9×9 grid** where each player starts with **10 walls**:

- **Starting Positions & Goal**:
  - **Player 0** starts at the bottom center `(8, 4)` and wins by reaching any cell in **row 0**.
  - **Player 1** starts at the top center `(0, 4)` and wins by reaching any cell in **row 8**.
- **Turns**: On each turn, a player performs exactly one action — either **move their pawn** or **place one wall**.
- **Pawn Movement**:
  - Move one cell orthogonally (up, down, left, or right) without crossing walls, leaving the board, or landing on the opponent's square.
  - **Straight Jump**: When adjacent to the opponent with no wall between the pawns, a player may jump straight over the opponent if the square behind them is inside the board and unblocked.
  - **Diagonal Detour**: Strictly when the straight jump is blocked by a wall or the board edge, the player may move diagonally around the opponent into an open perpendicular side cell.
- **Wall Placement & Path Rule**:
  - Each wall spans two adjacent cell edges (`H` horizontal or `V` vertical) anchored on the 8×8 wall grid (`0 <= row, col <= 7`).
  - Walls cannot overlap or cross existing walls and cannot be moved once placed.
  - **Path Rule (BFS)**: A wall is illegal if it completely cuts off **either** player from reaching their goal row.
- **Game Modes**: **Human vs Human** (same computer) and **Human vs Computer** (`Easy`, `Medium`, `Hard`).

---

## Team Ownership & Module Status

| Member | Module | Folder(s) | Status |
| --- | --- | --- | --- |
| **Saeed** | AI Algorithms & Shared Core | `ai/`, `core/`, `tests/test_ai.py`, `experiments/ai_benchmark.py`, `docs/AI_DESIGN_NOTES.md` | **Completed & Verified** |
| **Mohamed** | Pathfinding & Wall Validation | `pathfinding/` (`bfs.py`, `wall_validation.py`), `tests/test_pathfinding.py` | **Completed & Verified** |
| **Ziad** | Game Engine & Rules | `game/` (`movement.py`, `rules.py`, `__init__.py`), `tests/test_game.py` | **Completed & Verified** |
| **Marcelino** | GUI / User Experience | `ui/` (`board.py`, `controls.py`, `screens.py`, `engine_adapter.py`, `main.py`), `main.py` | **Completed & Integrated** |
| **Lotfy** | Final Integrated Experiments, Report & Demo | `tests/`, `experiments/`, `docs/report/`, `README.md`, Demo Video | In Progress |

---

## Architecture & Repository Structure

The project enforces a strict one-way dependency graph (`core/` -> `pathfinding/` -> `game/` -> `ai/` & `ui/`), with `game/rules.py::get_legal_actions(state)` as the single source of truth for both the GUI and the AI (see [docs/TEAM_CONTRACT.md](docs/TEAM_CONTRACT.md)):

```text
Quoridor-AI/
├── core/                         # Shared immutable models, constants & wall geometry
│   ├── constants.py              #   Board/wall dimensions, coordinates, action tags, limits
│   ├── models.py                 #   Frozen GameState and SearchResult dataclasses
│   └── board_geometry.py         #   Canonical H/V wall edge-blocking & overlap helpers
├── pathfinding/                  # Mohamed: BFS shortest path & wall legality (DONE)
│   ├── bfs.py                    #   find_path, shortest_path, shortest_path_length
│   └── wall_validation.py        #   is_wall_valid, wall_rejection_reason, get_valid_walls
├── game/                         # Ziad: Authoritative Game Engine & Rules (DONE)
│   ├── movement.py               #   Orthogonal moves, straight jumps, diagonal detours
│   ├── rules.py                  #   initial_state, get_legal_actions, apply_action, win checks
│   └── __init__.py               #   Public Game Engine re-exports
├── ai/                           # Saeed: Evaluation function & classical search (DONE)
│   ├── evaluation.py             #   7-feature zero-sum evaluation + GameAPI resolver/cache
│   ├── minimax.py                #   Fixed-depth plain Minimax & tactical wall selection
│   ├── alpha_beta.py             #   Alpha-Beta, Move Ordering, TT & 2.0s Iterative Deepening
│   └── levels.py                 #   Unified choose_move(state, difficulty) -> SearchResult
├── ui/                           # Marcelino: Tkinter Graphical User Interface (DONE)
│   ├── board.py                  #   9x9 canvas rendering, move highlights & wall previews
│   ├── controls.py               #   Turn indicator, wall counters, messages, AI stats & buttons
│   ├── screens.py                #   Main menu (mode/difficulty/side) & interactive game screen
│   ├── engine_adapter.py         #   Binds GUI cleanly to game.rules and ai.levels
│   ├── main.py                   #   Tkinter application window & keyboard bindings
│   └── mock_engine.py            #   Legacy parallel-development fallback mock
├── tests/                        # Unit & integration test suites (47 passing tests)
│   ├── test_ai.py                #   17 AI contract, evaluation & Minimax/AB equivalence tests
│   ├── test_game.py              #   21 Game Engine, movement, rules, HvH & integration tests
│   ├── test_pathfinding.py       #   9 BFS shortest-path & wall validation tests
│   └── mock_engine.py            #   Isolated test-only mock used by unit tests
├── experiments/                  # Automated tournaments & pruning/ID benchmarks
│   ├── ai_benchmark.py           #   CLI runner for pruning, ID, weight demo & tournaments
│   └── results/                  #   Saved JSON benchmark outputs
├── docs/
│   ├── TEAM_CONTRACT.md          #   Frozen data model, coordinate system & public API
│   ├── AI_DESIGN_NOTES.md        #   AI design, weights & experimental notes for the report
│   ├── Saeed_AI_Completed_Work_Status.pdf
│   ├── report/                   #   Final 6–10 page project report PDF
│   └── specs/                    #   Course project brief & team planning documents
├── main.py                       # Application entry point (launches the GUI)
├── requirements.txt
└── .gitignore
```

---

## Installation & Running

### Requirements
- **Python 3.10+** (tested on Python 3.12.10) with **Tkinter** (included with standard Python installers on Windows and macOS; on Debian/Ubuntu, install `python3-tk` if missing).
- The entire application (`core/`, `pathfinding/`, `game/`, `ai/`, `ui/`, and `tests/`) uses only the **Python standard library** — no third-party `pip` packages are required to play or run tests.
- If optional plotting/charting libraries are added later to `requirements.txt`, install them with:
  ```bash
  pip install -r requirements.txt
  ```

### Launch the Game (GUI)
Run from the `Quoridor-AI/` root directory:

```bash
python main.py
```

*(You can also launch directly via `python ui/main.py`.)*

---

## Controls

### Main Menu
- **Game mode**: Choose **Human vs Human** or **Human vs Computer**.
- **Difficulty** *(Human vs Computer)*: Select **Easy**, **Medium**, or **Hard**.
- **Side Selection** *(Human vs Computer)*: Play as **Player 0** (starts at the bottom, moves first) or **Player 1** (starts at the top).
- Click **Start game** to begin. The bottom status line confirms live bindings (`Engine: game.rules · AI: ai.levels`).

### In-Game Controls
| Action | Control |
| --- | --- |
| **Move pawn** | Left-click any highlighted **green** legal cell (includes straight jumps and legal diagonal detours). |
| **Preview a wall** | Hover the cursor over the gap between cells (**amber** = valid placement, **red** = illegal). |
| **Place a wall** | Left-click a valid wall preview. |
| **Rotate wall (`H` ↔ `V`)** | Press **`R`** on the keyboard, **right-click** on the board, or click **Rotate wall (R)** in the side panel (controls orientation at gap intersections). |
| **Restart match** | Click **Reset game** in the side panel. |
| **Change mode / difficulty** | Click **Main menu** in the side panel. |

The side panel displays the active turn, remaining wall counts for both players, move/error messages, winner announcements, and AI search statistics (`depth`, `nodes`, `cutoffs`, and elapsed time).

---

## Running Tests & Benchmarks

Run all commands from the `Quoridor-AI/` root directory:

```bash
# Run the full unit & integration test suite (47 tests: 17 AI + 21 Game Engine + 9 Pathfinding)
python -m unittest discover -s tests -v

# Run pruning (depth 3), 2.0s Iterative Deepening, and evaluation weight-sensitivity benchmarks
# against the integrated game.rules + pathfinding.bfs engine
python -m experiments.ai_benchmark --positions 24 --hard-time 2.0 --skip-tournaments --output experiments/results/pruning_and_id_integrated.json

# Run the full official 50-game alternating tournaments + benchmarks on the integrated engine
python -m experiments.ai_benchmark --games 50 --hard-time 2.0 --output experiments/results/final_report_results.json

# Run specific tournament matchups only (example: quick 2-game smoke test)
python -m experiments.ai_benchmark --only-tournaments --games 2 --matchups medium:easy
```

---

## AI & Evaluation Highlights

- **Difficulty Levels**:
  - `easy` — Greedy shortest-path pawn move (also exposes `random` and `greedy` explicitly for the required strength-target benchmarks).
  - `medium` — Plain fixed-depth **Minimax** (depth 3, no pruning) using the evaluation function.
  - `hard` — **Minimax + Alpha-Beta Pruning + Improved Move Ordering + Transposition Table + Iterative Deepening**, strictly bounded to **≤ 2.0 seconds** per move with a pre-search legal fallback guarantee.
- **Evaluation Function** (`ai/evaluation.py`): Zero-sum anti-symmetric 7-feature heuristic (`path_diff`, `wall_diff`, `closeness_diff`, `mobility_diff`, `center_diff`, `jump_advantage`, `tempo`) with distance-to-mate terminal scoring (`±(100,000 - ply)`).
- **Pre-Integration Verified Results** *(measured on `tests/mock_engine.py`; see [docs/AI_DESIGN_NOTES.md](docs/AI_DESIGN_NOTES.md) — official post-integration 50-game runs on `game.rules + pathfinding.bfs` are ready to be recorded via the command above)*:
  - **24/24 exact score equivalence** between Plain Minimax, Plain Alpha-Beta, Ordered Alpha-Beta, and Ordered Alpha-Beta + Transposition Table.
  - **85.54% node reduction** at depth 3 vs Plain Minimax (**43.49%** reduction over Plain Alpha-Beta from Move Ordering).
  - **5.25 avg plies** within `2.0s` (**+1.00 ply** over Plain Alpha-Beta ID, `0` time-limit violations).
  - **100% win rate** (50/50 alternating) in `Hard vs Random` (≥90% target), `Hard vs Greedy` (≥70% target), and `Medium vs Easy`; **90% (9/10)** in `Hard vs Medium` sample.

---

## Git Workflow

- Keep `main` stable; each member works on a dedicated feature branch (`feature/game-engine`, `feature/pathfinding`, `feature/ai`, `feature/gui`, `feature/testing`) and merges via Pull Request after tests pass.
- Never modify `core/models.py`, `core/constants.py`, or public function signatures without updating [docs/TEAM_CONTRACT.md](docs/TEAM_CONTRACT.md) and notifying the team.

---

## Screenshots & Demo Video

- **Demo Video Link**: _To be added by Lotfy upon final recording (3–5 minutes showing setup, UI overview, Human vs Human, and Human vs Computer at Easy / Medium / Hard)._
- **Screenshots**: _To be added in `docs/` (menu screen, mid-game board with legal moves/walls, and win state)._
