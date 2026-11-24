"""Tests for ``Connect4State``: a small immutable two-bitboard record."""

from __future__ import annotations

import dataclasses

import pytest

from connect_4.state import Connect4State

from .helpers import bit


def test_defaults_are_zero_scores() -> None:
    state = Connect4State(0, 0, True)
    assert (state.max_score, state.min_score) == (0, 0)


def test_filled_counts_discs_of_both_players() -> None:
    state = Connect4State(bit(0, 0) | bit(1, 0), bit(2, 0), False)
    assert state.filled == 3


def test_filled_is_zero_on_empty_board() -> None:
    assert Connect4State(0, 0, False).filled == 0


def test_state_is_frozen() -> None:
    state = Connect4State(0, 0, True)
    with pytest.raises(dataclasses.FrozenInstanceError):
        state.max_bitboard = 1  # type: ignore[misc]


def test_state_uses_slots_to_save_memory() -> None:
    """``slots=True`` means no per-instance ``__dict__`` (matters for big trees)."""
    assert not hasattr(Connect4State(0, 0, True), "__dict__")


def test_equal_states_are_equal_and_hash_alike() -> None:
    a = Connect4State(1, 2, True, 3, 4)
    b = Connect4State(1, 2, True, 3, 4)
    assert a == b
    assert hash(a) == hash(b)
    assert len({a, b}) == 1


@pytest.mark.parametrize(
    "other",
    [
        Connect4State(9, 2, True, 3, 4),
        Connect4State(1, 9, True, 3, 4),
        Connect4State(1, 2, False, 3, 4),
        Connect4State(1, 2, True, 9, 4),
        Connect4State(1, 2, True, 3, 9),
    ],
)
def test_every_field_participates_in_equality(other: Connect4State) -> None:
    assert Connect4State(1, 2, True, 3, 4) != other
