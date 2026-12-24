"""Board rendering and mouse hit-testing (Tkinter Canvas).

Supports dynamic odd board sizes (5x5, 7x7, 9x9, 11x11) and both 2-player and
4-player modes inside a consistent BOARD_PX square canvas.
"""
from __future__ import annotations

import tkinter as tk

from core.constants import BOARD_SIZE

# Default 9x9 geometry preserved for backward compatibility
CELL = 54
GAP = 12
MARGIN = 26
STEP = CELL + GAP
BOARD_PX = MARGIN * 2 + BOARD_SIZE * CELL + (BOARD_SIZE - 1) * GAP

COLORS = {
    "bg": "#1e2a38",
    "cell": "#d9c7a3",
    "goal0": "#e9d9b8",
    "goal1": "#e9d9b8",
    "legal": "#7fc98f",
    "legal_hover": "#4caf6a",
    # 4 distinct pawn palettes: P0 Blue, P1 Red, P2 Emerald, P3 Amber/Gold
    "pawn": ("#e8f0ff", "#202020", "#e6fff0", "#fff4d6"),
    "pawn_outline": ("#2d6cdf", "#d64545", "#2ea05f", "#d99226"),
    "wall": "#8b4a1c",
    "wall_ok": "#f0b048",
    "wall_bad": "#e05555",
    "last": "#ffd54f",
    "label": "#9fb3c8",
}


def compute_layout(board_size: int = BOARD_SIZE) -> tuple[int, int, int, int]:
    """Return ``(cell, gap, margin, step)`` sized cleanly for ``board_size`` inside BOARD_PX."""
    if board_size == BOARD_SIZE:
        return CELL, GAP, MARGIN, STEP
    gap = 10 if board_size >= 11 else 12
    usable = BOARD_PX - 2 * MARGIN - (board_size - 1) * gap
    cell = usable // board_size
    step = cell + gap
    used = board_size * cell + (board_size - 1) * gap
    margin = (BOARD_PX - used) // 2
    return cell, gap, margin, step


def cell_xy(r: int, c: int, board_size: int = BOARD_SIZE):
    """Top-left pixel of cell (r, c)."""
    _cell, _gap, margin, step = compute_layout(board_size)
    return margin + c * step, margin + r * step


def wall_rect(o: str, r: int, c: int, board_size: int = BOARD_SIZE):
    """Pixel rectangle (x1, y1, x2, y2) of a wall with the shared anchor rules."""
    cell, gap, _margin, _step = compute_layout(board_size)
    x, y = cell_xy(r, c, board_size)
    if o == "H":  # between row r and r+1, across columns c and c+1
        return x, y + cell, x + 2 * cell + gap, y + cell + gap
    return x + cell, y, x + cell + gap, y + 2 * cell + gap  # V


