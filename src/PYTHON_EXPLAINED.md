# Python Backend Explained — `backend/app.py`

This file is a Flask API with one chess game living in server memory.
It uses the `python-chess` library for rules/legality (so we never
have to reimplement how a knight moves or what "check" means), and
implements the AI ourselves with **minimax + alpha-beta pruning** over
a **piece-square-table evaluation function**.

---

## Imports and setup

```python
from flask import Flask, request, jsonify
from flask_cors import CORS
import chess
```
- `Flask` is the web framework that turns Python functions into HTTP routes.
- `request` lets a route function read the incoming JSON body.
- `jsonify` converts a Python dict into a proper JSON HTTP response.
- `flask_cors.CORS` allows the React dev server (a different port, `3000`) to call this API (`5000`) without the browser blocking it as cross-origin.
- `chess` is the `python-chess` library: it gives us `Board`, `Move`, legality checking, FEN parsing/exporting, and check/checkmate detection.

```python
app = Flask(__name__)
CORS(app)
```
- Creates the Flask application object, `app`, which the rest of the file registers routes on.
- Wraps it with CORS so all routes accept cross-origin requests.

```python
board = chess.Board()
```
- A single global `chess.Board` instance representing the one game this server is currently tracking. `chess.Board()` with no arguments starts from the normal starting position.

---

## Evaluation constants

```python
PIECE_VALUES = {
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 330,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 0,
}
```
- Standard "centipawn" values (pawn = 100 units = "1 pawn") used by most simple chess engines. The king gets `0` because it can never be captured/traded — its safety is handled separately by the king's own position table, not by material value.

```python
PAWN_TABLE = [ ... 64 numbers ... ]
KNIGHT_TABLE = [ ... ]
BISHOP_TABLE = [ ... ]
ROOK_TABLE = [ ... ]
QUEEN_TABLE = [ ... ]
KING_TABLE = [ ... ]
```
- Each of these is a **piece-square table**: 64 numbers, one per board square (index `0` = a1, index `7` = h1, index `63` = h8, matching `python-chess`'s square numbering). The number is a bonus/penalty added to that piece's raw value depending on *where* it sits.
- These are well-known, hand-tuned constants (not derived — every simple chess engine uses tables shaped like these), so instead of walking through each of the 384 individual numbers, here's what the shapes encode:
  - **Pawn table**: rewards pawns for advancing (higher values on higher rows) and for controlling the center on the 4th/5th ranks.
  - **Knight table**: high in the center, very negative in the corners — encodes "a knight on the rim is dim."
  - **Bishop table**: mild bonus for central diagonals, penalty for being boxed in on the back rank.
  - **Rook table**: small bonus for open central files and the 7th rank.
  - **Queen table**: gentle preference for the center, avoids extremes.
  - **King table**: strongly rewards staying on the back rank behind pawns (safety) early on — this simple version doesn't yet distinguish "endgame king activity" from "opening king safety."

```python
PIECE_SQUARE_TABLES = {
    chess.PAWN: PAWN_TABLE,
    chess.KNIGHT: KNIGHT_TABLE,
    chess.BISHOP: BISHOP_TABLE,
    chess.ROOK: ROOK_TABLE,
    chess.QUEEN: QUEEN_TABLE,
    chess.KING: KING_TABLE,
}
```
- A lookup dictionary so `evaluate_board` can grab `PIECE_SQUARE_TABLES[piece.piece_type]` instead of a chain of `if/elif`.

---

## `evaluate_board`

```python
def evaluate_board(current_board):
    """Return a score in centipawns; positive favors White, negative favors Black."""
```
- Takes a `chess.Board` and returns a single number: how good the position is. By convention here, positive = good for White, negative = good for Black — this is what lets one `minimax` function serve both sides.

```python
    if current_board.is_checkmate():
        return -99999 if current_board.turn == chess.WHITE else 99999
```
- If the position is checkmate, the side **whose turn it is** is the side that got mated (they have no legal move to escape check). So if it's White's turn and it's checkmate, White lost — return a huge negative number. Vice versa for Black. `99999` is just "much bigger than any realistic material/positional score" so checkmate always outweighs everything else.

```python
    if current_board.is_stalemate() or current_board.is_insufficient_material():
        return 0
```
- Both are draws, so the score is neutral (`0`) regardless of material on the board.

```python
    score = 0
    for square in chess.SQUARES:
        piece = current_board.piece_at(square)
        if piece is None:
            continue
```
- `chess.SQUARES` is all 64 square indices. For each one, ask the board what piece (if any) sits there. Empty squares contribute nothing, so `continue` to the next square.

```python
        value = PIECE_VALUES[piece.piece_type]
        table = PIECE_SQUARE_TABLES[piece.piece_type]
```
- Look up this piece's base material value and its positional table.

```python
        if piece.color == chess.WHITE:
            position_bonus = table[square]
            score += value + position_bonus
        else:
            mirrored_square = chess.square_mirror(square)
            position_bonus = table[mirrored_square]
            score -= value + position_bonus
```
- The tables above are written from White's perspective (row 0 = White's back rank). For a Black piece, we look up the **vertically mirrored** square (`chess.square_mirror` flips rank 1↔8, 2↔7, etc.) so the same table can score, say, "a Black knight on d5" the same way it would score "a White knight on d4."
- White pieces **add** to the score; Black pieces **subtract**, which is what makes the final number positive-for-White / negative-for-Black.

