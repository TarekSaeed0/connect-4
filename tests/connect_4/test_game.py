"""Tests for the rules in ``Connect4Game`` (moves, gravity, terminal, strings)."""

from __future__ import annotations

import dataclasses
import random

import pytest

from connect_4.game import Connect4Game
from connect_4.state import Connect4State

from .helpers import CAPACITY, COLS, ROWS, bit, from_rows, play, random_playout

SENTINEL_MASK = sum(1 << (c * (ROWS + 1) + ROWS) for c in range(COLS))


# --------------------------------------------------------------------------- #
# Initial state
# --------------------------------------------------------------------------- #
def test_initial_state_is_empty(game: Connect4Game) -> None:
    state = game.initial_state()
    assert (state.max_bitboard, state.min_bitboard) == (0, 0)
    assert (state.max_score, state.min_score) == (0, 0)
    assert state.filled == 0


def test_min_moves_first_by_default(game: Connect4Game) -> None:
    assert game.is_max_turn(game.initial_state()) is False


def test_max_starts_flag(max_first_game: Connect4Game) -> None:
    assert max_first_game.is_max_turn(max_first_game.initial_state()) is True


def test_initial_state_is_not_terminal(game: Connect4Game) -> None:
    assert not game.is_terminal(game.initial_state())


# --------------------------------------------------------------------------- #
# get_moves
# --------------------------------------------------------------------------- #
def test_all_columns_playable_on_empty_board(game: Connect4Game) -> None:
    assert game.get_moves(game.initial_state()) == list(range(COLS))


def test_full_column_is_not_offered(game: Connect4Game) -> None:
    state = play(game, [2] * ROWS)
    assert 2 not in game.get_moves(state)
    assert game.get_moves(state) == [c for c in range(COLS) if c != 2]


def test_column_with_one_free_cell_is_still_offered(game: Connect4Game) -> None:
    state = play(game, [2] * (ROWS - 1))
    assert 2 in game.get_moves(state)


def test_no_moves_when_board_is_full(game: Connect4Game) -> None:
    state = random_playout(game, random.Random(0))
    assert game.get_moves(state) == []


# --------------------------------------------------------------------------- #
# apply_move
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("column", range(COLS))
def test_first_disc_lands_on_bottom_row(game: Connect4Game, column: int) -> None:
    state = game.apply_move(game.initial_state(), column)
    assert state.min_bitboard == bit(column, 0)  # MIN moves first
    assert state.max_bitboard == 0


def test_discs_stack_with_gravity(game: Connect4Game) -> None:
    state = play(game, [3, 3, 3])
    occupied = state.max_bitboard | state.min_bitboard
    assert occupied == bit(3, 0) | bit(3, 1) | bit(3, 2)


def test_discs_go_to_the_player_whose_turn_it_is(game: Connect4Game) -> None:
    state = play(game, [0, 1, 2])  # MIN, MAX, MIN
    assert state.min_bitboard == bit(0, 0) | bit(2, 0)
    assert state.max_bitboard == bit(1, 0)


def test_turn_alternates(game: Connect4Game) -> None:
    state = game.initial_state()
    turns = []
    for column in range(4):
        turns.append(game.is_max_turn(state))
        state = game.apply_move(state, column)
    assert turns == [False, True, False, True]


def test_apply_move_returns_new_state_and_leaves_original(game: Connect4Game) -> None:
    before = game.initial_state()
    snapshot = dataclasses.astuple(before)
    after = game.apply_move(before, 3)
    assert after is not before
    assert dataclasses.astuple(before) == snapshot


def test_top_cell_of_a_column_can_be_filled(game: Connect4Game) -> None:
    state = play(game, [4] * ROWS)
    assert (state.max_bitboard | state.min_bitboard) == sum(
        bit(4, r) for r in range(ROWS)
    )


def test_playing_in_a_full_column_raises(game: Connect4Game) -> None:
    state = play(game, [4] * ROWS)
    with pytest.raises(ValueError, match="full"):
        game.apply_move(state, 4)


def test_full_column_does_not_corrupt_neighbor(game: Connect4Game) -> None:
    """A rejected move must not leak a bit into the next column / sentinel."""
    state = play(game, [0] * ROWS)
    with pytest.raises(ValueError, match="full"):
        game.apply_move(state, 0)
    assert state.max_bitboard & SENTINEL_MASK == 0
    assert state.min_bitboard & SENTINEL_MASK == 0


def test_sentinel_bits_are_never_set(game: Connect4Game) -> None:
    rng = random.Random(1)
    for _ in range(50):
        state = random_playout(game, rng)
        assert state.max_bitboard & SENTINEL_MASK == 0
        assert state.min_bitboard & SENTINEL_MASK == 0


def test_bitboards_never_overlap(game: Connect4Game) -> None:
    rng = random.Random(2)
    for _ in range(50):
        state = random_playout(game, rng)
        assert state.max_bitboard & state.min_bitboard == 0


