"""Small reusable building blocks for the screens (plain functions returning controls)."""

import flet as ft
import flet.canvas as cv

from . import palette as P
from .gfx import Scene, to_flet_shapes

WEIGHTS = {
    400: ft.FontWeight.W_400,
    500: ft.FontWeight.W_500,
    600: ft.FontWeight.W_600,
    700: ft.FontWeight.W_700,
}


def txt(
    value, size: float = 14, weight: int = 400, color: str = P.INK, **kwargs
) -> ft.Text:
    return ft.Text(str(value), size=size, weight=WEIGHTS[weight], color=color, **kwargs)


def canvas(scene: Scene, scale: float = 1.0) -> cv.Canvas:
    """Show a :class:`Scene` as a Flet canvas."""
    return cv.Canvas(
        shapes=to_flet_shapes(scene, scale),
        width=scene.width * scale,
        height=scene.height * scale,
    )


def card(content: ft.Control, *, padding: float = 18, **kwargs) -> ft.Container:
    return ft.Container(
        content=content,
        padding=padding,
        bgcolor=P.PAPER,
        border=ft.Border.all(1, P.HAIR),
        border_radius=10,
        **kwargs,
    )


def heading(value: str, size: float = 15) -> ft.Text:
    return txt(value, size, 700)


def hint(value: str, **kwargs) -> ft.Text:
    return txt(value, 12.5, 400, P.MUTED, **kwargs)


def disc(color_key: str, size: float = 20) -> ft.Container:
    style = P.DISCS[color_key]
    return ft.Container(
        width=size,
        height=size,
        border_radius=size / 2,
        bgcolor=style.face,
        border=ft.Border.all(max(size / 10, 1.5), style.edge),
    )


def on_disc(color_key: str) -> str:
    """Text colour that stays legible on a disc of this colour."""
    return "#FFFFFF" if color_key == "red" else P.INK


def primary_button(
    label: str, on_click, *, icon=None, disabled: bool = False
) -> ft.FilledButton:
    return ft.FilledButton(
        label,
        icon=icon,
        on_click=on_click,
        disabled=disabled,
        style=ft.ButtonStyle(
            bgcolor=P.INK if not disabled else P.HAIR,
            color="#FFFFFF",
            shape=ft.RoundedRectangleBorder(radius=8),
            padding=16,
        ),
    )


def secondary_button(
    label: str, on_click, *, icon=None, disabled: bool = False
) -> ft.OutlinedButton:
    return ft.OutlinedButton(
        label,
        icon=icon,
        on_click=on_click,
        disabled=disabled,
        style=ft.ButtonStyle(
            color=P.INK,
            shape=ft.RoundedRectangleBorder(radius=8),
            padding=14,
            side=ft.BorderSide(1, P.HAIR_STRONG),
        ),
    )


def icon_button(
    icon, tooltip: str, on_click, *, disabled: bool = False, size: float = 20
) -> ft.IconButton:
    return ft.IconButton(
        icon=icon,
        tooltip=tooltip,
        on_click=on_click,
        disabled=disabled,
        icon_size=size,
        icon_color=P.INK,
    )


def segmented(
    options: list[tuple[str, str]],
    selected: str,
    on_select,
    *,
    disabled: set | None = None,
) -> ft.Container:
    """Two-or-three-way toggle: *options* are (value, label); *on_select* gets the value."""
    disabled = disabled or set()

    def make(value: str):
        def handler():
            on_select(value)

        return handler

    pills = []
    for value, label in options:
        active = value == selected
        pills.append(
            ft.Container(
                content=txt(
                    label,
                    13.5,
                    600,
                    "#FFFFFF" if active else (P.FAINT if value in disabled else P.INK),
                ),
                padding=ft.Padding(left=16, top=9, right=16, bottom=9),
                bgcolor=P.INK if active else None,
                border_radius=7,
                ink=True,
                on_click=None if value in disabled else make(value),
            )
        )
    return ft.Container(
        content=ft.Row(pills, spacing=2, tight=True),
        padding=3,
        border=ft.Border.all(1, P.HAIR_STRONG),
        border_radius=10,
    )


def stepper(value: int, lo: int, hi: int, on_change, *, unit: str = "") -> ft.Row:
    """[-] value [+] control for small integers."""
    return ft.Row(
        [
            icon_button(
                ft.Icons.REMOVE,
                "Decrease",
                lambda: on_change(value - 1),
                disabled=value <= lo,
                size=18,
            ),
            ft.Container(
                content=txt(f"{value}{unit}", 14, 700),
                width=34,
                alignment=ft.Alignment.CENTER,
            ),
            icon_button(
                ft.Icons.ADD,
                "Increase",
                lambda: on_change(value + 1),
                disabled=value >= hi,
                size=18,
            ),
        ],
        spacing=0,
        tight=True,
    )


def stat_row(label: str, value, *, bold: bool = True) -> ft.Row:
    return ft.Row(
        [txt(label, 13, 400, P.MUTED), txt(value, 13.5, 700 if bold else 500)],
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
    )


def divider() -> ft.Divider:
    return ft.Divider(height=1, color=P.HAIR)


def progress_bar(
    fraction: float, width: float = 280, color: str = P.BOARD
) -> ft.Container:
    """A thin determinate bar built from two containers (keeps styling in our hands)."""
    fraction = max(0.0, min(1.0, fraction))
    return ft.Container(
        width=width,
        height=8,
        bgcolor=P.HAIR,
        border_radius=4,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        content=ft.Row(
            [ft.Container(width=max(width * fraction, 0), height=8, bgcolor=color)],
            spacing=0,
        ),
    )


def empty_state(title: str, body: str, action_label: str, on_action) -> ft.Container:
    return ft.Container(
        expand=True,
        alignment=ft.Alignment.CENTER,
        content=ft.Column(
            [
                txt(title, 20, 700),
                ft.Container(content=hint(body), width=420),
                ft.Container(height=6),
                primary_button(action_label, on_action),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=8,
            tight=True,
        ),
    )
