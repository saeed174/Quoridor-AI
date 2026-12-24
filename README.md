# Quoridor-AI — CSE472s Artificial Intelligence (Fall 2026)

A complete two-player Python implementation of the strategy board game **Quoridor** with a Tkinter graphical interface, an immutable rules engine, BFS pathfinding and wall validation, and a classical AI opponent built on **Minimax**, **Alpha-Beta Pruning**, **Improved Move Ordering**, **Transposition Table**, and **Iterative Deepening** under a strict 2.0-second per-move time limit.

- **Repository**: https://github.com/saeed174/Quoridor-AI
- **Demo Video**: https://drive.google.com/file/d/1ef_DGIhsyRQPdXVaX1K4x1IL1sYImt4e/view?usp=sharing
- **Project Report**: [docs/report/Quoridor_AI_Report.pdf](docs/report/Quoridor_AI_Report.pdf)

---

## Game Description & Rules

**Quoridor** is a two-player abstract strategy game played on a **9×9 grid** where each player starts with **10 walls**:

- **Starting Positions & Objective**:
  - **Player 0** (Blue) starts at the bottom center `(8, 4)` and wins by reaching any cell in **row 0**.
  - **Player 1** (Red) starts at the top center `(0, 4)` and wins by reaching any cell in **row 8**.
- **Turns**: On each turn, a player performs exactly one action — either **move their pawn** or **place one wall**.
- **Pawn Movement**:
  - Move one cell orthogonally (up, down, left, or right) without crossing walls, leaving the board, or landing on the opponent's square.
  - **Straight Jump**: When adjacent to the opponent with no intervening wall, jump straight over the opponent if the square directly behind them is inside the board and unblocked.
  - **Diagonal Detour**: Strictly when the straight jump is blocked by a wall or the board edge, move diagonally around the opponent into an open perpendicular side cell.
- **Wall Placement & Path Rule**:
  - Each wall spans two adjacent cell edges (`H` horizontal or `V` vertical) anchored on the 8×8 wall grid (`0 <= row, col <= 7`).
  - Walls cannot overlap or cross existing walls and cannot be moved once placed.
  - **Path Rule (BFS)**: A wall is rejected if it completely blocks **either** player from reaching their goal row.
- **Game Modes**: **Human vs Human** (same computer) and **Human vs Computer** (`Easy`, `Medium`, `Hard`, playing as Player 0 or Player 1).

---

## Team Members & Contributions

| Member | Student ID | Contribution | Status |
| --- | --- | --- | --- |
| **Saeed Bayoumy Nabawy** | `2200950` | Shared core models, 7-feature evaluation function & AI search (`core/`, `ai/`, `tests/test_ai.py`, `experiments/ai_benchmark.py`) | Completed & Verified |
| **Zeyad Abdallah Shaban** | `2200932` | Authoritative game engine, pawn movement, jumps & rules (`game/`, `tests/test_game.py`) | Completed & Verified |
| **Mohamed Hassan AbdelKaleq** | `2200944` | BFS shortest-path search & fast wall validation (`pathfinding/`, `tests/test_pathfinding.py`) | Completed & Verified |
| **Marcelino Maged Khalil** | `2200909` | Tkinter graphical interface & engine adapter (`ui/`, `main.py`) | Completed & Verified |
| **Mohamed Lotfy Mohamed Lotfy** | `2200945` | Integrated tournaments, replay verification, report & experiments (`experiments/tournament.py`, `experiments/results.py`, `tests/test_integrated_experiments.py`, `docs/report/Quoridor_AI_Report.pdf`) | Completed & Verified |

---

## Screenshots & Demo Video

