"""Fonts shipped inside the project, so images look identical on Windows, macOS, Linux and Cloud Run.
(Relying on system fonts made Windows fall back to a tiny bitmap font with no "Ω" or "₹" glyphs.)"""
from __future__ import annotations

import os
from functools import lru_cache

from PIL import ImageFont

FONT_DIR = os.path.join(os.path.dirname(__file__), "fonts")
FILES = {"sans": "DejaVuSans.ttf", "bold": "DejaVuSans-Bold.ttf", "mono": "DejaVuSansMono.ttf",
         "hand": "PatrickHand-Regular.ttf"}


@lru_cache(maxsize=256)
def font(kind: str = "sans", size: int = 16) -> ImageFont.FreeTypeFont:
    """Never falls back silently: a missing font file is an error, not a different-looking image."""
    return ImageFont.truetype(os.path.join(FONT_DIR, FILES[kind]), size)
