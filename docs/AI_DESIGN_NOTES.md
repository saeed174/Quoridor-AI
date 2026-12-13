# Quoridor Classical AI — Module Design & Experimental Notes (Saeed)

This document summarizes Saeed's **AI Algorithms** module (`ai/`) for team integration and for Lotfy's final CSE472s project report (Sections 3.3, 3.4, 3.5, and 5).

---

## 1. Ownership, Files, and Integration Contract

### Files Delivered
- **Shared Core Contract** (`core/`):
  - `core/constants.py` — board/wall dimensions, start/goal coordinates, action tags, search limits, and terminal scoring constants.
  - `core/models.py` — frozen `GameState` and `SearchResult` dataclasses and type aliases (`Position`, `Wall`, `Action`).
  - `core/board_geometry.py` — canonical `H`/`V` wall edge-blocking and overlap/crossing geometry helpers.
- **AI Module** (`ai/` — Saeed's primary deliverable):
  - `ai/evaluation.py` — `evaluate(state, player)`, `evaluate_features`, `EvaluationWeights`, `GameAPI` protocol, and `CachedGameAPI`.
  - `ai/minimax.py` — `minimax_search`, `select_candidate_actions`, and tactical wall relevance scoring.
  - `ai/alpha_beta.py` — `alpha_beta_search`, `order_actions` (PV, killer, history, tactical ordering), Transposition Table, and `iterative_deepening_search`.
  - `ai/levels.py` — public `choose_move(state, difficulty) -> SearchResult` entry point supporting `"easy"`, `"random"`, `"greedy"`, `"medium"`, and `"hard"`.
- **Parallel Testing & Benchmarks** (`tests/`, `experiments/`):
  - `tests/mock_engine.py` — **test-only** contract-compliant mock of `game.rules` and `pathfinding.bfs` (placed strictly in `tests/` so it never conflicts with Ziad's `game/` or Mohamed's `pathfinding/` branches).
  - `tests/test_ai.py` — 17 unit and property tests (including exact Minimax vs Alpha-Beta score equivalence).
  - `experiments/ai_benchmark.py` — reproducible pruning, Iterative Deepening, weight-sensitivity, and tournament runner.

### Single Source of Truth Integration
- `ai/` **never** generates legal moves independently or mutates `GameState`.
- At runtime, `resolve_game_api()` automatically imports:
  - `game.rules`: `get_legal_actions`, `apply_action`, `is_terminal`, `get_winner`
  - `pathfinding.bfs` (with fallback to `pathfinding.distance` for `shortest_path_length`): `shortest_path`, `shortest_path_length`
- Marcelino's GUI simply calls `result = choose_move(state, difficulty)` and submits `result.action` through Ziad's `apply_action(state, result.action)`.
- Lotfy's experiments inspect `result.completed_depth`, `result.nodes`, `result.cutoffs`, and `result.elapsed_seconds`.

---

## 2. AI Difficulty Levels (Section 3.3)

| Difficulty | Algorithm | Notes |
| --- | --- | --- |
| `easy` | Greedy shortest-path (`DEFAULT_EASY_STRATEGY = "greedy"`) | Evaluates legal pawn moves via `apply_action` + `shortest_path_length` (naturally taking straight/diagonal jumps) and breaks equal-length ties randomly. |
| `random` | Uniform random legal action | Exposed explicitly for the required `Hard vs Random` ($\ge 90\%$) strength target. |
| `greedy` | Shortest-path pawn move | Exposed explicitly for the required `Hard vs Greedy` ($\ge 70\%$) strength target. |
| `medium` | Plain fixed-depth Minimax (depth = 3) | Maximizes root player's score, minimizes opponent's score, uses `evaluate(state, root_player)`, no pruning (`cutoffs = 0`). |
| `hard` | Minimax + Alpha-Beta + Move Ordering + Transposition Table + Iterative Deepening | Strict `2.0s` monotonic time limit (`time.perf_counter()`), safety buffer, and mandatory pre-search legal fallback. |

---

## 3. Hand-Designed Evaluation Function (Section 3.4)

`evaluate(state, player)` returns a zero-sum anti-symmetric score satisfying `evaluate(state, 0) == -evaluate(state, 1)` for all states.

### Terminal Scoring
- Winning state for `player`: `+100,000.0` (during search: `+(100,000 - ply)` to strictly prefer faster wins).
- Losing state for `player`: `-100,000.0` (during search: `-(100,000 - ply)` to strictly delay losses).
- Non-terminal scores stay well within `[-1,000, +1,000]`, guaranteeing terminal outcomes always dominate heuristic terms.

### Non-Terminal Features & Weight Justification
Let $d_{\text{me}}, d_{\text{opp}}$ be BFS shortest-path lengths, $w_{\text{me}}, w_{\text{opp}}$ be remaining walls, and $m_{\text{me}}, m_{\text{opp}}$ be unblocked orthogonal exits around each pawn.

| Feature | Formula | Default Weight | Why Included & Weight Rationale |
| --- | --- | ---: | --- |
| `path_diff` | $d_{\text{opp}} - d_{\text{me}}$ | `10.0` | Primary race objective: every step gained or added to opponent directly drives victory. |
| `wall_diff` | $w_{\text{me}} - w_{\text{opp}}$ | `5.5` | Preserves walls as a finite resource. Set between $0.5 \cdot w_{\text{path}}$ and $1.0 \cdot w_{\text{path}}$: spending a wall that adds $\ge 2$ steps to opponent yields $+20 - 5.5 = +14.5 > +10$ (beats advancing 1 step), whereas a $+1$ step wall yields $+10 - 5.5 = +4.5 < +10$ (refuses wasteful walls). |
| `closeness_diff` | $\frac{1}{d_{\text{me}}+1} - \frac{1}{d_{\text{opp}}+1}$ | `18.0` | Non-linear endgame urgency: being 1 vs 2 steps from the goal ($+0.167 \times 18 = +3.0$) is far more decisive than 8 vs 9 steps ($+0.011 \times 18 = +0.20$). |
| `mobility_diff` | $m_{\text{me}} - m_{\text{opp}}$ | `1.2` | Penalizes boxed-in 1-exit corridors where a single wall causes a major detour. |
| `center_diff` | $(4 - \lvert c_{\text{me}}-4\rvert) - (4 - \lvert c_{\text{opp}}-4\rvert)$ | `0.4` | Tie-breaker favoring central columns with symmetric left/right escape routes. |
| `jump_advantage` | $+1$ / $-1$ / $0$ | `5.0` | Compensates for BFS ignoring opponent pawns: rewards having an immediate forward straight jump over an adjacent opponent on turn. |
| `tempo` | $+1$ if `current_player == player` else $-1$ | `2.0` | Captures turn-to-move initiative in equal races. |

### Concrete Weight-Sensitivity Example (Section 3.4 Requirement)
Consider the mid-game position:
- `pawns = ((5, 1), (2, 4))`, `walls = {("H", 2, 2)}`, `walls_left = (8, 8)`, `current_player = 0`.
- Player 0 has a clear path straight up column 1 ($d_0 = 5$), while Player 1 is at `(2, 4)` ($d_1 = 6$) with `("H", 2, 2)` already blocking columns 2–3. Extending the fence with `("WALL", "H", 2, 4)` lengthens Player 1's shortest path by **+2 steps** ($d_1 = 8$) without affecting Player 0 ($d_0 = 5$).

| Configuration | `wall_diff` Weight | Static Eval after `("WALL","H",2,4)` | Static Eval after `("MOVE",4,1)` | Depth-3 AI Choice | Depth-3 Score |
| --- | ---: | ---: | ---: | --- | ---: |
| Default weights | `5.5` | `+23.50` | `+17.83` | `("WALL", "H", 2, 4)` | `+13.95` |
| High wall conservation | `25.0` | `+4.00` | `+17.83` | `("MOVE", 4, 1)` | `+18.30` |

Increasing `wall_diff` from `5.5` to `25.0` flips the AI's decision from placing the tactical blocking wall to conserving its wall and advancing its pawn.

---

## 4. Search Optimizations & Bonus AI Innovations (Section 5)

1. **Tactical Wall Candidate Selection** (`ai/minimax.py`):
   - A 9x9 Quoridor board has up to ~128 legal wall placements per ply, making naive depth-3 Minimax ($130^3 \approx 2.2\text{M}$ nodes) infeasible in interactive play.
   - `select_candidate_actions` starts strictly from `get_legal_actions(state)`, **always keeps every legal pawn move**, and retains the top tactically relevant legal walls (walls cutting the opponent's shortest path, adjacent to either pawn, or extending existing walls, while penalizing self-blocking walls).
   - Both Plain Minimax and Alpha-Beta use the exact same candidate set and identical node-counting rule (`nodes += 1` upon entering the recursive search function).
2. **Improved Move Ordering (Bonus Innovation #1)** (`ai/alpha_beta.py`):
   - Orders candidate actions at each node using: (1) Principal Variation / Transposition Table hash move, (2) immediate winning pawn moves, (3) killer moves (2 per ply), (4) shortest-path pawn step & forward progress, (5) history heuristic + tactical wall disruption score.
3. **Transposition Table with Mate-Ply Adjustment (Bonus Innovation #2)** (`ai/alpha_beta.py`):
   - Caches `(depth, bound_flag, ply_normalized_score, best_action)` keyed by the frozen `GameState` (bounded to 100,000 entries). Across Iterative Deepening depths, stored `best_action` entries guide PV ordering at internal nodes and prune repeated board states reached via different move orders.
4. **Hard AI Time-Limit Guarantee (Section 13)**:
   - Uses `time.perf_counter()` (sub-microsecond monotonic clock on Windows, avoiding `time.monotonic()`'s 15.6 ms `GetTickCount64` tick granularity).
   - Records `legal_actions[0]` as a legal fallback before depth 1 begins, checks the deadline (`time_limit - safety_margin`) before every node and child expansion, and discards any incomplete iteration on timeout.

---

## 5. Pre-Integration Benchmark Results (Mock Engine)

> **Note for Lotfy**: The numbers below were measured against `tests/mock_engine.py` using `experiments/ai_benchmark.py`. Once Ziad's `game/rules.py` and Mohamed's `pathfinding/bfs.py` are merged, re-run:
> ```bash
> python -m experiments.ai_benchmark --games 50 --hard-time 2.0 --output experiments/final_report_results.json
> ```

### 5.1 Depth-3 Pruning & Bonus Innovation Comparison (24 Diverse Positions)
All 4 configurations achieved **24/24 exact root minimax score matches** under the same node-count definition (`max_wall_candidates = 8`).

| Algorithm (Depth 3) | Avg Nodes | Avg Cutoffs | Avg Time (s) | Node Reduction vs Minimax | Reduction vs Plain AB |
| --- | ---: | ---: | ---: | ---: | ---: |
| Plain Minimax | `1,526.79` | `0.00` | `0.2787` | — | — |
| Plain Alpha-Beta | `390.54` | `33.29` | `0.0898` | **74.42%** | — |
| Alpha-Beta + Improved Move Ordering | `220.71` | `25.33` | `0.0597` | **85.54%** | **43.49%** |
| Alpha-Beta + Move Ordering + TT | `220.71` | `25.33` | `0.0585` | **85.54%** | **43.49%** |

*(At fixed depth 3, board transpositions occur mainly at leaves; at depth 4 and in Iterative Deepening, the Transposition Table adds further node savings and PV guidance across depths.)*

### 5.2 Iterative Deepening at Official 2.0-Second Limit (24 Diverse Positions)

| Configuration (2.0s Time Limit) | Avg Completed Depth | Min / Max Depth | Avg Nodes | Avg Cutoffs | Max Move Time (s) | Time Violations |
| --- | ---: | :---: | ---: | ---: | ---: | ---: |
| Plain Alpha-Beta + ID | `4.25` | `1 / 12` | `20,365.17` | `3,952.92` | `1.9229` | `0` |
| **Hard AI (AB + Move Ordering + TT + ID)** | **`5.25`** | `1 / 20` | `7,733.62` | `1,323.00` | **`1.9216`** | **`0`** |

- **Bonus Innovation Impact**: Move Ordering + Transposition Table gained **+1.00 full extra ply** on average (`5.25` vs `4.25`) while searching **62.0% fewer nodes** within the exact same 2.0-second budget. (Positions with `min_depth = 1` were immediate 1-move forced wins that terminated early upon proving mate.)

### 5.3 Alternating-Side Tournament Win Rates

| Matchup | Games | Side A Wins | Side B Wins | Draws | Side A Win Rate | P0 / P1 Split | Avg Plies | Hard Time Limit Used | Target |
| --- | ---: | ---: | ---: | ---: | ---: | :---: | ---: | ---: | --- |
| **Hard vs Random** | 50 | **50** | 0 | 0 | **100.0%** | 25 / 25 | 23.22 | 0.35s (0 violations) | $\ge 90\%$ (PASS) |
| **Hard vs Greedy** | 50 | **50** | 0 | 0 | **100.0%** | 25 / 25 | 15.18 | 0.35s (0 violations) | $\ge 70\%$ (PASS) |
| **Medium vs Easy (Greedy)** | 50 | **50** | 0 | 0 | **100.0%** | 25 / 25 | 18.78 | N/A | Medium > Easy (PASS) |
| **Hard vs Medium** (sample) | 10 | **9** | 1 | 0 | **90.0%** | 4 / 5 | 68.20 | 0.50s (0 violations, avg depth 5.48) | Hard > Medium (PASS) |

---

## 6. Key Implementation Challenges & Solutions

1. **Branching Factor Explosion (~130 legal actions/ply)**: Solved by filtering legal walls (strictly from `get_legal_actions`) to tactically relevant candidates while always retaining all legal pawn moves, plus per-search memoization (`CachedGameAPI`) over immutable `GameState`.
2. **Windows Monotonic Clock Granularity**: Python's `time.monotonic()` uses `GetTickCount64` (~15.6 ms ticks on Windows), which caused imprecise sub-15 ms measurements. Switching to `time.perf_counter()` (`QueryPerformanceCounter`, monotonic and non-adjustable, 100 ns resolution) yielded accurate timing and zero deadline overruns across all tests and tournaments.
3. **BFS Pawn-Blindness and Jump Parity**: Because shortest-path BFS ignores pawns per the Path Rule, two pawns meeting face-to-face can produce a 2-cell straight jump not reflected in raw BFS distance. Adding the $O(1)$ `jump_advantage` feature accurately rewards immediate forward jump tempo at search leaves.
4. **Transposition Table Mate-Score Accuracy**: Terminal scores encode distance to win (`TERMINAL_WIN_SCORE - ply`). Normalizing mate scores relative to the node before storing in the TT and restoring by current `ply` on lookup preserved 100% exact score equivalence with plain Minimax.
