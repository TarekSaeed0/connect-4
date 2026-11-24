"""
minimax_engine.stats
====================
Benchmarking helper: runs the same position with K = 1 … N, with and without
alpha-beta pruning, and returns a structured table of results.

Responsibility
--------------
*Only* performance measurement lives here.  The engine, game, and heuristic
are injected; this module imports nothing concrete.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TypeVar

from .config import SearchConfig
from .game import Game
from .heuristic import Heuristic
from .minimax import Minimax

State = TypeVar("State")
Move = TypeVar("Move")


@dataclass(frozen=True)
class BenchmarkRow:
    """One row in the benchmark table.

    Attributes
    ----------
    k:
        Search depth (K value).
    alpha_beta:
        ``True`` if alpha-beta pruning was enabled for this run.
    nodes_expanded:
        Number of nodes whose children were generated.
    time_sec:
        Wall-clock seconds for this search.
    value:
        Minimax value returned by the engine (sanity check: should be equal
        for the same K regardless of ``alpha_beta``).
    """

    k: int
    alpha_beta: bool
    nodes_expanded: int
    time_sec: float
    value: float


def benchmark[State, Move](  # noqa: PLR0913
    game: Game[State, Move],
    heuristic: Heuristic[State],
    state: State,
    max_k: int,
    *,
    min_k: int = 1,
    repeats: int = 1,
) -> list[BenchmarkRow]:
    """Run minimax searches for K = *min_k* … *max_k*, with and without alpha-beta.

    For each (K, alpha_beta) combination the search is run *repeats* times
    and the **minimum** wall time is recorded (reduces OS scheduling noise).
    Tree recording is **disabled** during benchmarking (``build_tree=False``)
    to avoid allocating tree nodes from skewing the timings.

    Parameters
    ----------
    game:
        Concrete game implementation.
    heuristic:
        Concrete heuristic implementation.
    state:
        Root position from which all searches start.
    max_k:
        Largest K value to test (inclusive).
    min_k:
        Smallest K value to test (inclusive, default 1).
    repeats:
        Number of times to repeat each (K, alpha_beta) run.  The minimum
        time across repeats is reported.

    Returns
    -------
    list[BenchmarkRow]
        One row per (K, alpha_beta) pair, ordered by K then alpha_beta.
    """
    rows: list[BenchmarkRow] = []

    for k in range(min_k, max_k + 1):
        for use_ab in (False, True):
            cfg = SearchConfig(
                max_depth=k,
                use_alpha_beta=use_ab,
                build_tree=False,
                record_states=False,
            )
            engine: Minimax[State, Move] = Minimax(game, heuristic, cfg)

            best_nodes = 0
            best_time = float("inf")
            best_value = 0.0

            for _ in range(repeats):
                result = engine.best_move(state)
                if result.time_sec < best_time:
                    best_time = result.time_sec
                    best_nodes = result.nodes_expanded
                    best_value = result.value

            rows.append(
                BenchmarkRow(
                    k=k,
                    alpha_beta=use_ab,
                    nodes_expanded=best_nodes,
                    time_sec=best_time,
                    value=best_value,
                )
            )

    return rows


def format_table(rows: list[BenchmarkRow]) -> str:
    """Format *rows* as a plain-text ASCII table.

    Parameters
    ----------
    rows:
        Output of :func:`benchmark`.

    Returns
    -------
    str
        A multi-line string ready to print or embed in a report.
    """
    header = (
        f"{'K':>4}  {'AlphaBeta':>9}  {'Nodes':>10}  {'Time (s)':>12}  {'Value':>8}"
    )
    sep = "-" * len(header)
    lines = [sep, header, sep]

    for row in rows:
        ab_str = "Yes" if row.alpha_beta else "No"
        lines.append(
            f"{row.k:>4}  {ab_str:>9}  {row.nodes_expanded:>10}  "
            f"{row.time_sec:>12.6f}  {row.value:>8.2f}"
        )

    lines.append(sep)
    return "\n".join(lines)
