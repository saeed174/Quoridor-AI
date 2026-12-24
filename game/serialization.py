"""Bonus features: Game State Serialization (Save / Load) and Undo / Redo History.

Uses only the Python standard library (``json``, ``pathlib``) and strictly validates
loaded files so corrupted or illegal saved states cannot bypass Quoridor rules.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

from core.board_geometry import (
    is_in_bounds,
    is_wall_anchor_valid,
    walls_overlap_or_cross,
)
from core.constants import (
    ACTION_MOVE,
    ACTION_WALL,
    BOARD_SIZE,
    MAX_BOARD_SIZE,
    MAX_WALLS_PER_PLAYER,
    MIN_BOARD_SIZE,
    SUPPORTED_PLAYER_COUNTS,
)
from core.models import Action, GameState, Position, Wall

SAVE_SCHEMA_VERSION: int = 1


def _is_strict_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


@dataclass(frozen=True)
class HistoryEntry:
    """Single immutable snapshot in the Undo/Redo timeline."""

    state: GameState
    last_action: Action | None = None


class GameHistory:
    """Undo / Redo stack managing immutable ``GameState`` snapshots."""

    def __init__(
        self,
        initial_state: GameState,
        last_action: Action | None = None,
        *,
        undo_entries: Sequence[HistoryEntry] | None = None,
        redo_entries: Sequence[HistoryEntry] | None = None,
    ) -> None:
        if undo_entries is not None:
            if not undo_entries:
                raise ValueError("undo_entries must contain at least the current state.")
            self._undo_stack: list[HistoryEntry] = list(undo_entries)
        else:
            self._undo_stack = [HistoryEntry(state=initial_state, last_action=last_action)]
        self._redo_stack: list[HistoryEntry] = list(redo_entries) if redo_entries else []

    @property
    def current(self) -> HistoryEntry:
        return self._undo_stack[-1]

    @property
    def can_undo(self) -> bool:
        return len(self._undo_stack) > 1

    @property
    def can_redo(self) -> bool:
        return len(self._redo_stack) > 0

    @property
    def undo_count(self) -> int:
        return len(self._undo_stack) - 1

    @property
    def redo_count(self) -> int:
        return len(self._redo_stack)

    @property
    def undo_entries(self) -> tuple[HistoryEntry, ...]:
        return tuple(self._undo_stack)

    @property
    def redo_entries(self) -> tuple[HistoryEntry, ...]:
        return tuple(self._redo_stack)

    def push(self, state: GameState, action: Action) -> None:
        """Record a new state after an action and invalidate any stale redo branch."""
        self._undo_stack.append(HistoryEntry(state=state, last_action=action))
        self._redo_stack.clear()

    def undo(self, steps: int = 1) -> HistoryEntry:
        """Step backward up to ``steps`` plies (at least 1) and return the restored entry."""
        if not self.can_undo:
            raise ValueError("Nothing to undo.")
        actual = max(1, min(steps, self.undo_count))
        for _ in range(actual):
            self._redo_stack.append(self._undo_stack.pop())
        return self.current

    def redo(self, steps: int = 1) -> HistoryEntry:
        """Step forward up to ``steps`` plies (at least 1) and return the restored entry."""
        if not self.can_redo:
            raise ValueError("Nothing to redo.")
        actual = max(1, min(steps, self.redo_count))
        for _ in range(actual):
            self._undo_stack.append(self._redo_stack.pop())
        return self.current

    def reset(self, state: GameState) -> None:
        """Clear both stacks and initialize with ``state``."""
        self._undo_stack = [HistoryEntry(state=state, last_action=None)]
        self._redo_stack.clear()


@dataclass(frozen=True)
class SavedGame:
    """Deserialized game session loaded from JSON."""

    state: GameState
    mode: str
    difficulty: str
    human_players: tuple[int, ...]
    last_action: Action | None
    undo_entries: tuple[HistoryEntry, ...]
    redo_entries: tuple[HistoryEntry, ...]


def action_to_list(action: Action | None) -> list | None:
    """Convert an ``Action`` tuple into a JSON-serializable list (or ``None``)."""
    return list(action) if action is not None else None


def action_from_list(raw: object) -> Action | None:
    """Parse and validate a JSON action list back into a canonical ``Action`` tuple."""
    if raw is None:
        return None
    if not isinstance(raw, list) or not raw:
        raise ValueError(f"Invalid serialized action: {raw!r}")
    tag = raw[0]
    if tag == ACTION_MOVE and len(raw) == 3 and _is_strict_int(raw[1]) and _is_strict_int(raw[2]):
        return (ACTION_MOVE, raw[1], raw[2])
    if (
        tag == ACTION_WALL
        and len(raw) == 4
        and isinstance(raw[1], str)
        and _is_strict_int(raw[2])
        and _is_strict_int(raw[3])
    ):
        return (ACTION_WALL, raw[1], raw[2], raw[3])
    raise ValueError(f"Invalid serialized action format: {raw!r}")


def state_to_dict(state: GameState) -> dict:
    """Serialize an immutable ``GameState`` to a JSON-compatible dictionary."""
    return {
        "board_size": state.board_size,
        "pawns": [list(p) for p in state.pawns],
        "walls": [list(w) for w in sorted(state.walls)],
        "walls_left": list(state.walls_left),
        "current_player": state.current_player,
        "winner": state.winner,
    }


def state_from_dict(data: object) -> GameState:
    """Validate and deserialize a dictionary back into a ``GameState``."""
    if not isinstance(data, dict):
        raise ValueError("Serialized game state must be a JSON object.")

    board_size = data.get("board_size", BOARD_SIZE)
    if (
        not _is_strict_int(board_size)
        or not (MIN_BOARD_SIZE <= board_size <= MAX_BOARD_SIZE)
        or board_size % 2 == 0
    ):
        raise ValueError(f"Invalid board_size in saved state: {board_size!r}")

    raw_pawns = data.get("pawns")
    if not isinstance(raw_pawns, list) or len(raw_pawns) not in SUPPORTED_PLAYER_COUNTS:
        raise ValueError(f"Invalid pawns list in saved state: {raw_pawns!r}")

    pawns: list[Position] = []
    for item in raw_pawns:
        if (
            not isinstance(item, list)
            or len(item) != 2
            or not (_is_strict_int(item[0]) and _is_strict_int(item[1]))
            or not is_in_bounds(item[0], item[1], board_size)
        ):
            raise ValueError(f"Invalid pawn coordinate in saved state: {item!r}")
        pawns.append((item[0], item[1]))
    if len(set(pawns)) != len(pawns):
        raise ValueError("Saved state contains overlapping pawns.")

    num_players = len(pawns)
    raw_walls_left = data.get("walls_left")
    if (
        not isinstance(raw_walls_left, list)
        or len(raw_walls_left) != num_players
        or not all(_is_strict_int(w) and 0 <= w <= MAX_WALLS_PER_PLAYER for w in raw_walls_left)
    ):
        raise ValueError(f"Invalid walls_left in saved state: {raw_walls_left!r}")

    raw_walls = data.get("walls")
    if not isinstance(raw_walls, list):
        raise ValueError("Invalid walls list in saved state.")
    walls: set[Wall] = set()
    for item in raw_walls:
        if (
            not isinstance(item, list)
            or len(item) != 3
            or not isinstance(item[0], str)
            or not (_is_strict_int(item[1]) and _is_strict_int(item[2]))
        ):
            raise ValueError(f"Invalid wall record in saved state: {item!r}")
        wall: Wall = (item[0], item[1], item[2])
        if not is_wall_anchor_valid(wall, board_size):
            raise ValueError(f"Out-of-bounds wall in saved state: {wall!r}")
        if walls_overlap_or_cross(wall, walls):
            raise ValueError(f"Overlapping or crossing walls in saved state: {wall!r}")
        walls.add(wall)

    current_player = data.get("current_player")
    if not _is_strict_int(current_player) or not (0 <= current_player < num_players):
        raise ValueError(f"Invalid current_player in saved state: {current_player!r}")

    winner = data.get("winner")
    if winner is not None and (not _is_strict_int(winner) or not (0 <= winner < num_players)):
        raise ValueError(f"Invalid winner in saved state: {winner!r}")

    return GameState(
        pawns=tuple(pawns),
        walls=frozenset(walls),
        walls_left=tuple(raw_walls_left),
        current_player=current_player,
        winner=winner,
        board_size=board_size,
    )


def _entry_to_dict(entry: HistoryEntry) -> dict:
    return {
        "state": state_to_dict(entry.state),
        "last_action": action_to_list(entry.last_action),
    }


def _entry_from_dict(raw: object) -> HistoryEntry:
    if not isinstance(raw, dict) or "state" not in raw:
        raise ValueError(f"Invalid history entry: {raw!r}")
    return HistoryEntry(
        state=state_from_dict(raw["state"]),
        last_action=action_from_list(raw.get("last_action")),
    )


def save_game(
    path: str | Path,
    state: GameState,
    *,
    mode: str = "hvh",
    difficulty: str = "medium",
    human_players: Iterable[int] = (0,),
    last_action: Action | None = None,
    history: GameHistory | None = None,
) -> Path:
    """Persist the current Quoridor match, settings, and Undo/Redo history to JSON."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    undo_list = (
        [_entry_to_dict(e) for e in history.undo_entries]
        if history is not None
        else [_entry_to_dict(HistoryEntry(state=state, last_action=last_action))]
    )
    redo_list = (
        [_entry_to_dict(e) for e in history.redo_entries]
        if history is not None
        else []
    )

    payload = {
        "version": SAVE_SCHEMA_VERSION,
        "mode": mode,
        "difficulty": difficulty,
        "human_players": sorted(set(int(p) for p in human_players)),
        "state": state_to_dict(state),
        "last_action": action_to_list(last_action),
        "undo_history": undo_list,
        "redo_history": redo_list,
    }
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return out_path


