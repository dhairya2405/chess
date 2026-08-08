import React, { useState, useEffect, useCallback } from "react";
import "./App.css";

const API_BASE = "http://localhost:5000/api";

const UNICODE_PIECES = {
  P: "♙", N: "♘", B: "♗", R: "♖", Q: "♕", K: "♔",
  p: "♟", n: "♞", b: "♝", r: "♜", q: "♛", k: "♚",
};

function fenToBoard(fen) {
  const rows = fen.split(" ")[0].split("/");
  const boardMatrix = [];

  for (const row of rows) {
    const boardRow = [];
    for (const char of row) {
      if (/\d/.test(char)) {
        for (let i = 0; i < parseInt(char, 10); i++) {
          boardRow.push(null);
        }
      } else {
        boardRow.push(char);
      }
    }
    boardMatrix.push(boardRow);
  }

  return boardMatrix;
}

function squareName(row, col) {
  const files = "abcdefgh";
  const rank = 8 - row;
  return `${files[col]}${rank}`;
}

export default function App() {
  const [gameState, setGameState] = useState(null);
  const [selectedSquare, setSelectedSquare] = useState(null);
  const [legalTargets, setLegalTargets] = useState([]);
  const [thinking, setThinking] = useState(false);
  const [error, setError] = useState(null);

  const fetchBoard = useCallback(async () => {
    const res = await fetch(`${API_BASE}/board`);
    const data = await res.json();
    setGameState(data);
  }, []);

  useEffect(() => {
    fetchBoard();
  }, [fetchBoard]);

  const requestAiMove = useCallback(async () => {
    setThinking(true);
    try {
      const res = await fetch(`${API_BASE}/ai-move`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ depth: 3 }),
      });
      const data = await res.json();
      setGameState(data);
    } finally {
      setThinking(false);
    }
  }, []);

  const handleSquareClick = async (row, col) => {
    if (!gameState || gameState.is_game_over || thinking) return;

    const clicked = squareName(row, col);

    if (selectedSquare === null) {
      const boardMatrix = fenToBoard(gameState.fen);
      const hasPiece = boardMatrix[row][col];
      if (!hasPiece) return;

      const targets = gameState.legal_moves
        .filter((move) => move.startsWith(clicked))
        .map((move) => move.slice(2, 4));

      setSelectedSquare(clicked);
      setLegalTargets(targets);
      return;
    }

    const uci = `${selectedSquare}${clicked}`;
    const promotionUci = `${uci}q`;
    const moveToSend = gameState.legal_moves.includes(uci)
      ? uci
      : gameState.legal_moves.includes(promotionUci)
      ? promotionUci
      : null;

    setSelectedSquare(null);
    setLegalTargets([]);

    if (!moveToSend) return;

    setError(null);
    const res = await fetch(`${API_BASE}/move`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ move: moveToSend }),
    });
    const data = await res.json();

    if (data.error) {
      setError(data.error);
      return;
    }

    setGameState(data);
    if (!data.is_game_over) {
      requestAiMove();
    }
  };

  const handleReset = async () => {
    const res = await fetch(`${API_BASE}/reset`, { method: "POST" });
    const data = await res.json();
    setGameState(data);
    setSelectedSquare(null);
    setLegalTargets([]);
    setError(null);
  };

  if (!gameState) {
    return <div className="loading">Loading board…</div>;
  }

  const boardMatrix = fenToBoard(gameState.fen);

  return (
    <div className="app">
      <header className="app-header">
        <h1>AI in Chess</h1>
        <p className="status">
          {gameState.is_checkmate
            ? `Checkmate — ${gameState.turn === "white" ? "Black" : "White"} wins`
            : gameState.is_stalemate
            ? "Stalemate"
            : gameState.is_check
            ? `${gameState.turn} is in check`
            : `${gameState.turn} to move`}
          {thinking && " · AI is thinking…"}
        </p>
      </header>

      <div className="board">
        {boardMatrix.map((rowArr, row) =>
          rowArr.map((cell, col) => {
            const name = squareName(row, col);
            const isDark = (row + col) % 2 === 1;
            const isSelected = selectedSquare === name;
            const isTarget = legalTargets.includes(name);

            return (
              <div
                key={name}
                className={`square ${isDark ? "dark" : "light"} ${
                  isSelected ? "selected" : ""
                } ${isTarget ? "target" : ""}`}
                onClick={() => handleSquareClick(row, col)}
              >
                {cell && <span className="piece">{UNICODE_PIECES[cell]}</span>}
              </div>
            );
          })
        )}
      </div>

      {error && <p className="error">{error}</p>}

      <button className="reset-button" onClick={handleReset}>
        New Game
      </button>
    </div>
  );
}
