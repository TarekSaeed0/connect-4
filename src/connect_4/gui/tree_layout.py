"""Layout and drawing of the minimax tree (left-to-right, one column per ply).

The recorded tree can hold tens of thousands of nodes, so only a *window* of it
is laid out: nodes down to ``depth`` plus any branch the user opened by hand,
capped at ``cap`` cards.  The same layout feeds the live canvas, the click
targets and the exported SVG, so they can never disagree.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from minimax_engine import SearchNode

from . import palette as P
from .gfx import Circle, Curve, Label, Line, Poly, Rect, Scene, triangle
from .model import column_of, parse_state_str, principal_variation
from .scenes import board_scene, fmt_value

Path = tuple[int, ...]

MARGIN = 20.0
HEADER_H = 78.0


@dataclass(frozen=True)
class Metrics:
    """Card sizes; the 'boards in nodes' variant is bigger to fit a thumbnail."""

    w: float
    h: float
    row_pitch: float
    col_gap: float
    thumb_cell: float  # 0 = no thumbnail

    @property
    def col_pitch(self) -> float:
        return self.w + self.col_gap


COMPACT = Metrics(w=132, h=40, row_pitch=48, col_gap=58, thumb_cell=0)
WITH_BOARDS = Metrics(w=180, h=60, row_pitch=70, col_gap=58, thumb_cell=5.2)


@dataclass(frozen=True)
class NodeBox:
    path: Path
    node: SearchNode
    x: float
    y: float
    w: float
    h: float
    on_line: bool  # lies on the principal variation (the line the agent chose)
    open: bool  # children currently drawn
    hidden: int  # descendants not drawn (0 when open or leaf)

    @property
    def has_children(self) -> bool:
        return bool(self.node.children)

    @property
    def badge_center(self) -> tuple[float, float]:
        return self.x + self.w + 11, self.y + self.h / 2


@dataclass(frozen=True)
class StubBox:
    """Placeholder for the branches alpha-beta never visited under a node."""

    parent: Path
    columns: tuple[int, ...]
    x: float
    y: float
    w: float
    h: float


@dataclass
class TreeLayout:
    boxes: list[NodeBox] = field(default_factory=list)
    stubs: list[StubBox] = field(default_factory=list)
    width: float = 0.0
    height: float = 0.0
    depth: int = 1  # depth actually drawn (may be lower than requested)
    auto_reduced: bool = False
    metrics: Metrics = COMPACT
    root_is_max: bool = True
    header_h: float = HEADER_H
    by_path: dict[Path, NodeBox] = field(default_factory=dict)


def _is_open(
    node: SearchNode,
    path: Path,
    depth: int,
    expanded: frozenset[Path],
    collapsed: frozenset[Path],
) -> bool:
    if not node.children:
        return False
    return path in expanded or (len(path) < depth and path not in collapsed)


def _count_visible(
    node: SearchNode, path: Path, depth: int, expanded, collapsed, limit: int
) -> int:
    total = 1
    if _is_open(node, path, depth, expanded, collapsed):
        for i, child in enumerate(node.children):
            total += _count_visible(
                child, (*path, i), depth, expanded, collapsed, limit
            )
            if total > limit:
                return total
    return total


def _descendants(node: SearchNode) -> int:
    total, stack = 0, list(node.children)
    while stack:
        n = stack.pop()
        total += 1
        stack.extend(n.children)
    return total


def build_layout(
    root: SearchNode,
    *,
    depth: int = 2,
    expanded: frozenset[Path] = frozenset(),
    collapsed: frozenset[Path] = frozenset(),
    thumbs: bool = False,
    cap: int = 450,
    header_h: float = HEADER_H,
) -> TreeLayout:
    """Place the visible part of *root*'s tree.  Lowers *depth* if more than *cap* cards would show."""
    m = WITH_BOARDS if thumbs else COMPACT
    d = max(1, depth)
    while d > 1 and _count_visible(root, (), d, expanded, collapsed, cap) > cap:
        d -= 1
    layout = TreeLayout(
        depth=d,
        auto_reduced=d < depth,
        metrics=m,
        root_is_max=root.is_max,
        header_h=header_h,
    )
    on_line = principal_variation(root)
    cursor = [0.0]  # next free y (top of the next leaf row)
    max_col = [0]

    def place(node: SearchNode, path: Path) -> float:
        col = len(path)
        max_col[0] = max(max_col[0], col)
        x = MARGIN + col * m.col_pitch
        is_open = _is_open(node, path, d, expanded, collapsed)
        slot = len(layout.boxes)
        layout.boxes.append(None)  # type: ignore[arg-type]  # keep pre-order; filled below
        if is_open:
            child_centres = [
                place(child, (*path, i)) for i, child in enumerate(node.children)
            ]
            if node.pruned_moves:
                cols = tuple(
                    c
                    for c in (column_of(s) for s in node.pruned_moves)
                    if c is not None
                )
                stub_h, stub_space = (
                    26.0,
                    34.0,
                )  # the box, and the row space reserved for it
                layout.stubs.append(
                    StubBox(
                        path,
                        cols,
                        MARGIN + (col + 1) * m.col_pitch,
                        header_h + cursor[0] + (stub_space - stub_h) / 2,
                        m.w,
                        stub_h,
                    )
                )
                child_centres.append(cursor[0] + stub_space / 2)
                cursor[0] += stub_space
            centre = (child_centres[0] + child_centres[-1]) / 2
            hidden = 0
        else:
            centre = cursor[0] + m.row_pitch / 2
            cursor[0] += m.row_pitch
            hidden = _descendants(node) if node.children else 0
        box = NodeBox(
            path,
            node,
            x,
            header_h + centre - m.h / 2,
            m.w,
            m.h,
            path in on_line,
            is_open,
            hidden,
        )
        layout.boxes[slot] = box
        layout.by_path[path] = box
        return centre

    place(root, ())
    layout.width = MARGIN * 2 + (max_col[0] + 1) * m.col_pitch - m.col_gap + 24
    layout.height = header_h + cursor[0] + MARGIN
    return layout


