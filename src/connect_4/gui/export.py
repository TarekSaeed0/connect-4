"""Writes the files needed for a report.

Everything is written into a fresh time-stamped folder:

========================  ====================================================
``transcript.md/.json``   sample run: every move, score, nodes expanded, time
``tree_move_NN.svg``      the minimax tree of each computer move (a figure)
``trace_move_NN.txt``     the same tree as a console-style text trace
``storyboard.svg``        every position of the game in one picture
``benchmark.csv/.md``     time and nodes expanded for each K
``benchmark_*.svg``       charts of the benchmark
``README.md``             what each file is and where it fits in the report
========================  ====================================================
"""

from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from minimax_engine import BenchmarkRow, TreePrinter

from .gfx import to_svg
from .model import GameSession, Turn, count_nodes, state_grid
from .palette import VELLUM, Players
from .scenes import benchmark_scenes, fmt_value, storyboard_scene
from .tree_layout import build_layout, tree_scene

MAX_TRACE_NODES = (
    60_000  # beyond this the text trace is cut to depth 3 to keep files readable
)


def new_output_dir(base: str | Path = "report_output") -> Path:
    """Create ``report_output/<timestamp>`` next to the working directory."""
    folder = Path(base) / datetime.now().strftime("%Y%m%d-%H%M%S")
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def open_folder(path: Path) -> None:
    """Show *path* in the system file manager."""
    target = str(path.resolve())
    if sys.platform.startswith("win"):
        os.startfile(target)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", target])
    else:
        subprocess.Popen(["xdg-open", target])


# ---------------------------------------------------------------------------
# Trees
# ---------------------------------------------------------------------------
def tree_figure_svg(
    turn: Turn, players: Players, *, depth: int, thumbs: bool, cap: int = 900
) -> str:
    """SVG of one computer move's search tree, drawn down to *depth* plies."""
    root = turn.search.root if turn.search else None
    if root is None:
        raise ValueError("This move has no recorded tree (tree recording was off)")
    layout = build_layout(root, depth=depth, thumbs=thumbs, cap=cap)
    title = f"Move {turn.ply} · K={turn.depth} · {'alpha-beta' if turn.alpha_beta else 'plain minimax'}"
    return to_svg(
        tree_scene(layout, players, title=title), background=VELLUM, title=title
    )


def tree_trace_text(turn: Turn) -> str:
    """The tree as indented text, exactly what the console trace prints."""
    root = turn.search.root if turn.search else None
    if root is None:
        raise ValueError("This move has no recorded tree")
    lines: list[str] = []
    cut = 3 if count_nodes(root) > MAX_TRACE_NODES else None
    header = f"Move {turn.ply}: computer search tree (K={turn.depth})"
    if cut:
        header += f"  [text trace limited to depth {cut}: tree has {count_nodes(root):,} nodes]"
    lines.append(header)
    TreePrinter(sink=lines.append, show_states=True, max_print_depth=cut).print_tree(
        root
    )
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Sample run
# ---------------------------------------------------------------------------
def _turn_row(t: Turn) -> dict:
    return {
        "ply": t.ply,
        "player": t.player,
        "column": t.column + 1,
        "fours_gained": t.gained,
        "computer_score": t.after.max_score,
        "human_score": t.after.min_score,
        "depth_k": t.depth,
        "alpha_beta": t.alpha_beta,
        "nodes_expanded": t.nodes,
        "time_ms": round(t.time_ms, 3) if t.time_ms is not None else None,
        "minimax_value": round(t.search.value, 4) if t.search else None,
        "column_values": {
            str(c + 1): round(v, 4) for c, v in sorted(t.column_values.items())
        },
    }


def transcript_markdown(session: GameSession) -> str:
    s = session.settings
    pl = session.players
    outcome = {
        "human": "You win",
        "computer": "Computer wins",
        "draw": "Draw",
        "playing": "Game in progress",
    }[session.result()]
    lines = [
        "# Connect 4 sample run",
        "",
        f"**Result:** {outcome} — computer {session.state.max_score}, you {session.state.min_score}",
        "",
        "## Setup",
        "",
        f"- Search depth K: {s.depth}",
        f"- Pruning: {'minimax with alpha-beta' if s.use_alpha_beta else 'plain minimax (no pruning)'}",
        f"- First move: {'you' if s.human_first else 'computer'}",
        f"- Discs: you {pl.human}, computer {pl.computer}",
        f"- Heuristic weights: completed four ×{s.score_weight:g}; open windows with 1/2/3 discs "
        f"{s.window_weights[0]:g} / {s.window_weights[1]:g} / {s.window_weights[2]:g}; centre column ×{s.center_weight:g}",
        "",
        "## Moves",
        "",
        "| # | Player | Column | Fours | Score (cpu–you) | Nodes expanded | Time (ms) | Value |",
        "|--:|:--|--:|--:|:-:|--:|--:|--:|",
    ]
    for t in session.turns:
        who = "Computer" if t.player == "computer" else "You"
        nodes = f"{t.nodes:,}" if t.nodes is not None else "–"
        ms = f"{t.time_ms:.2f}" if t.time_ms is not None else "–"
        val = fmt_value(t.search.value) if t.search else "–"
        lines.append(
            f"| {t.ply} | {who} | {t.column + 1} | {t.gained} | {t.after.max_score}–{t.after.min_score} | {nodes} | {ms} | {val} |"
        )
    comp = session.computer_turns
    if comp:
        lines += [
            "",
            "## Value of each column the computer considered",
            "",
            "| Move | " + " | ".join(str(c) for c in range(1, 8)) + " | Chosen |",
            "|--:|" + "--:|" * 7 + "--:|",
        ]
        for t in comp:
            cells = [
                fmt_value(t.column_values[c]) if c in t.column_values else "–"
                for c in range(7)
            ]
            lines.append(f"| {t.ply} | " + " | ".join(cells) + f" | {t.column + 1} |")
        total_nodes = sum(t.nodes or 0 for t in comp)
        total_ms = sum(t.time_ms or 0 for t in comp)
        lines += [
            "",
            f"Across {len(comp)} computer moves: {total_nodes:,} nodes expanded in {total_ms / 1000:.2f} s "
            f"(average {total_ms / len(comp):.1f} ms per move).",
        ]
    return "\n".join(lines) + "\n"


