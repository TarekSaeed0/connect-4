"""
tests.minimax_engine.fakes
=========================
Minimal fake game and heuristic used exclusively for unit-testing the engine.

**No real game is implemented here** — this is just enough logic to produce
a deterministic, hand-traceable minimax tree.

The Fake Game: Bounded Nim
--------------------------
A single pile of ``n`` stones.  On their turn a player removes 1 or 2 stones.
The player who takes the **last** stone **wins** (normal play convention).

State:  ``(stones_left: int, max_to_move: bool)``
Move:   ``int``  (1 or 2)

This game is tiny, fully deterministic, and has known minimax values for
every position, making it ideal for correctness tests.

Heuristic: ``stones_left * (+1 if max_to_move else -1)``
(A dummy heuristic — not meaningful for Nim, but good enough to test the
engine's depth cut-off and heuristic invocation.)

Hand-computed tree for ``n=3, K=∞`` (plain minimax):
------------------------------------------------------
Root (3 stones, MAX to move):
  Take 1 → (2, MIN):
    Take 1 → (1, MAX):
      Take 1 → (0, MIN): MAX took last stone → utility = +1  ← MAX wins
    Take 2 → (0, MIN): MIN has no moves, but MAX took last stone at (2,MIN)
              Wait — MIN takes from (2,MIN):
      Take 1 → (1, MAX): MAX must take, takes last → +1
      Take 2 → (0, MAX): 0 stones, terminal.  MIN took last stone → utility = -1
    MIN picks min(+1, -1) = -1
  value of (1,MAX) = +1  (MAX takes the last stone)
  MIN picks min(+1, -1) = -1
Take 2 → (1, MIN):
  Take 1 → (0, MAX): 0 stones. MIN took last stone → utility = -1
  MIN = -1
MAX picks max(-1, -1) = -1

Root value = -1 (second player wins when n=3).

For n=4 root (MAX to move):
  Take 1 → n=3 (MIN to move) → value -1 from MIN's perspective
            = -(-1) ... wait — utility is from MAX's perspective always.
  Let's trace:
  Take 1 → (3, MIN):
    Take 1 → (2, MAX): value = +1 (MAX wins from 2)
    Take 2 → (1, MAX): value = +1 (MAX takes last)
    MIN picks min(+1,+1) = +1
  Take 2 → (2, MIN):
    Take 1 → (1, MAX): value = +1
    Take 2 → (0, MAX): MIN took last → -1
    MIN picks min(+1,-1) = -1
  MAX picks max(+1,-1) = +1
Root (4 stones, MAX) = +1 (first player / MAX wins).
"""

from __future__ import annotations

from minimax_engine.game import Game
from minimax_engine.heuristic import Heuristic

# State: (stones_remaining, is_max_turn)
NimState = tuple[int, bool]
NimMove = int  # number of stones to remove (1 or 2)

# Utility values (from MAX's perspective)
_MAX_WINS: float = 1.0
_MIN_WINS: float = -1.0
_DRAW: float = 0.0


class NimGame(Game[NimState, NimMove]):
    """Bounded Nim: remove 1 or 2 stones per turn, last stone wins.

    Used only for engine tests.  The rule set is simple enough that every
    minimax value can be verified by hand.
    """

    def get_moves(self, state: NimState) -> list[NimMove]:
        """Return [1] or [1, 2] depending on stones remaining."""
        stones, _ = state
        if stones <= 0:
            return []
        if stones == 1:
            return [1]
        return [1, 2]

    def apply_move(self, state: NimState, move: NimMove) -> NimState:
        """Return a new state with *move* stones removed and turn flipped."""
        stones, is_max = state
        return (stones - move, not is_max)

    def is_terminal(self, state: NimState) -> bool:
        """Terminal when no stones remain."""
        stones, _ = state
        return stones <= 0

    def is_max_turn(self, state: NimState) -> bool:
        """Return the turn flag stored in the state."""
        _, is_max = state
        return is_max

    def utility(self, state: NimState) -> float:
        """The player who just moved took the last stone and wins.

        When ``stones == 0`` and it is now MAX's turn, MIN just took the
        last stone, so MIN wins.  And vice versa.
        """
        _, is_max = state
        # is_max is the player who is *about* to move (but can't — no stones).
        # So the opponent (the one who took the last stone) wins.
        if is_max:
            # MAX is to move but can't → MIN took last stone → MIN wins
            return _MIN_WINS
        else:
            # MIN is to move but can't → MAX took last stone → MAX wins
            return _MAX_WINS

    def move_to_str(self, move: NimMove) -> str:
        return f"take-{move}"

    def state_to_str(self, state: NimState) -> str:
        stones, is_max = state
        turn = "MAX" if is_max else "MIN"
        return f"[{'O' * stones:<5}] {stones} stones | {turn} to move"


class NimHeuristic(Heuristic[NimState]):
    """Dummy heuristic for Nim: used only to test depth cut-off.

    Returns ``+stones`` when MAX is to move, ``-stones`` when MIN is to move.
    Not game-theoretically sound — only used to verify the engine calls the
    heuristic at the right depth.
    """

    def evaluate(self, state: NimState) -> float:
        stones, is_max = state
        return float(stones) if is_max else float(-stones)


# ------------------------------------------------------------------
# Known minimax values used in tests
# ------------------------------------------------------------------

# From the hand-trace above:
#   n=1, MAX to move: MAX takes the last stone → +1
#   n=2, MAX to move: MAX takes both → +1
#   n=3, MAX to move: second player wins → -1
#   n=4, MAX to move: first player wins → +1
KNOWN_VALUES: dict[int, float] = {
    1: _MAX_WINS,
    2: _MAX_WINS,
    3: _MIN_WINS,
    4: _MAX_WINS,
}
