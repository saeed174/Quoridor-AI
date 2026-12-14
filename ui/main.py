"""GUI application entry point: switches between menu and game screens."""
from __future__ import annotations

import os
import sys
import tkinter as tk

if __package__ in (None, ""):  # allow `python ui/main.py`
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ui.board import BOARD_PX, COLORS  # noqa: E402
from ui.screens import GameScreen, MenuScreen  # noqa: E402


class QuoridorApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Quoridor AI")
        self.configure(bg=COLORS["bg"])
        self.geometry(f"{BOARD_PX + 310}x{BOARD_PX + 32}")
        self.resizable(False, False)
        self.screen = None
        self.bind("<KeyPress-r>", self._rotate)
        self.bind("<KeyPress-R>", self._rotate)
        self.show_menu()

    def _swap(self, screen):
        if self.screen is not None:
            self.screen.destroy()
        self.screen = screen
        screen.pack(fill="both", expand=True)

    def show_menu(self):
        self._swap(MenuScreen(self, self.start_game))

    def start_game(self, mode, difficulty, human_side):
        self._swap(GameScreen(self, mode, difficulty, human_side, self.show_menu))

    def _rotate(self, _event):
        if isinstance(self.screen, GameScreen):
            self.screen.rotate()


def run():
    QuoridorApp().mainloop()


if __name__ == "__main__":
    run()
