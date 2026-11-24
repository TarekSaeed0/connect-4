
from __future__ import annotations

import time
from typing import Any, Generic, TypeVar

from .config import SearchConfig
from .game import Game
from .heuristic import Heuristic
from .node import SearchNode, SearchResult

State = TypeVar("State")
Move = TypeVar("Move")

# Named infinity constant used for alpha-beta window initialisation.
# Using a named constant avoids magic literals and makes the initial
# window [−∞, +∞] self-documenting.
_INF: float = float("inf")


class Minimax(Generic[State, Move]):
    """Minimax search engine with optional alpha-beta pruning.
    """

    def __init__(
        self,
        game: Game[State, Move],
        heuristic: Heuristic[State],
        config: SearchConfig,
    ) -> None:
        self._game = game
        self._heuristic = heuristic
        self._cfg = config

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def best_move(self, state: State) -> SearchResult:
        """Run the search from *state* and return the best move + metadata.
        """
        self._nodes_expanded: int = 0

        root_node: SearchNode | None = None
        if self._cfg.build_tree:
            root_node = SearchNode(
                move="<root>",
                is_max=self._game.is_max_turn(state),
                depth=0,
                state_str=(
                    self._game.state_to_str(state)
                    if self._cfg.record_states
                    else ""
                ),
                alpha=-_INF,
                beta=_INF,
            )

        t_start = time.perf_counter()

        best_move_obj, value = self._search(
            state=state,
            depth=0,
            alpha=-_INF,
            beta=_INF,
            node=root_node,
        )

        t_end = time.perf_counter()

        if root_node is not None:
            root_node.value = value

        return SearchResult(
            best_move=best_move_obj,
            value=value,
            nodes_expanded=self._nodes_expanded,
            time_sec=t_end - t_start,
            root=root_node,
        )

    # ------------------------------------------------------------------
    # Private recursive search
    # ------------------------------------------------------------------

    def _search(
        self,
        state: State,
        depth: int,
        alpha: float,
        beta: float,
        node: SearchNode | None,
    ) -> tuple[Any, float]:
        """Recursively evaluate *state* and return ``(best_move, value)``.

        Returns
        -------
        tuple[Move | None, float]
            The best move from this position and its backed-up value.
        """
        # ------------------------------------------------------------------
        # Base case 1: terminal state — use exact utility
        # ------------------------------------------------------------------
        if self._game.is_terminal(state):
            val = self._game.utility(state)
            if node is not None:
                node.is_leaf = True
                node.leaf_source = "terminal"
                node.value = val
            return None, val

        # ------------------------------------------------------------------
        # Base case 2: depth cut-off — use heuristic estimate
        # ------------------------------------------------------------------
        if depth >= self._cfg.max_depth:
            val = self._heuristic.evaluate(state)
            if node is not None:
                node.is_leaf = True
                node.leaf_source = "heuristic"
                node.value = val
            return None, val

        # ------------------------------------------------------------------
        # Recursive case: expand children
        # ------------------------------------------------------------------
        self._nodes_expanded += 1

        moves = self._game.get_moves(state)
        moves = self._game.order_moves(state, moves)

        is_max = self._game.is_max_turn(state)
        best_move: Any = moves[0] if moves else None
        best_val: float = -_INF if is_max else _INF

        for move in moves:
            child_state = self._game.apply_move(state, move)

            # Build child node for tree recording
            child_node: SearchNode | None = None
            if node is not None:
                child_node = SearchNode(
                    move=self._game.move_to_str(move),
                    is_max=self._game.is_max_turn(child_state),
                    depth=depth + 1,
                    state_str=(
                        self._game.state_to_str(child_state)
                        if self._cfg.record_states
                        else ""
                    ),
                    alpha=alpha,
                    beta=beta,
                )
                node.children.append(child_node)

            _, child_val = self._search(
                state=child_state,
                depth=depth + 1,
                alpha=alpha,
                beta=beta,
                node=child_node,
            )

            # Update best value and best move
            if is_max:
                if child_val > best_val:
                    best_val = child_val
                    best_move = move
                # Alpha update: MAX raises the floor
                if self._cfg.use_alpha_beta:
                    if best_val > alpha:
                        alpha = best_val
                    # Beta cut-off: MIN already has a path ≤ beta, so MAX
                    # cannot improve further — prune remaining siblings.
                    # Condition: alpha >= beta means the current subtree
                    # value is at least as good for MAX as beta, so MIN
                    # will never allow this branch from an ancestor.
                    if alpha >= beta:
                        # Record pruned siblings in the tree node
                        if node is not None:
                            remaining = moves[moves.index(move) + 1 :]
                            node.pruned_moves = [
                                self._game.move_to_str(m) for m in remaining
                            ]
                        break
            else:  # MIN node
                if child_val < best_val:
                    best_val = child_val
                    best_move = move
                # Beta update: MIN lowers the ceiling
                if self._cfg.use_alpha_beta:
                    if best_val < beta:
                        beta = best_val
                    # Alpha cut-off: MAX already has a path ≥ alpha, so MIN
                    # cannot improve further — prune remaining siblings.
                    # Condition: beta <= alpha means the subtree value is at
                    # most as good for MIN as alpha, so MAX won't play here.
                    if beta <= alpha:
                        if node is not None:
                            remaining = moves[moves.index(move) + 1 :]
                            node.pruned_moves = [
                                self._game.move_to_str(m) for m in remaining
                            ]
                        break

        # Propagate backed-up value to the recorded node
        if node is not None:
            node.value = best_val

        return best_move, best_val
