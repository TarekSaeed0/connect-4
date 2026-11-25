"""Play screen: game setup, then the board with live search information."""

import flet as ft

from . import palette as P
from .model import COLS, COMPUTER, HUMAN, ROWS, find_fours, state_grid
from .scenes import board_scene, fmt_count, fmt_time, fmt_value, last_move_cell
from .state import AppState
from .widgets import (
    canvas,
    card,
    disc,
    divider,
    heading,
    hint,
    on_disc,
    primary_button,
    secondary_button,
    segmented,
    stat_row,
    txt,
)

CELL = 72


@ft.component
def PlayScreen(state: AppState):
    if state.store.session is None:
        return SetupScreen(state)
    return GameScreen(state)


# ---------------------------------------------------------------------------
# Setup
# ---------------------------------------------------------------------------
def _slider(value: float, lo: float, hi: float, divisions: int, on_change) -> ft.Slider:
    return ft.Slider(
        value=value,
        min=lo,
        max=hi,
        divisions=divisions,
        expand=True,
        on_change=lambda e: on_change(e.control.value),
    )


def _weight_row(label: str, value: float, hi: float, on_change) -> ft.Row:
    return ft.Row(
        [
            ft.Container(content=txt(label, 13, 500), width=150),
            _slider(value, 0, hi, int(hi * 10), lambda v: on_change(round(v, 1))),
            ft.Container(
                content=txt(f"{value:g}", 13, 700),
                width=40,
                alignment=ft.Alignment.CENTER_RIGHT,
            ),
        ],
        spacing=8,
    )


