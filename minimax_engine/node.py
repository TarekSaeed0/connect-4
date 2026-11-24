

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal



_ROOT_LABEL = "<root>"


LeafSource = Literal["heuristic", "terminal"]


@dataclass
class SearchNode:

    move: str = _ROOT_LABEL
    is_max: bool = True
    depth: int = 0
    state_str: str = ""
    alpha: float = 0.0
    beta: float = 0.0
    value: float | None = None
    is_leaf: bool = False
    leaf_source: LeafSource | None = None
    pruned_moves: list[str] = field(default_factory=list)
    children: list["SearchNode"] = field(default_factory=list)

    @property
    def node_type(self) -> str:
        """Return ``"MAX"`` or ``"MIN"`` based on :attr:`is_max`."""
        return "MAX" if self.is_max else "MIN"

    @property
    def value_str(self) -> str:
        """Return :attr:`value` formatted to two decimal places, or ``"?"``."""
        if self.value is None:
            return "?"
        return f"{self.value:.2f}"


@dataclass
class SearchResult:

    best_move: object  # actual Move type, kept generic
    value: float
    nodes_expanded: int
    time_sec: float
    root: SearchNode | None = None
