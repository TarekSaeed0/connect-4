"""Game session, heuristic explanation and benchmarking (no GUI imports).

Everything the screens need to *know* lives here; the screens only draw it.

* :class:`Settings`      - what the player chose before the game (K, colours...).
* :class:`GameSession`   - one game: alternating human / computer turns, with the
  full search result (tree, nodes expanded, time) kept for every computer turn.
* :class:`ExplainedHeuristic` - the project's heuristic plus a breakdown of *why*
  a board got its value, so the GUI can show the heuristic's factors.
* :func:`run_benchmark`  - the K-sweep used for the report's performance analysis.
"""

from __future__ import annotations

import random
import re
import threading
from collections.abc import Callable
from dataclasses import dataclass, field, replace

from connect_4.constants import CONNECT_4_COLUMNS, CONNECT_4_ROWS
from connect_4.game import Connect4Game
from connect_4.heuristic import Connect4Heuristic
from connect_4.state import Connect4State
from minimax_engine import (
    BenchmarkRow,
    Minimax,
    SearchConfig,
    SearchNode,
    SearchResult,
    TreePrinter,
)

from .palette import Players, other_color

ROWS, COLS = CONNECT_4_ROWS, CONNECT_4_COLUMNS
Cell = tuple[int, int]  # (row from the top, column), both 0-based

EMPTY, COMPUTER, HUMAN = 0, 1, 2
DEFAULT_WINDOW_WEIGHTS = (0.2, 2.0, 5.0)


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Settings:
    """Everything chosen on the setup screen (immutable; use ``replace``)."""

    depth: int = 4  # K, the number of plies searched before the heuristic is applied
    human_first: bool = True
    human_color: str = "red"
    use_alpha_beta: bool = True
    record_tree: bool = True  # required for the tree view and the report figures
    console_trace: bool = False  # also print each tree to the console
    score_weight: float = 100.0
    window_weights: tuple[float, float, float] = DEFAULT_WINDOW_WEIGHTS
    center_weight: float = 0.5

    @property
    def players(self) -> Players:
        return Players(computer=other_color(self.human_color), human=self.human_color)

    def with_default_weights(self) -> Settings:
        return replace(
            self,
            score_weight=100.0,
            window_weights=DEFAULT_WINDOW_WEIGHTS,
            center_weight=0.5,
        )


# ---------------------------------------------------------------------------
# Board helpers
# ---------------------------------------------------------------------------
def state_grid(state: Connect4State) -> list[list[int]]:
    """Return the board as ``ROWS`` lists (top row first) of EMPTY/COMPUTER/HUMAN."""
    grid = []
    for top_row in range(ROWS):
        r = ROWS - 1 - top_row  # bit rows count from the bottom
        row = []
        for c in range(COLS):
            bit = 1 << (c * (ROWS + 1) + r)
            row.append(
                COMPUTER
                if state.max_bitboard & bit
                else HUMAN
                if state.min_bitboard & bit
                else EMPTY
            )
        grid.append(row)
    return grid


def grid_to_state(
    grid: list[list[int]], max_score: int, min_score: int, is_max_turn: bool
) -> Connect4State:
    """Inverse of :func:`state_grid` (used to re-score boards stored as text)."""
    max_bb = min_bb = 0
    for top_row, row in enumerate(grid):
        r = ROWS - 1 - top_row
        for c, value in enumerate(row):
            bit = 1 << (c * (ROWS + 1) + r)
            if value == COMPUTER:
                max_bb |= bit
            elif value == HUMAN:
                min_bb |= bit
    return Connect4State(max_bb, min_bb, is_max_turn, max_score, min_score)


_STATE_RE = re.compile(
    r"^\[(?P<rows>[^\]]*)\]\s*MAX=(?P<max>\d+)\s*MIN=(?P<min>\d+)\s*$"
)


def parse_state_str(text: str) -> tuple[list[list[int]], int, int] | None:
    """Parse ``Connect4Game.state_to_str`` output back into (grid, MAX score, MIN score)."""
    match = _STATE_RE.match(text.strip())
    if not match:
        return None
    rows = match["rows"].split("/")
    if len(rows) != ROWS or any(len(r) != COLS for r in rows):
        return None
    symbols = {"X": COMPUTER, "O": HUMAN, ".": EMPTY}
    return (
        [[symbols[ch] for ch in row] for row in rows],
        int(match["max"]),
        int(match["min"]),
    )


def find_fours(grid: list[list[int]]) -> dict[int, list[list[Cell]]]:
    """Every connected-four on the board, grouped by owner (overlaps counted separately)."""
    found: dict[int, list[list[Cell]]] = {COMPUTER: [], HUMAN: []}
    for r in range(ROWS):
        for c in range(COLS):
            owner = grid[r][c]
            if owner == EMPTY:
                continue
            for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
                cells = [(r + i * dr, c + i * dc) for i in range(4)]
                if all(
                    0 <= rr < ROWS and 0 <= cc < COLS and grid[rr][cc] == owner
                    for rr, cc in cells
                ):
                    found[owner].append(cells)
    return found


