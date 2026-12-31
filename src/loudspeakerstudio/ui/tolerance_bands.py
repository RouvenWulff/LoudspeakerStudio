"""Shared geometry of sampled level bands for the screen and vector export."""

import numpy as np
import pyqtgraph as pg  # type: ignore[import-untyped]
from PySide6.QtGui import QColor, QPainterPath

from .appearance import DARK, Theme
from .curve_styles import ESTIMATED_CASE, MONTE_CARLO, themed
from .diagram_view import Samples


def band_color(theme: Theme, band: str) -> QColor:
    return themed(ESTIMATED_CASE if band == "worst" else MONTE_CARLO, theme)


def tint(theme: Theme, band: str) -> QColor:
    color = band_color(theme, band)
    if band == "worst":
        color.setAlpha(67 if theme == DARK else 57)
    else:
        color.setAlpha(111 if theme == DARK else 96)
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
