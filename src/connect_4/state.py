from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Connect4State:
    """
    Bitboard layout
    ----------------------------------------------
    Each column occupies CONNECT_4_ROWS + 1 consecutive bits; the extra top bit is an always-
    empty sentinel that stops lines from wrapping between columns.

        bit index = column * (CONNECT_4_ROWS + 1) + row

        .  .  .  .  .  .  .  sentinel row
        5 12 19 26 33 40 47
        4 11 18 25 32 39 46
        3 10 17 24 31 38 45
        2  9 16 23 30 37 44
        1  8 15 22 29 36 43
        0  7 14 21 28 35 42
    """

    max_bitboard: int
    min_bitboard: int
    is_max_turn: bool
    max_score: int = 0
    min_score: int = 0

    @property
    def filled(self) -> int:
        """Number of discs on the board."""
        return (self.max_bitboard | self.min_bitboard).bit_count()
