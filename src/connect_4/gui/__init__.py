"""Flet front-end for the Connect 4 minimax agent.

Run it with ``uv run connect-4-gui`` or ``python -m connect_4.gui``.  Flet is
imported lazily so the non-visual modules in this package (``model``,
``scenes``, ``tree_layout``, ``export``) can be used and tested without it.
"""


def main() -> None:
    """Launch the desktop app."""
    from .app import main as run_app

    run_app()
