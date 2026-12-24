"""Screens: main menu (2P/4P, difficulty, custom board/walls, load) and game screen."""
from __future__ import annotations

import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox

from core.constants import (
    BOARD_SIZE,
    DEFAULT_WALLS_BY_PLAYERS,
    DIFFICULTIES,
    MAX_WALLS_PER_PLAYER,
    MIN_WALLS_PER_PLAYER,
    SUPPORTED_BOARD_SIZES,
)
from ui import engine_adapter as engine
from ui.board import BoardView, COLORS
from ui.controls import FG, MUTED, PANEL_BG, ControlPanel, styled_button


class MenuScreen(tk.Frame):
    """Lets the user configure mode (2P/4P, Human/AI), difficulty, custom board/walls, or load."""

    def __init__(self, master, on_start, on_load=None):
        super().__init__(master, bg=COLORS["bg"])
        self.on_start = on_start
        self.on_load = on_load

        self.mode = tk.StringVar(value="hvc")
        self.difficulty = tk.StringVar(value="medium")
        self.human_side = tk.IntVar(value=0)
        self.board_size = tk.IntVar(value=BOARD_SIZE)
        self.walls_per_player = tk.IntVar(value=DEFAULT_WALLS_BY_PLAYERS[2])
        self._last_num_players = 2

        box = tk.Frame(self, bg=PANEL_BG, padx=36, pady=20)
        box.place(relx=0.5, rely=0.5, anchor="center")
        tk.Label(box, text="QUORIDOR", bg=PANEL_BG, fg=FG, font=("Segoe UI", 26, "bold")).pack()
        tk.Label(
            box, text="CSE472s · Classical AI", bg=PANEL_BG, fg=MUTED, font=("Segoe UI", 9)
        ).pack(pady=(0, 10))

        self._section(box, "Game mode")
        modes_grid = tk.Frame(box, bg=PANEL_BG)
        modes_grid.pack(fill="x")
        mode_opts = (
            ("hvh", "Human vs Human (2P)", 0, 0),
            ("hvc", "Human vs Computer (2P)", 0, 1),
            ("4p_human", "4-Player Local (4 Humans)", 1, 0),
            ("4p_ai", "4-Player vs AI (1H + 3AI)", 1, 1),
        )
        for val, txt, r, c in mode_opts:
            rb = tk.Radiobutton(
                modes_grid,
                text=txt,
                variable=self.mode,
                value=val,
                bg=PANEL_BG,
                fg=FG,
                selectcolor="#1e2a38",
                activebackground=PANEL_BG,
                activeforeground=FG,
                font=("Segoe UI", 9),
                cursor="hand2",
            )
            rb.grid(row=r, column=c, sticky="w", padx=(0, 14), pady=1)

        self.ai_frame = tk.Frame(box, bg=PANEL_BG)
        self.ai_frame.pack(fill="x")
        self._section(self.ai_frame, "AI Difficulty")
        row = tk.Frame(self.ai_frame, bg=PANEL_BG)
        row.pack(anchor="w")
        for d in DIFFICULTIES:
            self._radio(row, d.capitalize(), self.difficulty, d, side="left")

        self.side_frame = tk.Frame(box, bg=PANEL_BG)
        self.side_frame.pack(fill="x")
        self._section(self.side_frame, "You play as")
        row2 = tk.Frame(self.side_frame, bg=PANEL_BG)
        row2.pack(anchor="w")
        self._radio(row2, "Player 0 (moves first)", self.human_side, 0, side="left")
        self._radio(row2, "Player 1", self.human_side, 1, side="left")

        # Bonus: Custom board size & wall count selectors
        self._section(box, "Board size & walls per player")
        custom_row = tk.Frame(box, bg=PANEL_BG)
        custom_row.pack(fill="x", pady=(2, 0))
        for sz in SUPPORTED_BOARD_SIZES:
            self._radio(custom_row, f"{sz}×{sz}", self.board_size, sz, side="left")

        wall_row = tk.Frame(box, bg=PANEL_BG)
        wall_row.pack(anchor="w", pady=(6, 0))
        tk.Label(
            wall_row, text="Walls per player (0–20):", bg=PANEL_BG, fg=FG, font=("Segoe UI", 9)
        ).pack(side="left", padx=(0, 8))
        self.wall_spin = tk.Spinbox(
            wall_row,
            from_=MIN_WALLS_PER_PLAYER,
            to=MAX_WALLS_PER_PLAYER,
            textvariable=self.walls_per_player,
            width=5,
            font=("Segoe UI", 10, "bold"),
            bg="#1e2a38",
            fg=FG,
            insertbackground=FG,
            buttonbackground="#3c5a78",
            relief="flat",
        )
        self.wall_spin.pack(side="left")

        btn_row = tk.Frame(box, bg=PANEL_BG)
        btn_row.pack(fill="x", pady=(16, 4))
        styled_button(btn_row, "Start game", self._start, pady=7, font_size=10).pack(
            side="left", fill="x", expand=True, padx=(0, 4 if self.on_load else 0)
        )
        if self.on_load is not None:
            styled_button(
                btn_row,
                "Load saved game…",
                self._load_dialog,
                accent="#2f6f7e",
                pady=7,
                font_size=10,
            ).pack(side="left", fill="x", expand=True, padx=(4, 0))

        tk.Label(
            box,
            text=f"Engine: {engine.ENGINE_SOURCE}   ·   AI: {engine.AI_SOURCE}",
            bg=PANEL_BG,
            fg=MUTED,
            font=("Segoe UI", 8),
        ).pack(pady=(6, 0))

        self.mode.trace_add("write", lambda *_: self._toggle_mode_options())
        self._toggle_mode_options()

    def _section(self, master, text):
        tk.Label(
            master, text=text, bg=PANEL_BG, fg=MUTED, font=("Segoe UI", 8, "bold")
        ).pack(anchor="w", pady=(8, 2))

    def _radio(self, master, text, var, value, side=None):
        rb = tk.Radiobutton(
            master,
            text=text,
            variable=var,
            value=value,
            bg=PANEL_BG,
            fg=FG,
            selectcolor="#1e2a38",
            activebackground=PANEL_BG,
            activeforeground=FG,
            font=("Segoe UI", 9),
            cursor="hand2",
        )
        rb.pack(side=side, anchor="w", padx=(0, 10))

    @staticmethod
    def _set_frame_state(frame, enabled: bool) -> None:
        st = "normal" if enabled else "disabled"
        for w in frame.winfo_children():
            for child in [w, *w.winfo_children()]:
                try:
                    child.config(state=st)
                except tk.TclError:
                    pass

    def _toggle_mode_options(self):
        mode = self.mode.get()
        uses_ai = mode in ("hvc", "4p_ai")
        self._set_frame_state(self.ai_frame, uses_ai)
        self._set_frame_state(self.side_frame, mode == "hvc")

        # Auto-switch default wall count when switching between 2P (10) and 4P (5)
        num_players = 4 if mode.startswith("4p") else 2
        if num_players != self._last_num_players:
            try:
                cur_walls = int(self.walls_per_player.get())
            except (tk.TclError, ValueError):
                cur_walls = DEFAULT_WALLS_BY_PLAYERS[self._last_num_players]
            if cur_walls == DEFAULT_WALLS_BY_PLAYERS[self._last_num_players]:
                self.walls_per_player.set(DEFAULT_WALLS_BY_PLAYERS[num_players])
            self._last_num_players = num_players

    def _start(self):
        try:
            walls = int(self.walls_per_player.get())
        except (tk.TclError, ValueError):
            messagebox.showerror("Invalid wall count", "Walls per player must be an integer 0–20.", parent=self)
            return
        if not (MIN_WALLS_PER_PLAYER <= walls <= MAX_WALLS_PER_PLAYER):
            messagebox.showerror("Invalid wall count", "Walls per player must be between 0 and 20.", parent=self)
            return
        self.on_start(
            self.mode.get(),
            self.difficulty.get(),
            self.human_side.get(),
            self.board_size.get(),
            walls,
        )

    def _load_dialog(self):
        path = filedialog.askopenfilename(
            parent=self,
            title="Load Saved Quoridor Game",
            filetypes=[("Quoridor Save Files", "*.json"), ("All Files", "*.*")],
        )
        if not path:
            return
        try:
            saved = engine.load_game(path)
        except ValueError as exc:
            messagebox.showerror("Could not load game", str(exc), parent=self)
            return
        self.on_load(saved)