def export_game(
    session: GameSession,
    out: Path,
    *,
    tree_depth: int = 2,
    thumbs: bool = True,
    traces: bool = True,
    trees: bool = True,
) -> list[Path]:
    """Write the transcript, storyboard and one tree figure + trace per computer move."""
    written: list[Path] = []

    def write(name: str, text: str) -> None:
        path = out / name
        path.write_text(text, encoding="utf-8")
        written.append(path)

    write("transcript.md", transcript_markdown(session))
    write(
        "transcript.json",
        json.dumps(
            {
                "settings": {
                    **session.settings.__dict__,
                    "window_weights": list(session.settings.window_weights),
                },
                "result": session.result(),
                "final_score": {
                    "computer": session.state.max_score,
                    "human": session.state.min_score,
                },
                "turns": [_turn_row(t) for t in session.turns],
            },
            indent=2,
        ),
    )
    if session.turns:
        write(
            "storyboard.svg",
            to_svg(
                storyboard_scene(session.turns, session.players),
                title="Game storyboard",
            ),
        )
    for t in session.computer_turns:
        if t.search is None or t.search.root is None:
            continue
        if trees:
            write(
                f"tree_move_{t.ply:02d}.svg",
                tree_figure_svg(t, session.players, depth=tree_depth, thumbs=thumbs),
            )
        if traces:
            write(f"trace_move_{t.ply:02d}.txt", tree_trace_text(t))
    return written


# ---------------------------------------------------------------------------
# Benchmark
# ---------------------------------------------------------------------------
def benchmark_markdown(rows: list[BenchmarkRow], *, start_label: str) -> str:
    lines = [
        f"Benchmark from: {start_label}",
        "",
        "| K | Pruning | Nodes expanded | Time | Minimax value |",
        "|--:|:--|--:|--:|--:|",
    ]
    for r in sorted(rows, key=lambda r: (r.k, r.alpha_beta)):
        t = f"{r.time_sec * 1000:.2f} ms" if r.time_sec < 1 else f"{r.time_sec:.2f} s"
        lines.append(
            f"| {r.k} | {'alpha-beta' if r.alpha_beta else 'none'} | {r.nodes_expanded:,} | {t} | {fmt_value(r.value, signed=False)} |"
        )
    return "\n".join(lines) + "\n"


def export_benchmark(
    rows: list[BenchmarkRow], out: Path, *, start_label: str
) -> list[Path]:
    """CSV + Markdown table + three SVG charts."""
    written: list[Path] = []
    csv_path = out / "benchmark.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            ["k", "alpha_beta", "nodes_expanded", "time_sec", "minimax_value"]
        )
        for r in sorted(rows, key=lambda r: (r.k, r.alpha_beta)):
            writer.writerow(
                [
                    r.k,
                    r.alpha_beta,
                    r.nodes_expanded,
                    f"{r.time_sec:.6f}",
                    f"{r.value:.4f}",
                ]
            )
    written.append(csv_path)
    md = out / "benchmark.md"
    md.write_text(benchmark_markdown(rows, start_label=start_label), encoding="utf-8")
    written.append(md)
    for key, scene in benchmark_scenes(rows).items():
        path = out / f"benchmark_{key}.svg"
        path.write_text(to_svg(scene, title=key), encoding="utf-8")
        written.append(path)
    return written


# ---------------------------------------------------------------------------
# Everything
# ---------------------------------------------------------------------------
README = """# Report data

Generated by the Connect 4 minimax GUI.

| File | Use it for |
|:--|:--|
| `transcript.md` / `transcript.json` | **Sample runs**: every move with score, nodes expanded and time |
| `tree_move_NN.svg` | **Minimax tree** figure for computer move NN (open in a browser, or insert into Word / LaTeX) |
| `trace_move_NN.txt` | The same tree as a text trace, for an appendix |
| `storyboard.svg` | The whole game, position by position |
| `benchmark.csv` / `benchmark.md` | **Time and nodes expanded** for each K, with and without alpha-beta |
| `benchmark_nodes.svg`, `benchmark_time.svg`, `benchmark_saved.svg` | Charts for the performance analysis |

SVG files are vector graphics. To get a PNG or PDF, open one in a browser and print / save it, or import it into Inkscape.
"""


def export_everything(
    session: GameSession | None,
    bench_rows: list[BenchmarkRow],
    *,
    bench_label: str,
    tree_depth: int,
    thumbs: bool,
    base: str | Path = "report_output",
) -> tuple[Path, list[Path]]:
    """Write every available artefact into a new folder and return (folder, files)."""
    out = new_output_dir(base)
    written: list[Path] = []
    if session is not None and session.turns:
        written += export_game(session, out, tree_depth=tree_depth, thumbs=thumbs)
    if bench_rows:
        written += export_benchmark(bench_rows, out, start_label=bench_label)
    (out / "README.md").write_text(README, encoding="utf-8")
    written.append(out / "README.md")
    return out, written


__all__ = [
    "export_benchmark",
    "export_everything",
    "export_game",
    "new_output_dir",
    "open_folder",
    "state_grid",
    "transcript_markdown",
    "tree_figure_svg",
    "tree_trace_text",
]
