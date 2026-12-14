"""Screens: main menu (mode / difficulty selection) and the game screen."""
from __future__ import annotations

import queue
import threading
import tkinter as tk
from tkinter import messagebox

from core.constants import DIFFICULTIES
from ui import engine_adapter as engine
from ui.board import BoardView, COLORS
from ui.controls import FG, MUTED, PANEL_BG, ControlPanel, styled_button


class MenuScreen(tk.Frame):
    """Lets the user pick Human vs Human or Human vs Computer + difficulty."""

    def __init__(self, master, on_start):
        super().__init__(master, bg=COLORS["bg"])
        self.on_start = on_start
        self.mode = tk.StringVar(value="hvc")
        self.difficulty = tk.StringVar(value="medium")
        self.human_side = tk.IntVar(value=0)

        box = tk.Frame(self, bg=PANEL_BG, padx=40, pady=30)
        box.place(relx=0.5, rely=0.5, anchor="center")
        tk.Label(box, text="QUORIDOR", bg=PANEL_BG, fg=FG,
                 font=("Segoe UI", 30, "bold")).pack()
        tk.Label(box, text="CSE472s · Classical AI", bg=PANEL_BG, fg=MUTED,
                 font=("Segoe UI", 10)).pack(pady=(0, 20))

        self._section(box, "Game mode")
        for val, txt in (("hvh", "Human vs Human"), ("hvc", "Human vs Computer")):
            self._radio(box, txt, self.mode, val)

        self.ai_frame = tk.Frame(box, bg=PANEL_BG)
        self.ai_frame.pack(fill="x")
        self._section(self.ai_frame, "Difficulty")
        row = tk.Frame(self.ai_frame, bg=PANEL_BG)
        row.pack(anchor="w")
        for d in DIFFICULTIES:
            self._radio(row, d.capitalize(), self.difficulty, d, side="left")
        self._section(self.ai_frame, "You play as")
        row2 = tk.Frame(self.ai_frame, bg=PANEL_BG)
        row2.pack(anchor="w")
        self._radio(row2, "Player 0 (moves first)", self.human_side, 0, side="left")
        self._radio(row2, "Player 1", self.human_side, 1, side="left")

        styled_button(box, "Start game", self._start).pack(fill="x", pady=(24, 4))
        tk.Label(box, text=f"Engine: {engine.ENGINE_SOURCE}   ·   AI: {engine.AI_SOURCE}",
                 bg=PANEL_BG, fg=MUTED, font=("Segoe UI", 8)).pack(pady=(8, 0))
        self.mode.trace_add("write", lambda *_: self._toggle_ai())

    def _section(self, master, text):
        tk.Label(master, text=text, bg=PANEL_BG, fg=MUTED,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(12, 2))

    def _radio(self, master, text, var, value, side=None):
        rb = tk.Radiobutton(master, text=text, variable=var, value=value, bg=PANEL_BG, fg=FG,
                            selectcolor="#1e2a38", activebackground=PANEL_BG,
                            activeforeground=FG, font=("Segoe UI", 10), cursor="hand2")
        rb.pack(side=side, anchor="w", padx=(0, 10))

    def _toggle_ai(self):
        for w in self.ai_frame.winfo_children():
            for child in [w, *w.winfo_children()]:
                try:
                    child.config(state="normal" if self.mode.get() == "hvc" else "disabled")
                except tk.TclError:
                    pass

    def _start(self):
        self.on_start(self.mode.get(), self.difficulty.get(), self.human_side.get())


