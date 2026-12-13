"""Test-only contract-compliant mock of Game Engine (Ziad) and Pathfinding (Mohamed).

PURPOSE:
    Per Quoridor_Team_Task_Distribution_EN.pdf (Section 04: Parallel Workflow),
    Saeed develops and tests the AI module against a mock implementation of the
    shared API contract while Ziad (game/) and Mohamed (pathfinding/) build the
    authoritative production modules on their own branches.

    This file lives strictly inside ``tests/`` so it never conflicts with
    ``game/`` or ``pathfinding/`` when merging Pull Requests.
"""

from __future__ import annotations

from collections import deque

from core.board_geometry import (
    is_edge_blocked,
    is_in_bounds,
    is_wall_anchor_valid,
    wall_blocked_edges,
    walls_overlap_or_cross,
)
from core.constants import (
    ACTION_MOVE,
    ACTION_WALL,
    GOAL_ROWS,
    INITIAL_WALLS_PER_PLAYER,
    PLAYER_0,
    PLAYER_1,
    START_POSITIONS,
    WALL_GRID_SIZE,
    WALL_HORIZONTAL,
    WALL_VERTICAL,
)
from core.models import Action, GameState, Position, Wall
from ai.evaluation import BoundGameAPI


def initial_state() -> GameState:
    """Create the canonical starting Quoridor state."""
    return GameState(
        pawns=START_POSITIONS,
        walls=frozenset(),
        walls_left=(INITIAL_WALLS_PER_PLAYER, INITIAL_WALLS_PER_PLAYER),
        current_player=PLAYER_0,
        winner=None,
    )


def _bfs_shortest_path(
    start: Position,
    goal_row: int,
    walls: frozenset[Wall],
) -> list[Position] | None:
    """Standard BFS over cell edges not blocked by walls (ignores opponent pawn)."""
    if start[0] == goal_row:
        return [start]

    queue: deque[Position] = deque([start])
    parent: dict[Position, Position | None] = {start: None}

    # Prefer moving toward the goal row first for clean, predictable shortest paths.
    row_step = -1 if goal_row == 0 else 1
    directions = ((row_step, 0), (0, -1), (0, 1), (-row_step, 0))

    while queue:
        cur = queue.popleft()
        r, c = cur
        for dr, dc in directions:
            nr, nc = r + dr, c + dc
            nxt = (nr, nc)
            if nxt in parent or not is_in_bounds(nr, nc):
                continue
            if is_edge_blocked(walls, cur, nxt):
                continue
            parent[nxt] = cur
            if nr == goal_row:
                path: list[Position] = [nxt]
                node = cur
                while node is not None:
                    path.append(node)
                    node = parent[node]
                path.reverse()
                return path
            queue.append(nxt)

    return None


def shortest_path(state: GameState, player: int) -> list[Position] | None:
    """Return a shortest path from ``player``'s pawn to their goal row, or None."""
    return _bfs_shortest_path(state.pawns[player], GOAL_ROWS[player], state.walls)


def shortest_path_length(state: GameState, player: int) -> int | None:
    """Return the number of steps in ``player``'s shortest route, or None."""
    path = shortest_path(state, player)
    return None if path is None else len(path) - 1


def _path_edges(path: list[Position]) -> set[tuple[Position, Position]]:
    """Return canonical undirected edges traversed by ``path``."""
    edges: set[tuple[Position, Position]] = set()
    for i in range(len(path) - 1):
        a, b = path[i], path[i + 1]
        edges.add((a, b) if a < b else (b, a))
    return edges


def is_wall_valid(state: GameState, wall: Wall) -> bool:
    """Validate wall anchor, remaining wall count, overlap/crossing, and path rule."""
    if state.winner is not None:
        return False
    if state.walls_left[state.current_player] <= 0:
        return False
    if not is_wall_anchor_valid(wall):
        return False
    if walls_overlap_or_cross(wall, state.walls):
        return False

    new_walls = state.walls | {wall}
    if _bfs_shortest_path(state.pawns[PLAYER_0], GOAL_ROWS[PLAYER_0], new_walls) is None:
        return False
    if _bfs_shortest_path(state.pawns[PLAYER_1], GOAL_ROWS[PLAYER_1], new_walls) is None:
        return False
    return True


def _get_legal_pawn_moves(state: GameState) -> list[Action]:
    """Generate all legal pawn movement actions including straight and diagonal jumps."""
    player = state.current_player
    opponent = 1 - player
    r, c = state.pawns[player]
    opp_pos = state.pawns[opponent]
    walls = state.walls

    moves: list[Action] = []
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        nr, nc = r + dr, c + dc
        if not is_in_bounds(nr, nc):
            continue
        if is_edge_blocked(walls, (r, c), (nr, nc)):
            continue

        if (nr, nc) != opp_pos:
            moves.append((ACTION_MOVE, nr, nc))
            continue

        # Pawns are adjacent with no wall between them: try straight jump first.
        jr, jc = nr + dr, nc + dc
        straight_blocked = (
            not is_in_bounds(jr, jc)
            or is_edge_blocked(walls, opp_pos, (jr, jc))
        )
        if not straight_blocked:
            moves.append((ACTION_MOVE, jr, jc))
        else:
            # Straight jump is blocked by a wall or board edge -> allow legal diagonal detours.
            side_dirs = ((0, -1), (0, 1)) if dr != 0 else ((-1, 0), (1, 0))
            for sdr, sdc in side_dirs:
                sr, sc = nr + sdr, nc + sdc
                if is_in_bounds(sr, sc) and not is_edge_blocked(walls, opp_pos, (sr, sc)):
                    moves.append((ACTION_MOVE, sr, sc))

    return moves


