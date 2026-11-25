"""A tiny retained-mode vector scene with two interchangeable back-ends.

Every graphic in the GUI (board, minimax tree, heuristic breakdown, charts) is
first described as a :class:`Scene` made of a few primitives.  The scene is then
rendered either

* to **Flet canvas shapes** (:func:`to_flet_shapes`) for the live app, or
* to an **SVG string** (:func:`to_svg`) for the figures exported for the report.

Describing a figure once and rendering it twice guarantees that what the
student sees on screen is exactly what ends up in the report, and it keeps all
drawing logic in plain Python that can be tested without a window.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from html import escape
from typing import Literal

import flet as ft
import flet.canvas as cv

Anchor = Literal["start", "middle", "end"]
Dash = tuple[float, float]  # (dash length, gap length)


# ---------------------------------------------------------------------------
# Primitives
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Rect:
    x: float
    y: float
    w: float
    h: float
    r: float = 0.0
    fill: str | None = None
    stroke: str | None = None
    sw: float = 1.0
    dash: Dash | None = None

    def moved(self, dx: float, dy: float) -> Rect:
        return replace(self, x=self.x + dx, y=self.y + dy)


@dataclass(frozen=True, slots=True)
class Circle:
    cx: float
    cy: float
    r: float
    fill: str | None = None
    stroke: str | None = None
    sw: float = 1.0

    def moved(self, dx: float, dy: float) -> Circle:
        return replace(self, cx=self.cx + dx, cy=self.cy + dy)


@dataclass(frozen=True, slots=True)
class Line:
    x1: float
    y1: float
    x2: float
    y2: float
    stroke: str
    sw: float = 1.0
    dash: Dash | None = None

    def moved(self, dx: float, dy: float) -> Line:
        return replace(
            self, x1=self.x1 + dx, y1=self.y1 + dy, x2=self.x2 + dx, y2=self.y2 + dy
        )


@dataclass(frozen=True, slots=True)
class Curve:
    """S-shaped connector with horizontal tangents at both ends (tree edges)."""

    x1: float
    y1: float
    x2: float
    y2: float
    stroke: str
    sw: float = 1.0

    def moved(self, dx: float, dy: float) -> Curve:
        return replace(
            self, x1=self.x1 + dx, y1=self.y1 + dy, x2=self.x2 + dx, y2=self.y2 + dy
        )


@dataclass(frozen=True, slots=True)
class Poly:
    points: tuple[tuple[float, float], ...]
    fill: str | None = None
    stroke: str | None = None
    sw: float = 1.0

    def moved(self, dx: float, dy: float) -> Poly:
        return replace(self, points=tuple((x + dx, y + dy) for x, y in self.points))


@dataclass(frozen=True, slots=True)
class Label:
    """Single line of text; (x, y) is the anchor point, vertically centred."""

    x: float
    y: float
    text: str
    size: float = 12.0
    color: str = "#000000"
    weight: int = 400
    anchor: Anchor = "start"

    def moved(self, dx: float, dy: float) -> Label:
        return replace(self, x=self.x + dx, y=self.y + dy)


Item = Rect | Circle | Line | Curve | Poly | Label


@dataclass
class Scene:
    """A sized, ordered list of primitives (painter's algorithm, first = bottom)."""

    width: float
    height: float
    items: list[Item] = field(default_factory=list)

    def add(self, *items: Item) -> Scene:
        self.items.extend(items)
        return self

    def place(self, other: Scene, dx: float, dy: float) -> Scene:
        """Copy *other*'s items into this scene, shifted by (dx, dy)."""
        self.items.extend(item.moved(dx, dy) for item in other.items)
        return self


def triangle(
    cx: float, cy: float, size: float, *, up: bool
) -> tuple[tuple[float, float], ...]:
    """Vertices of the MAX (up) / MIN (down) triangle used by the tree."""
    s = size
    if up:
        return ((cx, cy - s), (cx - s, cy + s * 0.8), (cx + s, cy + s * 0.8))
    return ((cx, cy + s), (cx - s, cy - s * 0.8), (cx + s, cy - s * 0.8))


# ---------------------------------------------------------------------------
# SVG back-end
# ---------------------------------------------------------------------------
_FONT = "'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"


def _n(value: float) -> str:
    """Compact number formatting for SVG attributes."""
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return text or "0"


def _paint(
    fill: str | None, stroke: str | None, sw: float, dash: Dash | None = None
) -> str:
    parts = [f'fill="{fill}"' if fill else 'fill="none"']
    if stroke:
        parts.append(f'stroke="{stroke}" stroke-width="{_n(sw)}"')
        parts.append('stroke-linecap="round" stroke-linejoin="round"')
        if dash:
            parts.append(f'stroke-dasharray="{_n(dash[0])} {_n(dash[1])}"')
    return " ".join(parts)


def svg_items(scene: Scene) -> str:
    """Render *scene*'s primitives as SVG elements (no <svg> wrapper)."""
    out: list[str] = []
    for it in scene.items:
        if isinstance(it, Rect):
            out.append(
                f'<rect x="{_n(it.x)}" y="{_n(it.y)}" width="{_n(it.w)}" height="{_n(it.h)}"'
                f' rx="{_n(it.r)}" {_paint(it.fill, it.stroke, it.sw, it.dash)}/>'
            )
        elif isinstance(it, Circle):
            out.append(
                f'<circle cx="{_n(it.cx)}" cy="{_n(it.cy)}" r="{_n(it.r)}"'
                f" {_paint(it.fill, it.stroke, it.sw)}/>"
            )
        elif isinstance(it, Line):
            out.append(
                f'<line x1="{_n(it.x1)}" y1="{_n(it.y1)}" x2="{_n(it.x2)}" y2="{_n(it.y2)}"'
                f" {_paint(None, it.stroke, it.sw, it.dash)}/>"
            )
        elif isinstance(it, Curve):
            xm = (it.x1 + it.x2) / 2
            out.append(
                f'<path d="M{_n(it.x1)} {_n(it.y1)} C{_n(xm)} {_n(it.y1)} {_n(xm)} {_n(it.y2)}'
                f' {_n(it.x2)} {_n(it.y2)}" {_paint(None, it.stroke, it.sw)}/>'
            )
        elif isinstance(it, Poly):
            pts = " ".join(f"{_n(x)},{_n(y)}" for x, y in it.points)
            out.append(f'<polygon points="{pts}" {_paint(it.fill, it.stroke, it.sw)}/>')
        elif isinstance(it, Label):
            out.append(
                f'<text x="{_n(it.x)}" y="{_n(it.y)}" font-size="{_n(it.size)}"'
                f' font-weight="{it.weight}" fill="{it.color}" text-anchor="{it.anchor}"'
                f' dominant-baseline="central">{escape(it.text)}</text>'
            )
    return "\n".join(out)


def to_svg(scene: Scene, *, background: str | None = "#FFFFFF", title: str = "") -> str:
    """Return a standalone SVG document for *scene*."""
    w, h = _n(scene.width), _n(scene.height)
    bg = f'<rect width="{w}" height="{h}" fill="{background}"/>' if background else ""
    heading = f"<title>{escape(title)}</title>" if title else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}"'
        f' viewBox="0 0 {w} {h}" font-family="{_FONT}">{heading}{bg}\n'
        f"{svg_items(scene)}\n</svg>\n"
    )


