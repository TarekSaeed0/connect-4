
from __future__ import annotations

from typing import Callable, TextIO

from .node import SearchNode

# Indentation unit per depth level
_INDENT = "    "

# Visual markers
_PRUNED_MARKER = "✂ PRUNED"
_MAX_LABEL = "MAX"
_MIN_LABEL = "MIN"


class TreePrinter:
    """Formats a :class:`~minimax_engine.node.SearchNode` tree as readable text.

    Examples
    --------
    ::

        result = engine.best_move(state)
        printer = TreePrinter(show_states=True, max_print_depth=3)
        printer.print_tree(result.root)
    """

    def __init__(
        self,
        sink: Callable[[str], None] | None = None,
        show_states: bool = True,
        max_print_depth: int | None = None,
    ) -> None:
        # Default sink: print() already adds a newline, so we wrap it to
        # match the expected ``sink(str)`` signature.
        self._sink: Callable[[str], None] = sink if sink is not None else print
        self._show_states = show_states
        self._max_print_depth = max_print_depth

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def print_tree(self, root: SearchNode | None) -> None:
        """Render *root* and its entire subtree to the configured sink.
        """
        if root is None:
            self._sink("(Tree not recorded — set build_tree=True in SearchConfig)")
            return
        self._render_node(root, prefix="", is_last=True)

    def _render_node(
        self, node: SearchNode, prefix: str, is_last: bool
    ) -> None:
        """Recursively render *node* using box-drawing characters.

        """
        if (
            self._max_print_depth is not None
            and node.depth > self._max_print_depth
        ):
            return

        connector = "└── " if is_last else "├── "
        child_prefix = prefix + ("    " if is_last else "│   ")

        # ------------------------------------------------------------------
        # Header line: type, move, alpha, beta, value
        # ------------------------------------------------------------------
        node_type = node.node_type
        move_label = node.move if node.move else "<root>"
        alpha_str = _fmt_float(node.alpha)
        beta_str = _fmt_float(node.beta)
        value_str = node.value_str

        leaf_tag = ""
        if node.is_leaf:
            source = node.leaf_source or "?"
            leaf_tag = f"  [LEAF/{source.upper()}]"

        header = (
            f"{prefix}{connector}"
            f"[{node_type}] move={move_label}"
            f"  α={alpha_str}  β={beta_str}"
            f"  value={value_str}"
            f"{leaf_tag}"
        )
        self._sink(header)

        # ------------------------------------------------------------------
        # State (board) display
        # ------------------------------------------------------------------
        if self._show_states and node.state_str:
            for board_line in node.state_str.splitlines():
                self._sink(f"{child_prefix}{board_line}")

        # ------------------------------------------------------------------
        # Pruned siblings marker
        # ------------------------------------------------------------------
        if node.pruned_moves:
            pruned_str = ", ".join(node.pruned_moves)
            self._sink(f"{child_prefix}{_PRUNED_MARKER}: [{pruned_str}]")

        # ------------------------------------------------------------------
        # Children (depth check applied inside recursive call)
        # ------------------------------------------------------------------
        for i, child in enumerate(node.children):
            is_last_child = i == len(node.children) - 1
            self._render_node(child, prefix=child_prefix, is_last=is_last_child)


# ------------------------------------------------------------------
# Module-level convenience function
# ------------------------------------------------------------------

def print_tree(
    root: SearchNode | None,
    sink: Callable[[str], None] | None = None,
    show_states: bool = True,
    max_print_depth: int | None = None,
) -> None:
    """Convenience wrapper: create a :class:`TreePrinter` and call it immediately.
    """
    TreePrinter(
        sink=sink,
        show_states=show_states,
        max_print_depth=max_print_depth,
    ).print_tree(root)


# ------------------------------------------------------------------
# Private helpers
# ------------------------------------------------------------------

def _fmt_float(value: float) -> str:
    """Format a float, replacing ±infinity with readable symbols."""
    if value == float("inf"):
        return "+∞"
    if value == float("-inf"):
        return "-∞"
    return f"{value:.2f}"
