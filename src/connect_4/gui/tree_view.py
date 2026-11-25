"""Search tree screen: pan/zoom the minimax tree and inspect any node."""

import flet as ft
import flet.canvas as cv

from . import palette as P
from .gfx import to_flet_shapes
from .model import find_fours, grid_to_state, parse_state_str
from .scenes import board_scene, breakdown_scene, fmt_count, fmt_time, fmt_value
from .state import MIN_SCALE, MAX_SCALE, ZoomState, AppState
from .tree_layout import tree_legend_scene, depth_header_scene
from .widgets import (
    canvas,
    card,
    divider,
    empty_state,
    heading,
    hint,
    icon_button,
    secondary_button,
    stat_row,
    stepper,
    txt,
)


@ft.component
def ZoomReadout(zoom: ZoomState):
    return ft.Container(
        content=txt(f"{round(zoom.scale * 100)}%", 13, 600),
        width=48,
        alignment=ft.Alignment.CENTER,
    )


@ft.component
def DepthHeaders(zoom: ZoomState, layout, players):
    # Reads the zoom state, so only this strip redraws while you pan or zoom.
    scene = depth_header_scene(layout, players, scale=zoom.scale, tx=zoom.translation_x)
    return ft.Container(
        height=scene.height,
        bgcolor=P.VELLUM,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        content=canvas(scene),
    )


@ft.component
def TreeScreen(state: AppState):
    session = state.store.session
    turns = (
        [t for t in session.computer_turns if t.search and t.search.root]
        if session
        else []
    )
    if not turns:
        msg = (
            "The computer's search tree appears here after its first move."
            if not session or not session.computer_turns
            else "Tree recording was off for this game. Turn on “Record the search tree” in the advanced options."
        )
        return empty_state(
            "No search tree yet", msg, "Go to the game", lambda: state.go("play")
        )

    index = (
        len(turns) - 1 if state.sel_turn < 0 else min(state.sel_turn, len(turns) - 1)
    )
    turn = turns[index]
    players = session.players
    key, layout, scene = state.store.tree_view(
        turn, players, state.tree_depth, state.tree_thumbs
    )
    zoom = 1.0
    shapes = state.store.cached(
        ("shapes", key, zoom), lambda: to_flet_shapes(scene, zoom)
    )

    sel_path = state.sel_path if state.sel_path in layout.by_path else ()
    chosen = layout.by_path[sel_path]

    # --- click targets on top of the canvas -------------------------------
    def pick(path):
        def handler():
            state.select_node(path)

        return handler

    def toggle(path, is_open):
        def handler():
            state.toggle_branch(path, is_open)

        return handler

    ring = 4 * zoom
    controls = [
        cv.Canvas(shapes=shapes, width=scene.width * zoom, height=scene.height * zoom),
        ft.Container(
            left=chosen.x * zoom - ring,
            top=chosen.y * zoom - ring,
            width=chosen.w * zoom + 2 * ring,
            height=chosen.h * zoom + 2 * ring,
            border=ft.Border.all(3, P.BOARD),
            border_radius=12 * zoom,
        ),
    ]
    for box in layout.boxes:
        controls.append(
            ft.Container(
                left=box.x * zoom,
                top=box.y * zoom,
                width=box.w * zoom,
                height=box.h * zoom,
                border_radius=9 * zoom,
                ink=True,
                on_click=pick(box.path),
            )
        )
        if box.has_children:
            cx, cy = box.badge_center
            controls.append(
                ft.Container(
                    left=(cx - 10) * zoom,
                    top=(cy - 10) * zoom,
                    width=20 * zoom,
                    height=20 * zoom,
                    border_radius=10 * zoom,
                    ink=True,
                    tooltip="Open or close this branch",
                    on_click=toggle(box.path, box.open),
                )
            )
    stage = ft.Stack(
        expand=True,
        width=scene.width * zoom,
        height=scene.height * zoom,
        controls=controls,
    )

    # --- move selector ---------------------------------------------------
    def choose(i):
        def handler():
            state.select_turn(i)

        return handler

    chips = []
    for i, t in enumerate(turns):
        active = i == index
        chips.append(
            ft.Container(
                content=ft.Column(
                    [
                        txt(f"Move {t.ply}", 13, 700, "#FFFFFF" if active else P.INK),
                        txt(
                            f"column {t.column + 1} · {fmt_count(t.nodes)} nodes",
                            11,
                            400,
                            "#C5CCE0" if active else P.MUTED,
                        ),
                    ],
                    spacing=1,
                    tight=True,
                ),
                padding=ft.Padding(left=14, top=8, right=14, bottom=8),
                border_radius=9,
                ink=True,
                on_click=choose(i),
                bgcolor=P.INK if active else P.PAPER,
                border=ft.Border.all(1, P.INK if active else P.HAIR),
            )
        )
    selector = ft.Row(chips, spacing=8, scroll=ft.ScrollMode.AUTO)

    async def zoom_in():
        await state.zoom_viewer(1.25)

    async def zoom_out():
        await state.zoom_viewer(0.8)

    async def reset_view():
        await state.reset_viewer()

    # --- toolbar -----------------------------------------------------------
    depth_max = max(turn.depth or 1, 1)
    toolbar = ft.Row(
        [
            txt("Depth shown", 13, 500, P.MUTED),
            stepper(layout.depth, 1, depth_max, state.set_tree_depth),
            ft.Container(width=8),
            ft.Switch(
                label="Boards in nodes",
                value=state.tree_thumbs,
                on_change=lambda e: state.set_thumbs(e.control.value),
            ),
            ft.Container(width=8),
            icon_button(ft.Icons.REMOVE, "Zoom out", zoom_out),
            ZoomReadout(state.store.zoom),
            icon_button(ft.Icons.ADD, "Zoom in", zoom_in),
            icon_button(ft.Icons.FIT_SCREEN, "Reset view", reset_view),
            ft.Container(expand=True),
            secondary_button(
                "Save as SVG",
                lambda: state.export_current_tree(turn, players),
                icon=ft.Icons.DOWNLOAD,
            ),
        ],
        spacing=6,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )

    summary = ft.Row(
        [
            txt(
                f"{fmt_count(turn.nodes)} nodes expanded · {fmt_time(turn.search.time_sec)} · K = {turn.depth} · "
                f"{'alpha-beta' if turn.alpha_beta else 'no pruning'} · {len(layout.boxes)} cards drawn",
                12.5,
                400,
                P.MUTED,
            ),
            txt(
                "Too large to draw in full: showing fewer levels. Use + on a card to open a branch.",
                12.5,
                600,
                P.INK,
            )
            if layout.auto_reduced
            else ft.Container(),
        ],
        spacing=16,
    )

    area = ft.Container(
        expand=True,
        bgcolor=P.VELLUM,
        border=ft.Border.all(1, P.HAIR),
        border_radius=10,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        content=ft.InteractiveViewer(
            ref=state.store.viewer,
            expand=True,
            constrained=False,
            min_scale=MIN_SCALE,
            max_scale=MAX_SCALE,
            boundary_margin=ft.Margin.all(300),
            on_transform_changed=lambda e: state.transform_changed(
                e.scale, e.translation_x
            ),
            interaction_update_interval=10,
            content=stage,
        ),
    )

    return ft.Row(
        [
            ft.Column(
                [
                    selector,
                    toolbar,
                    summary,
                    canvas(tree_legend_scene(players)),
                    ft.Column(
                        [DepthHeaders(state.store.zoom, layout, players), area],
                        spacing=0,
                        expand=True,
                    ),
                ],
                expand=True,
                spacing=10,
            ),
            ft.Container(
                width=330, content=Inspector(state, turn, layout, chosen, session)
            ),
        ],
        expand=True,
        spacing=18,
        vertical_alignment=ft.CrossAxisAlignment.START,
    )


