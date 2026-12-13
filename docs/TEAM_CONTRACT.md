# Quoridor-AI — Team Technical Contract

This document freezes the shared decisions required before and during parallel implementation (Section 2 & Section 20 of `docs/specs/Quoridor_Team_Shared_Standards_EN.pdf`).

## 1. Agreed Decisions

- **Language**: Python 3.10+ (4-space indentation, type hints on all public interfaces).
- **Coordinate System**: `(row, col)` with `0 <= row, col <= 8`.
  - Player `0` starts at `(8, 4)` and aims for any cell in row `0`.
  - Player `1` starts at `(0, 4)` and aims for any cell in row `8`.
- **Wall Anchor & Orientation**: `("H" | "V", row, col)` with `0 <= row, col <= 7`.
  - `"H"` lies on the horizontal boundary between `row` and `row + 1` across `col` and `col + 1` (blocks vertical movement).
  - `"V"` lies on the vertical boundary between `col` and `col + 1` across `row` and `row + 1` (blocks horizontal movement).
- **Single Source of Truth**: `game/rules.py::get_legal_actions(state)` is the **only** source of legal actions for both GUI and AI.

## 2. Frozen Data Models (`core/models.py`)

```python
Position = tuple[int, int]                 # (row, col)
Wall = tuple[str, int, int]                # ("H" or "V", row, col)
Action = tuple[str, int, int] | tuple[str, str, int, int]
# ("MOVE", row, col) | ("WALL", "H" | "V", row, col)

@dataclass(frozen=True)
class GameState:
    pawns: tuple[Position, Position]
    walls: frozenset[Wall]
    walls_left: tuple[int, int]
    current_player: int                    # 0 or 1
    winner: int | None = None              # None, 0, or 1

@dataclass(frozen=True)
class SearchResult:
    action: Action
    completed_depth: int
    nodes: int
    cutoffs: int
    elapsed_seconds: float
```

## 3. Public API Ownership

| Function | Module | Owner | Contract |
| --- | --- | --- | --- |
| `initial_state()` | `game/rules.py` | Ziad | Returns canonical starting `GameState`. |
| `get_legal_actions(state)` | `game/rules.py` | Ziad + Mohamed | Returns all legal `Action`s for `state.current_player`, or `[]` if terminal. |
| `is_legal_action(state, action)` | `game/rules.py` | Ziad | Returns `True` iff `action` is legal in `state`. |
| `apply_action(state, action)` | `game/rules.py` | Ziad | Validates action (raises `ValueError` if illegal) and returns new `GameState`. |
| `is_terminal(state)` | `game/rules.py` | Ziad | Returns `True` when a winner exists. |
| `get_winner(state)` | `game/rules.py` | Ziad | Returns `0`, `1`, or `None`. |
| `is_wall_valid(state, wall)` | `pathfinding/wall_validation.py` | Mohamed | Checks bounds, wall count, overlap/crossing, and BFS path for both players. |
| `shortest_path(state, player)` | `pathfinding/bfs.py` | Mohamed | Returns shortest route `[pos, ..., goal]` or `None`. |
| `shortest_path_length(state, player)` | `pathfinding/bfs.py` | Mohamed | Returns step count of shortest route or `None`. |
| `evaluate(state, player)` | `ai/evaluation.py` | Saeed | Returns score; positive favors `player`. |
| `choose_move(state, difficulty)` | `ai/levels.py` | Saeed | Returns `SearchResult` with a legal action; Hard ≤ 2.0s. |

## 4. Dependency Direction

```text
core/constants.py + core/models.py
  -> core/board_geometry.py
    -> pathfinding/ (bfs.py, wall_validation.py)
      -> game/ (rules.py, movement.py)
        -> ai/  &  ui/
          -> tests/  +  experiments/  +  docs/
```

## 5. Git Branch Rules

- Branches: `feature/game-engine`, `feature/pathfinding`, `feature/ai`, `feature/gui`, `feature/testing`.
- Keep `main` stable; merge via Pull Request after tests pass.
- Commit prefixes: `feat:`, `fix:`, `test:`, `docs:`, `refactor:`.