def column_of(move_label: str) -> int | None:
    """``"column 4"`` -> 3.  Returns ``None`` for the root label."""
    match = re.search(r"(\d+)$", move_label)
    return int(match.group(1)) - 1 if match else None


# ---------------------------------------------------------------------------
# Heuristic with an explanation
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Breakdown:
    """Why a board is worth what it is worth (all from the computer's point of view)."""

    terminal: bool
    score_diff: int  # computer fours minus human fours
    score_term: float  # score_diff * weight (or the exact utility if terminal)
    # one entry per window size 1..3: (computer windows, human windows, net contribution)
    windows: tuple[tuple[int, int, float], ...]
    center_term: float
    total: float


class ExplainedHeuristic(Connect4Heuristic):
    """The project's heuristic, plus :meth:`explain` for the GUI.

    ``explain`` mirrors :meth:`Connect4Heuristic.evaluate` term by term (its
    ``total`` always equals ``evaluate``), so the numbers shown in the
    inspector are the numbers the search actually used.
    """

    def explain(self, state: Connect4State) -> Breakdown:
        diff = state.max_score - state.min_score
        if self.game.is_terminal(state):
            exact = self.game.utility(state)
            return Breakdown(True, diff, exact, (), 0.0, exact)

        score_term = diff * self.score_weight
        counts_max = [0, 0, 0, 0]
        counts_min = [0, 0, 0, 0]
        for window in self.game.windows:
            a = (state.max_bitboard & window).bit_count()
            b = (state.min_bitboard & window).bit_count()
            if a and not b and a < 4:
                counts_max[a] += 1
            elif b and not a and b < 4:
                counts_min[b] += 1
        windows = tuple(
            (
                counts_max[n],
                counts_min[n],
                (counts_max[n] - counts_min[n]) * self.window_weight[n],
            )
            for n in (1, 2, 3)
        )

        center_term = 0.0
        for column, mask in enumerate(self.game._column_masks):
            center_term += self._column_weight[column] * (
                (state.max_bitboard & mask).bit_count()
                - (state.min_bitboard & mask).bit_count()
            )
        total = score_term + sum(w[2] for w in windows) + center_term
        return Breakdown(False, diff, score_term, windows, center_term, total)


# ---------------------------------------------------------------------------
# Game session
# ---------------------------------------------------------------------------
@dataclass
class Turn:
    """One disc dropped, by either player."""

    ply: int  # 1-based move number
    player: str  # "human" | "computer"
    column: int  # 0-based
    before: Connect4State
    after: Connect4State
    search: SearchResult | None = None  # computer turns only
    depth: int | None = None
    alpha_beta: bool | None = None
    column_values: dict[int, float] = field(default_factory=dict)

    @property
    def gained(self) -> int:
        """Connected-fours completed by this move."""
        if self.player == "computer":
            return self.after.max_score - self.before.max_score
        return self.after.min_score - self.before.min_score

    @property
    def nodes(self) -> int | None:
        return self.search.nodes_expanded if self.search else None

    @property
    def time_ms(self) -> float | None:
        return self.search.time_sec * 1000 if self.search else None


class GameSession:
    """One game of Connect 4, human (MIN) against the minimax agent (MAX)."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.players = settings.players
        self.game = Connect4Game(max_starts=not settings.human_first)
        self.heuristic = ExplainedHeuristic(
            self.game,
            score_weight=settings.score_weight,
            window_weight=settings.window_weights,
            center_weight=settings.center_weight,
        )
        self.start_state = self.game.initial_state()
        self.turns: list[Turn] = []

    # -- Queries -------------------------------------------------------------
    @property
    def state(self) -> Connect4State:
        return self.turns[-1].after if self.turns else self.start_state

    @property
    def is_over(self) -> bool:
        return self.game.is_terminal(self.state)

    @property
    def human_to_move(self) -> bool:
        return not self.is_over and not self.state.is_max_turn

    @property
    def legal_columns(self) -> list[int]:
        return sorted(self.game.get_moves(self.state))

    @property
    def computer_turns(self) -> list[Turn]:
        return [t for t in self.turns if t.player == "computer"]

    def result(self) -> str:
        """``"human"``, ``"computer"``, ``"draw"``, or ``"playing"``."""
        if not self.is_over:
            return "playing"
        diff = self.state.max_score - self.state.min_score
        return "computer" if diff > 0 else "human" if diff < 0 else "draw"

    # -- Moves ---------------------------------------------------------------
    def play_human(self, column: int) -> Turn:
        if not self.human_to_move:
            raise ValueError("It is not the human's turn")
        if column not in self.legal_columns:
            raise ValueError(f"Column {column + 1} is full")
        return self._push("human", column)

    def think(self) -> Turn:
        """Run minimax for the computer and play its move (blocking - run in a thread)."""
        if self.is_over or not self.state.is_max_turn:
            raise ValueError("It is not the computer's turn")
        cfg = SearchConfig(
            max_depth=self.settings.depth,
            use_alpha_beta=self.settings.use_alpha_beta,
            build_tree=self.settings.record_tree,
            record_states=self.settings.record_tree,
        )
        result = Minimax(self.game, self.heuristic, cfg).best_move(self.state)
        column = int(result.best_move)  # type: ignore[arg-type]

        values: dict[int, float] = {}
        if result.root is not None:
            for child in result.root.children:
                col = column_of(child.move)
                if col is not None and child.value is not None:
                    values[col] = child.value

        turn = self._push("computer", column, result, values)
        if self.settings.console_trace and result.root is not None:
            print(
                f"\n=== Move {turn.ply}: computer search tree (K={self.settings.depth}) ==="
            )
            TreePrinter(show_states=True).print_tree(result.root)
            print(
                f"=== chose column {column + 1} | value {result.value:.2f} | "
                f"nodes expanded {result.nodes_expanded} | {result.time_sec * 1000:.1f} ms ==="
            )
        return turn

    def play_random_human(self, rng: random.Random | None = None) -> Turn:
        """Drop a disc for the human in a random legal column (used by auto-play)."""
        return self.play_human((rng or random).choice(self.legal_columns))

    def undo_round(self) -> bool:
        """Take back the human's last move and everything after it."""
        for i in range(len(self.turns) - 1, -1, -1):
            if self.turns[i].player == "human":
                del self.turns[i:]
                return True
        return False

    def _push(
        self,
        player: str,
        column: int,
        search: SearchResult | None = None,
        values: dict[int, float] | None = None,
    ) -> Turn:
        before = self.state
        after = self.game.apply_move(before, column)
        turn = Turn(
            ply=len(self.turns) + 1,
            player=player,
            column=column,
            before=before,
            after=after,
            search=search,
            depth=self.settings.depth if search else None,
            alpha_beta=self.settings.use_alpha_beta if search else None,
            column_values=values or {},
        )
        self.turns.append(turn)
        return turn


