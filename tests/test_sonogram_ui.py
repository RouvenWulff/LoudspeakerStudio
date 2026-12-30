"""Independent raster, inspection and publication boundaries for both planes."""

import gc
import weakref
from dataclasses import replace
from pathlib import Path
from threading import Event
from unittest.mock import patch

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal
from numpy.typing import NDArray
from PySide6.QtCore import QLocale
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from test_component_properties import show
from test_error_presentation import unreliable
from test_live_presentation import delayed
from test_live_spatial import FRONT, changed, fixture, sample, system
from test_native_corrections import settle
from test_sonogram import row

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.spatial import SpatialSettings
from loudspeakerstudio.simulation.sonogram import Sonogram
from loudspeakerstudio.ui import sonogram_jobs
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.diagram_controls import AxisDialog
from loudspeakerstudio.ui.diagram_layout import Kind, Position
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.sonogram import SonogramDiagram, palette
from loudspeakerstudio.ui.sonogram_raster import (
    BASE,
    CLASSIC,
    Grids,
    Key,
    Options,
    Raster,
    colors,
    isobars,
    prepare,
)
from loudspeakerstudio.ui.sonogram_settings import SonogramSettings

pytestmark = pytest.mark.usefixtures("six_diagrams")

LEFT = Position.TOP_LEFT
RIGHT = Position.TOP_RIGHT
HOR = Kind.HORIZONTAL_SONOGRAM
VER = Kind.VERTICAL_SONOGRAM


def drain(qtbot: QtBot, w: MainWindow) -> None:
    qtbot.waitUntil(
        lambda: not w.results.busy and not w.results.maps.busy, timeout=10000
    )
    settle()


def plot(w: MainWindow, pos: Position = LEFT, kind: Kind = HOR) -> SonogramDiagram:
    w.diagrams.select(pos, kind)
    panel = w.diagrams.plots[pos]
    assert isinstance(panel, SonogramDiagram)
    return panel


def test_maps_endpoints_clipping_and_transparency() -> None:
    opts = Options()
    turbo = palette(False)
    classic = palette(True)
    assert_array_equal(
        turbo[[0, 128, -1]], [[48, 18, 59, 255], [164, 252, 60, 255], [122, 4, 3, 255]]
    )
    assert_array_equal(classic[0, :3], list(bytes.fromhex(CLASSIC[0])))
    assert_array_equal(classic[-1, :3], list(bytes.fromhex(CLASSIC[-1])))
    db = np.array([[-np.inf, -40.0, -30.0, 0.0, 12.0, np.nan]])
    before = db.copy()
    pixels = colors(db, opts, turbo)[0]
    assert_array_equal(pixels[:5], turbo[[0, 0, 0, -1, -1]])
    assert pixels[-1, 3] == 0
    assert_array_equal(db, before)
    positive = colors(db, replace(opts, relative_top=6), turbo)[0]
    assert not np.array_equal(positive[3], positive[4])


def test_isobar_boundaries_and_saddles() -> None:
    z = np.array([[-3.0, 3.0, np.nan], [-6.0, 2.0, 3.0]])
    assert_allclose(isobars(z, range(1)), [[0.5, 0], [0.75, 1]], rtol=0, atol=1e-14)
    assert not isobars(z, range(1), bands=np.array([10.0, 15.0])).size
    z = np.array([[-1.0, 1.0], [1.0, -1.0]])
    assert_array_equal(isobars(z, range(1)), [[0.5, 0], [1, 0.5], [0.5, 1], [0, 0.5]])
    assert_array_equal(isobars(-z, range(1)), [[1, 0.5], [0.5, 1], [0, 0.5], [0.5, 0]])
    z[0, 0] = -np.inf
    assert not isobars(z, range(1)).size


