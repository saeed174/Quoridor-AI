# `ui/` — GUI & User Experience (Owner: Marcelino)

## Planned Files
- `board.py` — 9×9 board, pawns, walls, and legal-move highlighting
- `controls.py` — mouse controls for pawn movement and wall placement (`H`/`V`)
- `screens.py` — mode selection (Human vs Human, Human vs Computer) and AI difficulty selection (Easy / Medium / Hard)
- `main.py` — GUI application loop exposing `main()`

## Contract
- Never re-implement game rules; obtain legal actions from `game/rules.py::get_legal_actions` and AI moves from `ai/levels.py::choose_move`.
