"""Scene builders for the board, heuristic breakdown, charts and storyboard.

All functions are pure: data in, :class:`~connect_4.gui.gfx.Scene` out.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from . import palette as P
from .gfx import Circle, Label, Line, Rect, Scene
from .model import (
    COLS,
    COMPUTER,
    EMPTY,
    ROWS,
    Breakdown,
    Cell,
    Turn,
    find_fours,
    state_grid,
)
import itertools


def fmt_value(value: float | None, *, signed: bool = True) -> str:
    """Compact human-readable heuristic value, e.g. ``+12.5`` or ``-3.1``."""
    if value is None:
        return "?"
    if value in (math.inf, -math.inf):
        return "+∞" if value > 0 else "-∞"
    text = f"{abs(value):.1f}" if abs(value) < 100 else f"{abs(value):.0f}"
    if text.endswith(".0") and abs(value) >= 10:
        text = text[:-2]
    if not signed:
        return ("-" if value < 0 else "") + text
    return ("+" if value > 0 else "-" if value < 0 else "") + text


def _fours(diff: int) -> str:
    return f"{diff:+d} {'four' if abs(diff) == 1 else 'fours'}"


def fmt_count(n: int) -> str:
    return f"{n:,}"


def fmt_time(seconds: float) -> str:
    if seconds < 1e-3:
        return f"{seconds * 1e6:.0f} µs"
    if seconds < 1:
        return f"{seconds * 1e3:.1f} ms"
    return f"{seconds:.2f} s"


# ---------------------------------------------------------------------------
# Board
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class BoardGeometry:
    """Where things sit inside a board scene (needed to place click targets)."""

    cell: float
    pad: float
    top: float  # y of the board frame (below the value-bar header)

    def column_rect(
        self, column: int, rows: int = ROWS
    ) -> tuple[float, float, float, float]:
        """(x, y, w, h) of the clickable strip covering *column*."""
        return (
            self.pad + column * self.cell,
            self.top,
            self.cell,
            rows * self.cell + 2 * self.pad,
        )


def board_scene(
    grid: list[list[int]],
    players: P.Players,
    *,
    cell: float = 64,
    last: Cell | None = None,
    fours: dict[int, list[list[Cell]]] | None = None,
    column_numbers: bool = False,
    column_values: dict[int, float | None] | None = None,
    chosen: int | None = None,
    full_columns: frozenset[int] = frozenset(),
    reserve_header: bool = False,
) -> tuple[Scene, BoardGeometry]:
    """Draw a Connect 4 board.

    ``column_values`` adds a bar chart above the board: one bar per column with
    the backed-up minimax value of dropping there.  Bars take the colour of the
    player the value favours (positive = computer, negative = human).
    """
    pad = cell * 0.22
    header = cell * 1.25 if (column_values is not None or reserve_header) else 0.0
    footer = cell * 0.5 if column_numbers else 0.0
    width = COLS * cell + 2 * pad
    frame_h = ROWS * cell + 2 * pad
    scene = Scene(width, header + frame_h + footer)
    geo = BoardGeometry(cell=cell, pad=pad, top=header)

    # --- value bars -------------------------------------------------------
    if column_values is not None:
        mid = header / 2
        reach = mid - cell * 0.3  # longest bar
        biggest = (
            max((abs(v) for v in column_values.values() if v is not None), default=1.0)
            or 1.0
        )
        scene.add(Line(pad, mid, width - pad, mid, P.HAIR, 1))
        bar_w = cell * 0.46
        for c in range(COLS):
            cx = pad + c * cell + cell / 2
            value = column_values.get(c)
            if c in full_columns or value is None:
                scene.add(
                    Line(cx - cell * 0.12, mid, cx + cell * 0.12, mid, P.FAINT, 2)
                )
                continue
            length = max(abs(value) / biggest * reach, 2.0)
            colour = players.computer_face if value >= 0 else players.human_face
            y = mid - length if value >= 0 else mid
            outline = P.INK if c == chosen else None
            scene.add(
                Rect(
                    cx - bar_w / 2,
                    y,
                    bar_w,
                    length,
                    r=3,
                    fill=colour,
                    stroke=outline,
                    sw=2.2,
                )
            )
            label_y = y - cell * 0.15 if value >= 0 else y + length + cell * 0.15
            scene.add(
                Label(
                    cx,
                    label_y,
                    fmt_value(value),
                    cell * 0.19,
                    P.INK if c == chosen else P.MUTED,
                    700 if c == chosen else 500,
                    "middle",
                )
            )

    # --- frame and holes -------------------------------------------------
    scene.add(
        Rect(
            0,
            header,
            width,
            frame_h,
            r=cell * 0.3,
            fill=P.BOARD,
            stroke=P.BOARD_DEEP,
            sw=max(cell * 0.04, 1),
        )
    )
    radius = cell * 0.4
    detailed = cell >= 14
    for r in range(ROWS):
        for c in range(COLS):
            cx = pad + c * cell + cell / 2
            cy = header + pad + r * cell + cell / 2
            owner = grid[r][c]
            if owner == EMPTY:
                scene.add(
                    Circle(
                        cx,
                        cy,
                        radius,
                        fill=P.HOLE,
                        stroke=P.BOARD_DEEP if detailed else None,
                        sw=cell * 0.05,
                    )
                )
                continue
            style = P.DISCS[players.computer if owner == COMPUTER else players.human]
            scene.add(
                Circle(
                    cx,
                    cy,
                    radius,
                    fill=style.face,
                    stroke=style.edge if detailed else None,
                    sw=cell * 0.05,
                )
            )
            if detailed:
                scene.add(
                    Circle(
                        cx,
                        cy,
                        radius * 0.66,
                        stroke=style.edge,
                        sw=max(cell * 0.025, 0.6),
                    )
                )
                scene.add(
                    Circle(
                        cx - radius * 0.32,
                        cy - radius * 0.34,
                        radius * 0.17,
                        fill=style.shine,
                    )
                )

    # --- completed fours and last move ----------------------------------
    for groups in (fours or {}).values():
        for cells in groups:
            (r1, c1), (r2, c2) = cells[0], cells[-1]
            scene.add(
                Line(
                    pad + c1 * cell + cell / 2,
                    header + pad + r1 * cell + cell / 2,
                    pad + c2 * cell + cell / 2,
                    header + pad + r2 * cell + cell / 2,
                    "#FFFFFF",
                    max(cell * 0.09, 1.2),
                )
            )
            for r, c in cells:
                scene.add(
                    Circle(
                        pad + c * cell + cell / 2,
                        header + pad + r * cell + cell / 2,
                        radius + cell * 0.03,
                        stroke="#FFFFFF",
                        sw=max(cell * 0.06, 1),
                    )
                )
    if last is not None:
        r, c = last
        scene.add(
            Circle(
                pad + c * cell + cell / 2,
                header + pad + r * cell + cell / 2,
                radius * 0.2,
                fill="#FFFFFF",
            )
        )

    if column_numbers:
        for c in range(COLS):
            scene.add(
                Label(
                    pad + c * cell + cell / 2,
                    header + frame_h + footer / 2 + 2,
                    str(c + 1),
                    cell * 0.26,
                    P.MUTED,
                    600,
                    "middle",
                )
            )
    return scene, geo


def drop_row(grid: list[list[int]], column: int) -> int | None:
    """Row (from the top) of the topmost disc in *column*, or ``None`` if empty."""
    for r in range(ROWS):
        if grid[r][column] != EMPTY:
            return r
    return None


def last_move_cell(turn: Turn | None) -> Cell | None:
    """Where the most recent disc landed (top-first coordinates)."""
    if turn is None:
        return None
    return drop_row(state_grid(turn.after), turn.column), turn.column  # type: ignore[return-value]


def board_for_turns(
    turns: list[Turn],
    start_grid: list[list[int]],
    players: P.Players,
    *,
    cell: float,
    upto: int | None = None,
    **kwargs,
) -> tuple[Scene, BoardGeometry]:
    """Board after the first *upto* turns (all of them by default)."""
    shown = turns if upto is None else turns[:upto]
    grid = state_grid(shown[-1].after) if shown else start_grid
    return board_scene(
        grid,
        players,
        cell=cell,
        last=last_move_cell(shown[-1] if shown else None),
        fours=find_fours(grid),
        **kwargs,
    )


# ---------------------------------------------------------------------------
# Heuristic breakdown
# ---------------------------------------------------------------------------
def breakdown_scene(
    b: Breakdown,
    players: P.Players,
    *,
    width: float = 300,
    weights: tuple[float, float, float] = (0.2, 2, 5),
) -> Scene:
    """Diverging bars showing how each heuristic factor pushes the value."""
    if b.terminal:
        rows = [("Final score difference", _fours(b.score_diff), b.score_term)]
    else:
        rows = [("Fours already scored", _fours(b.score_diff), b.score_term)]
        for n, (cpu, you, net) in enumerate(b.windows, start=1):
            rows.append(
                (
                    f"Open windows with {n} disc{'s' if n > 1 else ''}",
                    f"computer {cpu} · you {you}",
                    net,
                )
            )
        rows.append(("Centre control", "discs near the middle", b.center_term))

    row_h, top = 46.0, 6.0
    height = top + row_h * len(rows) + 52
    scene = Scene(width, height)
    biggest = max([abs(r[2]) for r in rows] + [abs(b.total), 1e-9])
    mid, reach = width * 0.5, width * 0.5 - 56
    scene.add(Line(mid, top, mid, top + row_h * len(rows), P.HAIR_STRONG, 1))
    for i, (title, note, value) in enumerate(rows):
        y = top + i * row_h
        scene.add(Label(0, y + 9, title, 11.5, P.INK, 600))
        scene.add(Label(width, y + 9, note, 10.5, P.MUTED, 400, "end"))
        length = abs(value) / biggest * reach
        colour = players.computer_face if value >= 0 else players.human_face
        x = mid if value >= 0 else mid - length
        if length > 0.3:
            scene.add(Rect(x, y + 20, length, 12, r=3, fill=colour))
        text_x = mid + length + 6 if value >= 0 else mid - length - 6
        scene.add(
            Label(
                text_x,
                y + 26,
                fmt_value(value),
                11,
                P.INK,
                600,
                "start" if value >= 0 else "end",
            )
        )
    y = top + row_h * len(rows) + 8
    scene.add(Line(0, y, width, y, P.INK, 1.2))
    scene.add(
        Label(
            0,
            y + 22,
            "Value of this board" if not b.terminal else "Exact value (game over)",
            12.5,
            P.INK,
            700,
        )
    )
    scene.add(Label(width, y + 22, fmt_value(b.total), 15, P.INK, 700, "end"))
    return scene


# ---------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Series:
    name: str
    color: str
    points: tuple[tuple[float, float], ...]  # (x, y)


def _nice_ticks_log(lo: float, hi: float) -> list[float]:
    start, end = math.floor(math.log10(lo)), math.ceil(math.log10(hi))
    return [10.0**e for e in range(start, end + 1)]


def _compact(v: float, *, unit: str = "") -> str:
    if unit == "s":
        return fmt_time(v)
    if v >= 1e6:
        return f"{v / 1e6:g}M"
    if v >= 1e3:
        return f"{v / 1e3:g}k"
    return f"{v:g}"


def line_chart_scene(
    series: list[Series],
    *,
    width: float = 420,
    height: float = 260,
    title: str = "",
    x_label: str = "K (search depth)",
    unit: str = "",
) -> Scene:
    """Log-scale line chart with markers (used for nodes-vs-K and time-vs-K)."""
    scene = Scene(width, height)
    left, right, top, bottom = 58.0, 16.0, 34.0, 44.0
    plot_w, plot_h = width - left - right, height - top - bottom
    ys = [y for s in series for _, y in s.points if y > 0]
    xs = sorted({x for s in series for x, _ in s.points})
    scene.add(Label(0, 10, title, 13, P.INK, 700))
    if not ys or not xs:
        scene.add(
            Label(
                width / 2,
                height / 2,
                "Run the benchmark to see this chart",
                12,
                P.MUTED,
                400,
                "middle",
            )
        )
        return scene
    lo, hi = min(ys), max(ys)
    ticks = _nice_ticks_log(lo, hi)
    log_lo, log_hi = math.log10(ticks[0]), math.log10(ticks[-1])
    if log_hi == log_lo:
        log_hi += 1

    def px(x: float) -> float:
        return (
            left + (x - xs[0]) / ((xs[-1] - xs[0]) or 1) * plot_w
            if len(xs) > 1
            else left + plot_w / 2
        )

    def py(y: float) -> float:
        return (
            top
            + plot_h
            - (math.log10(max(y, ticks[0])) - log_lo) / (log_hi - log_lo) * plot_h
        )

    for t in ticks:
        scene.add(Line(left, py(t), left + plot_w, py(t), P.HAIR, 1))
        scene.add(
            Label(left - 8, py(t), _compact(t, unit=unit), 10.5, P.MUTED, 400, "end")
        )
    for x in xs:
        scene.add(
            Label(px(x), top + plot_h + 14, f"{x:g}", 10.5, P.MUTED, 400, "middle")
        )
    scene.add(
        Label(left + plot_w / 2, height - 10, x_label, 11, P.MUTED, 500, "middle")
    )
    scene.add(Line(left, top + plot_h, left + plot_w, top + plot_h, P.HAIR_STRONG, 1.2))

    legend_x = left + 4
    for s in series:
        pts = [(px(x), py(y)) for x, y in s.points if y > 0]
        for (x1, y1), (x2, y2) in itertools.pairwise(pts):
            scene.add(Line(x1, y1, x2, y2, s.color, 2.4))
        for x, y in pts:
            scene.add(Circle(x, y, 3.8, fill=s.color, stroke="#FFFFFF", sw=1.4))
        scene.add(Rect(legend_x, 24, 14, 4, r=2, fill=s.color))
        scene.add(Label(legend_x + 20, 26, s.name, 11, P.INK, 500))
        legend_x += 30 + len(s.name) * 6.2
    return scene


def bar_chart_scene(
    labels: list[str],
    values: list[float],
    *,
    width: float = 420,
    height: float = 260,
    title: str = "",
    color: str = P.BOARD,
    x_label: str = "K (search depth)",
    value_fmt=lambda v: f"{v:.0f}%",
    vmax: float = 100.0,
) -> Scene:
    """Simple vertical bars (used for the share of nodes alpha-beta avoids)."""
    scene = Scene(width, height)
    left, right, top, bottom = 44.0, 16.0, 34.0, 44.0
    plot_w, plot_h = width - left - right, height - top - bottom
    scene.add(Label(0, 10, title, 13, P.INK, 700))
    if not values:
        scene.add(
            Label(
                width / 2,
                height / 2,
                "Needs runs with and without pruning",
                12,
                P.MUTED,
                400,
                "middle",
            )
        )
        return scene
    for frac in (0, 0.25, 0.5, 0.75, 1):
        y = top + plot_h - frac * plot_h
        scene.add(Line(left, y, left + plot_w, y, P.HAIR, 1))
        scene.add(Label(left - 8, y, value_fmt(frac * vmax), 10.5, P.MUTED, 400, "end"))
    slot = plot_w / len(values)
    bar_w = min(slot * 0.56, 36)
    for i, (label, value) in enumerate(zip(labels, values, strict=True)):
        cx = left + slot * i + slot / 2
        h = max(min(value / vmax, 1) * plot_h, 1.5)
        scene.add(Rect(cx - bar_w / 2, top + plot_h - h, bar_w, h, r=3, fill=color))
        scene.add(
            Label(
                cx, top + plot_h - h - 9, value_fmt(value), 10.5, P.INK, 600, "middle"
            )
        )
        scene.add(Label(cx, top + plot_h + 14, label, 10.5, P.MUTED, 400, "middle"))
    scene.add(
        Label(left + plot_w / 2, height - 10, x_label, 11, P.MUTED, 500, "middle")
    )
    return scene


# ---------------------------------------------------------------------------
# Storyboard (all positions of a game, for the report)
# ---------------------------------------------------------------------------
def storyboard_scene(
    turns: list[Turn], players: P.Players, *, per_row: int = 6, cell: float = 20
) -> Scene:
    """Grid of board snapshots, one per move, captioned with who played where."""
    if not turns:
        return Scene(10, 10)
    probe, _ = board_scene([[EMPTY] * COLS for _ in range(ROWS)], players, cell=cell)
    gap_x, gap_y, caption = 22.0, 18.0, 34.0
    rows = math.ceil(len(turns) / per_row)
    width = per_row * probe.width + (per_row + 1) * gap_x
    height = rows * (probe.height + caption + gap_y) + gap_y
    scene = Scene(width, height)
    for i, turn in enumerate(turns):
        r, c = divmod(i, per_row)
        x = gap_x + c * (probe.width + gap_x)
        y = gap_y + r * (probe.height + caption + gap_y)
        grid = state_grid(turn.after)
        mini, _ = board_scene(
            grid, players, cell=cell, last=last_move_cell(turn), fours=find_fours(grid)
        )
        scene.place(mini, x, y)
        who = "You" if turn.player == "human" else "Computer"
        face = players.human_face if turn.player == "human" else players.computer_face
        scene.add(Circle(x + 6, y + probe.height + 12, 5, fill=face))
        scene.add(
            Label(
                x + 16,
                y + probe.height + 12,
                f"{turn.ply}. {who} · column {turn.column + 1}",
                10.5,
                P.INK,
                600,
            )
        )
        scene.add(
            Label(
                x + 16,
                y + probe.height + 27,
                f"score {turn.after.max_score}–{turn.after.min_score} (cpu–you)",
                9.5,
                P.MUTED,
                400,
            )
        )
    return scene


# ---------------------------------------------------------------------------
# Benchmark figures
# ---------------------------------------------------------------------------
ALPHA_BETA_COLOR = P.BOARD
PLAIN_COLOR = "#8A96AF"


def benchmark_scenes(
    rows, *, width: float = 430, height: float = 270
) -> dict[str, Scene]:
    """The three report charts: nodes vs K, time vs K, and share of nodes pruned."""
    by_mode: dict[bool, dict[int, object]] = {True: {}, False: {}}
    for row in rows:
        by_mode[row.alpha_beta][row.k] = row

    def series(attr: str) -> list[Series]:
        out = []
        for ab, name, color in (
            (True, "Alpha-beta", ALPHA_BETA_COLOR),
            (False, "Plain minimax", PLAIN_COLOR),
        ):
            pts = tuple(
                (float(k), float(getattr(r, attr)))
                for k, r in sorted(by_mode[ab].items())
            )
            if pts:
                out.append(Series(name, color, pts))
        return out

    both = sorted(set(by_mode[True]) & set(by_mode[False]))
    saved = [
        100
        * (
            1
            - by_mode[True][k].nodes_expanded / max(by_mode[False][k].nodes_expanded, 1)  # type: ignore[arg-type]
        )
        for k in both
    ]
    return {
        "nodes": line_chart_scene(
            series("nodes_expanded"), width=width, height=height, title="Nodes expanded"
        ),
        "time": line_chart_scene(
            series("time_sec"),
            width=width,
            height=height,
            title="Time per move",
            unit="s",
        ),
        "saved": bar_chart_scene(
            [str(k) for k in both],
            saved,
            width=width,
            height=height,
            title="Nodes avoided by alpha-beta",
            color=ALPHA_BETA_COLOR,
        ),
    }
