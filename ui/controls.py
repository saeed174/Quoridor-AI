"""Side panel: turn indicator, wall counters (2P/4P), undo/redo, save/load, messages and buttons."""
from __future__ import annotations

import tkinter as tk

from ui.board import COLORS

PANEL_BG = "#243447"
FG = "#e6edf3"
MUTED = "#9fb3c8"


def styled_button(master, text, command, accent="#2d6cdf", pady=5, font_size=9):
    return tk.Button(
        master,
        text=text,
        command=command,
        bg=accent,
        fg="white",
        activebackground="#1b4fae",
        activeforeground="white",
        disabledforeground="#7d8da0",
        relief="flat",
        font=("Segoe UI", font_size, "bold"),
        padx=8,
        pady=pady,
        cursor="hand2",
    )


class ControlPanel(tk.Frame):
    def __init__(
        self,
        master,
        player_names,
        on_reset,
        on_menu,
        on_rotate,
        on_undo=None,
        on_redo=None,
        on_save=None,
        on_load=None,
    ):
        super().__init__(master, bg=PANEL_BG, padx=14, pady=12, width=268)
        self.pack_propagate(False)
        self.player_names = list(player_names)

        tk.Label(self, text="QUORIDOR", bg=PANEL_BG, fg=FG, font=("Segoe UI", 17, "bold")).pack(
            anchor="w"
        )
        self.mode_lbl = tk.Label(self, text="", bg=PANEL_BG, fg=MUTED, font=("Segoe UI", 8))
        self.mode_lbl.pack(anchor="w", pady=(0, 8))

        self.turn_lbl = tk.Label(
            self,
            text="",
            bg=PANEL_BG,
            fg=FG,
            font=("Segoe UI", 12, "bold"),
            wraplength=240,
            justify="left",
        )
        self.turn_lbl.pack(anchor="w", pady=(0, 6))

        self.wall_lbls = []
        row_pad = 1 if len(self.player_names) > 2 else 3
        wall_font = 9 if len(self.player_names) > 2 else 10
        for p in range(len(self.player_names)):
            row = tk.Frame(self, bg=PANEL_BG)
            row.pack(fill="x", pady=row_pad)
            tk.Label(
                row,
                text="●",
                fg=COLORS["pawn_outline"][p % len(COLORS["pawn_outline"])],
                bg=PANEL_BG,
                font=("Segoe UI", 12),
            ).pack(side="left")
            lbl = tk.Label(row, text="", bg=PANEL_BG, fg=FG, font=("Segoe UI", wall_font))
            lbl.pack(side="left", padx=4)
            self.wall_lbls.append(lbl)

        self.orient_lbl = tk.Label(self, text="", bg=PANEL_BG, fg=MUTED, font=("Segoe UI", 8))
        self.orient_lbl.pack(anchor="w", pady=(10, 2))
        styled_button(self, "Rotate wall (R)", on_rotate, "#3c5a78").pack(fill="x", pady=2)

        # Bonus controls: Undo / Redo
        if on_undo is not None and on_redo is not None:
            ur_row = tk.Frame(self, bg=PANEL_BG)
            ur_row.pack(fill="x", pady=(6, 2))
            self.undo_btn = styled_button(ur_row, "↶ Undo", on_undo, "#47627d", pady=4)
            self.undo_btn.pack(side="left", fill="x", expand=True, padx=(0, 3))
            self.redo_btn = styled_button(ur_row, "↷ Redo", on_redo, "#47627d", pady=4)
            self.redo_btn.pack(side="left", fill="x", expand=True, padx=(3, 0))
        else:
            self.undo_btn = None
            self.redo_btn = None

        # Bonus controls: Save / Load
        if on_save is not None and on_load is not None:
            sl_row = tk.Frame(self, bg=PANEL_BG)
            sl_row.pack(fill="x", pady=(2, 2))
            self.save_btn = styled_button(sl_row, "Save game", on_save, "#2f6f7e", pady=4)
            self.save_btn.pack(side="left", fill="x", expand=True, padx=(0, 3))
            self.load_btn = styled_button(sl_row, "Load game", on_load, "#2f6f7e", pady=4)
            self.load_btn.pack(side="left", fill="x", expand=True, padx=(3, 0))
        else:
            self.save_btn = None
            self.load_btn = None

        self.msg_lbl = tk.Label(
            self,
            text="",
            bg=PANEL_BG,
            fg="#ffd54f",
            font=("Segoe UI", 9),
            wraplength=240,
            justify="left",
            height=3,
            anchor="nw",
        )
        self.msg_lbl.pack(fill="x", pady=(8, 4))

        self.stats_lbl = tk.Label(
            self, text="", bg=PANEL_BG, fg=MUTED, font=("Consolas", 8), justify="left", anchor="w"
        )
        self.stats_lbl.pack(fill="x")

        tk.Frame(self, bg=PANEL_BG).pack(fill="both", expand=True)
        help_txt = (
            "Click a green cell to move. Hover gaps to\n"
            "preview walls; R / Right-click rotates H↔V.\n"
            "Ctrl+Z Undo · Ctrl+Y Redo · Ctrl+S Save"
        )
        tk.Label(self, text=help_txt, bg=PANEL_BG, fg=MUTED, font=("Segoe UI", 8), justify="left").pack(
            anchor="w", pady=(0, 6)
        )
        bottom_row = tk.Frame(self, bg=PANEL_BG)
        bottom_row.pack(fill="x", pady=2)
        styled_button(bottom_row, "Reset game", on_reset, "#2e8b57", pady=5).pack(
            side="left", fill="x", expand=True, padx=(0, 3)
        )
        styled_button(bottom_row, "Main menu", on_menu, "#6b7280", pady=5).pack(
            side="left", fill="x", expand=True, padx=(3, 0)
        )

    def update_view(self, state, mode_text, thinking=False):
        self.mode_lbl.config(text=mode_text)
        for p in range(min(len(self.wall_lbls), len(state.walls_left))):
            self.wall_lbls[p].config(
                text=f"{self.player_names[p]}: {state.walls_left[p]} walls"
            )
        if state.winner is not None:
            col = COLORS["pawn_outline"][state.winner % len(COLORS["pawn_outline"])]
            self.turn_lbl.config(text=f"🏆 {self.player_names[state.winner]} wins!", fg=col)
        else:
            p = state.current_player
            col = COLORS["pawn_outline"][p % len(COLORS["pawn_outline"])]
            suffix = " (thinking…)" if thinking else ""
            self.turn_lbl.config(text=f"Turn: {self.player_names[p]}{suffix}", fg=col)

    def set_history_controls(self, can_undo: bool, can_redo: bool) -> None:
        if self.undo_btn is not None:
            self.undo_btn.config(
                state="normal" if can_undo else "disabled",
                bg="#47627d" if can_undo else "#2d3d4f",
            )
        if self.redo_btn is not None:
            self.redo_btn.config(
                state="normal" if can_redo else "disabled",
                bg="#47627d" if can_redo else "#2d3d4f",
            )

    def set_orientation(self, o):
        self.orient_lbl.config(
            text=f"Intersection orientation: {'Horizontal' if o == 'H' else 'Vertical'}"
        )

    def message(self, text, error=False):
        self.msg_lbl.config(text=text, fg="#ff7b7b" if error else "#ffd54f")

    def stats(self, text):
        self.stats_lbl.config(text=text)
