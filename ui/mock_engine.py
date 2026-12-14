"""Mock Game Engine + mock AI used by the GUI until the real modules are merged.

THIS IS A STAND-IN ONLY. It follows the shared contract (state/action
formats and function names) so the GUI can be developed in parallel.
The authoritative rules live in game/ (Ziad) and pathfinding/ (Mohamed);
the real AI lives in ai/ (Saeed). Once those exist, ui/engine_adapter.py
uses them automatically and this file is ignored.
"""
from __future__ import annotations

import random
import time
from collections import deque
from dataclasses import replace

from core.constants import (BOARD_SIZE, PLAYER_GOAL_ROW, PLAYER_START,
                            WALL_ANCHOR_MAX, WALLS_PER_PLAYER)
from core.models import GameState, SearchResult

_DIRS = ((-1, 0), (1, 0), (0, -1), (0, 1))


def initial_state() -> GameState:
    return GameState(PLAYER_START, frozenset(), (WALLS_PER_PLAYER,) * 2, 0, None)


def _inside(r, c):
    return 0 <= r < BOARD_SIZE and 0 <= c < BOARD_SIZE


def _blocked(walls, r, c, dr, dc) -> bool:
    """True if a wall blocks the step (r,c) -> (r+dr, c+dc)."""
    if dr:  # vertical step crosses a horizontal boundary
        br = min(r, r + dr)
        return ("H", br, c) in walls or ("H", br, c - 1) in walls
    bc = min(c, c + dc)
    return ("V", r, bc) in walls or ("V", r - 1, bc) in walls


def _can_step(walls, r, c, dr, dc):
    return _inside(r + dr, c + dc) and not _blocked(walls, r, c, dr, dc)


def _has_path(walls, start, goal_row) -> bool:
    seen, q = {start}, deque([start])
    while q:
        r, c = q.popleft()
        if r == goal_row:
            return True
        for dr, dc in _DIRS:
            n = (r + dr, c + dc)
            if n not in seen and _can_step(walls, r, c, dr, dc):
                seen.add(n)
                q.append(n)
    return False


def _shortest_len(walls, start, goal_row):
    dist, q = {start: 0}, deque([start])
    while q:
        r, c = q.popleft()
        if r == goal_row:
            return dist[(r, c)]
        for dr, dc in _DIRS:
            n = (r + dr, c + dc)
            if n not in dist and _can_step(walls, r, c, dr, dc):
                dist[n] = dist[(r, c)] + 1
                q.append(n)
    return None


def _wall_ok(state: GameState, o, r, c) -> bool:
    if not (0 <= r <= WALL_ANCHOR_MAX and 0 <= c <= WALL_ANCHOR_MAX):
        return False
    if state.walls_left[state.current_player] <= 0:
        return False
    w = state.walls
    if (o, r, c) in w or ("V" if o == "H" else "H", r, c) in w:
        return False
    if o == "H" and (("H", r, c - 1) in w or ("H", r, c + 1) in w):
        return False
    if o == "V" and (("V", r - 1, c) in w or ("V", r + 1, c) in w):
        return False
    nw = w | {(o, r, c)}
    return all(_has_path(nw, state.pawns[p], PLAYER_GOAL_ROW[p]) for p in (0, 1))


def _pawn_moves(state: GameState):
    me, opp = state.pawns[state.current_player], state.pawns[1 - state.current_player]
    w, out = state.walls, []
    for dr, dc in _DIRS:
        r, c = me
        if not _can_step(w, r, c, dr, dc):
            continue
        n = (r + dr, c + dc)
        if n != opp:
            out.append(n)
            continue
        if _can_step(w, n[0], n[1], dr, dc):  # straight jump
            out.append((n[0] + dr, n[1] + dc))
        else:  # diagonal detour
            for sr, sc in ((dc, dr), (-dc, -dr)):
                if _can_step(w, n[0], n[1], sr, sc):
                    out.append((n[0] + sr, n[1] + sc))
    return out


def get_legal_actions(state: GameState):
    if state.winner is not None:
        return []
    acts = [("MOVE", r, c) for r, c in _pawn_moves(state)]
    if state.walls_left[state.current_player] > 0:
        for o in ("H", "V"):
            for r in range(WALL_ANCHOR_MAX + 1):
                for c in range(WALL_ANCHOR_MAX + 1):
                    if _wall_ok(state, o, r, c):
                        acts.append(("WALL", o, r, c))
    return acts


def apply_action(state: GameState, action) -> GameState:
    if action not in get_legal_actions(state):
        raise ValueError(f"Illegal action: {action}")
    p = state.current_player
    if action[0] == "MOVE":
        pawns = list(state.pawns)
        pawns[p] = (action[1], action[2])
        if action[1] == PLAYER_GOAL_ROW[p]:
            return replace(state, pawns=tuple(pawns), winner=p)
        return replace(state, pawns=tuple(pawns), current_player=1 - p)
    left = list(state.walls_left)
    left[p] -= 1
    return replace(state, walls=state.walls | {action[1:]},
                   walls_left=tuple(left), current_player=1 - p)


def is_terminal(state: GameState) -> bool:
    return state.winner is not None


def get_winner(state: GameState):
    return state.winner


def choose_move(state: GameState, difficulty: str) -> SearchResult:
    """Mock AI: greedy shortest-path move (random on 'easy')."""
    t0 = time.monotonic()
    time.sleep(0.3)  # makes the 'thinking' indicator visible
    acts = get_legal_actions(state)
    moves = [a for a in acts if a[0] == "MOVE"]
    p = state.current_player
    if difficulty == "easy":
        best = random.choice(moves or acts)
    else:
        def score(a):
            s = replace(state, pawns=tuple((a[1], a[2]) if i == p else q
                                           for i, q in enumerate(state.pawns)))
            d = _shortest_len(s.walls, s.pawns[p], PLAYER_GOAL_ROW[p])
            return d if d is not None else 99
        best = min(moves, key=score) if moves else acts[0]
    return SearchResult(best, 1, len(acts), 0, time.monotonic() - t0)