# ---------------------------------------------------------------------------
# Drawing
# ---------------------------------------------------------------------------
def _fmt_bound(v: float) -> str:
    if v == float("inf"):
        return "∞"
    if v == float("-inf"):
        return "-∞"
    return fmt_value(v, signed=False)


def _short_move(label: str) -> str:
    return "Root" if label == "<root>" else label.replace("column ", "col ")


def _abbrev(n: int) -> str:
    return f"{n / 1000:.1f}k" if n >= 1000 else str(n)


def _draw_legend(
    scene: Scene, players: P.Players, title: str = "", *, y: float = 12, note: str = ""
) -> None:
    x = MARGIN
    if title:
        scene.add(Label(x, y, title, 13, P.INK, 700))
        x += len(title) * 7.4 + 22
    for up, face, text in (
        (True, players.computer_face, "Computer picks the highest value (MAX)"),
        (False, players.human_face, "You pick the lowest (MIN)"),
    ):
        scene.add(Poly(triangle(x + 6, y, 6, up=up), fill=face, stroke=P.INK, sw=1))
        scene.add(Label(x + 18, y, text, 11, P.MUTED))
        x += 30 + len(text) * 5.6
    scene.add(Rect(x, y - 6, 18, 12, r=2, stroke=P.FAINT, sw=1.2, dash=(3, 2.5)))
    scene.add(Label(x + 26, y, "Pruned by alpha-beta", 11, P.MUTED))
    x += 40 + 20 * 5.6
    scene.add(Line(x, y, x + 22, y, P.INK, 3))
    scene.add(Label(x + 30, y, "Line the computer chose", 11, P.MUTED))
    if note:
        scene.add(Label(x + 30 + 24 * 5.6, y, note, 11, P.MUTED))


