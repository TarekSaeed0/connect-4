"""Report screen: one place to export everything the assignment asks for."""

import flet as ft

from . import palette as P
from .state import AppState
from .widgets import card, heading, hint, primary_button, secondary_button, stepper, txt


def _item(title: str, body: str, ready: bool) -> ft.Row:
    return ft.Row(
        [
            ft.Container(
                width=10,
                height=10,
                border_radius=5,
                bgcolor=P.GOOD if ready else P.HAIR_STRONG,
            ),
            ft.Column(
                [txt(title, 13.5, 600), hint(body)], spacing=1, tight=True, expand=True
            ),
        ],
        spacing=12,
        vertical_alignment=ft.CrossAxisAlignment.START,
    )


@ft.component
def ReportScreen(state: AppState):
    store = state.store
    session = store.session
    turns = session.turns if session else []
    comp = session.computer_turns if session else []
    trees = [t for t in comp if t.search and t.search.root]
    rows = store.bench_rows
    has_game, has_bench = bool(turns), bool(rows)

    options = card(
        ft.Column(
            [
                heading("Figure options"),
                ft.Row(
                    [
                        txt("Tree depth in figures", 13.5, 500),
                        stepper(
                            state.export_depth,
                            1,
                            6,
                            lambda v: setattr(state, "export_depth", v),
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                ft.Switch(
                    label="Draw a small board inside every node",
                    value=state.export_thumbs,
                    on_change=lambda e: setattr(
                        state, "export_thumbs", e.control.value
                    ),
                ),
                hint(
                    "Depth 2 with boards is easiest to read on a page. Deeper trees are drawn without the 900-card limit being exceeded."
                ),
            ],
            spacing=10,
            tight=True,
        ),
        padding=18,
    )

    sample = card(
        ft.Column(
            [
                heading("Sample run"),
                _item(
                    "Transcript",
                    f"{len(turns)} moves with scores, nodes expanded and time (Markdown and JSON)."
                    if has_game
                    else "Play a game first.",
                    has_game,
                ),
                _item(
                    "Minimax trees",
                    f"{len(trees)} tree figures (SVG) and text traces, one per computer move."
                    if trees
                    else "Appear after the computer moves.",
                    bool(trees),
                ),
                _item(
                    "Storyboard",
                    "Every position of the game in one picture (SVG).",
                    has_game,
                ),
                ft.Row(
                    [
                        secondary_button(
                            "Save sample run",
                            state.export_sample_run,
                            disabled=not has_game,
                        ),
                        secondary_button("Play a game", lambda: state.go("play")),
                    ]
                    if not has_game
                    else [secondary_button("Save sample run", state.export_sample_run)],
                    spacing=10,
                ),
            ],
            spacing=12,
            tight=True,
        ),
        padding=18,
    )

    bench = card(
        ft.Column(
            [
                heading("Time and nodes for each K"),
                _item(
                    "Table",
                    f"{len(rows)} results as CSV and Markdown."
                    if has_bench
                    else "Run the benchmark first.",
                    has_bench,
                ),
                _item(
                    "Charts",
                    "Nodes, time and share of nodes pruned (SVG)."
                    if has_bench
                    else "Drawn from the benchmark results.",
                    has_bench,
                ),
                ft.Row(
                    [
                        secondary_button(
                            "Save benchmark",
                            state.export_benchmark,
                            disabled=not has_bench,
                        ),
                        secondary_button("Open benchmark", lambda: state.go("bench")),
                    ]
                    if not has_bench
                    else [secondary_button("Save benchmark", state.export_benchmark)],
                    spacing=10,
                ),
            ],
            spacing=12,
            tight=True,
        ),
        padding=18,
    )

    return ft.Column(
        [
            txt("Report data", 28, 700),
            ft.Container(
                width=620,
                content=hint(
                    "Everything is saved into a new time-stamped folder under report_output, ready to drop into your report."
                ),
            ),
            ft.Row(
                [
                    ft.Column([options, sample], spacing=14, width=470, tight=True),
                    ft.Column([bench], spacing=14, width=470, tight=True),
                ],
                wrap=True,
                spacing=16,
                run_spacing=16,
                vertical_alignment=ft.CrossAxisAlignment.START,
            ),
            ft.Container(height=2),
            primary_button(
                "Save everything",
                state.export_everything,
                icon=ft.Icons.DOWNLOAD,
                disabled=not (has_game or has_bench),
            ),
        ],
        spacing=14,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
        tight=False,
    )
