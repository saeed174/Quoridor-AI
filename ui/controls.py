"""Side panel: turn indicator, wall counters, messages and buttons."""
from __future__ import annotations

import tkinter as tk

from ui.board import COLORS

PANEL_BG = "#243447"
FG = "#e6edf3"
MUTED = "#9fb3c8"


def styled_button(master, text, command, accent="#2d6cdf"):
    return tk.Button(master, text=text, command=command, bg=accent, fg="white",
                     activebackground="#1b4fae", activeforeground="white",
                     relief="flat", font=("Segoe UI", 10, "bold"), padx=10, pady=6,
                     cursor="hand2")


class ControlPanel(tk.Frame):
    def __init__(self, master, player_names, on_reset, on_menu, on_rotate):
        super().__init__(master, bg=PANEL_BG, padx=16, pady=16, width=260)
        self.pack_propagate(False)
        self.player_names = player_names

        tk.Label(self, text="QUORIDOR", bg=PANEL_BG, fg=FG,
                 font=("Segoe UI", 18, "bold")).pack(anchor="w")
        self.mode_lbl = tk.Label(self, text="", bg=PANEL_BG, fg=MUTED, font=("Segoe UI", 9))
        self.mode_lbl.pack(anchor="w", pady=(0, 12))

        self.turn_lbl = tk.Label(self, text="", bg=PANEL_BG, fg=FG,
                                 font=("Segoe UI", 13, "bold"), wraplength=228, justify="left")
        self.turn_lbl.pack(anchor="w", pady=(0, 10))

        self.wall_lbls = []
        for p in (0, 1):
            row = tk.Frame(self, bg=PANEL_BG)
            row.pack(fill="x", pady=3)
            tk.Label(row, text="●", fg=COLORS["pawn_outline"][p], bg=PANEL_BG,
                     font=("Segoe UI", 14)).pack(side="left")
            lbl = tk.Label(row, text="", bg=PANEL_BG, fg=FG, font=("Segoe UI", 10))
            lbl.pack(side="left", padx=4)
            self.wall_lbls.append(lbl)

        self.orient_lbl = tk.Label(self, text="", bg=PANEL_BG, fg=MUTED, font=("Segoe UI", 9))
        self.orient_lbl.pack(anchor="w", pady=(14, 2))
        styled_button(self, "Rotate wall (R)", on_rotate, "#3c5a78").pack(fill="x", pady=2)

        self.msg_lbl = tk.Label(self, text="", bg=PANEL_BG, fg="#ffd54f", font=("Segoe UI", 10),
                                wraplength=228, justify="left", height=4, anchor="nw")
        self.msg_lbl.pack(fill="x", pady=(14, 6))

        self.stats_lbl = tk.Label(self, text="", bg=PANEL_BG, fg=MUTED, font=("Consolas", 8),
                                  justify="left", anchor="w")
        self.stats_lbl.pack(fill="x")

        tk.Frame(self, bg=PANEL_BG).pack(fill="both", expand=True)
        help_txt = ("Click a green cell to move.\n"
                    "Hover between cells to preview a wall,\n"
                    "click to place it. Right-click / R rotates\n"
                    "the wall at gap intersections.")
        tk.Label(self, text=help_txt, bg=PANEL_BG, fg=MUTED, font=("Segoe UI", 8),
                 justify="left").pack(anchor="w", pady=(0, 8))
        styled_button(self, "Reset game", on_reset, "#2e8b57").pack(fill="x", pady=2)
        styled_button(self, "Main menu", on_menu, "#6b7280").pack(fill="x", pady=2)

    def update_view(self, state, mode_text, thinking=False):
        self.mode_lbl.config(text=mode_text)
        for p in (0, 1):
            self.wall_lbls[p].config(
                text=f"{self.player_names[p]}: {state.walls_left[p]} walls left")
        if state.winner is not None:
            self.turn_lbl.config(text=f"🏆 {self.player_names[state.winner]} wins!",
                                 fg=COLORS["pawn_outline"][state.winner])
        else:
            p = state.current_player
            suffix = " (thinking…)" if thinking else ""
            self.turn_lbl.config(text=f"Turn: {self.player_names[p]}{suffix}",
                                 fg=COLORS["pawn_outline"][p])

    def set_orientation(self, o):
        self.orient_lbl.config(text=f"Intersection wall orientation: "
                                    f"{'Horizontal' if o == 'H' else 'Vertical'}")

    def message(self, text, error=False):
        self.msg_lbl.config(text=text, fg="#ff7b7b" if error else "#ffd54f")

    def stats(self, text):
        self.stats_lbl.config(text=text)