def tree_legend_scene(players: P.Players) -> Scene:
    """The legend on its own, shown fixed above the pannable tree in the app."""
    scene = Scene(1250, 26)
    _draw_legend(
        scene,
        players,
        y=13,
        note="Columns left to right are successive moves (depth 0, 1, 2…)",
    )
    return scene


def tree_scene(
    layout: TreeLayout, players: P.Players, *, title: str = "", header=True
) -> Scene:
    """Draw *layout*: legend, depth headers, edges, pruned stubs and node cards."""
    m = layout.metrics
    legend_width = 1010 + (
        len(title) * 7.4 + 22 if title else 0
    )  # keeps the legend inside the figure
    scene = Scene(max(layout.width, legend_width), layout.height)
    values = [
        abs(b.node.value)
        for b in layout.boxes
        if b.node.value is not None and abs(b.node.value) != float("inf")
    ]
    vmax = max(values, default=1.0) or 1.0
    root_is_max = layout.root_is_max

    if header:
        _draw_legend(scene, players, title)
        for depth in range(max((len(b.path) for b in layout.boxes), default=0) + 1):
            cx = MARGIN + depth * m.col_pitch
            is_max = root_is_max == (depth % 2 == 0)
            who = "Computer to move" if is_max else "You to move"
            scene.add(
                Poly(
                    triangle(cx + 7, 48, 6, up=is_max),
                    fill=players.computer_face if is_max else players.human_face,
                    stroke=P.INK,
                    sw=1,
                )
            )
            scene.add(Label(cx + 20, 42, f"Depth {depth}", 12, P.INK, 700))
            scene.add(Label(cx + 20, 58, who, 10.5, P.MUTED))
        scene.add(
            Line(MARGIN, HEADER_H - 8, scene.width - MARGIN, HEADER_H - 8, P.HAIR, 1)
        )

    # --- edges (under the cards) ------------------------------------------
    for box in layout.boxes:
        if not box.open:
            continue
        for i, _child in enumerate(box.node.children):
            child = layout.by_path[(*box.path, i)]
            hot = child.on_line and box.on_line
            scene.add(
                Curve(
                    box.x + box.w,
                    box.y + box.h / 2,
                    child.x,
                    child.y + child.h / 2,
                    P.INK if hot else P.HAIR_STRONG,
                    3 if hot else 1.3,
                )
            )
    for stub in layout.stubs:
        parent = layout.by_path[stub.parent]
        scene.add(
            Line(
                parent.x + parent.w,
                parent.y + parent.h / 2,
                stub.x,
                stub.y + stub.h / 2,
                P.FAINT,
                1.2,
                dash=(4, 3),
            )
        )
        scene.add(
            Rect(
                stub.x,
                stub.y,
                stub.w,
                stub.h,
                r=4,
                fill=P.PAPER_TINT,
                stroke=P.FAINT,
                sw=1.2,
                dash=(4, 3),
            )
        )
        scene.add(
            Line(
                stub.x + 8,
                stub.y + stub.h / 2 - 4,
                stub.x + 16,
                stub.y + stub.h / 2 + 4,
                P.MUTED,
                1.4,
            )
        )
        scene.add(
            Line(
                stub.x + 8,
                stub.y + stub.h / 2 + 4,
                stub.x + 16,
                stub.y + stub.h / 2 - 4,
                P.MUTED,
                1.4,
            )
        )
        text = "pruned: " + ", ".join(str(c + 1) for c in stub.columns)
        scene.add(Label(stub.x + 24, stub.y + stub.h / 2, text, 10, P.MUTED))

    # --- node cards ----------------------------------------------------------
    for box in layout.boxes:
        n = box.node
        terminal = n.is_leaf and n.leaf_source == "terminal"
        fill = P.INK if terminal else P.PAPER if not n.is_leaf else P.PAPER_TINT
        text_col = "#FFFFFF" if terminal else P.INK
        sub_col = "#C5CCE0" if terminal else P.FAINT
        scene.add(
            Rect(
                box.x,
                box.y,
                box.w,
                box.h,
                r=3 if n.is_leaf else 9,
                fill=fill,
                stroke=P.INK if box.on_line else P.HAIR_STRONG,
                sw=2.4 if box.on_line else 1.1,
            )
        )
        text_x = box.x + 10
        if m.thumb_cell:
            parsed = parse_state_str(n.state_str) if n.state_str else None
            if parsed:
                mini, _ = board_scene(parsed[0], players, cell=m.thumb_cell)
                scene.place(mini, box.x + 7, box.y + (box.h - mini.height) / 2)
                text_x = box.x + 7 + mini.width + 9
        face = players.computer_face if n.is_max else players.human_face
        tcy = box.y + (14 if not m.thumb_cell else 18)
        scene.add(
            Poly(
                triangle(text_x + 5, tcy, 5, up=n.is_max),
                fill=face,
                stroke="#FFFFFF" if terminal else P.INK,
                sw=1,
            )
        )
        scene.add(Label(text_x + 15, tcy, _short_move(n.move), 12, text_col, 600))
        scene.add(
            Label(
                box.x + box.w - 9, tcy, fmt_value(n.value), 12.5, text_col, 700, "end"
            )
        )
        alpha_beta = f"α {_fmt_bound(n.alpha)}   β {_fmt_bound(n.beta)}"
        if n.is_leaf:
            alpha_beta = "game over" if terminal else "heuristic"
        scene.add(Label(text_x, tcy + 15, alpha_beta, 9.5, sub_col))
        if n.value is not None and abs(n.value) != float("inf"):
            span = box.x + box.w - 9 - text_x
            length = max(abs(n.value) / vmax * span, 2)
            colour = players.computer_face if n.value >= 0 else players.human_face
            scene.add(Rect(text_x, box.y + box.h - 7, length, 3.5, r=1.7, fill=colour))

    # --- expand / collapse badges -----------------------------------------
    for box in layout.boxes:
        if not box.has_children:
            continue
        cx, cy = box.badge_center
        scene.add(Circle(cx, cy, 8, fill=P.PAPER, stroke=P.MUTED, sw=1.3))
        scene.add(Line(cx - 3.5, cy, cx + 3.5, cy, P.INK, 1.6))
        if not box.open:
            scene.add(Line(cx, cy - 3.5, cx, cy + 3.5, P.INK, 1.6))
            scene.add(Label(cx + 13, cy, f"+{_abbrev(box.hidden)}", 10, P.MUTED))
    return scene


def depth_header_scene(
    layout: TreeLayout,
    players: P.Players,
    *,
    scale: float,
    tx: float,
    width: float = 2400,
) -> Scene:
    """Column headers positioned to follow a panned / zoomed tree.

    A card column at scene x appears at ``scale * x + tx``. Text keeps a fixed
    size; only the positions move.
    """
    m = layout.metrics
    scene = Scene(width, 40)
    for depth in range(max((len(b.path) for b in layout.boxes), default=0) + 1):
        x = (MARGIN + depth * m.col_pitch) * scale + tx
        if x < -260 or x > width:
            continue  # off-screen: nothing to draw
        is_max = layout.root_is_max == (depth % 2 == 0)
        who = "Computer to move" if is_max else "You to move"
        scene.add(
            Poly(
                triangle(x + 7, 19, 6, up=is_max),
                fill=players.computer_face if is_max else players.human_face,
                stroke=P.INK,
                sw=1,
            )
        )
        scene.add(Label(x + 20, 12, f"Depth {depth}", 12, P.INK, 700))
        scene.add(Label(x + 20, 27, who, 10.5, P.MUTED))
    scene.add(Line(0, 39, width, 39, P.HAIR, 1))
    return scene
