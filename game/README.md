# `game/` — Game Engine & Rules (Owner: Ziad)

## Planned Files
- `rules.py` — `initial_state`, `get_legal_actions`, `is_legal_action`, `apply_action`, `is_terminal`, `get_winner`
- `movement.py` — orthogonal pawn movement, straight jump over adjacent opponent, and diagonal detours when straight jump is blocked

## Contract
- Consume `GameState`, `Action`, and constants from `core/`.
- Delegate wall validation and path preservation to Mohamed's `pathfinding/`.
- Return new immutable `GameState` objects from `apply_action` without mutating the input state.
