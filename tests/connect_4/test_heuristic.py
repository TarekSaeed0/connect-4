"""Tests for ``Connect4Heuristic`` (static evaluation from MAX's view)."""

from __future__ import annotations

import random

import pytest

from connect_4.game import Connect4Game
from connect_4.heuristic import Connect4Heuristic
from connect_4.state import Connect4State
from minimax_engine import Heuristic

from .helpers import CAPACITY, from_rows, random_playout

EMPTY = "......."


def mirrored(state: Connect4State) -> Connect4State:
    """Swap the roles of MAX and MIN."""
    return Connect4State(
        state.min_bitboard,
        state.max_bitboard,
        not state.is_max_turn,
        state.min_score,
        state.max_score,
    )


def single_disc(column: int, *, piece: str = "X") -> Connect4State:
    """Board with one disc on the bottom row, in *column*."""
    row = ["."] * 7
    row[column] = piece
    return from_rows([EMPTY] * 5 + ["".join(row)], max_turn=piece != "X")


def test_implements_heuristic_interface(heuristic: Connect4Heuristic) -> None:
    assert isinstance(heuristic, Heuristic)


def test_empty_board_is_neutral(
    heuristic: Connect4Heuristic, game: Connect4Game
) -> None:
    assert heuristic.evaluate(game.initial_state()) == 0


# --------------------------------------------------------------------------- #
# Terminal positions defer to the exact utility
# --------------------------------------------------------------------------- #
def test_terminal_state_returns_exact_utility(
    heuristic: Connect4Heuristic, game: Connect4Game
) -> None:
    rng = random.Random(5)
    for _ in range(20):
        state = random_playout(game, rng)
        assert state.filled == CAPACITY
        assert heuristic.evaluate(state) == game.utility(state)


# --------------------------------------------------------------------------- #
# Symmetry
# --------------------------------------------------------------------------- #
def test_evaluation_is_antisymmetric(
    heuristic: Connect4Heuristic, game: Connect4Game
) -> None:
    """Swapping MAX and MIN negates the value."""
    rng = random.Random(11)
    for _ in range(200):
        state = random_playout(game, rng, stop_after=rng.randint(0, CAPACITY - 1))
        assert heuristic.evaluate(mirrored(state)) == pytest.approx(
            -heuristic.evaluate(state)
        )


def test_evaluation_does_not_depend_on_whose_turn_it_is(
    heuristic: Connect4Heuristic, game: Connect4Game
) -> None:
    state = random_playout(game, random.Random(2), stop_after=20)
    flipped = Connect4State(
        state.max_bitboard,
        state.min_bitboard,
        not state.is_max_turn,
        state.max_score,
        state.min_score,
    )
    assert heuristic.evaluate(flipped) == heuristic.evaluate(state)


# --------------------------------------------------------------------------- #
# Ordering properties (what a "good" heuristic must prefer)
# --------------------------------------------------------------------------- #
def test_extra_completed_four_is_valued_highly(
    heuristic: Connect4Heuristic,
) -> None:
    base = from_rows([EMPTY] * 5 + ["XXX.OOO"], max_turn=True)
    scored = Connect4State(base.max_bitboard, base.min_bitboard, True, 1, 0)
    assert heuristic.evaluate(scored) - heuristic.evaluate(base) == pytest.approx(100)


def test_score_term_scales_with_score_weight(game: Connect4Game) -> None:
    state = Connect4State(0, 0, True, max_score=2, min_score=0)
    assert Connect4Heuristic(game, score_weight=7).evaluate(state) == pytest.approx(14)


def test_more_discs_in_an_open_window_is_better(heuristic: Connect4Heuristic) -> None:
    two = from_rows([EMPTY] * 5 + ["XX....."], max_turn=False)
    three = from_rows([EMPTY] * 5 + ["XXX...."], max_turn=False)
    assert heuristic.evaluate(three) > heuristic.evaluate(two) > 0


def test_opponent_threat_is_penalised(heuristic: Connect4Heuristic) -> None:
    assert heuristic.evaluate(from_rows([EMPTY] * 5 + ["OOO...."], True)) < 0


def test_center_disc_beats_edge_disc(heuristic: Connect4Heuristic) -> None:
    assert heuristic.evaluate(single_disc(3)) > heuristic.evaluate(single_disc(0))


def test_center_preference_is_symmetric_left_to_right(
    heuristic: Connect4Heuristic,
) -> None:
    for left in range(3):
        assert heuristic.evaluate(single_disc(left)) == pytest.approx(
            heuristic.evaluate(single_disc(6 - left))
        )


# --------------------------------------------------------------------------- #
# Exact values with isolated weights
# --------------------------------------------------------------------------- #
def test_window_term_counts_every_open_window_through_a_disc(
    game: Connect4Game,
) -> None:
    """A bottom-left corner disc lies in 3 windows (row, column, diagonal)."""
    only_windows = Connect4Heuristic(
        game, score_weight=0, window_weight=(1, 0, 0), center_weight=0
    )
    assert only_windows.evaluate(single_disc(0)) == pytest.approx(3)


def test_window_term_for_a_center_disc(game: Connect4Game) -> None:
    """A bottom-row disc in column 3 lies in 4 horizontal + 1 vertical
    + 1 rising + 1 falling diagonal window = 7 windows."""
    only_windows = Connect4Heuristic(
        game, score_weight=0, window_weight=(1, 0, 0), center_weight=0
    )
    assert only_windows.evaluate(single_disc(3)) == pytest.approx(7)


def test_mixed_window_counts_for_neither_player(game: Connect4Game) -> None:
    """A window holding both colours is dead and contributes nothing."""
    only_windows = Connect4Heuristic(
        game, score_weight=0, window_weight=(1, 1, 1), center_weight=0
    )
    # X and O side by side in the bottom-left corner.
    state = from_rows([EMPTY] * 5 + ["XO....."], max_turn=True)
    # Horizontal windows touching both discs are dead and score nothing.
    # X (c0r0) keeps its vertical and rising-diagonal windows:        +2
    # O (c1r0) keeps its vertical, rising and falling windows:        -3
    assert only_windows.evaluate(state) == pytest.approx(-1)


def test_center_term_only(game: Connect4Game) -> None:
    only_center = Connect4Heuristic(
        game, score_weight=0, window_weight=(0, 0, 0), center_weight=2
    )
    assert only_center.evaluate(single_disc(3)) == pytest.approx(2)  # weight 1.0
    assert only_center.evaluate(single_disc(0)) == pytest.approx(0)  # edge
    assert only_center.evaluate(single_disc(1)) == pytest.approx(2 * (1 - 2 / 3))


def test_evaluate_does_not_mutate_state(
    heuristic: Connect4Heuristic, game: Connect4Game
) -> None:
    state = random_playout(game, random.Random(8), stop_after=15)
    before = (state.max_bitboard, state.min_bitboard, state.max_score, state.min_score)
    heuristic.evaluate(state)
    assert before == (
        state.max_bitboard,
        state.min_bitboard,
        state.max_score,
        state.min_score,
    )