@ft.component
def Inspector(state: AppState, turn, layout, box, session):
    """Right-hand panel: the selected node's board, numbers and heuristic breakdown."""
    node, players = box.node, session.players
    who = "Computer to move (MAX)" if node.is_max else "You to move (MIN)"
    parts: list[ft.Control] = [
        heading("Root" if not box.path else node.move.replace("column", "Column"), 17),
        hint(f"{who} · depth {len(box.path)}"),
    ]

    parsed = parse_state_str(node.state_str) if node.state_str else None
    if parsed:
        grid, max_score, min_score = parsed
        mini, _ = board_scene(grid, players, cell=32, fours=find_fours(grid))
        parts.append(ft.Container(content=canvas(mini), alignment=ft.Alignment.CENTER))

    leaf = {
        "heuristic": "Leaf: scored by the heuristic",
        "terminal": "Leaf: board full, exact score",
    }.get(node.leaf_source or "", "")
    facts: list[ft.Control] = [stat_row("Value", fmt_value(node.value))]
    if not node.is_leaf:
        facts.append(
            stat_row("α, β on entry", f"{_bound(node.alpha)}, {_bound(node.beta)}")
        )
        facts.append(stat_row("Children searched", len(node.children)))
        if node.pruned_moves:
            facts.append(stat_row("Children pruned", len(node.pruned_moves)))
    else:
        facts.append(hint(leaf))
    parts.append(card(ft.Column(facts, spacing=8, tight=True), padding=14))

    if parsed:
        grid, max_score, min_score = parsed
        breakdown = session.heuristic.explain(
            grid_to_state(grid, max_score, min_score, node.is_max)
        )
        parts.append(heading("How the heuristic sees this board", 14))
        parts.append(canvas(breakdown_scene(breakdown, players)))

    if box.has_children:
        parts.append(divider())
        parts.append(
            secondary_button(
                "Close this branch"
                if box.open
                else f"Open this branch ({fmt_count(box.hidden)} below)",
                lambda: state.toggle_branch(box.path, box.open),
                icon=ft.Icons.UNFOLD_LESS if box.open else ft.Icons.UNFOLD_MORE,
            )
        )
    return ft.Container(
        content=ft.Column(parts, spacing=12, scroll=ft.ScrollMode.AUTO),
        padding=ft.Padding(left=4, top=0, right=4, bottom=0),
    )


def _bound(v: float) -> str:
    return (
        "∞"
        if v == float("inf")
        else "−∞"
        if v == float("-inf")
        else fmt_value(v, signed=False)
    )
