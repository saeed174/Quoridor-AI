# `game/` — Game Engine & Rules (Owner: Ziad)

## Implemented Files
- `movement.py` — orthogonal pawn movement, straight jump over an adjacent opponent, and diagonal detours when a straight jump is blocked by a wall or board boundary.
- `rules.py` — `initial_state`, `get_legal_actions`, `is_legal_action`, `apply_action`, `is_terminal`, `get_winner`, and `action_rejection_reason`.
- `__init__.py` — re-exports the public Game Engine API.

## Contract
- Consumes `GameState`, `Action`, constants, and geometry helpers from `core/`.
- Delegates wall validation and path preservation to Mohamed's `pathfinding/wall_validation.py`.
- Returns new immutable `GameState` objects from `apply_action` without mutating the input state.
- Keeps `current_player` as the winning player and sets `winner` immediately when a pawn reaches its goal row.

## Running a Human vs Human Match Through Code
```python
from game.rules import apply_action, get_legal_actions, get_winner, initial_state, is_terminal

state = initial_state()
while not is_terminal(state):
    legal_actions = get_legal_actions(state)
    action = legal_actions[0]  # choose a pawn move or wall placement
    state = apply_action(state, action)

print(f"Winner: Player {get_winner(state)}")
```
