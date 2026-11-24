# Minimax Engine

A **game-agnostic** Minimax search engine with alpha-beta pruning, written in Python 3.10+.  
Designed for the Connect 4 AI assignment but works for any two-player, zero-sum, turn-based game.

---

## Package layout

```
minimax_engine/
  __init__.py       # Public API exports
  game.py           # Abstract Game interface
  heuristic.py      # Abstract Heuristic interface
  config.py         # SearchConfig dataclass  (runtime knobs)
  node.py           # SearchNode + SearchResult dataclasses
  minimax.py        # The search engine
  tree_printer.py   # Console tree renderer
  stats.py          # Benchmark helper

tests/
  fakes.py          # Bounded Nim (fake game used only for tests)
  test_minimax.py   # Engine correctness tests
  test_tree_printer.py
```

---

## Interface methods your game must implement

### `Game[State, Move]`  (`minimax_engine.game`)

| Method | Signature | Required? | Description |
|--------|-----------|-----------|-------------|
| `get_moves` | `(state) -> list[Move]` | YES | All legal moves from *state*. Return `[]` for terminal states. |
| `apply_move` | `(state, move) -> State` | YES | Return **new** state; never mutate *state*. |
| `is_terminal` | `(state) -> bool` | YES | `True` when the game is over (win/loss/draw). |
| `is_max_turn` | `(state) -> bool` | YES | `True` when it is the AI (MAX) player's turn. |
| `utility` | `(state) -> float` | YES | Exact score of a **terminal** state from MAX's view. |
| `order_moves` | `(state, moves) -> list[Move]` | optional (default: unchanged) | Re-order for better alpha-beta pruning. |
| `move_to_str` | `(move) -> str` | optional (default: `str(move)`) | Human-readable move label (tree output). |
| `state_to_str` | `(state) -> str` | optional (default: `str(state)`) | Board string shown in tree output. |

### `Heuristic[State]`  (`minimax_engine.heuristic`)

| Method | Signature | Required? | Description |
|--------|-----------|-----------|-------------|
| `evaluate` | `(state) -> float` | YES | Estimated advantage for MAX at non-terminal depth-cutoff states. |

### Sign convention

```
value > 0   ->  MAX (computer) is advantaged
value = 0   ->  approximately equal / draw
value < 0   ->  MIN (human) is advantaged
```

Both `utility()` and `evaluate()` must follow this convention so the engine can compare them directly.

---

## `SearchConfig` parameters

| Field | Type | Default | Meaning |
|-------|------|---------|---------|
| `max_depth` | `int` | (required) | Search depth K (must be >= 1). |
| `use_alpha_beta` | `bool` | `True` | Enable alpha-beta pruning. |
| `build_tree` | `bool` | `True` | Record the search tree for printing/GUI. |
| `record_states` | `bool` | `True` | Store `state_to_str()` in each node. |

---

## 10-line usage example (Connect 4)

```python
from minimax_engine import Minimax, SearchConfig, TreePrinter

# --- your teammate's code ---
from connect4 import Connect4Game, Connect4Heuristic, initial_board

game      = Connect4Game()
heuristic = Connect4Heuristic()
state     = initial_board()

# --- your engine code ---
k = int(input("Search depth K: "))          # runtime parameter from main program
cfg    = SearchConfig(max_depth=k, use_alpha_beta=True)
engine = Minimax(game, heuristic, cfg)

result = engine.best_move(state)            # run the search

print(f"Best move: {result.best_move}  value: {result.value:.2f}")
print(f"Nodes expanded: {result.nodes_expanded}  time: {result.time_sec:.4f}s")

TreePrinter(show_states=True).print_tree(result.root)   # print the full tree
```

---

## Running the tests

```bash
cd connect-4
python -m pytest tests/ -v
```

---

## Benchmarking across K values

```python
from minimax_engine import benchmark, format_table
from connect4 import Connect4Game, Connect4Heuristic, initial_board

rows = benchmark(
    game=Connect4Game(),
    heuristic=Connect4Heuristic(),
    state=initial_board(),
    max_k=6,          # test K = 1 ... 6
)
print(format_table(rows))
```

Output columns: `K`, `AlphaBeta` (Yes/No), `Nodes`, `Time (s)`, `Value`.

---

## `TreePrinter` options

```python
TreePrinter(
    sink=print,           # output destination (default: print)
    show_states=True,     # print board at each node
    max_print_depth=3,    # limit tree depth in output (None = unlimited)
).print_tree(result.root)
```

Each node shows:
```
[MAX] move=col-4  alpha=-inf  beta=+inf  value=1.00
    <board here if show_states=True>
    PRUNED: [col-5, col-6]     <- pruned siblings
```
Leaves additionally carry `[LEAF/HEURISTIC]` or `[LEAF/TERMINAL]`.

---

## Design summary (for your report)

### One paragraph

The engine is built around four concerns kept in separate modules following SOLID principles. The **`Game`** and **`Heuristic`** abstract base classes define the only interfaces the engine sees; no concrete game is ever imported. **`Minimax`** implements the classic alpha-beta minimax algorithm: it recursively calls `get_moves` / `apply_move` / `is_terminal` on each state, calls `utility` at terminal nodes, and calls `heuristic.evaluate` at the depth cutoff K. Alpha-beta maintains a window [alpha, beta]; a MAX node raises alpha and prunes when alpha >= beta; a MIN node lowers beta and prunes when beta <= alpha. When `build_tree=True`, each recursive frame allocates a **`SearchNode`** that stores the move label, node type (MAX/MIN), entry alpha/beta, backed-up value, leaf source, and pruned siblings - entirely separate from the search logic. **`TreePrinter`** walks the resulting tree and renders it to any injectable output sink. **`stats.benchmark`** runs the engine for K = 1...N with and without alpha-beta and returns a `BenchmarkRow` table for the report.

### Classes and responsibilities

| Class / function | Responsibility |
|-----------------|----------------|
| `Game[S,M]` | Abstract interface: rules of the game (moves, apply, terminal, utility). |
| `Heuristic[S]` | Abstract interface: static evaluation at the search horizon. |
| `SearchConfig` | Dataclass: all runtime knobs (K, alpha-beta on/off, tree recording on/off). |
| `SearchNode` | Dataclass: one node in the recorded search tree (move, alpha/beta, value, children). |
| `SearchResult` | Dataclass: output of one `best_move` call (move, value, nodes, time, root). |
| `Minimax` | Search engine: runs minimax with optional alpha-beta; builds the node tree. |
| `TreePrinter` | Renderer: walks a `SearchNode` tree and writes readable text to a sink. |
| `benchmark` / `format_table` | Benchmark helper: measures nodes and time across K values, formats a table. |
