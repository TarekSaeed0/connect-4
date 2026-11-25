"""Reactive application state (Flet declarative style).

``AppState`` is an ``@ft.observable`` dataclass: assigning to any of its fields
re-renders the components that read it.  Heavy or non-primitive objects (the
game session, caches, benchmark rows) live in the plain :class:`Store` so the
observable machinery never has to wrap them; after changing the store a method
bumps ``rev`` to trigger a re-render.

Every method here is an event handler or a helper for one.  Long-running work
(the minimax search, the benchmark, file export) runs in a worker thread via
``asyncio.to_thread`` so the window stays responsive.
"""

import asyncio
from pathlib import Path
from collections import OrderedDict
from dataclasses import dataclass, field, replace

import flet as ft

from connect_4.game import Connect4Game

from . import export
from .model import (
    BenchmarkJob,
    ExplainedHeuristic,
    GameSession,
    Settings,
    run_benchmark,
)
from .tree_layout import build_layout, tree_scene

SCREENS = ("play", "tree", "bench", "report")

MIN_SCALE, MAX_SCALE = 0.3, 3.0


@ft.observable
@dataclass
class ZoomState:
    """The tree viewer's real scale as reported by Flet (1.0 = as drawn)."""

    scale: float = 1.0
    translation_x: float = 0.0


class Store:
    """Non-reactive holder for objects Flet should not try to observe."""

    def __init__(self) -> None:
        self.settings = Settings()
        self.session: GameSession | None = None
        self.bench_rows: list = []
        self.bench_start_label = ""
        self.bench_job: BenchmarkJob | None = None
        self.expanded: frozenset = frozenset()  # tree branches opened by hand
        self.collapsed: frozenset = frozenset()  # tree branches closed by hand
        self.viewer = ft.Ref[
            ft.InteractiveViewer
        ]()  # handle to the tree's pan/zoom viewer
        self.zoom = ZoomState()
        self._cache: OrderedDict = OrderedDict()

    def cached(self, key, factory):
        """Tiny LRU so selecting a node does not re-layout or re-convert a big tree."""
        if key in self._cache:
            self._cache.move_to_end(key)
            return self._cache[key]
        value = self._cache[key] = factory()
        while len(self._cache) > 8:
            self._cache.popitem(last=False)
        return value

    def tree_view(self, turn, players, depth, thumbs):
        """(layout, scene) for *turn*'s tree with the current hand-opened branches."""
        key = ("tree", turn.ply, depth, thumbs, self.expanded, self.collapsed, players)

        def build():
            layout = build_layout(
                turn.search.root,
                depth=depth,
                expanded=self.expanded,
                collapsed=self.collapsed,
                thumbs=thumbs,
                header_h=14,
            )
            return layout, tree_scene(layout, players, header=False)

        return key, *self.cached(key, build)


