from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TypeVar

State = TypeVar("State")


class Heuristic[State](ABC):
    """Strategy interface for static evaluation of non-terminal positions."""

    @abstractmethod
    def evaluate(self, state: State) -> float:
        """Return a heuristic score for *state* from MAX's perspective."""
