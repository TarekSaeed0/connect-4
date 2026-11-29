<h1 align="center">Connect 4</h1>

<p align="center"> Connect 4 game where you play against an AI agent using minimax with alpha-beta pruning.. </p>

<div align="center">

[Features](#features) · [Quick start](#quick-start) · [Game rules](#game-rules) · [Minimax engine](#minimax-engine) · [Project structure](#project-structure)

</div>

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Requirements](#requirements)
- [Quick start](#quick-start)
  - [Install](#install)
  - [Run the app](#run-the-app)
  - [Run the tests](#run-the-tests)
- [Game rules](#game-rules)
- [Minimax engine](#minimax-engine)
  - [Using it for another game](#using-it-for-another-game)
  - [Search configuration](#search-configuration)
  - [Benchmarking](#benchmarking)
- [Connect 4 AI](#connect-4-ai)
  - [Board representation](#board-representation)
  - [Heuristic](#heuristic)
- [Report export](#report-export)
- [How it works](#how-it-works)
- [Project structure](#project-structure)
- [Building](#building)
- [Tech stack](#tech-stack)

---

## Overview

Connect 4 · Minimax Lab is a desktop app built with [Flet](https://flet.dev). You play a game against the computer, and the app shows how the computer reasoned about every move.

| Screen          | What you do                                        | What you get                                                    |
| --------------- | -------------------------------------------------- | --------------------------------------------------------------- |
| **Play**        | Set the depth _K_, who starts and your disc colour | A game against the computer, with search details for each move  |
| **Search tree** | Pick any computer move                             | The minimax tree behind it, with values and pruned branches     |
| **Benchmark**   | Choose a range of _K_ values                       | Time and nodes expanded, with and without alpha-beta pruning    |
| **Report**      | Click save                                         | Transcript, figures, tables and charts in a time-stamped folder |

## Features

- **Play against minimax** with a search depth _K_ from 1 to 10, your choice of who moves first and of disc colour, and an undo button.
- **Search tree viewer** with zoom, depth control and a per-node breakdown of how the heuristic sees that board.
- **Alpha-beta pruning** that can be switched off to compare against plain minimax.
- **Tunable heuristic**: change every weight from the advanced options and restore the defaults at any time.
- **Benchmark** that measures time and nodes expanded for each _K_, starting from an empty board or from the current game.
- **One-click report export** with SVG figures, text traces, CSV and Markdown tables.
- **Game-agnostic engine** that you can reuse for any two-player game by implementing two small interfaces.
- **Fast bitboard game logic**, so deeper searches stay practical.

## Requirements

| Requirement                                     | Needed for      | Notes                                |
| ----------------------------------------------- | --------------- | ------------------------------------ |
| [Python](https://www.python.org/) 3.12 or newer | Everything      | `.python-version` pins 3.12          |
| [uv](https://docs.astral.sh/uv/)                | Everything      | Manages the environment and packages |
| A desktop OS                                    | Running the app | Windows, macOS or Linux              |

## Quick start

### Install

```bash
git clone https://github.com/TarekSaeed0/connect-4
cd connect-4
uv sync
```

### Run the app

```bash
uv run connect-4-gui
```

or, equivalently:

```bash
uv run python -m connect_4.gui
```

| Screen          | What it does                                                                                        |
| --------------- | --------------------------------------------------------------------------------------------------- |
| **Play**        | Choose _K_, who moves first and your colour, then click **Start game** and drop discs into columns. |
| **Search tree** | Open the tree of any computer move, change the depth shown, zoom and click a node to inspect it.    |
| **Benchmark**   | Pick how far to go with and without pruning, set the repeats and run. The fastest repeat is kept.   |
| **Report**      | Save the sample run, the benchmark or everything at once.                                           |

> At _K_ of 7 or more, a move can take many seconds. Without pruning the work grows about 7× per level, so keep the plain minimax range low in the benchmark.

### Run the tests

```bash
uv run pytest
```

Linting uses [Ruff](https://docs.astral.sh/ruff/):

```bash
uv run ruff check
```

## Game rules

This is the **score-based** variant of Connect 4 on the standard 7 × 6 board.

- Players take turns dropping a disc into a column.
- The game does **not** stop at the first four. It ends only when the board is full.
- Every connected four (horizontal, vertical or diagonal) scores a point for the player who completes it, and one disc can complete several fours at once.
- The player with more fours at the end wins.

## Minimax engine

`minimax_engine` is a standalone package with no dependency on Connect 4. It searches any two-player game that implements the `Game` interface and scores positions with a `Heuristic`.

### Using it for another game

1. Subclass `Game` and implement the moves, `apply_move`, the terminal test and the utility.
2. Subclass `Heuristic` and implement `evaluate`.
3. Create a `SearchConfig` with the depth _K_.
4. Call `Minimax(...).best_move(state)`.

<details open>
<summary><b>Example</b></summary>

```python
from minimax_engine import Game, Heuristic, Minimax, SearchConfig, TreePrinter


class MyGame(Game[MyState, MyMove]):
    ...  # implement the abstract methods


class MyHeuristic(Heuristic[MyState]):
    def evaluate(self, state: MyState) -> float:
        ...


config = SearchConfig(max_depth=4)
engine = Minimax(MyGame(), MyHeuristic(), config)

result = engine.best_move(start_state)
TreePrinter(show_states=True).print_tree(result.root)
```

</details>

### Search configuration

| Option           | Type   | Default | Notes                                                            |
| ---------------- | ------ | ------- | ---------------------------------------------------------------- |
| `max_depth`      | `int`  |         | The depth _K_, at least 1. Nodes at this depth use the heuristic |
| `use_alpha_beta` | `bool` | `True`  | Turn off for plain minimax                                       |
| `build_tree`     | `bool` | `True`  | Record the search tree. Turn off for maximum speed               |
| `record_states`  | `bool` | `True`  | Store each node's state as text. Needs `build_tree`              |

### Benchmarking

`benchmark` runs the search for a range of depths and `format_table` prints the result, so you can see how much alpha-beta pruning saves.

## Connect 4 AI

### Board representation

Each player's discs are stored as an integer bitboard. Every column takes 7 bits, which are 6 cells and an always-empty sentinel bit that stops lines from wrapping between columns. Dropping a disc, finding new fours and checking whether a column is full are all a few bitwise operations.

```text
.  .  .  .  .  .  .   sentinel row
5 12 19 26 33 40 47
4 11 18 25 32 39 46
3 10 17 24 31 38 45
2  9 16 23 30 37 44
1  8 15 22 29 36 43
0  7 14 21 28 35 42
```

Moves are tried from the centre outwards, which gives alpha-beta more cutoffs.

### Heuristic

The value of a non-terminal position is the difference between MAX and MIN over three factors. Finished games use the exact score difference instead.

| Factor             | Default weight                        | Meaning                                                                     |
| ------------------ | ------------------------------------- | --------------------------------------------------------------------------- |
| **Completed four** | `100`                                 | Fours already scored                                                        |
| **Open window**    | `0.2` / `2` / `5` for 1 / 2 / 3 discs | Four-cell windows that hold only one player's discs and are otherwise empty |
| **Centre control** | `0.5`                                 | Discs in central columns, which belong to more windows                      |

All weights can be changed in the **Advanced options** of the Play screen.

## Report export

The **Report** screen writes everything into a fresh `report_output/<timestamp>/` folder next to where you launched the app.

| File                      | Contents                                            |
| ------------------------- | --------------------------------------------------- |
| `transcript.md` / `.json` | Every move with its score, nodes expanded and time  |
| `tree_move_NN.svg`        | The minimax tree of each computer move, as a figure |
| `trace_move_NN.txt`       | The same tree as a console-style text trace         |
| `storyboard.svg`          | Every position of the game in one picture           |
| `benchmark.csv` / `.md`   | Time and nodes expanded for each _K_                |
| `benchmark_*.svg`         | Charts of nodes, time and share of nodes pruned     |
| `README.md`               | What each file is and where it fits in a report     |

## How it works

```mermaid
flowchart LR
    A["Settings<br/>(K, weights, pruning)"] --> B["SearchConfig"]
    C["Connect4Game<br/>(bitboards)"] --> D["Minimax engine"]
    E["Connect4Heuristic"] --> D
    B --> D
    D -->|"best move"| F["Play screen"]
    D -->|"search tree"| G["Search tree screen"]
    D -->|"nodes and time per K"| H["Benchmark screen"]
    F --> I["Report export"]
    G --> I
    H --> I
    I --> J["SVG figures, traces,<br/>CSV and Markdown"]
```

The code is split into a reusable engine, the game on top of it, and the GUI. The engine knows nothing about Connect 4 and the game knows nothing about the GUI. The GUI draws the board, the trees and the charts itself as vector scenes, which is also what lets it write the same figures out as SVG files.

## Project structure

```
connect-4/
├── pyproject.toml
├── src/
│   ├── minimax_engine/                # Game-agnostic search engine
│   │   ├── minimax.py                 # Minimax with alpha-beta pruning
│   │   ├── game.py                    # Game interface
│   │   ├── heuristic.py               # Heuristic interface
│   │   ├── config.py                  # SearchConfig
│   │   ├── node.py                    # SearchNode and SearchResult
│   │   ├── stats.py                   # Benchmarking and table formatting
│   │   └── tree_printer.py            # Console tree output
│   └── connect_4/
│       ├── constants.py               # Board size
│       ├── state.py                   # Immutable bitboard state
│       ├── game.py                    # Rules, move generation, fours
│       ├── heuristic.py               # Static evaluation
│       └── gui/
│           ├── app.py                 # Window, navigation, toasts
│           ├── state.py               # App state and actions
│           ├── model.py               # Game session and turn records
│           ├── play_view.py           # Play screen
│           ├── tree_view.py           # Search tree screen
│           ├── tree_layout.py         # Tree layout
│           ├── bench_view.py          # Benchmark screen
│           ├── report_view.py         # Report screen
│           ├── export.py              # Report files
│           ├── scenes.py              # Board, charts and storyboard scenes
│           ├── gfx.py                 # Vector scenes and SVG output
│           ├── palette.py             # Colours
│           └── widgets.py             # Shared widgets
└── tests/
    ├── connect_4/                     # Game, state, scoring, heuristic, integration
    └── minimax_engine/                # Search and tree printer
```

## Building

The `flet-cli` and `flet-desktop` packages are in the dev dependencies, so you can build a desktop release with Flet:

```bash
uv run flet build windows  # Windows
uv run flet build macos    # macOS
uv run flet build linux    # Linux
```

See the [Flet publishing docs](https://flet.dev/docs/publish) for details and other targets.

## Tech stack

[Python](https://www.python.org) · [Flet](https://flet.dev) · [uv](https://docs.astral.sh/uv/) · [pytest](https://pytest.org) · [Ruff](https://docs.astral.sh/ruff/)