class BoardView(tk.Canvas):
    """Draws a GameState (2P or 4P, custom size) and reports user intents via callbacks.

    on_cell(row, col)      -> user clicked a cell
    on_wall(o, row, col)   -> user clicked a wall slot
    on_hover(target)       -> target is ("MOVE", r, c), ("WALL", o, r, c) or None
    """

    def __init__(self, master, on_cell, on_wall, on_hover=None):
        super().__init__(
            master,
            width=BOARD_PX,
            height=BOARD_PX,
            bg=COLORS["bg"],
            highlightthickness=0,
        )
        self.on_cell, self.on_wall, self.on_hover = on_cell, on_wall, on_hover
        self.state = None
        self.board_size = BOARD_SIZE
        self.legal_moves: set = set()
        self.legal_walls: set = set()
        self.interactive = True
        self.preferred_orientation = "H"
        self.hover = None
        self.last_action = None
        self.bind("<Motion>", self._motion)
        self.bind("<Leave>", lambda e: self._set_hover(None))
        self.bind("<Button-1>", self._click)
        self.bind("<Button-3>", lambda e: self.toggle_orientation(e))

    # ---------------------------------------------------------------- public
    def show(self, state, legal_actions, interactive=True, last_action=None):
        self.state = state
        self.board_size = getattr(state, "board_size", BOARD_SIZE)
        self.legal_moves = {(a[1], a[2]) for a in legal_actions if a[0] == "MOVE"}
        self.legal_walls = {a[1:] for a in legal_actions if a[0] == "WALL"}
        self.interactive = interactive
        self.last_action = last_action
        self.redraw()

    def toggle_orientation(self, event=None):
        self.preferred_orientation = "V" if self.preferred_orientation == "H" else "H"
        if event is not None:
            self._motion(event)
        return self.preferred_orientation

    # ------------------------------------------------------------- hit test
    def target_at(self, x: float, y: float):
        """Map a pixel to ("MOVE", r, c), ("WALL", o, r, c) or None."""
        n = self.board_size
        cell, _gap, margin, step = compute_layout(n)
        fx, fy = (x - margin) / step, (y - margin) / step
        c, r = int(fx), int(fy)
        if fx < 0 or fy < 0 or c >= n or r >= n:
            return None
        in_cell_x = (fx - c) * step < cell
        in_cell_y = (fy - r) * step < cell
        if in_cell_x and in_cell_y:
            return ("MOVE", r, c)
        if not in_cell_x and not in_cell_y:  # gap intersection
            return self._wall(self.preferred_orientation, r, c)
        if in_cell_x:  # horizontal gap below row r -> H wall
            half_left = (fx - c) * step < cell / 2
            ac = c - 1 if half_left and c > 0 else c
            return self._wall("H", r, ac)
        half_top = (fy - r) * step < cell / 2  # vertical gap right of col c
        ar = r - 1 if half_top and r > 0 else r
        return self._wall("V", ar, c)

    def _wall(self, o, r, c):
        wall_max = self.board_size - 2
        if r > wall_max:
            return None if o == "H" else ("WALL", o, wall_max, min(c, wall_max))
        if c > wall_max:
            return None if o == "V" else ("WALL", o, r, wall_max)
        return ("WALL", o, r, c)

    # ---------------------------------------------------------------- events
    def _motion(self, e):
        self._set_hover(self.target_at(e.x, e.y) if self.interactive else None)

    def _set_hover(self, t):
        if t != self.hover:
            self.hover = t
            self.redraw()
            if self.on_hover:
                self.on_hover(t)

    def _click(self, e):
        if not self.interactive:
            return
        t = self.target_at(e.x, e.y)
        if t is None:
            return
        if t[0] == "MOVE":
            self.on_cell(t[1], t[2])
        else:
            self.on_wall(*t[1:])

    # --------------------------------------------------------------- drawing
    def redraw(self):
        self.delete("all")
        if self.state is None:
            return
        s = self.state
        n = getattr(s, "board_size", BOARD_SIZE)
        num_players = len(s.pawns)
        cell, gap, margin, step = compute_layout(n)
        board_span = n * step - gap

        # Coordinate labels
        for i in range(n):
            x, y = cell_xy(i, i, n)
            self.create_text(
                x + cell / 2,
                margin / 2,
                text=str(i),
                fill=COLORS["label"],
                font=("Segoe UI", 8),
            )
            self.create_text(
                margin / 2,
                y + cell / 2,
                text=str(i),
                fill=COLORS["label"],
                font=("Segoe UI", 8),
            )

        hover_cell = self.hover[1:] if self.hover and self.hover[0] == "MOVE" else None
        for r in range(n):
            for c in range(n):
                x, y = cell_xy(r, c, n)
                fill = COLORS["cell"]
                is_edge = r in (0, n - 1) or (num_players == 4 and c in (0, n - 1))
                if is_edge:
                    fill = COLORS["goal0"]
                if self.interactive and (r, c) in self.legal_moves:
                    fill = COLORS["legal_hover"] if hover_cell == (r, c) else COLORS["legal"]
                self.create_rectangle(x, y, x + cell, y + cell, fill=fill, outline="")

        # Goal edge markers (top & bottom in 2P; all 4 sides in 4P)
        x0, y0 = cell_xy(0, 0, n)
        # P0 aims for top row 0
        self.create_rectangle(
            x0, y0 - 4, x0 + board_span, y0 - 2, fill=COLORS["pawn_outline"][0], outline=""
        )
        # P1 aims for bottom row n - 1
        y_bot = y0 + board_span + 2
        self.create_rectangle(
            x0, y_bot, x0 + board_span, y_bot + 2, fill=COLORS["pawn_outline"][1], outline=""
        )
        if num_players == 4:
            # P2 aims for right col n - 1
            x_right = x0 + board_span + 2
            self.create_rectangle(
                x_right, y0, x_right + 2, y0 + board_span, fill=COLORS["pawn_outline"][2], outline=""
            )
            # P3 aims for left col 0
            self.create_rectangle(
                x0 - 4, y0, x0 - 2, y0 + board_span, fill=COLORS["pawn_outline"][3], outline=""
            )

        if self.last_action and self.last_action[0] == "MOVE":
            x, y = cell_xy(self.last_action[1], self.last_action[2], n)
            self.create_rectangle(
                x + 1, y + 1, x + cell - 1, y + cell - 1, outline=COLORS["last"], width=2
            )

        for o, r, c in s.walls:
            last = self.last_action == ("WALL", o, r, c)
            self.create_rectangle(
                *wall_rect(o, r, c, n),
                fill=COLORS["wall"],
                outline=COLORS["last"] if last else "",
                width=2 if last else 0,
            )

        pad = max(5, int(cell * 0.15))
        font_sz = 9 if n >= 11 else (11 if n <= 7 else 10)
        for p, (r, c) in enumerate(s.pawns):
            x, y = cell_xy(r, c, n)
            width = 4 if p == s.current_player and s.winner is None else 2
            self.create_oval(
                x + pad,
                y + pad,
                x + cell - pad,
                y + cell - pad,
                fill=COLORS["pawn"][p % len(COLORS["pawn"])],
                outline=COLORS["pawn_outline"][p % len(COLORS["pawn_outline"])],
                width=width,
            )
            self.create_text(
                x + cell / 2,
                y + cell / 2,
                text=f"P{p}",
                fill=COLORS["pawn_outline"][p % len(COLORS["pawn_outline"])],
                font=("Segoe UI", font_sz, "bold"),
            )

        if self.interactive and self.hover and self.hover[0] == "WALL":
            ok = self.hover[1:] in self.legal_walls
            self.create_rectangle(
                *wall_rect(*self.hover[1:], n),
                fill=COLORS["wall_ok"] if ok else COLORS["wall_bad"],
                outline="",
                stipple="" if ok else "gray50",
            )
