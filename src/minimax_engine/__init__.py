"""
minimax_engine
==============
A game-agnostic Minimax search engine with alpha-beta pruning.

Public API
----------
To use the engine in a new project:

1. Subclass :class:`Game` and implement all abstract methods for your game.
2. Subclass :class:`Heuristic` and implement :meth:`Heuristic.evaluate`.
3. Create a :class:`SearchConfig` with the desired depth K.
4. Instantiate :class:`Minimax` and call :meth:`Minimax.best_move`.
5. Optionally render the recorded tree with :class:`TreePrinter`.
6. Optionally benchmark across K values with :func:`~minimax_engine.stats.benchmark`.

Example::

    from minimax_engine import Game, Heuristic, SearchConfig, Minimax, TreePrinter

    class MyGame(Game[MyState, MyMove]):
        ...  # implement abstract methods

    class MyHeuristic(Heuristic[MyState]):
        def evaluate(self, state: MyState) -> float:
            ...

    cfg = SearchConfig(max_depth=4)
    engine = Minimax(MyGame(), MyHeuristic(), cfg)
    result = engine.best_move(start_state)
    TreePrinter(show_states=True).print_tree(result.root)
"""

from .config import SearchConfig
from .game import Game
from .heuristic import Heuristic
from .minimax import Minimax
from .node import SearchNode, SearchResult
from .stats import BenchmarkRow, benchmark, format_table
from .tree_printer import TreePrinter, print_tree

__all__ = [  # noqa: RUF022
    # Interfaces
    "Game",
    "Heuristic",
    # Configuration
    "SearchConfig",
    # Engine
    "Minimax",
    # Data structures
    "SearchNode",
    "SearchResult",
    # Tree output
    "TreePrinter",
    "print_tree",
    # Benchmarking
    "BenchmarkRow",
    "benchmark",
    "format_table",
]
