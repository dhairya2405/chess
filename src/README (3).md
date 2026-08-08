# AI in Chess

A full-stack chess game: a Python (Flask) backend that runs a minimax
chess engine on top of `python-chess`, and a React frontend that
renders the board and talks to it over a small JSON API.

## Run the backend

```bash
cd backend
pip install -r requirements.txt
python app.py
```

This starts the API at `http://localhost:5000`.

## Run the frontend

```bash
cd frontend
npm install
npm start
```

This starts the React dev server at `http://localhost:3000`. Make
your move by clicking a piece, then clicking a destination square —
the AI replies automatically as Black.

## Line-by-line explanations

See `PYTHON_EXPLAINED.md` and `REACT_EXPLAINED.md` for a walkthrough
of every line in `backend/app.py` and `frontend/src/App.jsx`.