# ---------------------------------------------------------------------------
# Flet back-end
# ---------------------------------------------------------------------------
def _dashed_segments(
    x1: float, y1: float, x2: float, y2: float, dash: Dash
) -> list[tuple[float, float, float, float]]:
    """Split a straight line into the visible dashes of a dash pattern."""
    length = math.hypot(x2 - x1, y2 - y1)
    if length == 0:
        return []
    ux, uy = (x2 - x1) / length, (y2 - y1) / length
    segments, pos = [], 0.0
    while pos < length:
        end = min(pos + dash[0], length)
        segments.append((x1 + ux * pos, y1 + uy * pos, x1 + ux * end, y1 + uy * end))
        pos += dash[0] + dash[1]
    return segments


def to_flet_shapes(scene: Scene, scale: float = 1.0) -> list:
    """Convert *scene* into ``flet.canvas`` shapes, uniformly scaled by *scale*."""

    s = scale
    weights = {
        400: ft.FontWeight.W_400,
        500: ft.FontWeight.W_500,
        600: ft.FontWeight.W_600,
        700: ft.FontWeight.W_700,
    }
    anchors = {
        "start": ft.Alignment.CENTER_LEFT,
        "middle": ft.Alignment.CENTER,
        "end": ft.Alignment.CENTER_RIGHT,
    }

    def fill_paint(color: str) -> ft.Paint:
        return ft.Paint(color=color, style=ft.PaintingStyle.FILL)

    def stroke_paint(color: str, width: float) -> ft.Paint:
        return ft.Paint(
            color=color,
            stroke_width=max(width * s, 0.5),
            style=ft.PaintingStyle.STROKE,
            stroke_cap=ft.StrokeCap.ROUND,
            stroke_join=ft.StrokeJoin.ROUND,
        )

    def line(x1, y1, x2, y2, color, width, dash=None) -> list:
        if dash is None:
            return [
                cv.Line(
                    x1=x1 * s,
                    y1=y1 * s,
                    x2=x2 * s,
                    y2=y2 * s,
                    paint=stroke_paint(color, width),
                )
            ]
        return [
            cv.Line(
                x1=a * s, y1=b * s, x2=c * s, y2=d * s, paint=stroke_paint(color, width)
            )
            for a, b, c, d in _dashed_segments(x1, y1, x2, y2, dash)
        ]

    shapes: list = []
    for it in scene.items:
        if isinstance(it, Rect):
            if it.fill:
                shapes.append(
                    cv.Rect(
                        x=it.x * s,
                        y=it.y * s,
                        width=it.w * s,
                        height=it.h * s,
                        border_radius=it.r * s,
                        paint=fill_paint(it.fill),
                    )
                )
            if it.stroke and it.dash is None:
                shapes.append(
                    cv.Rect(
                        x=it.x * s,
                        y=it.y * s,
                        width=it.w * s,
                        height=it.h * s,
                        border_radius=it.r * s,
                        paint=stroke_paint(it.stroke, it.sw),
                    )
                )
            elif it.stroke:  # dashed outline = four dashed edges
                x0, y0, x1, y1 = it.x, it.y, it.x + it.w, it.y + it.h
                for a, b, c, d in (
                    (x0, y0, x1, y0),
                    (x1, y0, x1, y1),
                    (x1, y1, x0, y1),
                    (x0, y1, x0, y0),
                ):
                    shapes.extend(line(a, b, c, d, it.stroke, it.sw, it.dash))
        elif isinstance(it, Circle):
            if it.fill:
                shapes.append(
                    cv.Circle(
                        x=it.cx * s,
                        y=it.cy * s,
                        radius=it.r * s,
                        paint=fill_paint(it.fill),
                    )
                )
            if it.stroke:
                shapes.append(
                    cv.Circle(
                        x=it.cx * s,
                        y=it.cy * s,
                        radius=it.r * s,
                        paint=stroke_paint(it.stroke, it.sw),
                    )
                )
        elif isinstance(it, Line):
            shapes.extend(line(it.x1, it.y1, it.x2, it.y2, it.stroke, it.sw, it.dash))
        elif isinstance(it, Curve):
            xm = (it.x1 + it.x2) / 2
            shapes.append(
                cv.Path(
                    elements=[
                        cv.Path.MoveTo(x=it.x1 * s, y=it.y1 * s),
                        cv.Path.CubicTo(
                            cp1x=xm * s,
                            cp1y=it.y1 * s,
                            cp2x=xm * s,
                            cp2y=it.y2 * s,
                            x=it.x2 * s,
                            y=it.y2 * s,
                        ),
                    ],
                    paint=stroke_paint(it.stroke, it.sw),
                )
            )
        elif isinstance(it, Poly):
            elements = [cv.Path.MoveTo(x=it.points[0][0] * s, y=it.points[0][1] * s)]
            elements += [cv.Path.LineTo(x=x * s, y=y * s) for x, y in it.points[1:]]
            elements.append(cv.Path.Close())
            if it.fill:
                shapes.append(cv.Path(elements=elements, paint=fill_paint(it.fill)))
            if it.stroke:
                shapes.append(
                    cv.Path(elements=elements, paint=stroke_paint(it.stroke, it.sw))
                )
        elif isinstance(it, Label):
            shapes.append(
                cv.Text(
                    x=it.x * s,
                    y=it.y * s,
                    value=it.text,
                    style=ft.TextStyle(
                        size=it.size * s,
                        color=it.color,
                        weight=weights.get(it.weight, ft.FontWeight.W_400),
                    ),
                    alignment=anchors[it.anchor],
                )
            )
    return shapes
