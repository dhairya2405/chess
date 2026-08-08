# React Frontend Explained — `frontend/src/App.jsx`

This component owns no chess rules itself — it only renders whatever
FEN the backend sends, and asks the backend "is this move legal?" by
checking the `legal_moves` list it already returned. All the actual
chess logic (legality, check, checkmate) lives in Python.

---

## Imports and constants

```jsx
import React, { useState, useEffect, useCallback } from "react";
import "./App.css";
```
- `React` is required for JSX to compile down to `React.createElement` calls.
- `useState` holds values that change over time and re-render the component when they do.
- `useEffect` runs a side effect (like a network call) after render.
- `useCallback` memoizes a function so it isn't recreated on every render — needed here because these functions are used inside `useEffect`'s dependency array.
- `./App.css` is imported purely for its side effect of injecting styles.

```jsx
const API_BASE = "http://localhost:5000/api";
```
- The base URL for every backend call. Centralized here so it's a one-line change if the backend moves (e.g. to a deployed URL).

```jsx
const UNICODE_PIECES = {
  P: "♙", N: "♘", B: "♗", R: "♖", Q: "♕", K: "♔",
  p: "♟", n: "♞", b: "♝", r: "♜", q: "♛", k: "♚",
};
```
- Maps FEN's piece letters to the Unicode chess glyphs used to render them. FEN uses **uppercase for White**, **lowercase for Black** — which is exactly why this object needs both cases as separate keys, each pointing at a visually distinct (filled vs. outline) glyph.

---

## `fenToBoard`