def test_each_move_adds_exactly_one_disc(game: Connect4Game) -> None:
    rng = random.Random(3)
    state = game.initial_state()
    while not game.is_terminal(state):
        nxt = game.apply_move(state, rng.choice(game.get_moves(state)))
        assert nxt.filled == state.filled + 1
        state = nxt


# --------------------------------------------------------------------------- #
# is_terminal
# --------------------------------------------------------------------------- #
def test_game_ends_only_when_board_is_full(game: Connect4Game) -> None:
    rng = random.Random(4)
    state = game.initial_state()
    while state.filled < CAPACITY:
        assert not game.is_terminal(state)
        state = game.apply_move(state, rng.choice(game.get_moves(state)))
    assert game.is_terminal(state)


def test_a_connected_four_does_not_end_the_game(game: Connect4Game) -> None:
    """Assignment rule: play continues until the board is full."""
    # MIN stacks col 0, MAX stacks col 1 -> MIN gets four vertically.
    state = play(game, [0, 1, 0, 1, 0, 1, 0])
    assert state.min_score == 1
    assert not game.is_terminal(state)
    assert game.get_moves(state)


# --------------------------------------------------------------------------- #
# utility
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    ("max_score", "min_score", "expected"),
    [(0, 0, 0), (1, 0, 1000), (0, 1, -1000), (3, 1, 2000), (2, 5, -3000)],
)
def test_utility_is_scaled_score_difference(
    game: Connect4Game, max_score: int, min_score: int, expected: float
) -> None:
    state = Connect4State(0, 0, True, max_score, min_score)
    assert game.utility(state) == expected


def test_utility_scale_constant(game: Connect4Game) -> None:
    assert game.utility(Connect4State(0, 0, True, 1, 0)) == Connect4Game.TERMINAL_SCALE


# --------------------------------------------------------------------------- #
# order_moves
# --------------------------------------------------------------------------- #
def test_order_moves_is_center_first(game: Connect4Game) -> None:
    assert game.order_moves(game.initial_state(), list(range(COLS))) == [
        3, 2, 4, 1, 5, 0, 6,
    ]  # fmt: skip


def test_order_moves_keeps_the_same_moves(game: Connect4Game) -> None:
    moves = [6, 0, 5, 1]
    ordered = game.order_moves(game.initial_state(), moves)
    assert sorted(ordered) == sorted(moves)
    assert ordered == [5, 1, 6, 0]  # ties keep input order


def test_order_moves_does_not_mutate_input(game: Connect4Game) -> None:
    moves = [0, 6, 3]
    game.order_moves(game.initial_state(), moves)
    assert moves == [0, 6, 3]


def test_order_moves_handles_empty_list(game: Connect4Game) -> None:
    assert game.order_moves(game.initial_state(), []) == []


# --------------------------------------------------------------------------- #
# Strings
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    ("move", "text"), [(0, "column 1"), (3, "column 4"), (6, "column 7")]
)
def test_move_to_str_is_one_based(game: Connect4Game, move: int, text: str) -> None:
    assert game.move_to_str(move) == text


def test_state_to_str_empty_board(game: Connect4Game) -> None:
    empty_row = "." * COLS
    expected = "[" + "/".join([empty_row] * ROWS) + "] MAX=0 MIN=0"
    assert game.state_to_str(game.initial_state()) == expected


def test_state_to_str_shows_top_row_first_and_symbols(game: Connect4Game) -> None:
    state = play(game, [0, 1])  # MIN (O) in col 0, MAX (X) in col 1, bottom row
    text = game.state_to_str(state)
    rows = text[1 : text.index("]")].split("/")
    assert len(rows) == ROWS
    assert rows[-1] == "OX....."  # bottom row is last
    assert all(r == "." * COLS for r in rows[:-1])


def test_state_to_str_includes_scores(game: Connect4Game) -> None:
    state = play(game, [0, 1, 0, 1, 0, 1, 0])
    assert game.state_to_str(state).endswith("MAX=0 MIN=1")


def test_state_to_str_is_a_single_line(game: Connect4Game) -> None:
    assert "\n" not in game.state_to_str(play(game, [3, 3, 2]))


def test_render_layout(game: Connect4Game) -> None:
    state = from_rows(
        [
            ".......",
            ".......",
            ".......",
            ".......",
            ".......",
            "XO.....",
        ],
        max_turn=True,
    )
    lines = game.render(state).splitlines()
    assert lines[0] == "1 2 3 4 5 6 7"
    assert lines[-2] == "X O . . . . ."
    assert len(lines) == ROWS + 2
    assert lines[-1] == "Score -> MAX (X): 0 | MIN (O): 0"


def test_render_custom_symbols(game: Connect4Game) -> None:
    state = from_rows(
        [".......", ".......", ".......", ".......", ".......", "XO....."], True
    )
    lines = game.render(state, max_symbol="A", min_symbol="H").splitlines()
    assert lines[-2] == "A H . . . . ."
    assert lines[-1].startswith("Score -> MAX (A)")
