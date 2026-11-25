"""Application shell: window setup, navigation and the toast message."""

import flet as ft

from . import palette as P
from .bench_view import BenchScreen
from .gfx import Circle, Rect, Scene
from .play_view import PlayScreen
from .report_view import ReportScreen
from .state import AppState
from .tree_view import TreeScreen
from .widgets import canvas, txt

NAV = (
    ("play", "Play", ft.Icons.GRID_VIEW),
    ("tree", "Search tree", ft.Icons.ACCOUNT_TREE),
    ("bench", "Benchmark", ft.Icons.SPEED),
    ("report", "Report", ft.Icons.DESCRIPTION),
)


def _logo() -> ft.Control:
    """A tiny board with a red and a yellow disc."""
    scene = Scene(
        40,
        34,
        [
            Rect(0, 0, 40, 34, r=8, fill=P.BOARD),
            Circle(12, 17, 7, fill=P.DISCS["red"].face),
            Circle(28, 17, 7, fill=P.DISCS["yellow"].face),
        ],
    )
    return canvas(scene)


def _nav(state: AppState) -> ft.Control:
    def go(name: str):
        def handler():
            state.go(name)

        return handler

    items = []
    for name, label, icon in NAV:
        active = state.screen == name
        items.append(
            ft.Container(
                width=78,
                height=66,
                border_radius=12,
                ink=True,
                on_click=go(name),
                bgcolor="#DCE3F4" if active else None,
                content=ft.Column(
                    [
                        ft.Icon(icon, size=22, color=P.INK if active else P.MUTED),
                        txt(
                            label,
                            11.5,
                            700 if active else 500,
                            P.INK if active else P.MUTED,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=4,
                ),
            )
        )
    return ft.Container(
        width=96,
        bgcolor=P.PAPER,
        border=ft.Border(right=ft.BorderSide(1, P.HAIR)),
        padding=ft.Padding(left=9, top=18, right=9, bottom=12),
        content=ft.Column(
            [_logo(), ft.Container(height=10), *items],
            spacing=6,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


def _toast(state: AppState) -> ft.Control:
    return ft.Container(
        left=0,
        right=0,
        bottom=24,
        alignment=ft.Alignment.CENTER,
        content=ft.Container(
            bgcolor=P.INK,
            border_radius=26,
            padding=ft.Padding(left=22, top=6, right=8, bottom=6),
            content=ft.Row(
                [
                    txt(state.toast, 13.5, 500, "#FFFFFF"),
                    ft.TextButton(
                        "Open folder",
                        on_click=state.open_toast_folder,
                        style=ft.ButtonStyle(color="#FFFFFF"),
                    )
                    if state.toast_path
                    else ft.Container(),
                    ft.IconButton(
                        icon=ft.Icons.CLOSE,
                        icon_size=16,
                        icon_color="#FFFFFF",
                        on_click=state.dismiss_toast,
                    ),
                ],
                tight=True,
                spacing=6,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
        ),
    )


@ft.component
def App():
    state, _ = ft.use_state(AppState())
    screen = {
        "play": PlayScreen,
        "tree": TreeScreen,
        "bench": BenchScreen,
        "report": ReportScreen,
    }[state.screen]
    body = ft.Row(
        [
            _nav(state),
            ft.Container(
                expand=True,
                alignment=ft.Alignment.TOP_LEFT,
                padding=ft.Padding(left=28, top=24, right=28, bottom=20),
                content=screen(state),
            ),
        ],
        spacing=0,
        expand=True,
    )
    return ft.Stack(
        expand=True, controls=[body, *([_toast(state)] if state.toast else [])]
    )


def _setup(page: ft.Page) -> None:
    page.title = "Connect 4 · Minimax lab"
    page.padding = 0
    page.bgcolor = P.VELLUM
    page.theme_mode = ft.ThemeMode.LIGHT
    page.theme = ft.Theme(color_scheme_seed=P.BOARD)
    page.window.width, page.window.height = 1380, 900
    page.window.min_width, page.window.min_height = 1120, 720
    page.render(App)


def main() -> None:
    ft.run(_setup)
