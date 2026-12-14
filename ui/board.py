"""Board rendering and mouse hit-testing (Tkinter Canvas)."""
from __future__ import annotations

import tkinter as tk

from core.constants import BOARD_SIZE, PLAYER_GOAL_ROW, WALL_ANCHOR_MAX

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
    "pawn": ("#e8f0ff", "#202020"),
    "pawn_outline": ("#2d6cdf", "#d64545"),
    "wall": "#8b4a1c",
    "wall_ok": "#f0b048",
    "wall_bad": "#e05555",
    "last": "#ffd54f",
    "label": "#9fb3c8",
}


def cell_xy(r: int, c: int):
    """Top-left pixel of cell (r, c)."""
    return MARGIN + c * STEP, MARGIN + r * STEP


def wall_rect(o: str, r: int, c: int):
    """Pixel rectangle (x1, y1, x2, y2) of a wall with the shared anchor rules."""
    x, y = cell_xy(r, c)
    if o == "H":  # between row r and r+1, across columns c and c+1
        return x, y + CELL, x + 2 * CELL + GAP, y + CELL + GAP
    return x + CELL, y, x + CELL + GAP, y + 2 * CELL + GAP  # V


class BoardView(tk.Canvas):
    """Draws a GameState and reports user intents via callbacks.

    on_cell(row, col)      -> user clicked a cell
    on_wall(o, row, col)   -> user clicked a wall slot
    on_hover(target)       -> target is ("MOVE", r, c), ("WALL", o, r, c) or None
    """

    def __init__(self, master, on_cell, on_wall, on_hover=None):
        super().__init__(master, width=BOARD_PX, height=BOARD_PX,
                         bg=COLORS["bg"], highlightthickness=0)
        self.on_cell, self.on_wall, self.on_hover = on_cell, on_wall, on_hover
        self.state = None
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
        fx, fy = (x - MARGIN) / STEP, (y - MARGIN) / STEP
        c, r = int(fx), int(fy)
        if fx < 0 or fy < 0 or c >= BOARD_SIZE or r >= BOARD_SIZE:
            return None
        in_cell_x = (fx - c) * STEP < CELL
        in_cell_y = (fy - r) * STEP < CELL
        if in_cell_x and in_cell_y:
            return ("MOVE", r, c)
        if not in_cell_x and not in_cell_y:  # gap intersection
            o = self.preferred_orientation
            return self._wall(o, r, c)
        if in_cell_x:  # horizontal gap below row r -> H wall
            half_left = (fx - c) * STEP < CELL / 2
            ac = c - 1 if half_left and c > 0 else c
            return self._wall("H", r, ac)
        half_top = (fy - r) * STEP < CELL / 2  # vertical gap right of col c
        ar = r - 1 if half_top and r > 0 else r
        return self._wall("V", ar, c)

    @staticmethod
    def _wall(o, r, c):
        if r > WALL_ANCHOR_MAX:
            return None if o == "H" else ("WALL", o, WALL_ANCHOR_MAX, min(c, WALL_ANCHOR_MAX))
        if c > WALL_ANCHOR_MAX:
            return None if o == "V" else ("WALL", o, r, WALL_ANCHOR_MAX)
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
        for i in range(BOARD_SIZE):  # coordinate labels
            x, y = cell_xy(i, i)
            self.create_text(x + CELL / 2, MARGIN / 2, text=str(i), fill=COLORS["label"],
                             font=("Segoe UI", 8))
            self.create_text(MARGIN / 2, y + CELL / 2, text=str(i), fill=COLORS["label"],
                             font=("Segoe UI", 8))

        hover_cell = self.hover[1:] if self.hover and self.hover[0] == "MOVE" else None
        for r in range(BOARD_SIZE):
            for c in range(BOARD_SIZE):
                x, y = cell_xy(r, c)
                fill = COLORS["cell"]
                if r in PLAYER_GOAL_ROW:
                    fill = COLORS["goal0"]
                if self.interactive and (r, c) in self.legal_moves:
                    fill = COLORS["legal_hover"] if hover_cell == (r, c) else COLORS["legal"]
                self.create_rectangle(x, y, x + CELL, y + CELL, fill=fill, outline="")
        # goal row markers
        for p, row in enumerate(PLAYER_GOAL_ROW):
            x, y = cell_xy(row, 0)
            col = COLORS["pawn_outline"][p]
            yy = y - 4 if row == 0 else y + CELL + 2
            self.create_rectangle(x, yy, x + BOARD_SIZE * STEP - GAP, yy + 2, fill=col, outline="")

        if self.last_action and self.last_action[0] == "MOVE":
            x, y = cell_xy(self.last_action[1], self.last_action[2])
            self.create_rectangle(x + 1, y + 1, x + CELL - 1, y + CELL - 1,
                                  outline=COLORS["last"], width=2)

        for o, r, c in s.walls:
            last = self.last_action == ("WALL", o, r, c)
            self.create_rectangle(*wall_rect(o, r, c), fill=COLORS["wall"],
                                  outline=COLORS["last"] if last else "", width=2 if last else 0)

        for p, (r, c) in enumerate(s.pawns):
            x, y = cell_xy(r, c)
            pad = 8
            width = 4 if p == s.current_player and s.winner is None else 2
            self.create_oval(x + pad, y + pad, x + CELL - pad, y + CELL - pad,
                             fill=COLORS["pawn"][p], outline=COLORS["pawn_outline"][p], width=width)
            self.create_text(x + CELL / 2, y + CELL / 2, text=f"P{p}",
                             fill=COLORS["pawn_outline"][p], font=("Segoe UI", 10, "bold"))

        if self.interactive and self.hover and self.hover[0] == "WALL":
            ok = self.hover[1:] in self.legal_walls
            self.create_rectangle(*wall_rect(*self.hover[1:]),
                                  fill=COLORS["wall_ok"] if ok else COLORS["wall_bad"],
                                  outline="", stipple="" if ok else "gray50")