# ---------------------------------------------------------------------------
# Tree utilities
# ---------------------------------------------------------------------------
def count_nodes(root: SearchNode) -> int:
    """Number of recorded nodes in the tree (iterative; trees can be deep and wide)."""
    total, stack = 0, [root]
    while stack:
        node = stack.pop()
        total += 1
        stack.extend(node.children)
    return total


def principal_variation(root: SearchNode) -> frozenset[tuple[int, ...]]:
    """Paths (child-index tuples) along the line of best play the search chose."""
    path: tuple[int, ...] = ()
    on_line: set[tuple[int, ...]] = {path}
    node = root
    while node.children and node.value is not None:
        for i, child in enumerate(node.children):
            if child.value == node.value:
                path += (i,)
                on_line.add(path)
                node = child
                break
        else:
            break
    return frozenset(on_line)


def node_at(root: SearchNode, path: tuple[int, ...]) -> SearchNode | None:
    node = root
    for i in path:
        if i >= len(node.children):
            return None
        node = node.children[i]
    return node


# ---------------------------------------------------------------------------
# Benchmark (time / nodes vs K)
# ---------------------------------------------------------------------------
@dataclass
class BenchmarkJob:
    """Shared progress record: the worker thread writes, the UI polls."""

    total: int = 0
    done: int = 0
    label: str = ""
    cancel: threading.Event = field(default_factory=threading.Event)


def run_benchmark(
    session_game: Connect4Game,
    heuristic: ExplainedHeuristic,
    state: Connect4State,
    *,
    ab_max_k: int,
    plain_max_k: int,
    repeats: int = 1,
    job: BenchmarkJob | None = None,
    on_row: Callable[[BenchmarkRow], None] | None = None,
) -> list[BenchmarkRow]:
    """Search *state* for K = 1..max with alpha-beta and (up to a lower K) without.

    Plain minimax grows as 7^K, so it gets its own, lower, ceiling.  Each
    configuration is repeated *repeats* times and the fastest run is kept
    (reduces OS scheduling noise); the tree is not recorded so allocation does
    not distort the timings.
    """
    job = job or BenchmarkJob()
    plan = [
        (k, ab)
        for k in range(1, max(ab_max_k, plain_max_k) + 1)
        for ab in (False, True)
        if (ab and k <= ab_max_k) or (not ab and k <= plain_max_k)
    ]
    job.total, job.done = len(plan), 0
    rows: list[BenchmarkRow] = []
    for k, use_ab in plan:
        if job.cancel.is_set():
            break
        job.label = f"K = {k}, {'alpha-beta' if use_ab else 'plain minimax'}"
        cfg = SearchConfig(
            max_depth=k, use_alpha_beta=use_ab, build_tree=False, record_states=False
        )
        engine = Minimax(session_game, heuristic, cfg)
        best = None
        for _ in range(max(1, repeats)):
            result = engine.best_move(state)
            if best is None or result.time_sec < best.time_sec:
                best = result
        assert best is not None
        row = BenchmarkRow(
            k=k,
            alpha_beta=use_ab,
            nodes_expanded=best.nodes_expanded,
            time_sec=best.time_sec,
            value=best.value,
        )
        rows.append(row)
        job.done += 1
        if on_row:
            on_row(row)
    job.label = "Stopped" if job.cancel.is_set() else "Done"
    return rows