class GameScreen(tk.Frame):
    """Displays the board, routes clicks to the Engine API, runs AI turns."""

    def __init__(self, master, mode, difficulty, human_side, on_menu):
        super().__init__(master, bg=COLORS["bg"])
        self.mode, self.difficulty, self.human_side = mode, difficulty, human_side
        self.on_menu = on_menu
        if mode == "hvc":
            names = ["You", f"Computer ({difficulty})"]
            if human_side == 1:
                names.reverse()
            self.mode_text = f"Human vs Computer · {difficulty.capitalize()}"
        else:
            names = ["Player 0", "Player 1"]
            self.mode_text = "Human vs Human"
        names = [f"{n} [P{i}]" for i, n in enumerate(names)]

        self.board = BoardView(self, self._cell_clicked, self._wall_clicked, self._hovered)
        self.board.pack(side="left", padx=16, pady=16)
        self.panel = ControlPanel(self, names, self.reset, self._back, self.rotate)
        self.panel.pack(side="right", fill="y", padx=(0, 16), pady=16)
        self.panel.set_orientation(self.board.preferred_orientation)

        self._ai_queue: queue.Queue = queue.Queue()
        self._game_id = 0
        self.reset()

    # ------------------------------------------------------------ game flow
    def reset(self):
        self._game_id += 1  # invalidates any AI search still running
        self.state = engine.new_game()
        self.last_action = None
        self.thinking = False
        self.panel.message("New game started.")
        self.panel.stats("")
        self._refresh()

    def rotate(self, event=None):
        self.panel.set_orientation(self.board.toggle_orientation())

    def _is_human_turn(self):
        return self.mode == "hvh" or self.state.current_player == self.human_side

    def _refresh(self):
        over = engine.is_terminal(self.state)
        legal = [] if over else engine.get_legal_actions(self.state)
        self.legal = set(legal)
        interactive = not over and self._is_human_turn() and not self.thinking
        self.board.show(self.state, legal if interactive else [], interactive, self.last_action)
        self.panel.update_view(self.state, self.mode_text, self.thinking)
        if over:
            self._announce_winner()
        elif not self._is_human_turn() and not self.thinking:
            self._start_ai()

    def _submit(self, action):
        """Only path by which a human action reaches the engine."""
        if action not in self.legal:
            self._explain_illegal(action)
            return
        try:
            self.state = engine.apply_action(self.state, action)
        except ValueError as exc:
            self.panel.message(f"Rejected by engine: {exc}", error=True)
            return
        self.last_action = action
        self.panel.message(self._describe(action, self.state))
        self._refresh()

    def _explain_illegal(self, action):
        p = self.state.current_player
        if action[0] == "MOVE":
            if (action[1], action[2]) in self.state.pawns:
                msg = "That cell is occupied."
            else:
                msg = "Illegal move: pick one of the highlighted green cells."
        elif self.state.walls_left[p] <= 0:
            msg = "You have no walls left — move your pawn instead."
        else:
            msg = ("Illegal wall: it overlaps or crosses another wall, "
                   "or would block a player's last path to the goal.")
        self.panel.message(msg, error=True)
        self.bell()

    @staticmethod
    def _describe(action, state):
        who = 1 - state.current_player if state.winner is None else state.winner
        if action[0] == "MOVE":
            return f"P{who} moved to ({action[1]}, {action[2]})."
        kind = "horizontal" if action[1] == "H" else "vertical"
        return f"P{who} placed a {kind} wall at ({action[2]}, {action[3]})."

    def _announce_winner(self):
        name = self.panel.player_names[self.state.winner]
        self.panel.message(f"Game over — {name} wins! Press Reset to play again.")
        self.after(150, lambda: messagebox.showinfo("Game over", f"{name} wins!", parent=self))

    # ---------------------------------------------------------------- AI turn
    def _start_ai(self):
        self.thinking = True
        self.panel.update_view(self.state, self.mode_text, thinking=True)
        self.board.show(self.state, [], False, self.last_action)
        gid, state = self._game_id, self.state

        def work():
            try:
                self._ai_queue.put((gid, engine.choose_action(state, self.difficulty), None))
            except Exception as exc:  # surfaced in the UI, not swallowed
                self._ai_queue.put((gid, None, exc))

        threading.Thread(target=work, daemon=True).start()
        self.after(50, self._poll_ai)

    def _poll_ai(self):
        try:
            gid, res, err = self._ai_queue.get_nowait()
        except queue.Empty:
            self.after(50, self._poll_ai)
            return
        if gid != self._game_id or not self.winfo_exists():
            return  # result from a game that was reset
        self.thinking = False
        if err is not None:
            self.panel.message(f"AI error: {err}", error=True)
            self._refresh_board_only()
            return
        action, result = res
        try:
            self.state = engine.apply_action(self.state, action)
        except ValueError as exc:
            self.panel.message(f"AI returned an illegal action {action}: {exc}", error=True)
            self._refresh_board_only()
            return
        self.last_action = action
        self.panel.message(self._describe(action, self.state))
        if hasattr(result, "nodes"):
            self.panel.stats(f"AI depth {result.completed_depth} · nodes {result.nodes}\n"
                             f"cutoffs {result.cutoffs} · {result.elapsed_seconds:.2f}s")
        self._refresh()

    def _refresh_board_only(self):
        self.panel.update_view(self.state, self.mode_text)
        self.board.show(self.state, [], False, self.last_action)

    # ------------------------------------------------------------ callbacks
    def _cell_clicked(self, r, c):
        self._submit(("MOVE", r, c))

    def _wall_clicked(self, o, r, c):
        self._submit(("WALL", o, r, c))

    def _hovered(self, target):
        if target and target[0] == "WALL" and target not in self.legal:
            self.panel.message("Wall not allowed here.", error=True)

    def _back(self):
        self._game_id += 1
        self.on_menu()
