from typing import override

from connect_4.constants import CONNECT_4_COLUMNS, CONNECT_4_ROWS
from minimax_engine import Game

from .state import Connect4State


class Connect4Game(Game[Connect4State, int]):
    TERMINAL_SCALE = 1000

    def __init__(self, max_starts: bool = False):
        self.max_starts = max_starts

        # Masks that are 1 for the bits in a column (excluding bits in the sentinel row)
        # and 0 everywhere else.
        self._column_masks = [
            ((1 << CONNECT_4_ROWS) - 1) << (c * (CONNECT_4_ROWS + 1))
            for c in range(CONNECT_4_COLUMNS)
        ]
        # Mask that is 1 for the bottom row and 0 everywhere else.
        self._bottom_mask = [
            1 << (c * (CONNECT_4_ROWS + 1)) for c in range(CONNECT_4_COLUMNS)
        ]
        # Masks that are 1 for the top bit in a column (the one right under the sentinel row)
        # and 0 everywhere else, used for checking if a column is full.
        self._top_mask = [
            1 << (c * (CONNECT_4_ROWS + 1) + CONNECT_4_ROWS - 1)
            for c in range(CONNECT_4_COLUMNS)
        ]

        self._shifts = (
            1,
            (CONNECT_4_ROWS + 1),
            (CONNECT_4_ROWS + 1) + 1,
            (CONNECT_4_ROWS + 1) - 1,
        )

        self.windows = self._build_windows()

    def initial_state(self) -> Connect4State:
        return Connect4State(0, 0, self.max_starts)

    def _index(self, c: int, r: int) -> int:
        return c * (CONNECT_4_ROWS + 1) + r

    def _build_windows(self) -> list[int]:
        windows = []
        for c in range(CONNECT_4_COLUMNS):
            for r in range(CONNECT_4_ROWS):
                for dc, dr in ((0, 1), (1, 0), (1, 1), (1, -1)):
                    if (
                        0 <= c + 3 * dc < CONNECT_4_COLUMNS
                        and 0 <= r + 3 * dr < CONNECT_4_ROWS
                    ):
                        mask = 0
                        for i in range(4):
                            mask |= 1 << self._index(c + i * dc, r + i * dr)
                        windows.append(mask)
        return windows

    @override
    def get_moves(self, state: Connect4State) -> list[int]:
        """A column is playable if its top playable cell is empty."""
        mask = state.max_bitboard | state.min_bitboard
        return [c for c in range(CONNECT_4_COLUMNS) if not (mask & self._top_mask[c])]

    @override
    def apply_move(self, state: Connect4State, move: int) -> Connect4State:
        """Drop a disc in column move and return the new state."""
        mask = state.max_bitboard | state.min_bitboard

        # Adding the column's bottom bit to the occupancy mask makes the carry
        # ripple through the stacked discs and land on the first empty cell.
        bit = (mask + self._bottom_mask[move]) & self._column_masks[move]
        if not bit:
            raise ValueError(f"Column {move} is full")

        if state.is_max_turn:
            mine = state.max_bitboard | bit
            gained = self._new_fours(mine, bit)

            return Connect4State(
                mine,
                state.min_bitboard,
                False,
                state.max_score + gained,
                state.min_score,
            )
        else:
            mine = state.min_bitboard | bit
            gained = self._new_fours(mine, bit)

            return Connect4State(
                state.max_bitboard,
                mine,
                True,
                state.max_score,
                state.min_score + gained,
            )

    @override
    def is_terminal(self, state: Connect4State) -> bool:
        """The game ends only when the board is full."""
        return state.filled == CONNECT_4_ROWS * CONNECT_4_COLUMNS

    @override
    def is_max_turn(self, state: Connect4State) -> bool:
        return state.is_max_turn

    @override
    def utility(self, state: Connect4State) -> float:
        """Exact terminal value from MAX's view: > 0 if MAX has more fours."""
        return (state.max_score - state.min_score) * self.TERMINAL_SCALE

    @override
    def order_moves(self, state: Connect4State, moves: list[int]) -> list[int]:
        """Center-first ordering to improve alpha-beta cutoffs."""
        center = (CONNECT_4_COLUMNS - 1) / 2

        return sorted(moves, key=lambda c: abs(c - center))

    @override
    def move_to_str(self, move: int) -> str:
        return f"column {move + 1}"

    @override
    def state_to_str(self, state: Connect4State) -> str:
        """Compact one-line form for tree output: rows top->bottom."""
        rows = "/".join(
            self._row_str(state, r) for r in range(CONNECT_4_ROWS - 1, -1, -1)
        )
        return f"[{rows}] MAX={state.max_score} MIN={state.min_score}"

    def _new_fours(self, bitboard: int, bit: int) -> int:
        """Count the connected-fours, in bitboard, that contain *bit*.

        For a shift d, `f` has a 1 at every start position s where cells
        s, s+d, s+2d, s+3d are all set. A four contains the new disc n iff its
        start is n, n-d, n-2d or n-3d, i.e. one of bit, bit>>d, bit>>2d, bit>>3d.
        The sentinel row prevents false fours that wrap across columns.
        """
        total = 0
        for d in self._shifts:
            f = bitboard & (bitboard >> d) & (bitboard >> 2 * d) & (bitboard >> 3 * d)
            if f:
                near = bit | (bit >> d) | (bit >> 2 * d) | (bit >> 3 * d)
                total += (f & near).bit_count()
        return total

    def _row_str(self, state: Connect4State, r: int) -> str:
        out = []
        for c in range(CONNECT_4_COLUMNS):
            b = 1 << self._index(c, r)
            out.append(
                "X"
                if state.max_bitboard & b
                else "O"
                if state.min_bitboard & b
                else "."
            )
        return "".join(out)

    def render(
        self, state: Connect4State, max_symbol: str = "X", min_symbol: str = "O"
    ) -> str:
        """Multi-line board for the console UI."""
        lines = [" ".join(str(c + 1) for c in range(CONNECT_4_COLUMNS))]
        for r in range(CONNECT_4_ROWS - 1, -1, -1):
            row = (
                self._row_str(state, r)
                .replace("X", max_symbol)
                .replace("O", min_symbol)
            )
            lines.append(" ".join(row))
        lines.append(
            f"Score -> MAX ({max_symbol}): {state.max_score} | MIN ({min_symbol}): {state.min_score}"
        )
        return "\n".join(lines)
