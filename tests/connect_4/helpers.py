"""Shared helpers for the Connect 4 tests.

Everything here is deliberately written *without* using the bitboard code
under test (no shifts, no masks, no ``game.windows``), so that tests compare
the implementation against an independent grid-based reference.
"""

from __future__ import annotations

import random

from connect_4.constants import CONNECT_4_COLUMNS, CONNECT_4_ROWS
from connect_4.game import Connect4Game
from connect_4.state import Connect4State

ROWS, COLS = CONNECT_4_ROWS, CONNECT_4_COLUMNS
CAPACITY = ROWS * COLS
_DIRECTIONS = ((0, 1), (1, 0), (1, 1), (1, -1))  # (d_row, d_col)


def bit(column: int, row: int) -> int:
    """Bit mask of the cell at (*column*, *row*); row 0 is the bottom row."""
    return 1 << (column * (ROWS + 1) + row)


def count_fours(grid: list[str], piece: str) -> int:
    """Count every connected-four of *piece* in an ASCII grid (top row first).

    Overlapping fours are counted separately (a run of 5 holds two fours).
    """
    total = 0
    for r in range(ROWS):
        for c in range(COLS):
            for dr, dc in _DIRECTIONS:
                end_r, end_c = r + 3 * dr, c + 3 * dc
                if not (0 <= end_r < ROWS and 0 <= end_c < COLS):
                    continue
                if all(grid[r + i * dr][c + i * dc] == piece for i in range(4)):
                    total += 1
    return total


def to_grid(game: Connect4Game, state: Connect4State) -> list[str]:
    """Convert *state* to an ASCII grid (top row first) via ``render`` internals."""
    grid = []
    for row in range(ROWS - 1, -1, -1):
        line = ""
        for column in range(COLS):
            if state.max_bitboard & bit(column, row):
                line += "X"
            elif state.min_bitboard & bit(column, row):
                line += "O"
            else:
                line += "."
        grid.append(line)
    return grid


def from_rows(rows: list[str], max_turn: bool) -> Connect4State:
    """Build a state from ``ROWS`` strings of ``COLS`` chars, top row first.

    ``X`` is MAX, ``O`` is MIN, ``.`` is empty. Scores are filled in from the
    independent reference counter so the state is internally consistent.
    """
    assert len(rows) == ROWS, f"expected {ROWS} rows, got {len(rows)}"
    max_bb = min_bb = 0
    for top_index, line in enumerate(rows):
        assert len(line) == COLS, f"row {line!r} must have {COLS} cells"
        row = ROWS - 1 - top_index
        for column, char in enumerate(line):
            if char == "X":
                max_bb |= bit(column, row)
            elif char == "O":
                min_bb |= bit(column, row)
            else:
                assert char == ".", f"bad cell {char!r}"
    return Connect4State(
        max_bb,
        min_bb,
        max_turn,
        max_score=count_fours(rows, "X"),
        min_score=count_fours(rows, "O"),
    )


def play(game: Connect4Game, columns: list[int], state: Connect4State | None = None):
    """Apply a sequence of column moves, starting from *state* (default: start)."""
    state = game.initial_state() if state is None else state
    for column in columns:
        state = game.apply_move(state, column)
    return state


def random_playout(
    game: Connect4Game, rng: random.Random, stop_after: int = CAPACITY
) -> Connect4State:
    """Play uniformly random legal moves until *stop_after* discs are placed."""
    state = game.initial_state()
    while state.filled < stop_after and not game.is_terminal(state):
        state = game.apply_move(state, rng.choice(game.get_moves(state)))
    return state