def load_game(path: str | Path) -> SavedGame:
    """Load and strictly validate a saved Quoridor match from a JSON file."""
    in_path = Path(path)
    try:
        raw_text = in_path.read_text(encoding="utf-8")
        data = json.loads(raw_text)
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Could not read saved game file '{in_path}': {exc}") from exc

    if not isinstance(data, dict):
        raise ValueError("Saved game file must contain a JSON object.")

    version = data.get("version", SAVE_SCHEMA_VERSION)
    if version != SAVE_SCHEMA_VERSION:
        raise ValueError(f"Unsupported save file version: {version!r}")

    state = state_from_dict(data.get("state"))
    last_action = action_from_list(data.get("last_action"))

    mode = data.get("mode", "hvh")
    if mode not in ("hvh", "hvc", "4p_human", "4p_ai"):
        raise ValueError(f"Unsupported saved game mode: {mode!r}")

    difficulty = str(data.get("difficulty", "medium")).strip().lower()
    if difficulty not in ("easy", "medium", "hard", "random", "greedy"):
        raise ValueError(f"Unsupported saved difficulty: {difficulty!r}")

    raw_humans = data.get("human_players")
    if raw_humans is None:
        if mode in ("hvh", "4p_human"):
            human_players = tuple(range(state.num_players))
        else:
            human_players = (0,)
    else:
        if (
            not isinstance(raw_humans, list)
            or not all(_is_strict_int(p) and 0 <= p < state.num_players for p in raw_humans)
        ):
            raise ValueError(f"Invalid human_players in saved game: {raw_humans!r}")
        human_players = tuple(sorted(set(raw_humans)))

    raw_undo = data.get("undo_history")
    if raw_undo is None:
        undo_entries = (HistoryEntry(state=state, last_action=last_action),)
    else:
        if not isinstance(raw_undo, list) or not raw_undo:
            raise ValueError("Invalid undo_history in saved game.")
        undo_entries = tuple(_entry_from_dict(e) for e in raw_undo)
        if undo_entries[-1].state != state:
            raise ValueError("Saved undo_history does not match current saved state.")

    raw_redo = data.get("redo_history", [])
    if not isinstance(raw_redo, list):
        raise ValueError("Invalid redo_history in saved game.")
    redo_entries = tuple(_entry_from_dict(e) for e in raw_redo)

    return SavedGame(
        state=state,
        mode=mode,
        difficulty=difficulty,
        human_players=human_players,
        last_action=last_action,
        undo_entries=undo_entries,
        redo_entries=redo_entries,
    )
