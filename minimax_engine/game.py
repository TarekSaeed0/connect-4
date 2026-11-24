
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Generic, TypeVar

State = TypeVar("State")
Move = TypeVar("Move")


class Game(ABC, Generic[State, Move]):
    """Interface that a concrete game must implement to use the Minimax engine.
    """

    @abstractmethod
    def get_moves(self, state: State) -> list[Move]:
        """Return all legal moves available from *state*.
        """

    @abstractmethod
    def apply_move(self, state: State, move: Move) -> State:
        """Apply *move* to *state* and return the resulting **new** state.
        """

    @abstractmethod
    def is_terminal(self, state: State) -> bool:
        """Return ``True`` if *state* is a game-over position.
        """

    @abstractmethod
    def is_max_turn(self, state: State) -> bool:
        """Return ``True`` when it is the MAX (computer / AI) player's turn.
        """

    @abstractmethod
    def utility(self, state: State) -> float:
        """Return the exact terminal value of *state* from MAX's perspective.
        """

    def order_moves(self, state: State, moves: list[Move]) -> list[Move]:
        """Re-order *moves* to improve alpha-beta pruning efficiency.
        """
        return moves

    def move_to_str(self, move: Move) -> str:
        """Convert *move* to a human-readable string for tree output.
        """
        return str(move)

    def state_to_str(self, state: State) -> str:
        """Convert *state* to a human-readable string for tree output.
        """
        return str(state)
