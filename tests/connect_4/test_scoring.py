"""Tests for incremental scoring of connected-fours in ``apply_move``.

Each scenario is an ASCII picture (top row first) from which one final disc is
dropped; we check how many fours that disc completed. Pictures are
gravity-valid, and expected values come from hand analysis, with the
grid-based reference counter in ``helpers`` as an independent cross-check.
"""

from __future__ import annotations

import random

import pytest

from connect_4.game import Connect4Game

from .helpers import count_fours, from_rows, random_playout, to_grid

EMPTY = "......."


def drop(game: Connect4Game, rows: list[str], column: int, *, max_turn: bool):
    """Drop a disc for the side to move and return ``(before, after)``."""
    before = from_rows(rows, max_turn=max_turn)
    return before, game.apply_move(before, column)


# --------------------------------------------------------------------------- #
# One four per direction
# --------------------------------------------------------------------------- #
def test_horizontal_four(game: Connect4Game) -> None:
    rows = [EMPTY] * 5 + ["XXX...."]
    before, after = drop(game, rows, 3, max_turn=True)
    assert (before.max_score, after.max_score) == (0, 1)


def test_vertical_four(game: Connect4Game) -> None:
    rows = [EMPTY] * 3 + ["X......", "X......", "X......"]
    before, after = drop(game, rows, 0, max_turn=True)
    assert (before.max_score, after.max_score) == (0, 1)


def test_rising_diagonal_four(game: Connect4Game) -> None:
    """X at c0r0, c1r1, c2r2; the drop in column 3 lands on r3."""
    rows = [
        EMPTY,
        EMPTY,
        EMPTY,
        "..XO...",
        ".XOX...",
        "XOOO...",
    ]
    before, after = drop(game, rows, 3, max_turn=True)
    assert (before.max_score, after.max_score) == (0, 1)


def test_falling_diagonal_four(game: Connect4Game) -> None:
    """X at c1r2, c2r1, c3r0; the drop in column 0 lands on r3."""
    rows = [
        EMPTY,
        EMPTY,
        EMPTY,
        "OX.....",
        "OOX....",
        "OOOX...",
    ]
    before, after = drop(game, rows, 0, max_turn=True)
    assert (before.max_score, after.max_score) == (0, 1)


# --------------------------------------------------------------------------- #
# Not-quite-fours and the wrong player
# --------------------------------------------------------------------------- #
def test_three_in_a_row_scores_nothing(game: Connect4Game) -> None:
    rows = [EMPTY] * 5 + ["XX....."]
    _, after = drop(game, rows, 2, max_turn=True)
    assert after.max_score == 0


def test_line_broken_by_opponent_disc_scores_nothing(game: Connect4Game) -> None:
    rows = [EMPTY] * 5 + ["XXOX..."]
    _, after = drop(game, rows, 4, max_turn=True)  # X X O X X: no four
    assert after.max_score == 0


def test_only_the_mover_scores(game: Connect4Game) -> None:
    rows = [EMPTY] * 5 + ["OOO...."]
    before, after = drop(game, rows, 3, max_turn=False)
    assert after.min_score == before.min_score + 1
    assert after.max_score == before.max_score


def test_blocking_disc_scores_nothing(game: Connect4Game) -> None:
    """MIN blocks MAX's three-in-a-row at column 3: nobody gains a point."""
    rows = [EMPTY] * 5 + ["XXX...."]
    before, after = drop(game, rows, 3, max_turn=False)
    assert (after.max_score, after.min_score) == (before.max_score, before.min_score)
    assert (after.max_score, after.min_score) == (0, 0)


def test_no_wraparound_between_columns(game: Connect4Game) -> None:
    """X holds c0r3, c0r4, c0r5. In a layout with no sentinel row these would
    sit right next to c1r0, so a disc dropped into column 1 would wrongly
    complete a vertical 'four' across the column boundary."""
    rows = [
        "X......",
        "X......",
        "X......",
        "O......",
        "X......",
        "O......",
    ]
    before, after = drop(game, rows, 1, max_turn=True)  # lands on c1r0
    assert after.max_score == before.max_score == 0


# --------------------------------------------------------------------------- #
# Overlapping fours (a run of N holds N-3 fours)
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    ("row", "column", "expected_gain"),
    [
        ("XXX....", 3, 1),  # run of 4
        ("XX.XX..", 2, 2),  # run of 5
        ("XXX.XX.", 3, 3),  # run of 6
        ("XXX.XXX", 3, 4),  # run of 7
    ],
)
def test_overlapping_horizontal_fours(
    game: Connect4Game, row: str, column: int, expected_gain: int
) -> None:
    rows = [EMPTY] * 5 + [row]
    before, after = drop(game, rows, column, max_turn=True)
    assert after.max_score - before.max_score == expected_gain


def test_one_disc_completes_fours_in_three_directions(game: Connect4Game) -> None:
    """Dropping in column 3 lands on c3r4 and finishes a horizontal four
    (r4), a vertical four (c3 r1-r4) and a rising diagonal (c0r1-c3r4)."""
    rows = [
        EMPTY,
        "XXX....",
        "XOXX...",
        "OXOX...",
        "XOXX...",
        "OXOO...",
    ]
    before, after = drop(game, rows, 3, max_turn=True)
    assert before.max_score == 0
    assert after.max_score == 3


# --------------------------------------------------------------------------- #
# Whole-game properties against the independent reference counter
# --------------------------------------------------------------------------- #
def test_incremental_scores_match_full_recount_on_random_games(
    game: Connect4Game,
) -> None:
    rng = random.Random(12345)
    for _ in range(300):
        state = random_playout(game, rng)
        grid = to_grid(game, state)
        assert state.max_score == count_fours(grid, "X")
        assert state.min_score == count_fours(grid, "O")


def test_scores_match_recount_after_every_move(game: Connect4Game) -> None:
    rng = random.Random(99)
    for _ in range(30):
        state = game.initial_state()
        while not game.is_terminal(state):
            state = game.apply_move(state, rng.choice(game.get_moves(state)))
            grid = to_grid(game, state)
            assert state.max_score == count_fours(grid, "X")
            assert state.min_score == count_fours(grid, "O")


def test_scores_never_decrease_and_only_the_mover_changes(game: Connect4Game) -> None:
    rng = random.Random(7)
    for _ in range(50):
        state = game.initial_state()
        while not game.is_terminal(state):
            mover_is_max = game.is_max_turn(state)
            nxt = game.apply_move(state, rng.choice(game.get_moves(state)))
            if mover_is_max:
                assert nxt.max_score >= state.max_score
                assert nxt.min_score == state.min_score
            else:
                assert nxt.min_score >= state.min_score
                assert nxt.max_score == state.max_score
            state = nxt
