from __future__ import annotations

import pytest

from connect_4.game import Connect4Game
from connect_4.heuristic import Connect4Heuristic


@pytest.fixture
def game() -> Connect4Game:
    """A Connect 4 game where MIN moves first (the default)."""
    return Connect4Game()


@pytest.fixture
def max_first_game() -> Connect4Game:
    return Connect4Game(max_starts=True)


@pytest.fixture
def heuristic(game: Connect4Game) -> Connect4Heuristic:
    return Connect4Heuristic(game)
