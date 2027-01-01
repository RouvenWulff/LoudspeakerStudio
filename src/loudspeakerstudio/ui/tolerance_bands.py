"""Shared geometry of sampled level bands for the screen and vector export."""

import numpy as np
import pyqtgraph as pg  # type: ignore[import-untyped]
from PySide6.QtGui import QColor, QPainterPath

from .appearance import DARK, Theme
from .curve_styles import REFERENCE, themed
from .diagram_view import Samples

# Back to front, above the grid (-10). Each boundary sits one step above
# its own fill and below the next layer.
BAND_Z = {"worst": -4, "mc": -2}


def band_color(theme: Theme, band: str) -> QColor:
    """Keep the sum's lightness contrast without inheriting its slight hue."""
    canvas = QColor(theme.canvas).lightness()
    nominal = themed(REFERENCE, theme).lightness()
    contrast = 0.62 if band == "worst" else 0.82
    gray = round(canvas + contrast * (nominal - canvas))
    return QColor(gray, gray, gray)


def tint(theme: Theme, band: str, coverage: int = 95) -> QColor:
    color = band_color(theme, band)
    if band == "worst":
        opacity = 0.10 if theme == DARK else 0.08
    else:
        # Source-over gives 32.5% (dark) or 26.4% (light) at 95% coverage
        # where both bands overlap. Give narrower intervals more weight.
        opacity = (0.25 if theme == DARK else 0.20) + {50: 0.04, 100: -0.04}.get(
            coverage, 0.0
        )
    color.setAlpha(round(255 * opacity))
    return color


def band_path(x: Samples, first: Samples, second: Samples) -> QPainterPath:
    """Close each shared finite run independently, retaining real crossings.

    The default odd-even fill follows both sides even when they cross inside
    a segment. Sorting endpoints at each frequency would fill a false bridge.
    """
    valid = np.isfinite(first) & np.isfinite(second)
    changes = np.flatnonzero(np.diff(valid, prepend=False, append=False))
    path = QPainterPath()
    for lo, hi in changes.reshape(-1, 2):
        if hi - lo < 2:
            continue
        xs = x[lo:hi]
        path.addPath(
            pg.arrayToQPath(
                np.concatenate((xs, xs[::-1])),
                np.concatenate((first[lo:hi], second[lo:hi][::-1])),
                connect="all",
            )
        )
        path.closeSubpath()
    return path
