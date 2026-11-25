"""Benchmark screen: time and nodes expanded for each K, with and without pruning."""

import flet as ft

from . import palette as P
from .export import export_benchmark  # noqa: F401  (re-exported for discoverability)
from .scenes import benchmark_scenes, fmt_count, fmt_time, fmt_value
from .state import AppState
from .widgets import (
    canvas,
    card,
    divider,
    heading,
    hint,
    primary_button,
    progress_bar,
    secondary_button,
    segmented,
    txt,
)


def _slider(value, lo, hi, on_change):
    return ft.Slider(
        value=value,
        min=lo,
        max=hi,
        divisions=hi - lo,
        expand=True,
        on_change=lambda e: on_change(int(e.control.value)),
    )


def _table(rows) -> ft.Control:
    plain = {r.k: r for r in rows if not r.alpha_beta}
    widths = (46, 110, 130, 100, 90, 120)

    def cell(i, value, *, bold=False, color=P.INK, align=ft.Alignment.CENTER_LEFT):
        return ft.Container(
            content=txt(value, 13, 700 if bold else 400, color),
            width=widths[i],
            alignment=align,
        )

    head = ft.Row(
        [
            cell(i, h, bold=True, color=P.MUTED)
            for i, h in enumerate(
                ("K", "Pruning", "Nodes expanded", "Time", "Value", "Matches plain")
            )
        ],
        spacing=0,
    )
    body = []
    for r in sorted(rows, key=lambda r: (r.k, r.alpha_beta)):
        same = ""
        if r.alpha_beta and r.k in plain:
            same = (
                "same value" if abs(plain[r.k].value - r.value) < 1e-9 else "DIFFERENT"
            )
        body.append(
            ft.Container(
                content=ft.Row(
                    [
                        cell(0, r.k, bold=True),
                        cell(1, "alpha-beta" if r.alpha_beta else "none"),
                        cell(2, fmt_count(r.nodes_expanded)),
                        cell(3, fmt_time(r.time_sec)),
                        cell(4, fmt_value(r.value, signed=False)),
                        cell(5, same, color=P.GOOD if same == "same value" else P.INK),
                    ],
                    spacing=0,
                ),
                padding=ft.Padding(left=0, top=7, right=0, bottom=7),
                border=ft.Border(top=ft.BorderSide(1, P.HAIR)),
                bgcolor=P.PAPER_TINT if r.alpha_beta else None,
            )
        )
    return ft.Column([head, *body], spacing=0, tight=True)


@ft.component
def BenchScreen(state: AppState):
    store = state.store
    session = store.session
    rows = list(store.bench_rows)
    can_current = session is not None and bool(session.computer_turns)
    running = state.bench_running

    controls = card(
        ft.Column(
            [
                heading("Run a benchmark"),
                hint(
                    "Searches one position for K = 1, 2, 3… and records time and nodes expanded."
                ),
                divider(),
                txt("Starting position", 13, 600),
                segmented(
                    [("empty", "Empty board"), ("current", "Current game")],
                    "current" if state.bench_from_current and can_current else "empty",
                    lambda v: setattr(state, "bench_from_current", v == "current"),
                    disabled=set() if can_current else {"current"},
                ),
                hint(
                    "“Current game” uses the position the computer last searched. Play at least one move first."
                )
                if not can_current
                else ft.Container(height=0),
                ft.Container(height=4),
                txt("Alpha-beta up to K", 13, 600),
                ft.Row(
                    [
                        _slider(
                            state.bench_ab_k,
                            1,
                            10,
                            lambda v: setattr(state, "bench_ab_k", v),
                        ),
                        ft.Container(content=txt(state.bench_ab_k, 15, 700), width=28),
                    ]
                ),
                txt("Plain minimax up to K", 13, 600),
                ft.Row(
                    [
                        _slider(
                            state.bench_plain_k,
                            0,
                            10,
                            lambda v: setattr(state, "bench_plain_k", v),
                        ),
                        ft.Container(
                            content=txt(state.bench_plain_k, 15, 700), width=28
                        ),
                    ]
                ),
                hint(
                    "Without pruning the work grows about 7× per level, so keep this low. 0 skips it."
                ),
                txt("Repeats per setting", 13, 600),
                ft.Row(
                    [
                        _slider(
                            state.bench_repeats,
                            1,
                            5,
                            lambda v: setattr(state, "bench_repeats", v),
                        ),
                        ft.Container(
                            content=txt(state.bench_repeats, 15, 700), width=28
                        ),
                    ]
                ),
                hint("The fastest repeat is kept, which smooths out timing noise."),
                ft.Container(height=4),
                secondary_button("Stop after this search", state.stop_benchmark)
                if running
                else primary_button(
                    "Run benchmark", state.run_benchmark, icon=ft.Icons.SPEED
                ),
                ft.Column(
                    [
                        progress_bar(
                            state.bench_done / state.bench_total
                            if state.bench_total
                            else 0,
                            290,
                        ),
                        hint(
                            f"{state.bench_label} ({state.bench_done}/{state.bench_total})"
                        ),
                    ],
                    spacing=6,
                    tight=True,
                )
                if (running or state.bench_total)
                else ft.Container(height=0),
            ],
            spacing=8,
            tight=True,
        ),
        padding=18,
        width=350,
    )

    if not rows:
        results: ft.Control = ft.Container(
            expand=True,
            alignment=ft.Alignment.CENTER,
            content=ft.Column(
                [
                    txt("No results yet", 20, 700),
                    hint(
                        "Run the benchmark to see how pruning changes the work the search does."
                    ),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=6,
                tight=True,
            ),
        )
    else:
        scenes = benchmark_scenes(rows)
        results = ft.Column(
            [
                ft.Row(
                    [
                        txt(
                            f"Searched from {store.bench_start_label}", 13, 500, P.MUTED
                        ),
                        ft.Container(expand=True),
                        secondary_button(
                            "Save CSV and charts",
                            state.export_benchmark,
                            icon=ft.Icons.DOWNLOAD,
                        ),
                    ]
                ),
                ft.Row(
                    [
                        card(canvas(scenes["nodes"]), padding=14),
                        card(canvas(scenes["time"]), padding=14),
                    ],
                    wrap=True,
                    spacing=14,
                    run_spacing=14,
                ),
                ft.Row(
                    [
                        card(canvas(scenes["saved"]), padding=14),
                        card(_table(rows), padding=14),
                    ],
                    wrap=True,
                    spacing=14,
                    run_spacing=14,
                    vertical_alignment=ft.CrossAxisAlignment.START,
                ),
            ],
            spacing=14,
            scroll=ft.ScrollMode.AUTO,
            expand=True,
        )

    return ft.Row(
        [controls, ft.Container(expand=True, content=results)],
        expand=True,
        spacing=22,
        vertical_alignment=ft.CrossAxisAlignment.START,
    )