class GameScreen(tk.Frame):
    """Displays the board, routes clicks to the Engine API, runs AI turns, Undo/Redo, Save/Load."""

    def __init__(
        self,
        master,
        mode,
        difficulty,
        human_side,
        on_menu,
        board_size=BOARD_SIZE,
        walls_per_player=None,
        saved_game=None,
        on_load_saved=None,
    ):
        super().__init__(master, bg=COLORS["bg"])
        self.on_menu = on_menu
        self.on_load_saved = on_load_saved

        if saved_game is not None:
            self.mode = saved_game.mode
            self.difficulty = saved_game.difficulty
            self.board_size = saved_game.state.board_size
            self.num_players = saved_game.state.num_players
            self.human_players = set(saved_game.human_players)
            self.human_side = min(self.human_players) if self.human_players else 0
            self.walls_per_player = (
                saved_game.undo_entries[0].state.walls_left[0]
                if saved_game.undo_entries
                else DEFAULT_WALLS_BY_PLAYERS[self.num_players]
            )
        else:
            self.mode = mode
            self.difficulty = difficulty
            self.board_size = board_size
            self.num_players = 4 if mode.startswith("4p") else 2
            self.walls_per_player = (
                DEFAULT_WALLS_BY_PLAYERS[self.num_players]
                if walls_per_player is None
                else walls_per_player
            )
            self.human_side = human_side
            if mode == "hvh":
                self.human_players = {0, 1}
            elif mode == "hvc":
                self.human_players = {human_side}
            elif mode == "4p_human":
                self.human_players = {0, 1, 2, 3}
            elif mode == "4p_ai":
                self.human_players = {0}
            else:
                self.human_players = {0, 1}

        names, self.mode_text = self._build_labels()

        self.board = BoardView(self, self._cell_clicked, self._wall_clicked, self._hovered)
        self.board.pack(side="left", padx=16, pady=16)
        self.panel = ControlPanel(
            self,
            names,
            on_reset=self.reset,
            on_menu=self._back,
            on_rotate=self.rotate,
            on_undo=self.undo,
            on_redo=self.redo,
            on_save=self._save_dialog,
            on_load=self._load_dialog,
        )
        self.panel.pack(side="right", fill="y", padx=(0, 16), pady=16)
        self.panel.set_orientation(self.board.preferred_orientation)

        self._ai_queue: queue.Queue = queue.Queue()
        self._game_id = 0
        self.thinking = False
        self.history = None

        if saved_game is not None:
            self._apply_saved_game(saved_game)
        else:
            self.reset()

    def _build_labels(self):
        sz_tag = f"{self.board_size}×{self.board_size}"
        if self.mode == "hvc":
            names = ["You", f"Computer ({self.difficulty})"]
            if self.human_side == 1:
                names.reverse()
            mode_text = f"Human vs AI ({self.difficulty.capitalize()}) · {sz_tag}"
        elif self.mode == "hvh":
            names = ["Player 0", "Player 1"]
            mode_text = f"Human vs Human (2P) · {sz_tag}"
        elif self.mode == "4p_ai":
            names = [
                "You" if p in self.human_players else f"AI ({self.difficulty})"
                for p in range(4)
            ]
            mode_text = f"4-Player vs AI ({self.difficulty.capitalize()}) · {sz_tag}"
        else:
            names = [f"Player {p}" for p in range(self.num_players)]
            mode_text = f"4-Player Local · {sz_tag}"
        return [f"{n} [P{i}]" for i, n in enumerate(names)], mode_text

    # ------------------------------------------------------------ game flow
    def reset(self):
        self._game_id += 1  # invalidates any AI search still running
        self.state = engine.new_game(
            num_players=self.num_players,
            board_size=self.board_size,
            walls_per_player=self.walls_per_player,
        )
        self.last_action = None
        self.thinking = False
        if engine.GameHistory is not None:
            self.history = engine.GameHistory(self.state)
        self.panel.message("New game started.")
        self.panel.stats("")
        self._refresh()

    def _apply_saved_game(self, saved):
        self._game_id += 1
        self.state = saved.state
        self.last_action = saved.last_action
        self.thinking = False
        if engine.GameHistory is not None:
            self.history = engine.GameHistory(
                saved.state,
                last_action=saved.last_action,
                undo_entries=saved.undo_entries,
                redo_entries=saved.redo_entries,
            )
        self.panel.message("Saved game loaded.")
        self.panel.stats("")
        self._refresh()

    def rotate(self, event=None):
        self.panel.set_orientation(self.board.toggle_orientation())

    def _is_human_turn(self, state=None):
        st = self.state if state is None else state
        return st.current_player in self.human_players

    def _uses_ai(self) -> bool:
        return len(self.human_players) < self.num_players

    def _sync_history_buttons(self):
        if self.history is None:
            self.panel.set_history_controls(False, False)
        else:
            self.panel.set_history_controls(self.history.can_undo, self.history.can_redo)

    def _refresh(self, trigger_ai: bool = True):
        over = engine.is_terminal(self.state)
        legal = [] if over else engine.get_legal_actions(self.state)
        self.legal = set(legal)
        interactive = not over and self._is_human_turn() and not self.thinking
        self.board.show(self.state, legal if interactive else [], interactive, self.last_action)
        self.panel.update_view(self.state, self.mode_text, self.thinking)
        self._sync_history_buttons()
        if over:
            self._announce_winner()
        elif trigger_ai and not self._is_human_turn() and not self.thinking:
            self._start_ai()

    # ------------------------------------------------------------ undo / redo
    def undo(self, event=None) -> bool:
        """Undo the previous move (or back to the previous human turn in AI modes)."""
        if self.history is None or not self.history.can_undo:
            self.panel.message("Nothing to undo.", error=True)
            return False

        # Cancel any in-flight AI search cleanly
        self._game_id += 1
        self.thinking = False

        if self._uses_ai():
            # Step back at least 1 ply until we land on a human turn (or initial state)
            entry = self.history.undo(1)
            while self.history.can_undo and not self._is_human_turn(entry.state):
                entry = self.history.undo(1)
        else:
            entry = self.history.undo(1)

        self.state = entry.state
        self.last_action = entry.last_action
        self.panel.message("Undid move.")
        self.panel.stats("")
        self._refresh(trigger_ai=not self._is_human_turn())
        return True

    def redo(self, event=None) -> bool:
        """Redo a previously undone move (or forward to the next human turn in AI modes)."""
        if self.history is None or not self.history.can_redo:
            self.panel.message("Nothing to redo.", error=True)
            return False

        self._game_id += 1
        self.thinking = False

        if self._uses_ai():
            entry = self.history.redo(1)
            while (
                self.history.can_redo
                and not engine.is_terminal(entry.state)
                and not self._is_human_turn(entry.state)
            ):
                entry = self.history.redo(1)
        else:
            entry = self.history.redo(1)

        self.state = entry.state
        self.last_action = entry.last_action
        self.panel.message("Redid move.")
        self.panel.stats("")
        self._refresh(trigger_ai=not self._is_human_turn())
        return True

    # ------------------------------------------------------------ save / load
    def save_to_file(self, path: str) -> None:
        """Save current match state, settings, and Undo/Redo stacks to JSON."""
        if engine.save_game is None:
            raise RuntimeError("Save/Load requires game.serialization.")
        engine.save_game(
            path,
            self.state,
            mode=self.mode,
            difficulty=self.difficulty,
            human_players=sorted(self.human_players),
            last_action=self.last_action,
            history=self.history,
        )
        self.panel.message("Game saved successfully.")

    def _save_dialog(self, event=None):
        if engine.save_game is None:
            self.panel.message("Save/Load unavailable in mock mode.", error=True)
            return
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Save Quoridor Game",
            defaultextension=".json",
            initialfile="quoridor_save.json",
            filetypes=[("Quoridor Save Files", "*.json"), ("All Files", "*.*")],
        )
        if not path:
            return
        try:
            self.save_to_file(path)
        except (OSError, ValueError) as exc:
            self.panel.message(f"Save failed: {exc}", error=True)

    def _load_dialog(self):
        if engine.load_game is None:
            self.panel.message("Save/Load unavailable in mock mode.", error=True)
            return
        path = filedialog.askopenfilename(
            parent=self,
            title="Load Saved Quoridor Game",
            filetypes=[("Quoridor Save Files", "*.json"), ("All Files", "*.*")],
        )
        if not path:
            return
        try:
            saved = engine.load_game(path)
        except ValueError as exc:
            self.panel.message(f"Load failed: {exc}", error=True)
            return
        if self.on_load_saved is not None:
            self._game_id += 1
            self.on_load_saved(saved)
        else:
            self._apply_saved_game(saved)

    # ------------------------------------------------------------ actions
    def _submit(self, action):
        """Only path by which a human action reaches the engine."""
        if action not in self.legal:
            self._explain_illegal(action)
            return
        try:
            prev_player = self.state.current_player
            self.state = engine.apply_action(self.state, action)
        except ValueError as exc:
            self.panel.message(f"Rejected by engine: {exc}", error=True)
            return
        self.last_action = action
        if self.history is not None:
            self.history.push(self.state, action)
        self.panel.message(self._describe(action, prev_player))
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
            msg = (
                "Illegal wall: it overlaps or crosses another wall, "
                "or would block a player's last path to the goal."
            )
        self.panel.message(msg, error=True)
        self.bell()

    @staticmethod
    def _describe(action, who: int):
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
        self._sync_history_buttons()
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
            return  # result from a game that was reset, undone, or exited
        self.thinking = False
        if err is not None:
            self.panel.message(f"AI error: {err}", error=True)
            self._refresh_board_only()
            return
        action, result = res
        prev_player = self.state.current_player
        try:
            self.state = engine.apply_action(self.state, action)
        except ValueError as exc:
            self.panel.message(f"AI returned an illegal action {action}: {exc}", error=True)
            self._refresh_board_only()
            return
        self.last_action = action
        if self.history is not None:
            self.history.push(self.state, action)
        self.panel.message(self._describe(action, prev_player))
        if hasattr(result, "nodes"):
            self.panel.stats(
                f"AI depth {result.completed_depth} · nodes {result.nodes}\n"
                f"cutoffs {result.cutoffs} · {result.elapsed_seconds:.2f}s"
            )
        self._refresh()

    def _refresh_board_only(self):
        self.panel.update_view(self.state, self.mode_text)
        self.board.show(self.state, [], False, self.last_action)
        self._sync_history_buttons()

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
