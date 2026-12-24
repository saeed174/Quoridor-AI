# Quoridor-AI — CSE472s Artificial Intelligence (Fall 2026)

A complete Python implementation of the strategy board game **Quoridor** with a Tkinter graphical interface, an immutable rules engine, BFS pathfinding and wall validation, a classical AI opponent built on **Minimax**, **Alpha-Beta Pruning**, **Improved Move Ordering**, **Transposition Table**, and **Iterative Deepening** (strictly `≤ 2.0s` per move), plus **all Section 5 bonus features**: **Save/Load**, **Undo/Redo**, **4-Player Mode**, **Custom Board Sizes & Wall Counts**, and **AI Innovations**.

- **Repository**: https://github.com/saeed174/Quoridor-AI
- **Demo Video**: https://drive.google.com/file/d/1ef_DGIhsyRQPdXVaX1K4x1IL1sYImt4e/view?usp=sharing
- **Project Report**: [docs/report/Quoridor_AI_Report.pdf](docs/report/Quoridor_AI_Report.pdf)

---

## Game Description & Rules

**Quoridor** is an abstract strategy board game played on a square grid (standard **9×9** with **10 walls per player** in 2-player mode, or **5 walls per player** in 4-player mode, plus customizable sizes and wall counts):

- **Starting Positions & Objectives**:
  - **Player 0** (Blue) starts at the bottom center `(N-1, mid)` and wins by reaching **row 0** (top edge).
  - **Player 1** (Red) starts at the top center `(0, mid)` and wins by reaching **row N-1** (bottom edge).
  - **Player 2** (Green, 4-player) starts at the left center `(mid, 0)` and wins by reaching **column N-1** (right edge).
  - **Player 3** (Gold, 4-player) starts at the right center `(mid, N-1)` and wins by reaching **column 0** (left edge).
- **Turns**: On each turn, the active player performs exactly one action — either **move their pawn** or **place one wall**.
- **Pawn Movement**:
  - Move one cell orthogonally (up, down, left, or right) without crossing walls, leaving the board, or landing on an occupied cell.
  - **Straight Jump**: When adjacent to an opponent with no intervening wall, jump straight over them if the square directly behind is in bounds, unblocked, and unoccupied.
  - **Diagonal Detour**: Strictly when the straight jump is blocked by a wall, the board edge, or a third pawn (in 4-player mode), move diagonally around the adjacent opponent into an open, unoccupied perpendicular side cell.
- **Wall Placement & Path Rule**:
  - Each wall spans two adjacent cell edges (`H` horizontal or `V` vertical) anchored on the `(N-1)×(N-1)` wall grid (`0 <= row, col <= N-2`).
  - Walls cannot overlap or cross existing walls and cannot be moved once placed.
  - **Path Rule (BFS)**: A wall is rejected if it completely blocks **any** player from reaching their goal edge.
- **Game Modes**: **Human vs Human (2P)**, **Human vs Computer (2P)** (`Easy`, `Medium`, `Hard`), **4-Player Local (4 Humans)**, and **4-Player vs AI (1 Human + 3 AI)**.

---

## Bonus Features Implemented (Section 5 — All 5 Categories)

| Bonus Feature | Implementation Summary |
| --- | --- |
| **AI Innovations** *(Improved Move Ordering + Transposition Table)* | PV/TT hash ordering, immediate winning moves, killer moves, history heuristic, and ply-normalized `TTEntry` Transposition Table in `ai/alpha_beta.py`, benchmarked against plain Alpha-Beta (**-44.01%** depth-3 nodes vs plain AB, **-85.53%** vs Minimax, **+0.50** avg ID plies). |
| **Game State Saving & Loading** | Validated JSON serialization (`game/serialization.py::save_game`, `load_game`) preserving board state, walls, mode, AI difficulty, player count, custom board size, and full Undo/Redo stacks. Accessible via **Save game** / **Load game** (`Ctrl+S`) and **Load saved game…** on the Main Menu. |
| **Undo & Redo** | Immutable `GameHistory` stack (`game/serialization.py`) integrated into `GameScreen` with **↶ Undo** (`Ctrl+Z`) and **↷ Redo** (`Ctrl+Y`). Smartly steps back to the human's previous turn in AI modes and cancels any in-flight AI worker thread cleanly. |
| **4-Player Mode** | Full 4-player Quoridor ruleset (`Player 0..3`, 4 goal edges, cyclic turns, official 3-pawn jump blocking, 4-player BFS path preservation, and 4-player AI evaluation/search) in both **4-Player Local** and **4-Player vs AI** modes. |
| **Custom Board Sizes & Wall Counts** | Selectable directly in the GUI Main Menu: odd board sizes **5×5**, **7×7**, **9×9**, and **11×11** with custom **0–20 walls per player** (auto-defaulting to 10 in 2P and 5 in 4P), dynamically scaled in `BoardView` and supported across engine, BFS, and all AI levels. |

---

## Team Members & Contributions