@ft.observable
@dataclass
class AppState:
    screen: str = "play"
    rev: int = 0  # bumped after the store changes, to re-render
    store: Store = field(default_factory=Store)
    # --- play ---
    thinking: bool = False
    search_id: int = 0
    autoplay: bool = False
    show_advanced: bool = False
    # --- tree ---
    sel_turn: int = -1  # -1 = latest computer move
    sel_path: tuple = ()
    tree_depth: int = 2
    tree_zoom: float = 1.0
    tree_thumbs: bool = True
    # --- benchmark ---
    bench_ab_k: int = 6
    bench_plain_k: int = 5
    bench_repeats: int = 1
    bench_from_current: bool = False
    bench_running: bool = False
    bench_done: int = 0
    bench_total: int = 0
    bench_label: str = ""
    # --- report ---
    export_depth: int = 2
    export_thumbs: bool = True
    # --- toast ---
    toast: str = ""
    toast_path: str = ""
    toast_token: int = 0

    # ------------------------------------------------------------------
    # Navigation and settings
    # ------------------------------------------------------------------
    def go(self, screen: str) -> None:
        self.screen = screen

    def change_settings(self, **changes) -> None:
        self.store.settings = replace(self.store.settings, **changes)
        self.rev += 1

    def set_window_weight(self, index: int, value: float) -> None:
        weights = list(self.store.settings.window_weights)
        weights[index] = value
        self.change_settings(window_weights=tuple(weights))

    def reset_weights(self) -> None:
        self.store.settings = self.store.settings.with_default_weights()
        self.rev += 1

    def toggle_advanced(self) -> None:
        self.show_advanced = not self.show_advanced

    # ------------------------------------------------------------------
    # Playing
    # ------------------------------------------------------------------
    async def start_game(self) -> None:
        self.search_id += 1
        self.thinking = False
        self.store.session = GameSession(self.store.settings)
        self.sel_turn, self.sel_path = -1, ()
        self.store.expanded = self.store.collapsed = frozenset()
        self.rev += 1
        if not self.store.settings.human_first:
            await self.computer_turn()

    async def play_column(self, column: int) -> None:
        session = self.store.session
        if session is None or self.thinking or not session.human_to_move:
            return
        session.play_human(column)
        self.rev += 1
        if not session.is_over:
            await self.computer_turn()

    async def computer_turn(self) -> None:
        session = self.store.session
        if session is None or session.is_over or not session.state.is_max_turn:
            return
        self.search_id += 1
        mine = self.search_id
        self.thinking = True
        try:
            await asyncio.to_thread(
                session.think
            )  # runs on this game's own session object
        finally:
            if self.search_id == mine:  # a newer game may own the flag now
                self.thinking = False
        if self.store.session is not session or self.search_id != mine:
            return  # the game was replaced while searching: discard this result
        self.sel_turn, self.sel_path = -1, ()
        self.store.expanded = self.store.collapsed = frozenset()
        self.rev += 1

    async def toggle_autoplay(self) -> None:
        """Let random moves stand in for the human so a whole sample run takes seconds."""
        if self.autoplay:
            self.autoplay = False
            return
        self.autoplay = True
        try:
            while self.autoplay:
                session = self.store.session
                if session is None or session.is_over:
                    break
                if self.thinking:
                    await asyncio.sleep(0.1)
                    continue
                if session.human_to_move:
                    session.play_random_human()
                    self.rev += 1
                    await asyncio.sleep(0.05)
                if not session.is_over and session.state.is_max_turn:
                    await self.computer_turn()
        finally:
            self.autoplay = False

    def undo(self) -> None:
        session = self.store.session
        if session and not self.thinking and session.undo_round():
            self.sel_turn, self.sel_path = -1, ()
            self.rev += 1

    def new_game(self) -> None:
        self.autoplay = False
        self.search_id += 1  # orphan any search still running
        self.thinking = False
        self.store.session = None
        self.rev += 1

    # ------------------------------------------------------------------
    # Tree view
    # ------------------------------------------------------------------
    def open_tree(self, turn_index: int = -1) -> None:
        self.sel_turn, self.sel_path = turn_index, ()
        self.store.expanded = self.store.collapsed = frozenset()
        self.screen = "tree"

    def select_turn(self, index: int) -> None:
        self.sel_turn, self.sel_path = index, ()
        self.store.expanded = self.store.collapsed = frozenset()
        self.rev += 1

    def select_node(self, path: tuple) -> None:
        self.sel_path = path

    def toggle_branch(self, path: tuple, currently_open: bool) -> None:
        store = self.store
        if currently_open:
            store.collapsed, store.expanded = (
                store.collapsed | {path},
                store.expanded - {path},
            )
        else:
            store.expanded, store.collapsed = (
                store.expanded | {path},
                store.collapsed - {path},
            )
        self.sel_path = path
        self.rev += 1

    def set_tree_depth(self, depth: int) -> None:
        self.store.expanded = self.store.collapsed = frozenset()
        self.tree_depth = max(1, depth)
        self.rev += 1

    def set_thumbs(self, value: bool) -> None:
        self.tree_thumbs = value

    def transform_changed(self, scale: float, translation_x: float) -> None:
        z = self.store.zoom
        z.scale, z.translation_x = scale, translation_x

    async def zoom_viewer(self, factor: float) -> None:
        viewer = self.store.viewer.current
        if viewer is not None:
            await viewer.zoom(factor)  # the viewer reports the new scale itself

    async def reset_viewer(self) -> None:
        viewer = self.store.viewer.current
        if viewer is not None:
            await viewer.reset()

    # ------------------------------------------------------------------
    # Benchmark
    # ------------------------------------------------------------------
    async def run_benchmark(self) -> None:
        if self.bench_running:
            return
        store, session = self.store, self.store.session
        settings = store.settings
        computer_turns = session.computer_turns if session is not None else []
        if session is not None and self.bench_from_current and computer_turns:
            last = computer_turns[-1]
            game, heuristic, start = session.game, session.heuristic, last.before
            label = (
                f"the position before the computer's move {last.ply} (computer to move)"
            )
        else:
            game = Connect4Game(max_starts=True)
            heuristic = ExplainedHeuristic(
                game,
                score_weight=settings.score_weight,
                window_weight=settings.window_weights,
                center_weight=settings.center_weight,
            )
            start, label = game.initial_state(), "the empty board (computer to move)"
        job = BenchmarkJob()
        store.bench_job, store.bench_rows, store.bench_start_label = job, [], label
        self.bench_running = True
        worker = asyncio.create_task(
            asyncio.to_thread(
                run_benchmark,
                game,
                heuristic,
                start,
                ab_max_k=self.bench_ab_k,
                plain_max_k=self.bench_plain_k,
                repeats=self.bench_repeats,
                job=job,
                on_row=store.bench_rows.append,
            )
        )
        try:
            while not worker.done():  # poll: the worker thread must not touch UI state
                self.bench_done, self.bench_total, self.bench_label = (
                    job.done,
                    job.total,
                    job.label,
                )
                self.rev += 1
                await asyncio.sleep(0.2)
            await worker
        finally:
            self.bench_done, self.bench_total, self.bench_label = (
                job.done,
                job.total,
                job.label,
            )
            self.bench_running = False
            self.rev += 1

    def stop_benchmark(self) -> None:
        if self.store.bench_job:
            self.store.bench_job.cancel.set()  # takes effect after the search in progress

    # ------------------------------------------------------------------
    # Export
    # ------------------------------------------------------------------
    def show_toast(self, message: str, path: str = "") -> None:
        self.toast, self.toast_path = message, path
        self.toast_token += 1
        asyncio.get_running_loop().create_task(self._expire_toast(self.toast_token))

    async def _expire_toast(self, token: int) -> None:
        await asyncio.sleep(9)
        if token == self.toast_token:
            self.toast = ""

    def dismiss_toast(self) -> None:
        self.toast = ""

    def open_toast_folder(self) -> None:
        if self.toast_path:
            export.open_folder(Path(self.toast_path))

    async def export_everything(self) -> None:
        store = self.store
        session = store.session if store.session and store.session.turns else None
        if session is None and not store.bench_rows:
            self.show_toast(
                "Nothing to export yet: play a few moves or run the benchmark first."
            )
            return
        out, files = await asyncio.to_thread(
            export.export_everything,
            session,
            list(store.bench_rows),
            bench_label=store.bench_start_label,
            tree_depth=self.export_depth,
            thumbs=self.export_thumbs,
        )
        self.show_toast(f"Saved {len(files)} files to {out}", str(out))

    async def export_sample_run(self) -> None:
        session = self.store.session
        if session is None or not session.turns:
            self.show_toast("Play a few moves first: there is no game to export.")
            return

        def work():
            out = export.new_output_dir()
            return out, export.export_game(
                session, out, tree_depth=self.export_depth, thumbs=self.export_thumbs
            )

        out, files = await asyncio.to_thread(work)
        self.show_toast(f"Saved {len(files)} files to {out}", str(out))

    async def export_benchmark(self) -> None:
        rows = list(self.store.bench_rows)
        if not rows:
            self.show_toast("Run the benchmark first: there are no results to save.")
            return

        def work():
            out = export.new_output_dir()
            return out, export.export_benchmark(
                rows, out, start_label=self.store.bench_start_label
            )

        out, files = await asyncio.to_thread(work)
        self.show_toast(f"Saved {len(files)} files to {out}", str(out))

    async def export_current_tree(self, turn, players) -> None:
        def work():
            out = export.new_output_dir()
            path = out / f"tree_move_{turn.ply:02d}.svg"
            path.write_text(
                export.tree_figure_svg(
                    turn, players, depth=self.tree_depth, thumbs=self.tree_thumbs
                ),
                encoding="utf-8",
            )
            return out

        out = await asyncio.to_thread(work)
        self.show_toast(f"Saved the tree for move {turn.ply} to {out}", str(out))
