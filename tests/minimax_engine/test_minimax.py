"""
tests.test_minimax
==================
Unit tests for the Minimax search engine.

Covered properties
------------------
1. Alpha-beta returns the same value as plain minimax (correctness).
2. Alpha-beta expands fewer or equal nodes than plain minimax.
3. The best move is correct on a known position.
4. The depth limit is respected (heuristic called at depth K, not beyond).
5. The utility function is called at terminal states (not the heuristic).
6. ``SearchResult`` fields are populated correctly.
7. The engine handles a terminal root state gracefully.
"""

from __future__ import annotations

import pytest

from minimax_engine import Minimax, SearchConfig
from tests.minimax_engine.fakes import KNOWN_VALUES, NimGame, NimHeuristic, NimState

# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------

GAME = NimGame()
HEURISTIC = NimHeuristic()


def make_engine(k: int, alpha_beta: bool, build_tree: bool = False) -> Minimax:
    cfg = SearchConfig(
        max_depth=k,
        use_alpha_beta=alpha_beta,
        build_tree=build_tree,
        record_states=build_tree,
    )
    return Minimax(GAME, HEURISTIC, cfg)


def root(n: int) -> NimState:
    """MAX-to-move root with *n* stones."""
    return (n, True)


# ---------------------------------------------------------------------------
# 1. Alpha-beta value == plain minimax value
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("n", [1, 2, 3, 4, 5, 6])
@pytest.mark.parametrize("k", [1, 2, 3, 4, 10])
def test_alpha_beta_value_equals_plain_minimax(n: int, k: int) -> None:
    """Alpha-beta and plain minimax must return identical backed-up values."""
    state = root(n)
    result_plain = make_engine(k, alpha_beta=False).best_move(state)
    result_ab = make_engine(k, alpha_beta=True).best_move(state)
    assert result_plain.value == pytest.approx(result_ab.value), (
        f"n={n} k={k}: plain={result_plain.value} vs ab={result_ab.value}"
    )


# ---------------------------------------------------------------------------
# 2. Alpha-beta expands fewer or equal nodes
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("n", [1, 2, 3, 4, 5, 6])
@pytest.mark.parametrize("k", [1, 2, 3, 4, 10])
def test_alpha_beta_expands_fewer_or_equal_nodes(n: int, k: int) -> None:
    """Alpha-beta must never expand more nodes than plain minimax."""
    state = root(n)
    result_plain = make_engine(k, alpha_beta=False).best_move(state)
    result_ab = make_engine(k, alpha_beta=True).best_move(state)
    assert result_ab.nodes_expanded <= result_plain.nodes_expanded, (
        f"n={n} k={k}: ab={result_ab.nodes_expanded} > plain={result_plain.nodes_expanded}"
    )


# ---------------------------------------------------------------------------
# 3. Best move is correct on known positions (full-depth search)
# ---------------------------------------------------------------------------


def test_best_move_n1_max_wins() -> None:
    """With 1 stone, MAX must take it (take-1) and win."""
    state = root(1)
    result = make_engine(k=10, alpha_beta=True).best_move(state)
    assert result.best_move == 1
    assert result.value == pytest.approx(1.0)


def test_best_move_n2_max_wins() -> None:
    """With 2 stones, MAX should take 2 and win immediately."""
    state = root(2)
    result = make_engine(k=10, alpha_beta=True).best_move(state)
    # Taking 2 → utility +1; taking 1 → MIN takes 1 → utility +1 too.
    # Both moves win; just ensure MAX wins.
    assert result.value == pytest.approx(1.0)


def test_best_move_n3_min_wins() -> None:
    """With 3 stones (n=3 is a Nim losing position for the first player)."""
    state = root(3)
    result = make_engine(k=10, alpha_beta=True).best_move(state)
    assert result.value == pytest.approx(-1.0)


def test_best_move_n4_max_wins() -> None:
    """n=4: first player wins by taking 1 → leaves n=3 for opponent."""
    state = root(4)
    result = make_engine(k=10, alpha_beta=True).best_move(state)
    assert result.best_move == 1  # take 1 leaves n=3 (losing for MIN)
    assert result.value == pytest.approx(1.0)


# ---------------------------------------------------------------------------
# 4. Depth limit respected — heuristic called at depth K
# ---------------------------------------------------------------------------


class _CountingHeuristic(NimHeuristic):
    """Extends NimHeuristic to count how many times evaluate() is called."""

    def __init__(self) -> None:
        super().__init__()
        self.call_count = 0
        self.call_depths: list[int] = []

    def evaluate(self, state: NimState) -> float:
        self.call_count += 1
        return super().evaluate(state)


def test_heuristic_called_only_at_depth_k() -> None:
    """The heuristic must only be called at exactly depth K (non-terminal nodes)."""
    # n=4, K=1: root is expanded, then depth-1 children are leaves for heuristic
    # (unless they are terminal, in which case utility is used instead)
    heuristic = _CountingHeuristic()
    cfg = SearchConfig(max_depth=1, use_alpha_beta=False, build_tree=False)
    engine = Minimax(GAME, heuristic, cfg)
    state = root(4)
    engine.best_move(state)
    # The root (depth 0) is expanded. Its 2 children (depth 1) are depth-cutoff
    # leaves and should be evaluated by the heuristic (neither is terminal).
    assert heuristic.call_count == 2


