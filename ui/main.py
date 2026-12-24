"""GUI application entry point: switches between menu and game screens."""
from __future__ import annotations

import os
import sys
import tkinter as tk

if __package__ in (None, ""):  # allow `python ui/main.py`
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.constants import BOARD_SIZE  # noqa: E402
from ui.board import BOARD_PX, COLORS  # noqa: E402
from ui.screens import GameScreen, MenuScreen  # noqa: E402


class QuoridorApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Quoridor AI")
        self.configure(bg=COLORS["bg"])
        self.geometry(f"{BOARD_PX + 316}x{BOARD_PX + 32}")
        self.resizable(False, False)
        self.screen = None
        self.bind("<KeyPress-r>", self._rotate)
        self.bind("<KeyPress-R>", self._rotate)
        self.bind("<Control-z>", self._undo)
        self.bind("<Control-Z>", self._undo)
        self.bind("<Control-y>", self._redo)
        self.bind("<Control-Y>", self._redo)
        self.bind("<Control-s>", self._save)
        self.bind("<Control-S>", self._save)
        self.show_menu()

    def _swap(self, screen):
        if self.screen is not None:
            self.screen.destroy()
        self.screen = screen
        screen.pack(fill="both", expand=True)

    def show_menu(self):
        self._swap(MenuScreen(self, self.start_game, on_load=self.load_saved_game))

    def start_game(
        self,
        mode,
        difficulty,
        human_side,
        board_size=BOARD_SIZE,
        walls_per_player=None,
    ):
        self._swap(
            GameScreen(
                self,
                mode,
                difficulty,
                human_side,
                self.show_menu,
                board_size=board_size,
                walls_per_player=walls_per_player,
                on_load_saved=self.load_saved_game,
            )
        )

    def load_saved_game(self, saved_game):
        self._swap(
            GameScreen(
                self,
                saved_game.mode,
                saved_game.difficulty,
                0,
                self.show_menu,
                saved_game=saved_game,
                on_load_saved=self.load_saved_game,
            )
        )

    def _rotate(self, _event):
        if isinstance(self.screen, GameScreen):
            self.screen.rotate()

    def _undo(self, _event):
        if isinstance(self.screen, GameScreen):
            self.screen.undo()

    def _redo(self, _event):
        if isinstance(self.screen, GameScreen):
            self.screen.redo()

    def _save(self, _event):
        if isinstance(self.screen, GameScreen):
            self.screen._save_dialog()


def run():
    QuoridorApp().mainloop()


if __name__ == "__main__":
    run()
