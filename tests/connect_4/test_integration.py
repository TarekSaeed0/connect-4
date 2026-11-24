"""Connect 4 + the Minimax engine working together."""

from __future__ import annotations

import random

import pytest

from connect_4.game import Connect4Game
from connect_4.heuristic import Connect4Heuristic
from connect_4.state import Connect4State
from minimax_engine import Minimax, SearchConfig

from .helpers import CAPACITY, count_fours, from_rows, random_playout, to_grid

EMPTY = "......."


def engine(
    game: Connect4Game,
    heuristic: Connect4Heuristic,
    depth: int,
    *,
    alpha_beta: bool = True,
    build_tree: bool = False,
) -> Minimax[Connect4State, int]:
    cfg = SearchConfig(
        max_depth=depth,
        use_alpha_beta=alpha_beta,
        build_tree=build_tree,
        record_states=build_tree,
    )
    return Minimax(game, heuristic, cfg)


# --------------------------------------------------------------------------- #
# Tactics
# --------------------------------------------------------------------------- #
def test_takes_an_immediate_four(
    game: Connect4Game, heuristic: Connect4Heuristic
) -> None:
    state = from_rows([EMPTY] * 5 + ["XXX.OOO"], max_turn=True)
    result = engine(game, heuristic, 1).best_move(state)
    assert result.best_move == 3


def test_blocks_an_immediate_vertical_threat(
    game: Connect4Game, heuristic: Connect4Heuristic
) -> None:
    """MIN has three stacked in column 0; MAX must play there."""
    state = from_rows(
        [
            EMPTY,
            EMPTY,
            EMPTY,
            "O......",
            "OX.....",
            "OXX....",
        ],
        max_turn=True,
    )
    result = engine(game, heuristic, 2).best_move(state)
    assert result.best_move == 0


def test_blocks_an_open_horizontal_threat(
    game: Connect4Game, heuristic: Connect4Heuristic
) -> None:
    """MIN has O O O in the bottom row with column 3 open; MAX must take it."""
    state = from_rows([EMPTY] * 5 + ["OOO.XX."], max_turn=True)
    result = engine(game, heuristic, 2).best_move(state)
    assert result.best_move == 3


def test_opening_move_prefers_the_center(
    game: Connect4Game, heuristic: Connect4Heuristic
) -> None:
    result = engine(game, heuristic, 4).best_move(
        Connect4Game(max_starts=True).initial_state()
    )
    assert result.best_move == 3


# --------------------------------------------------------------------------- #
# Alpha-beta correctness on real positions
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("depth", [1, 2, 3, 4])
@pytest.mark.parametrize("filled", [0, 6, 14, 25])
def test_alpha_beta_matches_plain_minimax(
    game: Connect4Game, heuristic: Connect4Heuristic, depth: int, filled: int
) -> None:
    state = random_playout(game, random.Random(filled), stop_after=filled)
    plain = engine(game, heuristic, depth, alpha_beta=False).best_move(state)
    pruned = engine(game, heuristic, depth, alpha_beta=True).best_move(state)
    assert pruned.value == pytest.approx(plain.value)
    assert pruned.nodes_expanded <= plain.nodes_expanded


def test_alpha_beta_prunes_something_at_depth_five(
    game: Connect4Game, heuristic: Connect4Heuristic
) -> None:
    state = game.initial_state()
    plain = engine(game, heuristic, 5, alpha_beta=False).best_move(state)
    pruned = engine(game, heuristic, 5, alpha_beta=True).best_move(state)
    assert pruned.nodes_expanded < plain.nodes_expanded


def test_search_reaches_terminal_states_near_the_end(
    game: Connect4Game, heuristic: Connect4Heuristic
) -> None:
    """With 4 cells left a deep search is exact and agrees across modes."""
    state = random_playout(game, random.Random(21), stop_after=CAPACITY - 4)
    plain = engine(game, heuristic, 10, alpha_beta=False).best_move(state)
    pruned = engine(game, heuristic, 10, alpha_beta=True).best_move(state)
    assert pruned.value == pytest.approx(plain.value)
    assert pruned.value % game.TERMINAL_SCALE == 0  # exact fours-based utility


def test_engine_never_mutates_the_root_state(
    game: Connect4Game, heuristic: Connect4Heuristic
) -> None:
    state = random_playout(game, random.Random(3), stop_after=12)
    snapshot = (
        state.max_bitboard,
        state.min_bitboard,
        state.max_score,
        state.min_score,
    )
    engine(game, heuristic, 3).best_move(state)
    assert snapshot == (
        state.max_bitboard,
        state.min_bitboard,
        state.max_score,
        state.min_score,
    )


# --------------------------------------------------------------------------- #
# Recorded tree (assignment requires printing heuristic values per board)
# --------------------------------------------------------------------------- #
def test_leaf_values_in_tree_are_the_heuristic_of_each_board(
    game: Connect4Game, heuristic: Connect4Heuristic
) -> None:
    root_state = game.apply_move(game.initial_state(), 3)  # MIN opens centre
    result = engine(game, heuristic, 1, build_tree=True).best_move(root_state)
    assert result.root is not None
    children = result.root.children
    assert [c.move for c in children] == [
        game.move_to_str(m)
        for m in game.order_moves(root_state, game.get_moves(root_state))
    ]
    for child, move in zip(
        children, game.order_moves(root_state, game.get_moves(root_state)), strict=True
    ):
        expected = heuristic.evaluate(game.apply_move(root_state, move))
        assert child.is_leaf
        assert child.leaf_source == "heuristic"
        assert child.value == pytest.approx(expected)
        assert child.state_str == game.state_to_str(game.apply_move(root_state, move))


def test_tree_root_matches_search_value(
    game: Connect4Game, heuristic: Connect4Heuristic
) -> None:
    state = random_playout(game, random.Random(4), stop_after=9)
    result = engine(game, heuristic, 3, build_tree=True).best_move(state)
    assert result.root is not None
    assert result.root.value == pytest.approx(result.value)
    assert result.root.is_max == game.is_max_turn(state)


# --------------------------------------------------------------------------- #
# Full games
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("seed", [0, 1, 2])
def test_ai_plays_a_complete_game_against_a_random_opponent(seed: int) -> None:
    game = Connect4Game(max_starts=True)
    heuristic = Connect4Heuristic(game)
    ai = engine(game, heuristic, 3)
    rng = random.Random(seed)

    state = game.initial_state()
    while not game.is_terminal(state):
        if game.is_max_turn(state):
            move = ai.best_move(state).best_move
        else:
            move = rng.choice(game.get_moves(state))
        assert move in game.get_moves(state)
        assert type(move) is int
        state = game.apply_move(state, move)

    grid = to_grid(game, state)
    assert state.filled == CAPACITY
    assert state.max_score == count_fours(grid, "X")
    assert state.min_score == count_fours(grid, "O")
    # A depth-3 search should comfortably beat random play.
    assert state.max_score > state.min_score


def test_ai_can_also_play_as_the_second_player() -> None:
    """The game is player-agnostic: MAX works whether it moves first or second."""
    game = Connect4Game(max_starts=False)
    heuristic = Connect4Heuristic(game)
    ai = engine(game, heuristic, 3)
    rng = random.Random(10)
    state = game.initial_state()
    while not game.is_terminal(state):
        move = (
            ai.best_move(state).best_move
            if game.is_max_turn(state)
            else rng.choice(game.get_moves(state))
        )
        state = game.apply_move(state, move)
    assert state.filled == CAPACITY
    assert state.max_score >= state.min_score