@pytest.mark.parametrize("scale", [1.0, 1.25])
def test_mixed_cursor_axes_and_resize(
    qtbot: QtBot, qapp: QApplication, scale: float
) -> None:
    p = system([sample(d, d.angle_deg / 3) for d in FRONT[:7]])
    w = show(qtbot, ProjectSession(p))
    minimum = w.minimumSize()
    a = plot(w)
    b = plot(w, RIGHT, VER)
    drain(qtbot, w)
    assert a.field and not b.field and b.message == "No vertical angles measured"
    assert w.minimumSize() == minimum
    font = w.font()
    font.setPointSizeF(font.pointSizeF() * scale)
    w.setFont(font)
    w.resize(w.minimumSize())
    settle()
    assert a.link_level is None and a.link_frequency.isChecked()
    line = w.diagrams.horizontal
    for curve in line.curves:
        assert curve.angle is not None
        assert_array_equal(curve.magnitude, a.field.rows[curve.angle].level_db)
    ident = a.image.pixmap().cacheKey()
    with patch.object(w.results.maps.executor, "submit") as submit:
        for theme in (LIGHT, DARK):
            w.apply_theme(theme)
            a.apply_view(replace(a.state, frequency=(150, 16000)))
            assert all(p.state.frequency == (150, 16000) for p in w.diagrams.panels)
            line.adjust(1, False)
            a.adjust(1, False)
            assert a.state.magnitude == (-90, 90)
            a.inspection.cursor.setChecked(True)
            for y in [37.5, 15, -32.5]:
                a.inspection.inspect(3, y)
                settle()
                overlay = a.inspection.overlay
                assert all(p.inspection.overlay.hz == 1000 for p in w.diagrams.panels)
                assert a.grab().width() > 0
                assert overlay.rect().contains(overlay.panel.toAlignedRect())
                if y == 37.5:
                    assert "Interpolated" in overlay.text and "+37.5°" in overlay.text
                elif y == 15:
                    expected = QLocale.system().toString(5.0, "f", 2)
                    assert f"{expected} dB re 0°" in overlay.text.splitlines()
                    assert "Measured · sum" in overlay.text.splitlines()
                else:
                    assert "Unavailable" in overlay.text
        assert a.image.pixmap().cacheKey() == ident
        submit.assert_not_called()
    b.link_frequency.trigger()
    b.apply_view(replace(b.state, frequency=(300, 12000)))
    assert a.state.frequency != (300, 12000)
    a.settings()
    axis = a.findChild(AxisDialog)
    assert axis
    axis.fields[2].setText("-180")
    axis.fields[3].setText("180")
    axis.accept()
    assert a.state.magnitude == (-180, 180)
    a.reset()
    assert a.state == a.defaults and b.state.frequency == (300, 12000)


def test_dialog_restart_and_layout_reset(qtbot: QtBot, tmp_path: Path) -> None:
    s = ProjectSession(fixture(2, FRONT))
    w = show(qtbot, s)
    a = plot(w)
    b = plot(w, RIGHT)
    drain(qtbot, w)
    prefs = w.files.settings
    prefs.setValue("unrelated", "saved")
    before = b.image.pixmap().cacheKey()
    with (
        patch.object(w.results.live, "submit") as submit,
        patch.object(s.simulation, "refresh") as refresh,
    ):
        a.options_action.trigger()
        dialog = a.findChild(SonogramSettings)
        assert dialog
        dialog.reference.setCurrentIndex(1)
        dialog.palette_choice.setCurrentIndex(1)
        dialog.span.setCurrentText("40 dB")
        dialog.upper.setValue(92)
        dialog.range_choice.setCurrentIndex(4)
        dialog.interpolate.setChecked(False)
        dialog.contours.setChecked(True)
        dialog.interval.setCurrentText("3 dB")
        dialog.accept()
        a.link_frequency.trigger()
        drain(qtbot, w)
        refresh.assert_not_called()
        submit.assert_not_called()
    assert a.field is b.field and b.image.pixmap().cacheKey() == before
    saved = a.options
    assert saved == Options(False, True, 40, 0, 92, False, True, 3)
    assert b.options == Options() and a.state.magnitude == (0, 90)
    assert a.unit.text() == "dB rel."
    assert not s.modified
    vertical = plot(w, LEFT, VER)
    assert vertical.options == Options()
    assert plot(w) is a
    drain(qtbot, w)
    prefs.sync()
    assert w.close()
    second = show(qtbot, ProjectSession(s.project))
    assert second.diagrams.kinds[LEFT] == second.diagrams.kinds[RIGHT] == HOR
    restored = plot(second)
    assert restored.options == saved and restored.state.magnitude == (0, 90)
    assert not restored.link_frequency.isChecked()
    assert plot(second, RIGHT).options == Options()
    drain(qtbot, second)
    field = restored.field
    assert field is not None
    second.reset_diagrams.trigger()
    assert second.diagrams.kinds[LEFT] == second.diagrams.kinds[RIGHT] == HOR
    assert restored.field is field and not restored.image.pixmap().isNull()
    assert not restored.link_frequency.isChecked() and restored.options == saved
    second.diagrams.select(LEFT, Kind.SPL)
    assert restored.image.pixmap().isNull() and restored.field is None
    assert second.files.settings.value("unrelated") == "saved"
    assert plot(second).options == saved


