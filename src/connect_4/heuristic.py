from typing import override

from minimax_engine.heuristic import Heuristic

from .constants import CONNECT_4_COLUMNS
from .game import Connect4Game
from .state import Connect4State


class Connect4Heuristic(Heuristic[Connect4State]):
    """Static evaluation of a non-terminal Connect 4 position (MAX's view).

    Factors:
      1. Score difference: fours already completed (dominant term).
      2. Open windows: 4-cell windows containing discs of only one player
         (rest empty) are potential fours, weighted by how many discs they
         hold (3 >> 2 >> 1). MAX's windows add, MIN's subtract.
      3. Center control: discs in central columns belong to more windows.
    """

    def __init__(
        self,
        game: Connect4Game,
        score_weight: float = 100,
        window_weight: tuple[float, float, float] = (0.2, 2, 5),
        center_weight: float = 0.5,
    ):
        self.game = game
        self.score_weight = score_weight
        self.window_weight = (0, *window_weight)

        center = (CONNECT_4_COLUMNS - 1) / 2

        self._column_weight = [
            center_weight * (1 - abs(c - center) / center)
            for c in range(CONNECT_4_COLUMNS)
        ]

    @override
    def evaluate(self, state: Connect4State) -> float:
        if self.game.is_terminal(state):
            return self.game.utility(state)

        value = (state.max_score - state.min_score) * self.score_weight

        for window in self.game.windows:
            a = (state.max_bitboard & window).bit_count()
            b = (state.min_bitboard & window).bit_count()
            if a and not b:
                value += self.window_weight[a] if a < 4 else 0  # noqa: PLR2004
            elif b and not a:
                value -= self.window_weight[b] if b < 4 else 0  # noqa: PLR2004

        for column, column_mask in enumerate(self.game._column_masks):
            value += self._column_weight[column] * (
                (state.max_bitboard & column_mask).bit_count()
                - (state.min_bitboard & column_mask).bit_count()
            )

        return value
