"""
AI in Chess — backend
A small Flask API that keeps one live chess game in memory and can
calculate a move for the AI side using minimax search with alpha-beta
pruning and a simple positional evaluation function.
"""

from flask import Flask, request, jsonify
from flask_cors import CORS
import chess

app = Flask(__name__)
CORS(app)

board = chess.Board()

PIECE_VALUES = {
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 330,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 0,
}

PAWN_TABLE = [
    0,   0,   0,   0,   0,   0,   0,   0,
    50,  50,  50,  50,  50,  50,  50,  50,
    10,  10,  20,  30,  30,  20,  10,  10,
    5,   5,  10,  25,  25,  10,   5,   5,
    0,   0,   0,  20,  20,   0,   0,   0,
    5,  -5, -10,   0,   0, -10,  -5,   5,
    5,  10,  10, -20, -20,  10,  10,   5,
    0,   0,   0,   0,   0,   0,   0,   0,
]

KNIGHT_TABLE = [
    -50, -40, -30, -30, -30, -30, -40, -50,
    -40, -20,   0,   0,   0,   0, -20, -40,
    -30,   0,  10,  15,  15,  10,   0, -30,
    -30,   5,  15,  20,  20,  15,   5, -30,
    -30,   0,  15,  20,  20,  15,   0, -30,
    -30,   5,  10,  15,  15,  10,   5, -30,
    -40, -20,   0,   5,   5,   0, -20, -40,
    -50, -40, -30, -30, -30, -30, -40, -50,
]

BISHOP_TABLE = [
    -20, -10, -10, -10, -10, -10, -10, -20,
    -10,   0,   0,   0,   0,   0,   0, -10,
    -10,   0,   5,  10,  10,   5,   0, -10,
    -10,   5,   5,  10,  10,   5,   5, -10,
    -10,   0,  10,  10,  10,  10,   0, -10,
    -10,  10,  10,  10,  10,  10,  10, -10,
    -10,   5,   0,   0,   0,   0,   5, -10,
    -20, -10, -10, -10, -10, -10, -10, -20,
]

ROOK_TABLE = [
    0,   0,   0,   0,   0,   0,   0,   0,
    5,  10,  10,  10,  10,  10,  10,   5,
    -5,   0,   0,   0,   0,   0,   0,  -5,
    -5,   0,   0,   0,   0,   0,   0,  -5,
    -5,   0,   0,   0,   0,   0,   0,  -5,
    -5,   0,   0,   0,   0,   0,   0,  -5,
    -5,   0,   0,   0,   0,   0,   0,  -5,
    0,   0,   0,   5,   5,   0,   0,   0,
]

QUEEN_TABLE = [
    -20, -10, -10,  -5,  -5, -10, -10, -20,
    -10,   0,   0,   0,   0,   0,   0, -10,
    -10,   0,   5,   5,   5,   5,   0, -10,
    -5,   0,   5,   5,   5,   5,   0,  -5,
    0,   0,   5,   5,   5,   5,   0,  -5,
    -10,   5,   5,   5,   5,   5,   0, -10,
    -10,   0,   5,   0,   0,   0,   0, -10,
    -20, -10, -10,  -5,  -5, -10, -10, -20,
]

KING_TABLE = [
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -20, -30, -30, -40, -40, -30, -30, -20,
    -10, -20, -20, -20, -20, -20, -20, -10,
    20,  20,   0,   0,   0,   0,  20,  20,
    20,  30,  10,   0,   0,  10,  30,  20,
]

PIECE_SQUARE_TABLES = {
    chess.PAWN: PAWN_TABLE,
    chess.KNIGHT: KNIGHT_TABLE,
    chess.BISHOP: BISHOP_TABLE,
    chess.ROOK: ROOK_TABLE,
    chess.QUEEN: QUEEN_TABLE,
    chess.KING: KING_TABLE,
}


def evaluate_board(current_board):
    """Return a score in centipawns; positive favors White, negative favors Black."""
    if current_board.is_checkmate():
        return -99999 if current_board.turn == chess.WHITE else 99999
    if current_board.is_stalemate() or current_board.is_insufficient_material():
        return 0

    score = 0
    for square in chess.SQUARES:
        piece = current_board.piece_at(square)
        if piece is None:
            continue

        value = PIECE_VALUES[piece.piece_type]
        table = PIECE_SQUARE_TABLES[piece.piece_type]

        if piece.color == chess.WHITE:
            position_bonus = table[square]
            score += value + position_bonus
        else:
            mirrored_square = chess.square_mirror(square)
            position_bonus = table[mirrored_square]
            score -= value + position_bonus

    return score


def minimax(current_board, depth, alpha, beta, maximizing):
    """Alpha-beta minimax. Returns (best_score, best_move)."""
    if depth == 0 or current_board.is_game_over():
        return evaluate_board(current_board), None

    best_move = None
    legal_moves = list(current_board.legal_moves)

    if maximizing:
        max_eval = float("-inf")
        for move in legal_moves:
            current_board.push(move)
            eval_score, _ = minimax(current_board, depth - 1, alpha, beta, False)
            current_board.pop()

            if eval_score > max_eval:
                max_eval = eval_score
                best_move = move

            alpha = max(alpha, eval_score)
            if beta <= alpha:
                break
        return max_eval, best_move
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


@app.route("/api/board", methods=["GET"])
def get_board():
    return jsonify(board_state())


@app.route("/api/reset", methods=["POST"])
def reset():
    global board
    board = chess.Board()
    return jsonify(board_state())


@app.route("/api/move", methods=["POST"])
def make_move():
    data = request.get_json(silent=True) or {}
    uci = data.get("move", "")

    try:
        move = chess.Move.from_uci(uci)
    except ValueError:
        return jsonify({"error": "Invalid move format"}), 400

    if move not in board.legal_moves:
        return jsonify({"error": "Illegal move"}), 400

    board.push(move)
    return jsonify(board_state())


@app.route("/api/ai-move", methods=["POST"])
def ai_move():
    if board.is_game_over():
        return jsonify(board_state())

    data = request.get_json(silent=True) or {}
    depth = data.get("depth", 3)

    maximizing = board.turn == chess.WHITE
    _, best_move = minimax(board, depth, float("-inf"), float("inf"), maximizing)

    if best_move is not None:
        board.push(best_move)

    return jsonify(board_state())


if __name__ == "__main__":
    app.run(debug=True, port=5000)
