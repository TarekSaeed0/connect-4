"""
tests.test_tree_printer
========================
Unit tests for :class:`~minimax_engine.tree_printer.TreePrinter`.

Covered properties
------------------
1. Each node's header contains the expected fields (type, move, α, β, value).
2. Leaf source tag appears on leaf nodes ("LEAF/HEURISTIC" or "LEAF/TERMINAL").
3. ``show_states=True`` includes the state string in the output.
4. ``show_states=False`` excludes the state string.
5. ``max_print_depth`` cuts off rendering at the given depth.
6. Pruned moves appear with the ``✂ PRUNED`` marker.
7. ``print_tree(None)`` prints a "not recorded" notice without crashing.
8. The convenience module-level ``print_tree`` function works.
"""

from __future__ import annotations

import io

import pytest

from minimax_engine import Minimax, SearchConfig, TreePrinter, print_tree
from minimax_engine.tree_printer import _PRUNED_MARKER
from tests.fakes import NimGame, NimHeuristic


GAME = NimGame()
HEURISTIC = NimHeuristic()


def _run_and_capture(
    n: int,
    k: int,
    alpha_beta: bool = True,
    show_states: bool = True,
    max_print_depth: int | None = None,
) -> str:
    """Run the engine and capture TreePrinter output as a string."""
    cfg = SearchConfig(
        max_depth=k,
        use_alpha_beta=alpha_beta,
        build_tree=True,
        record_states=True,
    )
    engine = Minimax(GAME, HEURISTIC, cfg)
    result = engine.best_move((n, True))

    lines: list[str] = []
    printer = TreePrinter(
        sink=lines.append,
        show_states=show_states,
        max_print_depth=max_print_depth,
    )
    printer.print_tree(result.root)
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 1. Node header contains required fields
# ---------------------------------------------------------------------------

def test_header_contains_node_type() -> None:
    output = _run_and_capture(n=3, k=2, show_states=False)
    assert "MAX" in output or "MIN" in output


def test_header_contains_move_label() -> None:
    output = _run_and_capture(n=3, k=2, show_states=False)
    # NimGame.move_to_str formats moves as "take-1" or "take-2"
    assert "take-1" in output or "take-2" in output


def test_header_contains_alpha_beta_value() -> None:
    output = _run_and_capture(n=3, k=2, show_states=False)
    assert "α=" in output
    assert "β=" in output
    assert "value=" in output


# ---------------------------------------------------------------------------
# 2. Leaf source tag
# ---------------------------------------------------------------------------

def test_terminal_leaf_has_terminal_tag() -> None:
    """With large K, some leaves will be terminal → tag LEAF/TERMINAL."""
    output = _run_and_capture(n=3, k=10, show_states=False)
    assert "LEAF/TERMINAL" in output


def test_heuristic_leaf_has_heuristic_tag() -> None:
    """With K=1, all non-terminal children at depth 1 are heuristic leaves."""
    # n=4: root has moves [1,2]. Children at depth 1 are (3,MIN) and (2,MIN).
    # Neither is terminal → heuristic is called.
    output = _run_and_capture(n=4, k=1, show_states=False)
    assert "LEAF/HEURISTIC" in output


# ---------------------------------------------------------------------------
# 3. show_states=True includes state string
# ---------------------------------------------------------------------------

def test_show_states_true_includes_board() -> None:
    output = _run_and_capture(n=3, k=2, show_states=True)
    # NimGame.state_to_str includes "stones"
    assert "stones" in output


# ---------------------------------------------------------------------------
# 4. show_states=False excludes state string
# ---------------------------------------------------------------------------

def test_show_states_false_excludes_board() -> None:
    output = _run_and_capture(n=3, k=2, show_states=False)
    assert "stones" not in output


# ---------------------------------------------------------------------------
# 5. max_print_depth limits output
# ---------------------------------------------------------------------------

def test_max_print_depth_zero_shows_only_root() -> None:
    """With max_print_depth=0, only the root node is rendered."""
    output = _run_and_capture(n=4, k=3, show_states=False, max_print_depth=0)
    # With depth limit 0, only the root appears; no "take-1" / "take-2" in children
    # The root itself has move "<root>" — children have take-N moves.
    lines = [l for l in output.splitlines() if "take-" in l]
    assert len(lines) == 0, f"Expected no child nodes, got: {output}"


def test_max_print_depth_limits_depth() -> None:
    """With max_print_depth=1, only depth-0 and depth-1 nodes appear."""
    output_limited = _run_and_capture(n=5, k=4, show_states=False, max_print_depth=1)
    output_full = _run_and_capture(n=5, k=4, show_states=False, max_print_depth=None)
    # The limited output should be strictly shorter than the full output
    assert len(output_limited) < len(output_full)


# ---------------------------------------------------------------------------
# 6. Pruned moves marker
# ---------------------------------------------------------------------------

def test_pruned_moves_appear_with_marker() -> None:
    """When alpha-beta prunes siblings, the ✂ PRUNED marker appears."""
    # n=4, k=4 with alpha-beta on a game that has known pruning
    output = _run_and_capture(n=5, k=4, alpha_beta=True, show_states=False)
    # At least one pruning should occur in a 5-stone, depth-4 tree
    assert _PRUNED_MARKER in output


def test_no_pruned_marker_without_alpha_beta() -> None:
    """Without alpha-beta, no pruning occurs and the marker must not appear."""
    output = _run_and_capture(n=5, k=4, alpha_beta=False, show_states=False)
    assert _PRUNED_MARKER not in output


# ---------------------------------------------------------------------------
# 7. None root prints notice, not crash
# ---------------------------------------------------------------------------

def test_none_root_prints_notice() -> None:
    lines: list[str] = []
    printer = TreePrinter(sink=lines.append)
    printer.print_tree(None)
    assert len(lines) == 1
    assert "not recorded" in lines[0].lower()


# ---------------------------------------------------------------------------
# 8. Module-level print_tree convenience function
# ---------------------------------------------------------------------------

def test_module_level_print_tree() -> None:
    """The module-level print_tree() convenience function must not crash."""
    cfg = SearchConfig(max_depth=2, use_alpha_beta=True, build_tree=True)
    engine = Minimax(GAME, HEURISTIC, cfg)
    result = engine.best_move((3, True))

    lines: list[str] = []
    print_tree(result.root, sink=lines.append, show_states=False)
    assert len(lines) > 0


# ---------------------------------------------------------------------------
# 9. Root node value present in output
# ---------------------------------------------------------------------------

def test_root_value_in_output() -> None:
    """The root node's backed-up value must appear in the output."""
    cfg = SearchConfig(max_depth=3, use_alpha_beta=True, build_tree=True)
    engine = Minimax(GAME, HEURISTIC, cfg)
    result = engine.best_move((4, True))

    lines: list[str] = []
    TreePrinter(sink=lines.append, show_states=False).print_tree(result.root)
    output = "\n".join(lines)

    # value=1.00 should appear for n=4 (MAX wins)
    assert "value=1.00" in output