@ft.component
def SetupScreen(state: AppState):
    s = state.store.settings
    players = s.players
    k_note = f"Looks {s.depth} move{'s' if s.depth > 1 else ''} ahead, then scores the boards it reaches with the heuristic."
    slow = s.depth >= 7

    def color_choice(key: str):
        def pick():
            state.change_settings(human_color=key)

        selected = s.human_color == key
        return ft.Container(
            content=ft.Column(
                [disc(key, 34), txt(P.COLOR_NAMES[key], 13, 600)],
                spacing=6,
                tight=True,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.Padding(left=22, top=12, right=22, bottom=10),
            border_radius=10,
            ink=True,
            on_click=pick,
            border=ft.Border.all(2.5 if selected else 1, P.INK if selected else P.HAIR),
        )

    advanced = []
    if state.show_advanced:
        advanced = [
            ft.Switch(
                label="Prune with alpha-beta (turn off for plain minimax)",
                value=s.use_alpha_beta,
                on_change=lambda e: state.change_settings(
                    use_alpha_beta=e.control.value
                ),
            ),
            ft.Switch(
                label="Record the search tree (needed for the Search tree screen)",
                value=s.record_tree,
                on_change=lambda e: state.change_settings(
                    record_tree=e.control.value,
                    console_trace=s.console_trace and e.control.value,
                ),
            ),
            ft.Switch(
                label="Also print each tree to the console",
                value=s.console_trace and s.record_tree,
                disabled=not s.record_tree,
                on_change=lambda e: state.change_settings(
                    console_trace=e.control.value
                ),
            ),
            divider(),
            heading("Heuristic weights", 14),
            hint("Higher means the computer cares more about that factor."),
            _weight_row(
                "Completed four",
                s.score_weight,
                200,
                lambda v: state.change_settings(score_weight=v),
            ),
            _weight_row(
                "Open window, 1 disc",
                s.window_weights[0],
                5,
                lambda v: state.set_window_weight(0, v),
            ),
            _weight_row(
                "Open window, 2 discs",
                s.window_weights[1],
                10,
                lambda v: state.set_window_weight(1, v),
            ),
            _weight_row(
                "Open window, 3 discs",
                s.window_weights[2],
                20,
                lambda v: state.set_window_weight(2, v),
            ),
            _weight_row(
                "Centre control",
                s.center_weight,
                5,
                lambda v: state.change_settings(center_weight=v),
            ),
            ft.TextButton("Restore default weights", on_click=state.reset_weights),
        ]

    form = ft.Column(
        [
            txt("New game", 28, 700),
            ft.Container(
                width=470,
                content=hint(
                    "You play against a minimax agent. Discs drop until the board is full, and whoever has "
                    "more connected fours wins."
                ),
            ),
            ft.Container(height=6),
            heading("Search depth K"),
            ft.Row(
                [
                    _slider(
                        s.depth, 1, 10, 9, lambda v: state.change_settings(depth=int(v))
                    ),
                    ft.Container(
                        content=txt(s.depth, 22, 700),
                        width=40,
                        alignment=ft.Alignment.CENTER,
                    ),
                ]
            ),
            hint(
                k_note
                if not slow
                else k_note + " At K of 7 or more a move can take many seconds."
            ),
            ft.Container(height=4),
            heading("Who moves first"),
            segmented(
                [("human", "You"), ("computer", "Computer")],
                "human" if s.human_first else "computer",
                lambda v: state.change_settings(human_first=v == "human"),
            ),
            ft.Container(height=4),
            heading("Your discs"),
            ft.Row([color_choice("red"), color_choice("yellow")], spacing=12),
            ft.Container(height=4),
            ft.TextButton(
                "Hide advanced options" if state.show_advanced else "Advanced options",
                on_click=state.toggle_advanced,
            ),
            *advanced,
            ft.Container(height=6),
            primary_button("Start game", state.start_game, icon=ft.Icons.PLAY_ARROW),
        ],
        spacing=10,
        tight=True,
    )

    demo = [[0] * COLS for _ in range(ROWS)]
    demo[5][2], demo[5][3], demo[5][4], demo[4][3] = HUMAN, COMPUTER, HUMAN, COMPUTER
    preview, _ = board_scene(demo, players, cell=60)
    return ft.Row(
        [
            ft.Container(
                content=ft.Column([form], scroll=ft.ScrollMode.AUTO),
                width=540,
                padding=ft.Padding(left=8, top=8, right=8, bottom=8),
            ),
            ft.Container(
                expand=True,
                alignment=ft.Alignment.CENTER,
                content=ft.Column(
                    [
                        canvas(preview),
                        ft.Row(
                            [
                                disc(players.human, 18),
                                txt("You", 13, 600),
                                ft.Container(width=14),
                                disc(players.computer, 18),
                                txt("Computer", 13, 600),
                            ],
                            alignment=ft.MainAxisAlignment.CENTER,
                            spacing=6,
                        ),
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=14,
                    tight=True,
                ),
            ),
        ],
        expand=True,
        vertical_alignment=ft.CrossAxisAlignment.START,
    )


# ---------------------------------------------------------------------------
# Game
# ---------------------------------------------------------------------------
def _score_pill(color_key: str, name: str, score: int) -> ft.Container:
    return ft.Container(
        content=ft.Row(
            [disc(color_key, 22), txt(name, 13.5, 600, P.MUTED), txt(score, 24, 700)],
            spacing=8,
        ),
        padding=ft.Padding(left=14, top=8, right=18, bottom=8),
        bgcolor=P.PAPER,
        border=ft.Border.all(1, P.HAIR),
        border_radius=10,
    )


def _status_text(value: str) -> ft.Text:
    return txt(
        value,
        16,
        600,
        expand=True,
        max_lines=2,
        overflow=ft.TextOverflow.ELLIPSIS,
    )


def _status(state: AppState, session) -> ft.Control:
    pl = session.players
    result = session.result()
    if result != "playing":
        s = session.state
        words = {
            "human": "You win",
            "computer": "The computer wins",
            "draw": "It's a draw",
        }[result]
        face = pl.human if result == "human" else pl.computer
        return ft.Row(
            [
                disc(face, 26) if result != "draw" else ft.Container(width=0),
                txt(
                    f"{words}  {s.min_score if result == 'human' else s.max_score}–"
                    f"{s.max_score if result == 'human' else s.min_score}",
                    20,
                    700,
                ),
            ],
            spacing=10,
        )
    if state.thinking:
        return ft.Row(
            [
                ft.ProgressRing(width=20, height=20, stroke_width=3),
                _status_text(
                    f"Computer is searching {session.settings.depth} moves ahead…"
                ),
            ],
            spacing=12,
        )
    if state.autoplay:
        return ft.Row(
            [
                ft.ProgressRing(width=20, height=20, stroke_width=3),
                _status_text("Auto-playing your moves…"),
            ],
            spacing=12,
        )
    return ft.Row(
        [disc(pl.human, 26), _status_text("Your move: pick a column")], spacing=10
    )


@ft.component
def GameScreen(state: AppState):
    session = state.store.session
    if (
        session is None
    ):  # "New game" just cleared it; the parent is about to show the setup screen
        return ft.Container()
    pl = session.players
    grid = state_grid(session.state)
    last_turn = session.turns[-1] if session.turns else None
    values = None
    chosen = None
    if (
        last_turn is not None
        and last_turn.player == "computer"
        and last_turn.column_values
    ):
        values = {c: last_turn.column_values.get(c) for c in range(COLS)}
        chosen = last_turn.column
    scene, geo = board_scene(
        grid,
        pl,
        cell=CELL,
        last=last_move_cell(last_turn),
        fours=find_fours(grid),
        column_numbers=True,
        column_values=values,
        chosen=chosen,
        reserve_header=True,
        full_columns=frozenset(set(range(COLS)) - set(session.legal_columns)),
    )

    def drop(col: int):
        async def handler():
            await state.play_column(col)

        return handler

    can_play = session.human_to_move and not state.thinking and not state.autoplay
    targets = []
    if can_play:
        for col in session.legal_columns:
            x, y, w, h = geo.column_rect(col)
            targets.append(
                ft.Container(
                    left=x,
                    top=y,
                    width=w,
                    height=h,
                    ink=True,
                    border_radius=14,
                    tooltip=f"Drop in column {col + 1}",
                    on_click=drop(col),
                )
            )
    board = ft.Stack(
        width=scene.width, height=scene.height, controls=[canvas(scene), *targets]
    )

    s = session.state
    status_row = ft.Row(
        [
            ft.Container(
                content=_status(state, session),
                expand=True,
            ),
            _score_pill(pl.human, "You", s.min_score),
            _score_pill(pl.computer, "Computer", s.max_score),
        ],
        spacing=10,
        width=scene.width,
    )
    caption = (
        hint(
            "Bars above the board: the value the computer found for each column (taller = better for the side whose colour it wears)."
        )
        if values
        else hint(" ")
    )

    return ft.Row(
        [
            ft.Column(
                [
                    status_row,
                    ft.Container(height=2),
                    board,
                    ft.Container(width=scene.width, content=caption),
                ],
                spacing=8,
                tight=True,
            ),
            ft.Container(width=330, content=SidePanel(state)),
        ],
        spacing=28,
        vertical_alignment=ft.CrossAxisAlignment.START,
        scroll=ft.ScrollMode.AUTO,
    )


@ft.component
def SidePanel(state: AppState):
    session = state.store.session
    if session is None:
        return ft.Container()
    pl = session.players
    comp = session.computer_turns
    busy = state.thinking

    if comp:
        t = comp[-1]
        assert t.search is not None
        info = card(
            ft.Column(
                [
                    heading(f"Computer's move {t.ply}"),
                    stat_row("Chose column", t.column + 1),
                    stat_row("Search depth K", t.depth),
                    stat_row("Pruning", "alpha-beta" if t.alpha_beta else "none"),
                    stat_row(
                        "Nodes expanded",
                        fmt_count(t.nodes) if t.nodes is not None else "–",
                    ),
                    stat_row("Time", fmt_time(t.search.time_sec)),
                    stat_row("Value of the move", fmt_value(t.search.value)),
                    ft.Container(height=2),
                    secondary_button(
                        "Open search tree",
                        lambda: state.open_tree(-1),
                        icon=ft.Icons.ACCOUNT_TREE,
                        disabled=t.search.root is None,
                    ),
                ],
                spacing=9,
                tight=True,
            ),
            padding=16,
        )
    else:
        info = card(
            ft.Column(
                [
                    heading("Search details"),
                    hint(
                        "Nodes expanded, time and the tree appear here after the computer's first move."
                    ),
                ],
                spacing=6,
                tight=True,
            ),
            padding=16,
        )

    chips = []
    for t in session.turns:
        who = "You" if t.player == "human" else "Computer"
        key = pl.human if t.player == "human" else pl.computer
        chips.append(
            ft.Container(
                width=30,
                height=30,
                border_radius=15,
                bgcolor=P.DISCS[key].face,
                border=ft.Border.all(2, P.DISCS[key].edge),
                alignment=ft.Alignment.CENTER,
                tooltip=f"Move {t.ply}: {who}, column {t.column + 1}",
                content=txt(t.column + 1, 12, 700, on_disc(key)),
            )
        )
    moves = card(
        ft.Column(
            [
                heading("Moves"),
                ft.Row(chips, wrap=True, spacing=6, run_spacing=6)
                if chips
                else hint("No moves yet."),
            ],
            spacing=10,
            tight=True,
        ),
        padding=16,
    )

    actions = ft.Column(
        [
            secondary_button(
                "Undo my last move",
                state.undo,
                icon=ft.Icons.UNDO,
                disabled=busy or state.autoplay or not session.turns,
            ),
            secondary_button(
                "Stop auto-play" if state.autoplay else "Auto-play my moves (random)",
                state.toggle_autoplay,
                icon=ft.Icons.STOP if state.autoplay else ft.Icons.FAST_FORWARD,
                disabled=(busy and not state.autoplay) or session.is_over,
            ),
            ft.TextButton("New game", on_click=state.new_game, disabled=busy),
        ],
        spacing=8,
        tight=True,
        horizontal_alignment=ft.CrossAxisAlignment.START,
    )
    return ft.Column([info, moves, actions], spacing=14, tight=True)
