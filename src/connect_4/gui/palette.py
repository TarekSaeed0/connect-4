"""Colour palette and sizing tokens shared by every screen and every figure.

The look is taken from the physical game: an ultramarine board, red and
yellow discs, set on a cool "drafting vellum" workspace with navy ink.
Keeping the tokens in one place lets the on-screen graphics and the exported
SVG report figures stay visually identical.
"""

from __future__ import annotations

from dataclasses import dataclass

# --- Workspace -------------------------------------------------------------
INK = "#14213D"  # primary text, strong lines
MUTED = "#55617F"  # secondary text
FAINT = "#8E99B3"  # tertiary text, disabled
HAIR = "#D5DBE8"  # hairlines and card borders
HAIR_STRONG = "#B4BDD1"  # edges in the tree
VELLUM = "#EEF1F6"  # app background
PAPER = "#FFFFFF"  # panels
PAPER_TINT = "#F5F7FC"  # leaf cards, quiet fills

# --- Board -----------------------------------------------------------------
BOARD = "#1D3FBB"
BOARD_DEEP = "#142C8A"
HOLE = "#E6ECF8"

# --- Players ---------------------------------------------------------------
GOOD = "#1F7A5C"  # positive confirmations (benchmark "same value")


@dataclass(frozen=True)
class DiscStyle:
    """Three tones that make a flat circle read as a plastic disc."""

    face: str
    edge: str
    shine: str


DISCS: dict[str, DiscStyle] = {
    "red": DiscStyle(face="#D93A3A", edge="#A12424", shine="#F29A9A"),
    "yellow": DiscStyle(face="#F2B91B", edge="#B98A00", shine="#FFE394"),
}

COLOR_NAMES = {"red": "Red", "yellow": "Yellow"}


def other_color(color: str) -> str:
    """Return the colour the opponent gets."""
    return "yellow" if color == "red" else "red"


@dataclass(frozen=True)
class Players:
    """Which disc colour belongs to whom for the current game."""

    computer: str = "yellow"
    human: str = "red"

    @property
    def computer_face(self) -> str:
        return DISCS[self.computer].face

    @property
    def human_face(self) -> str:
        return DISCS[self.human].face