- **Demo Video (Google Drive)**: [Watch the Quoridor AI Demo Video](https://drive.google.com/file/d/1ef_DGIhsyRQPdXVaX1K4x1IL1sYImt4e/view?usp=sharing)

### Main Menu (Mode, Difficulty & Side Selection)
![Main Menu](docs/screenshots/menu.png)

### Human vs Human — Wall Blocking & Blocked-Jump Diagonal Detour Highlights
![Human vs Human Gameplay](docs/screenshots/gameplay_hvh.png)

### Human vs Computer (Hard AI — Live Alpha-Beta, Cutoffs & ≤ 2.0s Iterative Deepening Telemetry)
![Hard AI Gameplay](docs/screenshots/gameplay_hard_ai.png)

---

## Installation & Run Instructions

### Requirements
- **Python 3.10+** (tested on Python 3.12.10) with **Tkinter** (bundled with standard Python on Windows and macOS; on Debian/Ubuntu install `python3-tk` if needed).
- Zero external third-party packages are required to play the game, run tests, or execute benchmarks — everything runs on the Python standard library.

### Launch the Game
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
- **You play as** *(Human vs Computer)*: Choose **Player 0 (moves first)** or **Player 1**.
- Click **Start game** to begin (the bottom strip confirms live bindings: `Engine: game.rules · AI: ai.levels`).

### In-Game Controls
| Action | Control |
| --- | --- |
| **Move pawn** | Left-click any highlighted **green** legal cell (orthogonal step, straight jump, or legal diagonal detour). |
| **Preview a wall** | Hover over the gap between cells (**amber** = valid placement, **red** = illegal). |
| **Place a wall** | Left-click a valid wall preview. |
| **Rotate wall (`H` ↔ `V`)** | Press **`R`**, **right-click** on the board, or click **Rotate wall (R)** in the side panel (controls orientation at gap intersections). |
| **Restart match** | Click **Reset game** in the side panel. |
| **Switch mode / difficulty** | Click **Main menu** in the side panel. |

The side panel displays the active turn, remaining wall counts for both players, move/illegal-action messages, winner announcements, and live AI telemetry (`depth`, `nodes`, `cutoffs`, and elapsed time).

---

## Repository Structure

```text
Quoridor-AI/
├── core/                         # Shared immutable models, constants & wall geometry
│   ├── constants.py              #   Board/wall dimensions, coordinates, action tags, limits
│   ├── models.py                 #   Frozen GameState and SearchResult dataclasses
│   └── board_geometry.py         #   Canonical H/V wall edge-blocking & overlap helpers
├── pathfinding/                  # BFS shortest path & wall legality validation
│   ├── bfs.py                    #   find_path, shortest_path, shortest_path_length
│   └── wall_validation.py        #   is_wall_valid, wall_rejection_reason, get_valid_walls
├── game/                         # Authoritative Game Engine & Rules
│   ├── movement.py               #   Orthogonal moves, straight jumps, diagonal detours
│   ├── rules.py                  #   initial_state, get_legal_actions, apply_action, win checks
│   └── __init__.py               #   Public Game Engine re-exports
├── ai/                           # Heuristic evaluation & classical search algorithms
│   ├── evaluation.py             #   7-feature zero-sum evaluation + GameAPI resolver/cache
│   ├── minimax.py                #   Fixed-depth plain Minimax & tactical wall selection
│   ├── alpha_beta.py             #   Alpha-Beta, Move Ordering, TT & 2.0s Iterative Deepening
│   └── levels.py                 #   Unified choose_move(state, difficulty) -> SearchResult
├── ui/                           # Tkinter Graphical User Interface
│   ├── board.py                  #   9x9 canvas rendering, move highlights & wall previews
│   ├── controls.py               #   Turn indicator, wall counters, messages, AI stats & buttons
│   ├── screens.py                #   Main menu & threaded game screen
│   ├── engine_adapter.py         #   Binds GUI cleanly to game.rules and ai.levels
│   ├── main.py                   #   Tkinter application window & keyboard bindings
│   └── mock_engine.py            #   Parallel-development fallback mock
├── tests/                        # Automated unit & integration test suite (55 tests)
│   ├── test_ai.py                #   17 AI contract, evaluation & Minimax/AB equivalence tests
│   ├── test_game.py              #   21 Game Engine, movement, rules, HvH & integration tests
│   ├── test_pathfinding.py       #   9 BFS shortest-path & wall validation tests
│   ├── test_integrated_experiments.py  # 8 integrated tournament & replay verification tests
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
# Run the full automated test suite (55 tests)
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

All reported results were measured on the integrated production engine (`game.rules + pathfinding.bfs`) and verified across **55/55 passing tests** and **250 replayed alternating games** (see [docs/report/Quoridor_AI_Report.pdf](docs/report/Quoridor_AI_Report.pdf)):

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