```python
    return score
```
- After summing every piece's contribution, return the total.

---

## `minimax`

```python
def minimax(current_board, depth, alpha, beta, maximizing):
    """Alpha-beta minimax. Returns (best_score, best_move)."""
```
- The recursive search. `depth` counts how many more plies (half-moves) to look ahead. `alpha` and `beta` are the alpha-beta pruning bounds. `maximizing` is `True` when it's the side trying to make the score bigger (White) is to move, `False` when it's Black's turn (trying to make it smaller).

```python
    if depth == 0 or current_board.is_game_over():
        return evaluate_board(current_board), None
```
- Base case: we've either searched as deep as asked, or the game already ended (checkmate/stalemate/draw) on this branch. Score the position as-is and return no move (there's nothing further to pick).

```python
    best_move = None
    legal_moves = list(current_board.legal_moves)
```
- Ask `python-chess` for every legal move from the current position (it already excludes moves that would leave your own king in check, so we never have to check that ourselves).

```python
    if maximizing:
        max_eval = float("-inf")
        for move in legal_moves:
            current_board.push(move)
            eval_score, _ = minimax(current_board, depth - 1, alpha, beta, False)
            current_board.pop()
```
- If it's the maximizing side's turn: start assuming the worst (`-inf`), then try each legal move. `push(move)` plays it on the actual board object (mutating it in place — this is why this function is only safe single-threaded), recurse one ply shallower with the *other* side maximizing, then `pop()` undoes the move so the board is back to how it was before trying the next candidate.

```python
            if eval_score > max_eval:
                max_eval = eval_score
                best_move = move

            alpha = max(alpha, eval_score)
            if beta <= alpha:
                break
        return max_eval, best_move
```
- Keep whichever move produced the highest score seen so far. Update `alpha` (the best score the maximizer can guarantee). If `beta <= alpha`, the minimizer up the call stack would never let this branch be reached anyway (they have a better option already) — so `break` out of the loop early. That's the "pruning" in alpha-beta: it skips exploring moves that can't change the final decision.

```python
    else:
        min_eval = float("inf")
        for move in legal_moves:
            current_board.push(move)
            eval_score, _ = minimax(current_board, depth - 1, alpha, beta, True)
            current_board.pop()

            if eval_score < min_eval:
                min_eval = eval_score
                best_move = move

            beta = min(beta, eval_score)
            if beta <= alpha:
                break
        return min_eval, best_move
```
- The mirror image of the block above, for when the minimizing side (Black) is choosing: it wants the *lowest* score, tracks `min_eval`/`beta` instead, and prunes the same way.

---

## `board_state`

