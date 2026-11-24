

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class SearchConfig:
    """Immutable* configuration for one Minimax search run.

    Parameters
    ----------
    max_depth:
        Maximum search depth, also called *K* in the assignment.  Nodes at
        this depth are scored by the heuristic rather than expanded further.
        Must be ≥ 1.
    use_alpha_beta:
        When ``True`` (default) alpha-beta pruning is applied, potentially
        skipping large subtrees.  Set to ``False`` for plain Minimax (useful
        for benchmarking and correctness verification).
    build_tree:
        When ``True`` (default) the engine records the full search tree as a
        :class:`~minimax_engine.node.SearchNode` hierarchy, available via
        :attr:`~minimax_engine.node.SearchResult.root`.  Set to ``False``
        for maximum speed (e.g. production runs where the tree is not needed).
    record_states:
        When ``True`` (default, requires *build_tree*) each
        :class:`~minimax_engine.node.SearchNode` stores the string
        representation of its game state (via
        :meth:`~minimax_engine.game.Game.state_to_str`).  Set to ``False``
        to reduce memory usage when states are large.

    Notes
    -----
    * ``record_states=True`` has no effect when ``build_tree=False``.
    * This dataclass is intentionally not frozen so callers can tweak
      individual fields between searches without constructing a new object;
      treat it as logically immutable during a single search.
    """

    max_depth: int
    use_alpha_beta: bool = True
    build_tree: bool = True
    record_states: bool = True

    def __post_init__(self) -> None:
        if self.max_depth < 1:
            raise ValueError(
                f"max_depth must be >= 1, got {self.max_depth!r}"
            )