| Member | Student ID | Contribution | Status |
| --- | --- | --- | --- |
| **Saeed Bayoumy Nabawy** | `2200950` | Shared core models, 7-feature evaluation function & AI search (`core/`, `ai/`, `tests/test_ai.py`, `experiments/ai_benchmark.py`) | Completed & Verified |
| **Zeyad Abdallah Shaban** | `2200932` | Authoritative game engine, pawn movement, jumps, rules & serialization (`game/`, `tests/test_game.py`, `tests/test_bonus_features.py`) | Completed & Verified |
| **Mohamed Hassan AbdelKaleq** | `2200944` | BFS shortest-path search & fast wall validation (`pathfinding/`, `tests/test_pathfinding.py`) | Completed & Verified |
| **Marcelino Maged Khalil** | `2200909` | Tkinter graphical interface & engine adapter (`ui/`, `main.py`) | Completed & Verified |
| **Mohamed Lotfy Mohamed Lotfy** | `2200945` | Integrated tournaments, replay verification, report & experiments (`experiments/tournament.py`, `experiments/results.py`, `tests/test_integrated_experiments.py`, `docs/report/Quoridor_AI_Report.pdf`) | Completed & Verified |

---

## Screenshots & Demo Video

- **Demo Video (Google Drive)**: [Watch the Quoridor AI Demo Video](https://drive.google.com/file/d/1ef_DGIhsyRQPdXVaX1K4x1IL1sYImt4e/view?usp=sharing)

### Main Menu (2P / 4P Modes, AI Difficulty, Custom Board Size & Wall Count, Load Game)
![Main Menu](docs/screenshots/menu.png)

### Human vs Human (9×9) — Wall Blocking & Blocked-Jump Diagonal Detour Highlights
![Human vs Human Gameplay](docs/screenshots/gameplay_hvh.png)

### Human vs Computer (Hard AI — Live Alpha-Beta, Cutoffs & ≤ 2.0s Iterative Deepening Telemetry)
![Hard AI Gameplay](docs/screenshots/gameplay_hard_ai.png)

### 4-Player Mode & Custom 7×7 Board with Undo/Redo & Save/Load Controls
![4-Player Custom 7x7 Gameplay](docs/screenshots/gameplay_4p_custom.png)

---

## Installation & Run Instructions

### Requirements
- **Python 3.10+** (tested on Python 3.12.10) with **Tkinter** (bundled with standard Python on Windows and macOS; on Debian/Ubuntu install `python3-tk` if needed).
- Zero external third-party packages are required to play the game, use all bonus features, run tests, or execute benchmarks — everything runs on the Python standard library.

### Launch the Game
Run from the `Quoridor-AI/` root directory:

```bash
python main.py
```

*(You can also launch directly via `python ui/main.py`.)*

---

## Controls

### Main Menu
- **Game mode**: Choose **Human vs Human (2P)**, **Human vs Computer (2P)**, **4-Player Local (4 Humans)**, or **4-Player vs AI (1H + 3AI)**.
- **AI Difficulty** *(AI modes)*: Select **Easy**, **Medium**, or **Hard**.
- **You play as** *(2P Human vs Computer)*: Choose **Player 0 (moves first)** or **Player 1**.
- **Board size & walls per player**: Select **5×5**, **7×7**, **9×9**, or **11×11** and **0–20 walls per player**.
- Click **Start game** to begin or **Load saved game…** to resume any saved `.json` match.

### In-Game Controls
| Action | Control |
| --- | --- |
| **Move pawn** | Left-click any highlighted **green** legal cell (orthogonal step, straight jump, or legal diagonal detour). |
| **Preview a wall** | Hover over the gap between cells (**amber** = valid placement, **red** = illegal). |
| **Place a wall** | Left-click a valid wall preview. |
| **Rotate wall (`H` ↔ `V`)** | Press **`R`**, **right-click** on the board, or click **Rotate wall (R)** in the side panel. |
| **Undo / Redo** | Click **↶ Undo** / **↷ Redo** or press **`Ctrl+Z`** / **`Ctrl+Y`**. |
| **Save / Load game** | Click **Save game** (`Ctrl+S`) or **Load game** to export/import `.json` match files. |
| **Restart / Menu** | Click **Reset game** or **Main menu** in the side panel. |

---

## Repository Structure

```text
Quoridor-AI/
├── core/                         # Shared immutable models, constants & geometry (2P/4P, custom sizes)
│   ├── constants.py              #   Board/wall dimensions, coordinates, action tags, bonus limits
│   ├── models.py                 #   Frozen GameState (board_size, 2P/4P) & SearchResult dataclasses
│   └── board_geometry.py         #   Wall edge-blocking, overlap/crossing & 2P/4P goal helpers
├── pathfinding/                  # BFS shortest path & wall legality validation (all players/sizes)
│   ├── bfs.py                    #   find_path, find_path_to_goal, shortest_path, shortest_path_length
│   └── wall_validation.py        #   is_wall_valid, wall_rejection_reason, get_valid_walls
├── game/                         # Authoritative Game Engine, Rules, Save/Load & Undo/Redo
│   ├── movement.py               #   Orthogonal moves, straight jumps, 3-pawn blocking & diagonal detours
│   ├── rules.py                  #   initial_state, get_legal_actions, apply_action, win checks
│   ├── serialization.py          #   GameHistory (Undo/Redo) & JSON save_game / load_game
│   └── __init__.py               #   Public Game Engine re-exports
├── ai/                           # Heuristic evaluation & classical search algorithms
│   ├── evaluation.py             #   7-feature evaluation (2P zero-sum + 4P paranoid) & GameAPI cache
│   ├── minimax.py                #   Fixed-depth plain Minimax & tactical wall selection
│   ├── alpha_beta.py             #   Alpha-Beta, Move Ordering, TT & 2.0s Iterative Deepening
│   └── levels.py                 #   Unified choose_move(state, difficulty) -> SearchResult
├── ui/                           # Tkinter Graphical User Interface
│   ├── board.py                  #   Dynamic 5x5–11x11 canvas rendering, 2P/4P pawns & goal bars
│   ├── controls.py               #   Turn indicator, 2P/4P wall counters, Undo/Redo, Save/Load & telemetry
│   ├── screens.py                #   Main menu (modes, custom size/walls, load) & threaded GameScreen
│   ├── engine_adapter.py         #   Binds GUI cleanly to game.rules, game.serialization & ai.levels
│   ├── main.py                   #   Tkinter application window & keyboard shortcuts (R, Ctrl+Z/Y/S)
│   └── mock_engine.py            #   Parallel-development fallback mock
├── tests/                        # Automated unit & integration test suite (67 tests)
│   ├── test_ai.py                #   17 AI contract, evaluation & Minimax/AB equivalence tests
│   ├── test_game.py              #   21 Game Engine, movement, rules, HvH & integration tests
│   ├── test_pathfinding.py       #   9 BFS shortest-path & wall validation tests
│   ├── test_integrated_experiments.py  # 8 integrated tournament & replay verification tests
│   ├── test_bonus_features.py    #   12 tests for 4P, custom board/walls, Undo/Redo, Save/Load & GUI
│   └── mock_engine.py            #   Test-only mock engine
├── experiments/                  # Automated benchmarks, tournaments & replay verifier
│   ├── ai_benchmark.py           #   Pruning, Iterative Deepening, weight demo & tournaments
│   ├── tournament.py             #   250-game alternating tournament runner
│   ├── results.py                #   Full step-by-step replay & summary verifier
│   └── results/                  #   Saved JSON/JSONL experimental outputs
├── docs/
│   ├── report/
│   │   └── Quoridor_AI_Report.pdf  # Final 10-page CSE472s project report
│   └── screenshots/              #   Application UI screenshots
├── main.py                       # Application entry point (launches the GUI)
└── .gitignore
```

---

## Running Tests & Reproducing Experiments

Run all commands from the `Quoridor-AI/` root directory:

```bash
# Run the full automated test suite (67 tests across core, pathfinding, game, AI, experiments & bonus features)
python -m unittest discover -s tests -v

# Re-run pruning (24 positions, depth 3), 2.0s Iterative Deepening & weight-sensitivity benchmarks
python -m experiments.ai_benchmark --positions 24 --hard-time 2.0 --skip-tournaments --output experiments/results/pruning_and_id_integrated.json

# Run alternating AI tournaments on the integrated engine
python -m experiments.tournament --games 50 --hard-time 2.0

# Replay and verify every logged game in experiments/results/games.jsonl
python -m experiments.results
```

---

## Verified Experimental Highlights

All reported results were measured on the integrated production engine (`game.rules + pathfinding.bfs`) and verified across **67/67 passing tests** and **250 replayed alternating games** (see [docs/report/Quoridor_AI_Report.pdf](docs/report/Quoridor_AI_Report.pdf)):

- **Depth-3 Pruning (24 diverse positions, 24/24 exact root score matches)**:
  - Plain Minimax: `1,583.04` avg nodes (`1.1103 s`)
  - Plain Alpha-Beta: `409.04` avg nodes (`-74.16%`, `0.3593 s`)
  - Alpha-Beta + Improved Move Ordering + Transposition Table: **`229.04` avg nodes (`-85.53%`, `0.2343 s`)**
- **2.0-Second Iterative Deepening (24 positions)**:
  - Plain Alpha-Beta ID: `2.92` avg plies (`0` violations)
  - Hard AI (Move Ordering + TT): **`3.42` avg plies (`+0.50` plies, peak `1.9273 s`, `0` violations)**
- **Alternating Tournaments (50 games per pairing, 250 total)**:
  - `Hard vs Random`: **50–0 (100%)** *(target ≥ 90%)*
  - `Hard vs Greedy`: **50–0 (100%)** *(target ≥ 70%)*
  - `Hard vs Easy`: **50–0 (100%)**
  - `Medium vs Easy`: **50–0 (100%)**
  - `Hard vs Medium`: **44–6 (88%)**