```python
def board_state():
    """Serialize the current game to plain JSON-friendly data."""
    return {
        "fen": board.fen(),
        "turn": "white" if board.turn == chess.WHITE else "black",
        "legal_moves": [move.uci() for move in board.legal_moves],
        "is_check": board.is_check(),
        "is_checkmate": board.is_checkmate(),
        "is_stalemate": board.is_stalemate(),
        "is_game_over": board.is_game_over(),
    }
```
- One helper used by every route to turn the global `board` into a plain dictionary the frontend can consume:
  - `fen`: the standard FEN string encoding the full position (piece placement, whose turn, castling rights, etc.) — the React side rebuilds the visual board from this.
  - `turn`: a friendly string instead of `python-chess`'s boolean.
  - `legal_moves`: every legal move in UCI form (e.g. `"e2e4"`), so the frontend can check "is the move the user is attempting actually legal" without needing its own chess rules engine.
  - `is_check` / `is_checkmate` / `is_stalemate` / `is_game_over`: booleans the UI uses to display status text and to stop accepting further moves once the game has ended.

---

## Routes

```python
@app.route("/api/board", methods=["GET"])
def get_board():
    return jsonify(board_state())
```
- `GET /api/board`: returns the current state. Called once when the React app first loads.

```python
@app.route("/api/reset", methods=["POST"])
def reset():
    global board
    board = chess.Board()
    return jsonify(board_state())
```
- `POST /api/reset`: replaces the global `board` with a brand-new starting position (the `global` keyword is required because we're *reassigning* the module-level name, not just mutating it). Used by the "New Game" button.

```python
@app.route("/api/move", methods=["POST"])
def make_move():
    data = request.get_json(silent=True) or {}
    uci = data.get("move", "")
```
- `POST /api/move`: reads the JSON body sent by the frontend. `silent=True` means a malformed/missing body returns `None` instead of raising, and `or {}` falls back to an empty dict so `.get("move", "")` never errors. `uci` is expected to look like `"e2e4"`.

```python
    try:
        move = chess.Move.from_uci(uci)
    except ValueError:
        return jsonify({"error": "Invalid move format"}), 400
```
- Try to parse the string into a `chess.Move`. If it's not valid UCI notation at all (wrong length, bad characters), `python-chess` raises `ValueError`, which we turn into a `400 Bad Request` with an error message instead of letting the server crash.

```python
    if move not in board.legal_moves:
        return jsonify({"error": "Illegal move"}), 400
```
- Even a well-formed move might not be legal right now (e.g. it's pinned, or it's not that piece's turn). `board.legal_moves` is checked directly rather than trusting the client.

```python
    board.push(move)
    return jsonify(board_state())
```
- If it passed both checks, actually play it on the global board, then return the fresh state.

```python
@app.route("/api/ai-move", methods=["POST"])
def ai_move():
    if board.is_game_over():
        return jsonify(board_state())
```
- `POST /api/ai-move`: if the game already ended, there's nothing to calculate — just return the current (final) state.

```python
    data = request.get_json(silent=True) or {}
    depth = data.get("depth", 3)
```
- Reads an optional `depth` from the request body, defaulting to `3` plies if the frontend doesn't specify one. Higher depth = stronger but slower play (search time grows roughly exponentially with depth).

```python
    maximizing = board.turn == chess.WHITE
    _, best_move = minimax(board, depth, float("-inf"), float("inf"), maximizing)
```
- Whoever's turn it actually is drives whether `minimax` is maximizing or minimizing. Alpha and beta start at negative/positive infinity (no bound yet). We only need the `best_move` from the returned tuple, so the score is discarded into `_`.

```python
    if best_move is not None:
        board.push(best_move)

    return jsonify(board_state())
```
- Play the move the search found (it will only be `None` if there were zero legal moves, which `is_game_over()` above already ruled out), and return the new state.

```python
if __name__ == "__main__":
    app.run(debug=True, port=5000)
```
- Only runs the built-in dev server when this file is executed directly (`python app.py`), not when it's imported elsewhere. `debug=True` gives auto-reload and readable tracebacks during development. `port=5000` matches `API_BASE` on the frontend.