```jsx
function fenToBoard(fen) {
  const rows = fen.split(" ")[0].split("/");
  const boardMatrix = [];
```
- A FEN string looks like `"rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"`. Splitting on spaces and taking index `0` isolates just the piece-placement field (the rest describes turn, castling rights, etc., which this function doesn't need). Splitting that on `/` gives 8 strings, one per rank, from rank 8 down to rank 1.

```jsx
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
```
- FEN packs consecutive empty squares as a single digit (e.g. `"8"` means "8 empty squares in a row"). For each character in a rank string: if it's a digit, push that many `null`s (empty squares); otherwise it's a piece letter, so push it directly. The result is an 8×8 array of arrays where each cell is either a piece letter or `null`.

---

## `squareName`

```jsx
function squareName(row, col) {
  const files = "abcdefgh";
  const rank = 8 - row;
  return `${files[col]}${rank}`;
}
```
- Converts a `(row, col)` grid position (row `0` = top of the screen = rank 8) into standard algebraic notation like `"e4"`. `col` indexes directly into `"abcdefgh"` since column 0 is the a-file; `rank = 8 - row` flips the screen's top-to-bottom order into chess's bottom-to-top rank numbering.

---

## Component state

```jsx
export default function App() {
  const [gameState, setGameState] = useState(null);
  const [selectedSquare, setSelectedSquare] = useState(null);
  const [legalTargets, setLegalTargets] = useState([]);
  const [thinking, setThinking] = useState(false);
  const [error, setError] = useState(null);
```
- `gameState`: the last JSON response from the backend (`fen`, `turn`, `legal_moves`, etc.). `null` until the first fetch completes.
- `selectedSquare`: which square the player has clicked as their "move from" square (e.g. `"e2"`), or `null` if nothing is selected yet.
- `legalTargets`: the destination squares reachable from `selectedSquare`, used to highlight them.
- `thinking`: `true` while waiting on the AI's move, used to disable clicks and show a status message.
- `error`: holds a message like `"Illegal move"` if the backend rejects an attempted move.

---

## `fetchBoard`

```jsx
  const fetchBoard = useCallback(async () => {
    const res = await fetch(`${API_BASE}/board`);
    const data = await res.json();
    setGameState(data);
  }, []);

  useEffect(() => {
    fetchBoard();
  }, [fetchBoard]);
```
- `fetchBoard` calls `GET /api/board` and stores the result. Wrapped in `useCallback` with an empty dependency array so it's created once and never changes identity.
- The `useEffect` runs `fetchBoard` exactly once, right after the component first mounts (its dependency, `fetchBoard`, never changes, so the effect never re-runs) — this is what loads the initial position when the page opens.

---

## `requestAiMove`

```jsx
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
```
- Sets `thinking` to `true` so the UI can show "AI is thinking…" and block further clicks.
- `POST`s to `/api/ai-move` with `depth: 3` in the body, telling the backend how many plies to search.
- On response, updates `gameState` with the board *after* the AI's move.
- `finally` guarantees `thinking` is set back to `false` whether the request succeeded or threw — so the UI never gets stuck showing "thinking" forever if the network call fails.

---

## `handleSquareClick`

```jsx
  const handleSquareClick = async (row, col) => {
    if (!gameState || gameState.is_game_over || thinking) return;

    const clicked = squareName(row, col);
```
- Bails out immediately if: the board hasn't loaded yet, the game already ended, or the AI is currently "thinking" (prevents the player from moving out of turn or double-clicking).
- Converts the clicked grid cell into its algebraic name.

```jsx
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
```
- **First click of a move**: if nothing is selected yet, this click is choosing a piece to move. If the clicked square is empty, do nothing (can't move from an empty square).
- Otherwise, filter the backend's `legal_moves` (UCI strings like `"e2e4"`) down to the ones that *start with* the clicked square — those are exactly the legal destinations for that piece. `.slice(2, 4)` pulls out just the destination part of each UCI string (characters 2–3, e.g. `"e4"` from `"e2e4"`).
- Store the selection and its legal targets (so the board can highlight them), then `return` — the second click is handled on a later call to this same function.

```jsx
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
```
- **Second click**: build the plain move string (e.g. `"e2e4"`) from the stored selection and the new click.
- Also build the *promotion* version of that same move (e.g. `"e7e8q"`) — UCI encodes pawn promotion as a 5th character for the chosen piece. This component always auto-promotes to a queen for simplicity, rather than prompting the player to choose.
- Check the backend's `legal_moves` for either form and use whichever one actually matches; if neither does, `moveToSend` is `null` (the click wasn't a legal destination).
- Clear the selection/highlighting regardless, since this click always ends the "picking a destination" step.
- If it turned out not to be a legal move, stop here — nothing is sent to the server, and the player can click again to start a fresh selection.

```jsx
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
```
- Clears any previous error message, then sends the chosen move to `POST /api/move`.
- If the backend rejects it (shouldn't normally happen, since we pre-checked against `legal_moves`, but the server is still the source of truth), show the error and stop.
- Otherwise, update the board with the player's move, and — as long as the game isn't over — immediately trigger `requestAiMove()` so Black replies without the player needing to click anything else.

---

## `handleReset`

```jsx
  const handleReset = async () => {
    const res = await fetch(`${API_BASE}/reset`, { method: "POST" });
    const data = await res.json();
    setGameState(data);
    setSelectedSquare(null);
    setLegalTargets([]);
    setError(null);
  };
```
- Calls `POST /api/reset`, which restarts the game on the server, and mirrors that fresh state into every relevant piece of local state (board, selection, highlights, error message) so the UI is fully back to a clean starting screen.

---

## Render: loading state

```jsx
  if (!gameState) {
    return <div className="loading">Loading board…</div>;
  }
```
- Until the very first `fetchBoard()` resolves, `gameState` is `null`. Rather than trying to render a board from nothing (which would crash on `gameState.fen`), show a simple loading message.

```jsx
  const boardMatrix = fenToBoard(gameState.fen);
```
- Once state exists, convert its FEN into the 8×8 array the grid below iterates over. Recomputed on every render, which is cheap and keeps the component free of stale derived state.

---

## Render: header

```jsx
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
```
- A chain of ternaries picks exactly one status line: checkmate (and since `board.turn` reports *whoever is stuck*, the winner is the opposite side), stalemate, check, or a plain "X to move." `thinking && "..."` appends the "AI is thinking…" suffix only while `thinking` is `true` (React renders `false` as nothing).

---

## Render: the board grid

```jsx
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
```
- Nested `.map` over the 8×8 matrix produces 64 `<div>`s, laid out into a grid purely by CSS (`App.css` defines `.board` as an 8-column, 8-row grid).
- `isDark` uses the classic chessboard checker pattern: a square is dark whenever `row + col` is odd.
- `isSelected` / `isTarget` compare this square's name against state, driving the highlight styling defined in `App.css` (`.selected`, `.target`).
- `key={name}` gives React a stable identity per square (algebraic names are unique across the whole board, so no two cells ever collide).
- The `className` template string composes four space-separated class names, some of which collapse to an empty string when their condition is false.
- `onClick` wires the click straight into `handleSquareClick` with this cell's coordinates.
- `{cell && <span>...}` renders the piece glyph only if `cell` isn't `null`; `UNICODE_PIECES[cell]` looks up the right symbol for that letter.

---

## Render: footer

```jsx
      {error && <p className="error">{error}</p>}

      <button className="reset-button" onClick={handleReset}>
        New Game
      </button>
    </div>
  );
}
```
- The error message only renders when `error` is a truthy string.
- The reset button is always visible and calls `handleReset` on click, letting the player restart at any point.
