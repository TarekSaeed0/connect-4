"""Flet front-end for the Connect 4 minimax agent.

Run it with ``uv run connect-4-gui`` or ``python -m connect_4.gui``.
"""

from .app import main as run_app


def main() -> None:
    """Launch the desktop app."""
    run_app()