def is_terminal(state: GameState) -> bool:
    """Return True if a winner exists."""
    return state.winner is not None


def get_winner(state: GameState) -> int | None:
    """Return 0, 1, or None."""
    return state.winner


def get_legal_actions(state: GameState) -> list[Action]:
    """Return all legal pawn moves and legal wall placements for ``state.current_player``."""
    if is_terminal(state):
        return []

    actions: list[Action] = _get_legal_pawn_moves(state)

    if state.walls_left[state.current_player] <= 0:
        return actions

    # Precompute current shortest path edges for both players.
    # If a candidate wall touches neither path, both paths remain guaranteed intact
    # without needing to re-run BFS (exact mathematical equivalence, much faster).
    p0_path = _bfs_shortest_path(state.pawns[PLAYER_0], GOAL_ROWS[PLAYER_0], state.walls)
    p1_path = _bfs_shortest_path(state.pawns[PLAYER_1], GOAL_ROWS[PLAYER_1], state.walls)
    p0_edges = _path_edges(p0_path) if p0_path is not None else set()
    p1_edges = _path_edges(p1_path) if p1_path is not None else set()

    for orientation in (WALL_HORIZONTAL, WALL_VERTICAL):
        for r in range(WALL_GRID_SIZE):
            for c in range(WALL_GRID_SIZE):
                wall: Wall = (orientation, r, c)
                if walls_overlap_or_cross(wall, state.walls):
                    continue

                e1, e2 = wall_blocked_edges(wall)
                touches_p0 = (e1 in p0_edges) or (e2 in p0_edges)
                touches_p1 = (e1 in p1_edges) or (e2 in p1_edges)

                if touches_p0 or touches_p1:
                    new_walls = state.walls | {wall}
                    if touches_p0 and _bfs_shortest_path(
                        state.pawns[PLAYER_0], GOAL_ROWS[PLAYER_0], new_walls
                    ) is None:
                        continue
                    if touches_p1 and _bfs_shortest_path(
                        state.pawns[PLAYER_1], GOAL_ROWS[PLAYER_1], new_walls
                    ) is None:
                        continue

                actions.append((ACTION_WALL, orientation, r, c))

    return actions


def is_legal_action(state: GameState, action: Action) -> bool:
    """Return True if ``action`` is legal in ``state``."""
    if is_terminal(state) or not isinstance(action, tuple) or not action:
        return False

    if action[0] == ACTION_MOVE and len(action) == 3:
        return action in _get_legal_pawn_moves(state)

    if action[0] == ACTION_WALL and len(action) == 4:
        wall: Wall = (action[1], action[2], action[3])  # type: ignore[assignment]
        return is_wall_valid(state, wall)

    return False


def apply_action(state: GameState, action: Action) -> GameState:
    """Apply a legal action and return a new immutable GameState."""
    if not is_legal_action(state, action):
        raise ValueError(f"Illegal action {action!r} for player {state.current_player}.")

    player = state.current_player
    if action[0] == ACTION_MOVE:
        dest: Position = (action[1], action[2])  # type: ignore[assignment]
        pawns = (
            (dest, state.pawns[PLAYER_1])
            if player == PLAYER_0
            else (state.pawns[PLAYER_0], dest)
        )
        if dest[0] == GOAL_ROWS[player]:
            # Per Section 10: winning action keeps current_player == winner.
            return GameState(
                pawns=pawns,
                walls=state.walls,
                walls_left=state.walls_left,
                current_player=player,
                winner=player,
            )
        return GameState(
            pawns=pawns,
            walls=state.walls,
            walls_left=state.walls_left,
            current_player=1 - player,
            winner=None,
        )

    wall: Wall = (action[1], action[2], action[3])  # type: ignore[assignment]
    walls_left = (
        (state.walls_left[PLAYER_0] - 1, state.walls_left[PLAYER_1])
        if player == PLAYER_0
        else (state.walls_left[PLAYER_0], state.walls_left[PLAYER_1] - 1)
    )
    return GameState(
        pawns=state.pawns,
        walls=state.walls | {wall},
        walls_left=walls_left,
        current_player=1 - player,
        winner=None,
    )


def create_mock_api() -> BoundGameAPI:
    """Return a BoundGameAPI backed by this test-only mock engine."""
    return BoundGameAPI(
        get_legal_actions=get_legal_actions,
        apply_action=apply_action,
        is_terminal=is_terminal,
        get_winner=get_winner,
        shortest_path=shortest_path,
        shortest_path_length=shortest_path_length,
    )