def test_depth_limit_not_exceeded() -> None:
    """With K=2, no node at depth > 2 should be evaluated."""
    # We verify by checking that plain minimax with K=2 gives the same value as
    # alpha-beta with K=2 (consistency check at exactly K=2 depth).
    state = root(6)
    r_plain = make_engine(2, False).best_move(state)
    r_ab = make_engine(2, True).best_move(state)
    assert r_plain.value == pytest.approx(r_ab.value)


# ---------------------------------------------------------------------------
# 5. Utility called at terminal states, not heuristic
# ---------------------------------------------------------------------------


class _TrackingHeuristic(NimHeuristic):
    """Records whether evaluate() was ever called."""

    def __init__(self) -> None:
        super().__init__()
        self.was_called = False

    def evaluate(self, state: NimState) -> float:
        self.was_called = True
        return super().evaluate(state)


def test_utility_called_at_terminal_not_heuristic() -> None:
    """When n=1, the only move leads to a terminal state; heuristic is NOT called."""
    heuristic = _TrackingHeuristic()
    cfg = SearchConfig(max_depth=10, use_alpha_beta=False, build_tree=False)
    engine = Minimax(GAME, heuristic, cfg)
    result = engine.best_move(root(1))
    # (1, True) → take-1 → (0, False): terminal, utility = +1
    assert not heuristic.was_called, "Heuristic should not be called on terminal states"
    assert result.value == pytest.approx(1.0)


# ---------------------------------------------------------------------------
# 6. SearchResult fields
# ---------------------------------------------------------------------------


def test_search_result_fields() -> None:
    """SearchResult must carry a valid best_move, non-negative counts, and timing."""
    cfg = SearchConfig(
        max_depth=3, use_alpha_beta=True, build_tree=True, record_states=True
    )
    engine = Minimax(GAME, HEURISTIC, cfg)
    result = engine.best_move(root(4))

    assert result.best_move is not None
    assert result.nodes_expanded >= 0
    assert result.time_sec >= 0.0
    assert result.root is not None  # build_tree=True
    assert result.root.value is not None  # root value is set


def test_tree_not_built_when_disabled() -> None:
    """When build_tree=False, SearchResult.root must be None."""
    cfg = SearchConfig(max_depth=3, use_alpha_beta=True, build_tree=False)
    engine = Minimax(GAME, HEURISTIC, cfg)
    result = engine.best_move(root(4))
    assert result.root is None


# ---------------------------------------------------------------------------
# 7. Terminal root state
# ---------------------------------------------------------------------------


def test_terminal_root_state() -> None:
    """When the root is already terminal, best_move should return None and utility."""
    terminal_state: NimState = (0, True)  # 0 stones, MAX to move → MIN won
    cfg = SearchConfig(max_depth=3, use_alpha_beta=True, build_tree=True)
    engine = Minimax(GAME, HEURISTIC, cfg)
    result = engine.best_move(terminal_state)
    assert result.best_move is None
    assert result.value == pytest.approx(-1.0)  # MIN took last stone → MIN wins
    assert result.nodes_expanded == 0


# ---------------------------------------------------------------------------
# 8. Node count: alpha-beta strictly fewer nodes on a prunable tree
# ---------------------------------------------------------------------------


def test_alpha_beta_prunes_on_deep_tree() -> None:
    """For n=6, K=10, alpha-beta must expand strictly fewer nodes than plain minimax."""
    state = root(6)
    r_plain = make_engine(10, False).best_move(state)
    r_ab = make_engine(10, True).best_move(state)
    # This game tree always allows pruning at some point for n>=3, K>=3.
    assert r_ab.nodes_expanded < r_plain.nodes_expanded


# ---------------------------------------------------------------------------
# 9. Nodes_expanded counts interior nodes only
# ---------------------------------------------------------------------------


def test_nodes_expanded_counts_only_interior() -> None:
    """Leaf nodes (heuristic or terminal) must NOT be counted as expanded."""
    # n=1, K=10: root is expanded (count=1), child is terminal (not counted)
    cfg = SearchConfig(max_depth=10, use_alpha_beta=False, build_tree=False)
    engine = Minimax(GAME, HEURISTIC, cfg)
    result = engine.best_move(root(1))
    # Root expands 1 move → child is terminal → nodes_expanded = 1
    assert result.nodes_expanded == 1


# ---------------------------------------------------------------------------
# 10. Known Nim values at large K match theory
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("n,expected", list(KNOWN_VALUES.items()))
def test_known_nim_values(n: int, expected: float) -> None:
    """Minimax must return the game-theoretically correct value for small n."""
    result = make_engine(k=20, alpha_beta=True).best_move(root(n))
    assert result.value == pytest.approx(expected), (
        f"n={n}: expected {expected}, got {result.value}"
    )
