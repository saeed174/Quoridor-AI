# `pathfinding/` — BFS & Wall Validation (Owner: Mohamed)

## Planned Files
- `bfs.py` — `shortest_path(state, player)` and `shortest_path_length(state, player)` using BFS over unblocked edges (ignoring opponent pawn)
- `wall_validation.py` — `is_wall_valid(state, wall)` enforcing bounds (`0..7`), remaining wall count, no overlap/crossing, and preserving a route to the goal row for both players

## Contract
- Must not import `ai/` or `ui/` (and avoid circular imports with `game/`).
- Use canonical geometry helpers from `core/board_geometry.py`.