def test_compatible_generation_failure_and_version(qtbot: QtBot) -> None:
    project = fixture(2, FRONT)
    s = ProjectSession(project)
    w = show(qtbot, s)
    a = plot(w)
    drain(qtbot, w)
    assert a.field
    old = weakref.ref(a.field)
    pixels = a.image.pixmap().cacheKey()
    with delayed() as entered:
        for value in (0.0013, 0.0015, 0.0019):
            s._apply(changed(project, value))
        assert entered.wait(5)
        assert a.inspection.paused and not a.field
        assert a.image.pixmap().cacheKey() == pixels
    drain(qtbot, w)
    assert a.field and a.image.pixmap().cacheKey() != pixels
    gc.collect()
    assert old() is None
    s._apply(unreliable(project))
    assert a.image.pixmap().isNull()
    drain(qtbot, w)
    assert not a.field and a.message
    s._apply(project)
    drain(qtbot, w)
    assert a.field
    with delayed() as entered:
        s.duplicate_version()
        assert entered.wait(5)
        assert not a.field and a.image.pixmap().isNull()
        s.new_project()
    drain(qtbot, w)
    assert a.image.pixmap().isNull() and not a.field


def test_stale_raster_and_symmetry(qtbot: QtBot) -> None:
    s = ProjectSession(fixture(1, FRONT[:7]))
    w = show(qtbot, s)
    drain(qtbot, w)
    entered, release = Event(), Event()

    def hold(jobs: dict[Key, NDArray[np.uint8]], samples: Grids) -> dict[Key, Raster]:
        entered.set()
        assert release.wait(10)
        return prepare(jobs, samples)

    with patch.object(sonogram_jobs, "prepare", side_effect=hold):
        try:
            a = plot(w)
            qtbot.waitUntil(entered.is_set)
            a.configure(Options(classic=True))
            w.diagrams.select(LEFT, Kind.SPL)
            w.results.preferences.set_spatial(
                SpatialSettings(horizontal=True, estimate_rear=True)
            )
            assert a.field is None and a.image.pixmap().isNull()
        finally:
            release.set()
        drain(qtbot, w)
    assert a.image.pixmap().isNull() and not w.results.maps.pending
    assert plot(w) is a
    drain(qtbot, w)
    assert "Mirrored" in a._tip(1000, -15)
    assert "mirrored" in a._tip(1000, -22.5)
    assert "Unavailable" in a._tip(1000, -125)
    assert a.options.classic
    assert w.close()
    assert w.results.maps.closed and a.field is None and a.image.pixmap().isNull()


def test_shared_samples_and_retirement(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession(fixture(1, FRONT[:7])))
    a = plot(w)
    drain(qtbot, w)
    b = plot(w, RIGHT)
    drain(qtbot, w)
    assert a.field and a.field is b.field
    assert a.image.pixmap().cacheKey() == b.image.pixmap().cacheKey()
    assert len(w.results.maps.samples) == 1
    with patch.object(a.field, "levels", side_effect=AssertionError):
        a.configure(replace(a.options, classic=True, contours=True))
        drain(qtbot, w)
        assert not a.message
        assert a.image.pixmap().cacheKey() != b.image.pixmap().cacheKey()
    w.reset_diagrams.trigger()
    assert a.field is b.field and a.field is not None
    w.diagrams.select(LEFT, Kind.SPL)
    w.diagrams.select(RIGHT, Kind.PHASE)
    drain(qtbot, w)
    for panel in (a, b):
        assert not panel.field and panel.image.pixmap().isNull()
        assert panel.lines.path().isEmpty()
        assert panel.inspection.cache.image.isNull()
    assert not w.results.maps.samples


def test_fractional_failed_direction_blocks_contours() -> None:
    field = Sonogram({0: row(0, [0] * 3), 0.5: None, 1: row(1, [-10] * 3)}, 15)
    key = field, Options(contours=True), BASE
    pixels = prepare({key: np.ones((256, 4), dtype=np.uint8)})[key]
    assert not pixels.segments.size
    assert not pixels.rgba[182:].any()
    assert field.support(0.5, True) is None


def test_displayed_pixels_survive_raster_release(qtbot: QtBot) -> None:
    project = system([sample(d, d.angle_deg / 3) for d in FRONT[:7]])
    w = show(qtbot, ProjectSession(project))
    panel = plot(w)
    drain(qtbot, w)
    pixels = np.array(
        [[[4, 17, 222, 255], [0, 0, 0, 0]], [[0, 0, 0, 0], [91, 23, 1, 255]]],
        dtype=np.uint8,
    )
    panel.display_raster(Raster(pixels, np.empty((0, 2)), 1.0, 2.0))
    shared = panel.image.pixmap()
    pixels.fill(0)
    del pixels
    gc.collect()
    image = shared.toImage()
    assert image.pixelColor(0, 0).getRgb() == (4, 17, 222, 255)
    assert image.pixelColor(1, 0).alpha() == 0
    assert image.pixelColor(1, 1).getRgb() == (91, 23, 1, 255)
