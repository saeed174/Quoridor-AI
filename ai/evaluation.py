"""Hand-designed heuristic evaluation function and Engine/Pathfinding API binding.

Public contract (Section 9 & 12 of Team Shared Standards):
    evaluate(state: GameState, player: int) -> float

A positive score favors ``player``; a negative score favors the opponent.
For all states, ``evaluate(state, 0) == -evaluate(state, 1)``.
Terminal wins/losses return +/-TERMINAL_WIN_SCORE, far outside the non-terminal range.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Protocol

from core.board_geometry import (
    goal_direction,
    is_edge_blocked,
    is_goal_cell,
    is_in_bounds,
)
from core.constants import (
    PLAYER_0,
    PLAYER_1,
    TERMINAL_WIN_SCORE,
)
from core.models import Action, GameState, Position


class GameAPI(Protocol):
    """Minimal public contract consumed by the AI from Game Engine and Pathfinding."""

    def get_legal_actions(self, state: GameState) -> list[Action]:
        ...

    def apply_action(self, state: GameState, action: Action) -> GameState:
        ...

    def is_terminal(self, state: GameState) -> bool:
        ...

    def get_winner(self, state: GameState) -> int | None:
        ...

    def shortest_path(self, state: GameState, player: int) -> list[Position] | None:
        ...

    def shortest_path_length(self, state: GameState, player: int) -> int | None:
        ...


@dataclass(frozen=True)
class BoundGameAPI:
    """Concrete adapter bundling the shared Game Engine and Pathfinding functions."""

    get_legal_actions: Callable[[GameState], list[Action]]
    apply_action: Callable[[GameState, Action], GameState]
    is_terminal: Callable[[GameState], bool]
    get_winner: Callable[[GameState], int | None]
    shortest_path: Callable[[GameState, int], list[Position] | None]
    shortest_path_length: Callable[[GameState, int], int | None]


class CachedGameAPI:
    """Per-search memoizing wrapper over a pure GameAPI.

    Because ``GameState`` is frozen and hashable and all engine/pathfinding queries
    are deterministic pure functions, caching avoids redundant BFS and wall-validation
    passes across Iterative Deepening depths and transpositions while still using the
    authoritative engine functions as the single source of truth.
    """

    def __init__(self, base_api: GameAPI, max_entries: int = 25_000) -> None:
        self._base = base_api
        self._max_entries = max_entries
        self._legal_cache: dict[GameState, tuple[Action, ...]] = {}
        self._path_cache: dict[tuple[GameState, int], tuple[Position, ...] | None] = {}
        self._dist_cache: dict[tuple[GameState, int], int | None] = {}

    def get_legal_actions(self, state: GameState) -> list[Action]:
        cached = self._legal_cache.get(state)
        if cached is None:
            actions = tuple(self._base.get_legal_actions(state))
            if len(self._legal_cache) >= self._max_entries:
                self._legal_cache.clear()
            self._legal_cache[state] = actions
            cached = actions
        return list(cached)

    def apply_action(self, state: GameState, action: Action) -> GameState:
        return self._base.apply_action(state, action)

    def is_terminal(self, state: GameState) -> bool:
        return self._base.is_terminal(state)

    def get_winner(self, state: GameState) -> int | None:
        return self._base.get_winner(state)

    def shortest_path(self, state: GameState, player: int) -> list[Position] | None:
        key = (state, player)
        if key not in self._path_cache:
            path = self._base.shortest_path(state, player)
            if len(self._path_cache) >= self._max_entries:
                self._path_cache.clear()
            self._path_cache[key] = tuple(path) if path is not None else None
            if path is not None:
                self._dist_cache[key] = len(path) - 1
            else:
                self._dist_cache[key] = None
        cached = self._path_cache[key]
        return list(cached) if cached is not None else None

    def shortest_path_length(self, state: GameState, player: int) -> int | None:
        key = (state, player)
        if key not in self._dist_cache:
            dist = self._base.shortest_path_length(state, player)
            if len(self._dist_cache) >= self._max_entries:
                self._dist_cache.clear()
            self._dist_cache[key] = dist
        return self._dist_cache[key]


_DEFAULT_API_OVERRIDE: GameAPI | None = None


def set_default_game_api(api: GameAPI | None) -> None:
    """Optionally register a default GameAPI (useful for tests/mocks before integration)."""
    global _DEFAULT_API_OVERRIDE
    _DEFAULT_API_OVERRIDE = api


def resolve_game_api(api: GameAPI | None = None) -> GameAPI:
    """Resolve the active Game Engine + Pathfinding API.

    Priority:
    1. Explicit ``api`` argument passed by caller.
    2. Registered override (e.g., mock engine during isolated testing).
    3. Team's authoritative ``game.rules`` and ``pathfinding.bfs`` modules.
    """
    if api is not None:
        return api
    if _DEFAULT_API_OVERRIDE is not None:
        return _DEFAULT_API_OVERRIDE

    try:
        from game import rules as game_rules
    except ImportError as exc:
        raise RuntimeError(
            "Could not import 'game.rules'. Ensure Ziad's Game Engine module is on PYTHONPATH "
            "or pass an explicit mock GameAPI for isolated AI testing."
        ) from exc

    try:
        from pathfinding import bfs as pathfinding_bfs
    except ImportError as exc:
        raise RuntimeError(
            "Could not import 'pathfinding.bfs'. Ensure Mohamed's Pathfinding module is on "
            "PYTHONPATH or pass an explicit mock GameAPI for isolated AI testing."
        ) from exc

    shortest_path_fn = getattr(pathfinding_bfs, "shortest_path", None)
    shortest_path_length_fn = getattr(pathfinding_bfs, "shortest_path_length", None)

    # Support Mohamed placing shortest_path_length in pathfinding.distance if split
    if shortest_path_length_fn is None:
        try:
            from pathfinding import distance as pathfinding_distance

            shortest_path_length_fn = getattr(pathfinding_distance, "shortest_path_length", None)
        except ImportError:
            shortest_path_length_fn = None

    if shortest_path_fn is None:
        raise RuntimeError("Module 'pathfinding.bfs' does not expose 'shortest_path'.")

    if shortest_path_length_fn is None:
        def _derived_length(state: GameState, player: int) -> int | None:
            path = shortest_path_fn(state, player)
            return None if path is None else max(0, len(path) - 1)

        shortest_path_length_fn = _derived_length

    return BoundGameAPI(
        get_legal_actions=game_rules.get_legal_actions,
        apply_action=game_rules.apply_action,
        is_terminal=game_rules.is_terminal,
        get_winner=game_rules.get_winner,
        shortest_path=shortest_path_fn,
        shortest_path_length=shortest_path_length_fn,
    )


@dataclass(frozen=True)
class EvaluationWeights:
    """Configurable linear weights for the hand-designed Quoridor evaluation function.

    Design rationale (all features are zero-sum anti-symmetric between players):
    - ``path_diff`` (10.0): Primary race metric (opp_dist - my_dist). Each step gained
      or added to the opponent is worth 10 points.
    - ``wall_diff`` (5.5): Strategic wall reserve (my_walls - opp_walls). Set between
      0.5 * path_diff and 1.0 * path_diff so spending a wall to add >= 2 steps to the
      opponent's path (+20 - 5.5 = +14.5) beats advancing 1 step (+10), while wasting
      a wall for only +1 step (+10 - 5.5 = +4.5) does not.
    - ``closeness_diff`` (18.0): Non-linear urgency term 1/(my_dist + 1) - 1/(opp_dist + 1).
      Amplifies differences near the goal row (e.g., 1 vs 2 steps is far more urgent than
      8 vs 9 steps) so the AI aggressively finishes races and blocks imminent threats.
    - ``mobility_diff`` (1.2): Difference in unblocked orthogonal exits around each pawn
      (0..4). Penalizes pawns trapped inside tight 1-exit corridors.
    - ``center_diff`` (0.4): Control of central columns (4 - |col - 4|). Keeping a pawn
      central preserves symmetric left/right bypass options against horizontal walls.
    - ``jump_advantage`` (5.0): Compensates for BFS ignoring opponent pawns: when pawns
      are orthogonally adjacent and the active player can straight-jump toward their goal
      row, that player gains ~half a step of effective jump tempo.
    - ``tempo`` (2.0): Small bonus for holding the turn to move in tight races.
    """

    path_diff: float = 10.0
    wall_diff: float = 5.5
    closeness_diff: float = 18.0
    mobility_diff: float = 1.2
    center_diff: float = 0.4
    jump_advantage: float = 5.0
    tempo: float = 2.0


DEFAULT_WEIGHTS = EvaluationWeights()


def _pawn_open_exits(state: GameState, pos: Position) -> int:
    """Count orthogonal unblocked neighboring cells for ``pos`` (in 0..4)."""
    r, c = pos
    board_size = state.board_size
    exits = 0
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        nr, nc = r + dr, c + dc
        if is_in_bounds(nr, nc, board_size) and not is_edge_blocked(state.walls, pos, (nr, nc)):
            exits += 1
    return exits


def _forward_jump_signal(state: GameState, player: int) -> float:
    """Return +1 if ``player`` has an immediate forward jump on turn, -1 if opponent does, else 0."""
    board_size = state.board_size
    mover = state.current_player
    mover_pos = state.pawns[mover]
    desired_dr, desired_dc = goal_direction(mover)
    adj_pos = (mover_pos[0] + desired_dr, mover_pos[1] + desired_dc)
    if not is_in_bounds(adj_pos[0], adj_pos[1], board_size):
        return 0.0

    other_pawns = {pos for idx, pos in enumerate(state.pawns) if idx != mover}
    if adj_pos not in other_pawns:
        return 0.0
    if is_edge_blocked(state.walls, mover_pos, adj_pos):
        return 0.0

    land_pos = (adj_pos[0] + desired_dr, adj_pos[1] + desired_dc)
    if not is_in_bounds(land_pos[0], land_pos[1], board_size):
        return 0.0
    if land_pos in other_pawns:
        return 0.0
    if is_edge_blocked(state.walls, adj_pos, land_pos):
        return 0.0

    return 1.0 if mover == player else -1.0


def evaluate_features(
    state: GameState,
    player: int,
    *,
    api: GameAPI | None = None,
) -> dict[str, float]:
    """Compute the raw (unweighted) heuristic features from ``player``'s perspective.

    Useful for unit testing, weight tuning, and illustrating feature contributions
    in the project report. Preserves exact 2-player zero-sum anti-symmetry and
    generalizes cleanly to 4-player mode and custom board sizes.
    """
    num_players = state.num_players
    if not isinstance(player, int) or isinstance(player, bool) or not (0 <= player < num_players):
        raise ValueError(f"player must be in 0..{num_players - 1}, got {player!r}")

    resolved_api = resolve_game_api(api)
    my_dist = resolved_api.shortest_path_length(state, player)
    my_pos = state.pawns[player]
    center = state.board_size // 2

    if num_players == 2:
        opponent = 1 - player
        opp_dist = resolved_api.shortest_path_length(state, opponent)

        if my_dist is None or opp_dist is None:
            # Defensive guard: legal Quoridor states always maintain a path for all players.
            path_diff = 0.0 if my_dist == opp_dist else (-50.0 if my_dist is None else 50.0)
            closeness_diff = 0.0
        else:
            path_diff = float(opp_dist - my_dist)
            closeness_diff = (1.0 / (my_dist + 1.0)) - (1.0 / (opp_dist + 1.0))

        wall_diff = float(state.walls_left[player] - state.walls_left[opponent])
        opp_pos = state.pawns[opponent]
        mobility_diff = float(_pawn_open_exits(state, my_pos) - _pawn_open_exits(state, opp_pos))

        my_center = center - abs(my_pos[1] - center)
        opp_center = center - abs(opp_pos[1] - center)
        center_diff = float(my_center - opp_center)
    else:
        # 4-player paranoid evaluation: measure race against the closest opponent.
        opponents = [p for p in range(num_players) if p != player]
        opp_dists = [resolved_api.shortest_path_length(state, p) for p in opponents]
        valid_opp_dists = [d for d in opp_dists if d is not None]
        best_opp_dist = min(valid_opp_dists) if valid_opp_dists else None

        if my_dist is None or best_opp_dist is None:
            path_diff = 0.0 if my_dist == best_opp_dist else (-50.0 if my_dist is None else 50.0)
            closeness_diff = 0.0
        else:
            path_diff = float(best_opp_dist - my_dist)
            closeness_diff = (1.0 / (my_dist + 1.0)) - (1.0 / (best_opp_dist + 1.0))

        avg_opp_walls = sum(state.walls_left[p] for p in opponents) / len(opponents)
        wall_diff = float(state.walls_left[player] - avg_opp_walls)

        avg_opp_exits = sum(_pawn_open_exits(state, state.pawns[p]) for p in opponents) / len(opponents)
        mobility_diff = float(_pawn_open_exits(state, my_pos) - avg_opp_exits)

        def _axis_center(pos: Position, p: int) -> float:
            axis_coord = pos[1] if p in (PLAYER_0, PLAYER_1) else pos[0]
            return float(center - abs(axis_coord - center))

        avg_opp_center = sum(_axis_center(state.pawns[p], p) for p in opponents) / len(opponents)
        center_diff = _axis_center(my_pos, player) - avg_opp_center

    jump_advantage = _forward_jump_signal(state, player)
    tempo = 1.0 if state.current_player == player else -1.0

    return {
        "path_diff": path_diff,
        "wall_diff": wall_diff,
        "closeness_diff": closeness_diff,
        "mobility_diff": mobility_diff,
        "center_diff": center_diff,
        "jump_advantage": jump_advantage,
        "tempo": tempo,
    }


def evaluate(
    state: GameState,
    player: int,
    *,
    weights: EvaluationWeights | None = None,
    api: GameAPI | None = None,
) -> float:
    """Evaluate ``state`` from ``player``'s perspective.

    Args:
        state: Immutable Quoridor GameState.
        player: Player index whose perspective determines the sign.
        weights: Optional custom EvaluationWeights (defaults to DEFAULT_WEIGHTS).
        api: Optional GameAPI override (defaults to game.rules + pathfinding.bfs).

    Returns:
        Heuristic score where higher values favor ``player``. Terminal wins return
        +TERMINAL_WIN_SCORE and terminal losses return -TERMINAL_WIN_SCORE.
    """
    num_players = state.num_players
    if not isinstance(player, int) or isinstance(player, bool) or not (0 <= player < num_players):
        raise ValueError(f"player must be in 0..{num_players - 1}, got {player!r}")

    # Check winner directly from GameState (or goal edge) before calling pathfinding.
    winner = state.winner
    if winner is None:
        for idx, pos in enumerate(state.pawns):
            if is_goal_cell(pos, idx, state.board_size):
                winner = idx
                break

    if winner is not None:
        return TERMINAL_WIN_SCORE if winner == player else -TERMINAL_WIN_SCORE

    resolved_api = resolve_game_api(api)
    if resolved_api.is_terminal(state):
        api_winner = resolved_api.get_winner(state)
        if api_winner is not None:
            return TERMINAL_WIN_SCORE if api_winner == player else -TERMINAL_WIN_SCORE

    w = weights if weights is not None else DEFAULT_WEIGHTS
    features = evaluate_features(state, player, api=resolved_api)

    return (
        w.path_diff * features["path_diff"]
        + w.wall_diff * features["wall_diff"]
        + w.closeness_diff * features["closeness_diff"]
        + w.mobility_diff * features["mobility_diff"]
        + w.center_diff * features["center_diff"]
        + w.jump_advantage * features["jump_advantage"]
        + w.tempo * features["tempo"]
    )
