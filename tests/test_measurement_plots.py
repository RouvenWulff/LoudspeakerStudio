"""Verify what reaches the Drivers plots independently of the importer."""

from collections.abc import Iterator
from math import log10
from typing import Any

import numpy as np
import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QContextMenuEvent, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from loudspeakerstudio.models import (
    AcousticMeasurement,
    DriverDefinition,
    DriverSimulationSettings,
    ImpedanceMeasurement,
    MeasurementMetadata,
    MeasurementOrigin,
    MeasurementPlane,
    Project,
    ProjectDriver,
)
from loudspeakerstudio.ui.diagram_controls import AxisDialog
from loudspeakerstudio.ui.diagram_view import DiagramView
from loudspeakerstudio.ui.inspection_overlay import number
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.measurement_plots import MeasurementDiagram

H = MeasurementPlane.HORIZONTAL
V = MeasurementPlane.VERTICAL


@pytest.fixture
def window(qtbot: QtBot) -> Iterator[MainWindow]:
    previous = QApplication.palette()
    w = MainWindow()
    qtbot.addWidget(w, before_close_func=lambda _: w.session.new_project())
    w.resize(1320, 890)
    w.show()
    QApplication.processEvents()
    yield w
    QApplication.setPalette(previous)


def _load(
    w: MainWindow,
    acoustic: list[AcousticMeasurement],
    z: ImpedanceMeasurement | None = None,
) -> Project:
    driver = ProjectDriver(
        name="Monitor",
        definition=DriverDefinition(
            acoustic_measurements=acoustic, impedance_measurement=z
        ),
        settings=DriverSimulationSettings(
            level_adjustment_db=12, time_offset_s=-0.25, target_distance_m=4
        ),
    )
    empty = ProjectDriver(name="Monitor", definition=DriverDefinition())
    project = Project(drivers=[driver, empty])
    w.session._project = project
    w.session.simulation.refresh(project)
    w.drivers.refresh()
    w.drivers_button.click()
    QApplication.processEvents()
    return project


def _reference(w: MainWindow) -> Project:
    return _load(
        w,
        [
            AcousticMeasurement([30, 300, 3000], [75, 85, 101], angle_deg=10, plane=H),
            AcousticMeasurement([41, 3000], [80, 85], plane=V),
            AcousticMeasurement([25, 251, 4400], [83, 91, 89], angle_deg=0, plane=H),
            AcousticMeasurement([21, 299], [86, 88], angle_deg=-10, plane=H),
            AcousticMeasurement([40, 8000], [64, 71], angle_deg=10),
        ],
        ImpedanceMeasurement([29, 42, 400], [6, 22, 9]),
    )


def _levels(diagram: MeasurementDiagram) -> set[tuple[float, ...]]:
    items = diagram.plot.listDataItems()
    assert len(items) == len(set(items))
    assert {
        item
        for item in diagram.view.childGroup.childItems()
        if hasattr(item, "getOriginalDataset")
    } == set(items)
    return {tuple(item.getData()[1]) for item in items if item.isVisible()}


def _verify(item: Any, hz: list[float], magnitude: list[float]) -> None:
    original_x, original_y = item.getOriginalDataset()
    assert original_x.tolist() == hz and original_y.tolist() == magnitude
    assert item.opts["logMode"] == [True, False]
    x, y = item.getData()
    np.testing.assert_allclose(x, [log10(v) for v in hz], rtol=0, atol=1e-14)
    assert y.tobytes() == np.array(magnitude, dtype=np.float64).tobytes()


def test_original_samples_grids_units_and_provenance(window: MainWindow) -> None:
    raw = b"* unmodified\r\n20 78 721\r\n100 92 -365\r\n20000 83 0"
    metadata = MeasurementMetadata(
        original_filename="a.frd",
        distance_m=0.75,
        origin=MeasurementOrigin("a.frd", raw),
        notes="Keep",
        reference="ref",
    )
    a = AcousticMeasurement(
        [20, 100, 20000],
        [78, 92, 83],
        [721, -365, 0],
        plane=H,
        angle_deg=0,
        metadata=metadata,
    )
    b = AcousticMeasurement(
        [37.75, 1000, 1234.125, 15100], [71.125, 89, 95.25, 85], plane=H, angle_deg=5
    )
    z = ImpedanceMeasurement([21, 30, 5501], [8, 37.125, 7.625], [12, -45, 15])
    original = _load(window, [b, a], z)
    area = window.drivers.measurements
    first, second = area.response.plot.listDataItems()
    (electrical,) = area.impedance.plot.listDataItems()
    _verify(first, [20, 100, 20000], [78, 92, 83])
    _verify(second, [37.75, 1000, 1234.125, 15100], [71.125, 89, 95.25, 85])
    _verify(electrical, [21, 30, 5501], [8, 37.125, 7.625])
    assert first.opts["pen"].widthF() > second.opts["pen"].widthF()
    assert first.zValue() > second.zValue()
    for diagram, unit, limits in [
        (area.response, "dB SPL", [60, 110]),
        (area.impedance, "Ω", [0, 40]),
    ]:
        assert diagram.unit.text() == unit and diagram.frequency.logMode
        assert diagram.view.viewRange()[0] == pytest.approx(
            [log10(20), log10(20000)], abs=1e-14, rel=0
        )
        assert diagram.view.viewRange()[1] == limits
        assert not diagram.plot.isInteractive()
    area.pages[0].table.selectRow(0)
    window.theme_action.trigger()
    assert a.metadata is metadata and metadata.origin and metadata.origin.content is raw
    assert a.phase_deg is not None and a.phase_deg.tolist() == [721, -365, 0]
    assert not a.spl_db.flags.writeable and not z.frequency_hz.flags.writeable
    assert window.session.project is original and not window.session.modified


def test_filtering_planes_impedance_and_escape(window: MainWindow) -> None:
    original = _reference(window)
    area = window.drivers.measurements
    response = area.response
    (z,) = area.impedance.plot.listDataItems()
    table = area.pages[0].table
    assert _levels(response) == {(86, 88), (83, 91, 89), (75, 85, 101)}
    table.setCurrentCell(0, 0)
    assert _levels(response) == {(86, 88)}
    QTest.keyClick(table, Qt.Key.Key_Down, Qt.KeyboardModifier.ShiftModifier)
    for index, expected in [
        (2, {(86, 88), (83, 91, 89)}),
        (1, {(80, 85)}),
        (2, {(80, 85)}),
        (3, {(64, 71)}),
        (2, {(64, 71)}),
        (0, {(86, 88), (83, 91, 89)}),
    ]:
        area.tabs.setCurrentIndex(index)
        assert _levels(response) == expected
        assert area.impedance.plot.listDataItems() == [z]
        assert _levels(area.impedance) == {(6, 22, 9)}
    QTest.keyClick(table, Qt.Key.Key_Escape)
    assert not area.pages[0].selected() and len(_levels(response)) == 3
    assert window.session.project is original and not window.session.modified


@pytest.mark.parametrize("tab", [0, 1, 2, 3])
def test_driver_switch_clears_stale_state(window: MainWindow, tab: int) -> None:
    original = _reference(window)
    area = window.drivers.measurements
    area.pages[0].table.selectRow(2)
    area.tabs.setCurrentIndex(tab)
    window.drivers.list.setCurrentRow(1)
    for diagram in (area.response, area.impedance):
        assert diagram.empty.isVisible() and diagram.empty.text() == "No data"
        assert not diagram.plot.listDataItems()
    assert not area.tabs.isTabVisible(3)
    window.drivers.list.setCurrentRow(0)
    area.tabs.setCurrentIndex(0)
    assert len(_levels(area.response)) == 3 and not area.pages[0].selected()
    assert window.session.project is original and not window.session.modified


@pytest.mark.parametrize(
    "hz,values,visible",
    [
        ([19, 20001], [88, 88], False),
        ([20, 20000], [60, 110], True),
        ([20, 30], [59.999, 110.001], False),
        ([10, 25], [81, 120], False),
        ([20], [110], True),
        ([20000], [60], True),
        ([25000], [86], False),
        ([40, 800], [0, 0], False),
        ([10, 25, 24000], [61, 82, 74], True),
    ],
)
def test_actual_points_in_fixed_view(
    window: MainWindow, hz: list[float], values: list[float], visible: bool
) -> None:
    _load(window, [AcousticMeasurement(hz, values, plane=H)])
    area = window.drivers.measurements
    (curve,) = area.response.plot.listDataItems()
    _verify(curve, hz, values)
    assert curve.isVisible() is visible
    assert area.response.empty.isVisible() != visible
    if not visible:
        assert area.response.empty.text() == "Outside view"
    assert area.impedance.empty.text() == "No data"
    area.tabs.setCurrentIndex(1)
    assert (
        area.response.empty.text() == "No data"
        and not area.response.plot.listDataItems()
    )


def test_extreme_graphics_bounds_keep_visible_samples(window: MainWindow) -> None:
    samples = [-1e308, 78, 1e308, 91]
    a = AcousticMeasurement([1e-320, 30, 300, 3000], samples, plane=H)
    z = ImpedanceMeasurement([20, 200], [1e308, 1e308])
    _load(window, [a], z)
    area = window.drivers.measurements
    assert not area.grab().isNull()
    (curve,) = area.response.plot.listDataItems()
    _verify(curve, [30, 3000], [78, 91])
    assert (
        curve.opts["pen"].style() == Qt.PenStyle.NoPen and curve.opts["symbol"] == "o"
    )
    assert area.impedance.empty.text() == "Outside view"
    assert a.spl_db.tolist() == samples and z.magnitude_ohm.tolist() == [1e308, 1e308]


def test_dense_plane_identity_theme_and_layout(window: MainWindow) -> None:
    rows = [
        AcousticMeasurement(
            [20, 10000], [81 + i / 10, 91 - i / 10], angle_deg=i * 5, plane=H
        )
        for i in range(-18, 19)
    ]
    original = _load(window, list(reversed(rows)))
    area = window.drivers.measurements
    table = area.pages[0].table
    layout = area.splitter.sizes()

    def colors() -> dict[str, str]:
        return {
            c.name(): c.opts["pen"].color().name()
            for c in area.response.plot.listDataItems()
        }

    initial = colors()
    assert len(initial) == len(set(initial.values())) == 37
    for i in [3, 20, 11, 18, 0, 36]:
        table.setCurrentCell(i, 0)
        (curve,) = area.response.plot.listDataItems()
        assert _levels(area.response) == {tuple(rows[i].spl_db)}
        key = table.item(i, 0)
        assert key and not key.icon().isNull()
        assert (
            key.icon().pixmap(16, 8).toImage().pixelColor(0, 0).name()
            == initial[curve.name()]
        )
        assert colors() == {curve.name(): initial[curve.name()]}
        window.theme_action.trigger()
        assert area.response.plot.listDataItems() == [curve]
        assert colors()[curve.name()] != initial[curve.name()]
        table.clearSelection()
        window.theme_action.trigger()
        assert colors() == initial and len(_levels(area.response)) == 37
    assert area.splitter.sizes() == layout
    assert window.session.project is original and not window.session.modified


def test_repeated_unknown_measurements_are_separate(window: MainWindow) -> None:
    unknown = AcousticMeasurement([30], [85])
    _load(window, [unknown, unknown])
    area = window.drivers.measurements
    area.tabs.setCurrentIndex(3)
    a, b = area.response.plot.listDataItems()
    assert a is not b
    area.pages[3].table.setCurrentCell(1, 0)
    assert area.response.plot.listDataItems() == [b]
    area.tabs.setCurrentIndex(2)
    assert area.response.plot.listDataItems() == [b]


def _wheel(
    d: MeasurementDiagram,
    angle: int = 0,
    pixels: int = 0,
    *,
    control: bool = False,
    horizontal: bool = False,
    phase: Qt.ScrollPhase = Qt.ScrollPhase.NoScrollPhase,
    stamp: int = 0,
    inverted: bool = False,
) -> None:
    target = d.plot.viewport()
    pos = target.rect().center()
    event = QWheelEvent(
        QPointF(pos),
        QPointF(target.mapToGlobal(pos)),
        QPoint(pixels, 0) if horizontal else QPoint(0, pixels),
        QPoint(angle, 0) if horizontal else QPoint(0, angle),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.ControlModifier
        if control
        else Qt.KeyboardModifier.NoModifier,
        phase,
        inverted,
    )
    event.setTimestamp(stamp)
    QApplication.sendEvent(target, event)
    assert event.isAccepted()


def test_scroll_and_buttons(window: MainWindow) -> None:
    original = _reference(window)
    area = window.drivers.measurements
    a, z = area.response, area.impedance
    for d, (low, high) in [(a, (60, 110)), (z, (0, 40))]:
        _wheel(d, 120, 20, inverted=True)
        assert d.state.magnitude == (low + 5, high + 5)
        _wheel(d, -120, control=True)
        assert d.state.magnitude == (low + 5, high)
        _wheel(d, -120)
        assert d.state.magnitude == (low, high - 5)
        _wheel(d, 120, control=True)
        assert d.state == d.defaults
        _wheel(d, 120, horizontal=True)
        assert d.state == d.defaults
        QTest.keyClick(d.controls.plus, Qt.Key.Key_Space)
        assert d.state.magnitude == (low, high + 5)
        assert d.controls.minus.accessibleName() and d.controls.plus.toolTip()
        d.controls.minus.click()
        assert d.state == d.defaults
        _wheel(d, -120 * 15, control=True)
        assert d.state.magnitude == (low, low + 5)
        assert not d.controls.minus.isEnabled()
        assert d.state.frequency == (20, 20000) and d.state.phase == (-180, 180)
        d.reset()
    _wheel(z, -120)
    assert z.state == z.defaults
    assert window.session.project is original and not window.session.modified


def test_fine_scroll_and_momentum(window: MainWindow) -> None:
    _reference(window)
    d = window.drivers.measurements.response
    phase = Qt.ScrollPhase
    _wheel(d, 60)
    _wheel(d, 60)
    assert d.state.magnitude == (65, 115)
    _wheel(d, phase=phase.ScrollBegin)
    for i in range(1, 6):
        _wheel(d, 20, 10, phase=phase.ScrollUpdate, stamp=i)
    _wheel(d, 20, 10, phase=phase.ScrollUpdate, stamp=5)
    assert d.state.magnitude == (65, 115)
    _wheel(d, 20, 10, phase=phase.ScrollUpdate, stamp=6)
    _wheel(d, 240, 120, phase=phase.ScrollMomentum)
    _wheel(d, phase=phase.ScrollEnd)
    assert d.state.magnitude == (70, 120)
    _wheel(d, -120, -60, phase=phase.ScrollUpdate, control=True)
    assert d.state.magnitude == (70, 115)
    _wheel(d, 120, 60, phase=phase.ScrollUpdate, control=True, horizontal=True)
    expected = 120 if QApplication.platformName() == "cocoa" else 115
    assert d.state.magnitude == (70, expected)


def test_secondary_click_and_keyboard_menu(window: MainWindow) -> None:
    window.drivers_button.click()
    d = window.drivers.measurements.response
    menu = d.controls.menu
    viewport = d.plot.viewport()
    pos = viewport.rect().center()
    QTest.mouseClick(viewport, Qt.MouseButton.RightButton, pos=pos)
    assert menu.isVisible() and not any(
        a.text() == "Fit to Data" for a in menu.actions()
    )
    event = QContextMenuEvent(
        QContextMenuEvent.Reason.Mouse, pos, viewport.mapToGlobal(pos)
    )
    QApplication.sendEvent(viewport, event)
    assert event.isAccepted() and menu.isVisible()
    menu.close()
    QTest.keyClick(d.plot, Qt.Key.Key_F10, Qt.KeyboardModifier.ShiftModifier)
    assert menu.isVisible()
    menu.close()
    QApplication.sendEvent(
        viewport,
        QContextMenuEvent(
            QContextMenuEvent.Reason.Mouse, pos, viewport.mapToGlobal(pos)
        ),
    )
    assert menu.isVisible()
    menu.close()
    assert [a.text() for a in menu.actions() if not a.isSeparator()] == [
        "Axis Settings…",
        "Reset View",
        "Show Phase",
        "Measurement Cursor",
        "Show Min/Max",
        "Export Graphics…",
    ]


def test_axis_dialog_validation_and_preservation(window: MainWindow) -> None:
    project = _reference(window)
    area = window.drivers.measurements
    d = area.response
    d.controls.phase.trigger()
    initial = d.state
    d.controls.menu.actions()[0].trigger()
    dialog = d.findChild(AxisDialog)
    assert dialog and len(dialog.fields) == 6
    for i, bad in [
        (0, "0"),
        (1, "nan"),
        (2, "inf"),
        (3, "-3"),
        (4, "180"),
        (5, "1e999"),
    ]:
        line = dialog.fields[i]
        old = line.text()
        line.setText(bad)
        dialog.accept()
        assert dialog.error.text() and d.state == initial and dialog.isVisible()
        line.setText(old)
    dialog.fields[0].setText("10")
    dialog.reject()
    assert d.state == initial
    d.settings()
    (dialog,) = [x for x in d.findChildren(AxisDialog) if x.isVisible()]
    for line, value in zip(
        dialog.fields, ["10,5", "30000", "55.5", "95", "-260", "330"], strict=True
    ):
        line.setText(value)
    dialog.accept()
    saved = d.state
    assert saved.frequency == (10.5, 30000) and saved.magnitude == (55.5, 95)
    assert saved.phase == (-260, 330) and not saved.auto_phase
    area.pages[0].table.selectRow(0)
    window.drivers.list.setCurrentRow(1)
    window.workspace.click()
    window.theme_action.trigger()
    window.resize(window.minimumSize())
    window.drivers_button.click()
    window.drivers.list.setCurrentRow(0)
    QApplication.processEvents()
    assert d.state == saved and area.impedance.state == area.impedance.defaults
    assert d.view.viewRange()[0] == pytest.approx(
        [log10(10.5), log10(30000)], abs=1e-14, rel=0
    )
    assert d.phase_view.viewRange()[1] == [-260, 330]
    assert window.session.project is project and not window.session.modified


def test_phase_layers_preserve_samples_and_selection(window: MainWindow) -> None:
    raw = b"original"
    metadata = MeasurementMetadata(
        original_filename="a.frd", origin=MeasurementOrigin("a.frd", raw)
    )
    a = AcousticMeasurement(
        [25, 100, 1000],
        [72, 79, 80],
        [721, -182, 0],
        plane=H,
        angle_deg=0,
        metadata=metadata,
    )
    b = AcousticMeasurement([40, 350], [83, 86], plane=H, angle_deg=15)
    z = ImpedanceMeasurement([29, 101], [4, 10], [170, -178])
    original = _load(window, [a, b], z)
    area = window.drivers.measurements
    d = area.response
    assert not d.right.isVisible() and not area.impedance.state.show_phase
    d.controls.phase.trigger()
    assert d.state.phase[0] < -182 and d.state.phase[1] > 721
    assert not area.impedance.state.show_phase
    area.impedance.controls.phase.trigger()
    QApplication.processEvents()
    trace = d._traces[0]
    phase = trace.phase_item
    assert phase is not None and d._traces[1].phase_item is None
    _verify(phase, [25, 100, 1000], [721, -182, 0])
    assert phase.opts["pen"].style() == Qt.PenStyle.DashLine
    assert phase.opts["pen"].color() == trace.item.opts["pen"].color()
    electrical = next(iter(area.impedance._traces.values())).phase_item
    _verify(electrical, [29, 101], [170, -178])
    for hz in [25, 1000]:
        p = QPointF(log10(hz), 0)
        assert d.view.mapViewToScene(p).x() == pytest.approx(
            d.phase_view.mapViewToScene(p).x(), rel=0, abs=1e-8
        )
    area.pages[0].table.setCurrentCell(1, 0)
    assert area.pages[0].selected() == {1}
    assert len(d.plot.listDataItems()) == 1 and phase.scene() is None
    assert electrical is not None and electrical.isVisible()
    area.show_all.click()
    d.toggle_phase(False)
    assert not d.right.isVisible() and area.impedance.state.show_phase
    assert a.phase_deg is not None and a.phase_deg.tolist() == [721, -182, 0]
    assert a.metadata and a.metadata.origin and a.metadata.origin.content is raw
    assert window.session.project is original and not window.session.modified


def test_manual_view_selection_and_reset(window: MainWindow) -> None:
    _load(
        window,
        [
            AcousticMeasurement([1, 80000], [15, 135], angle_deg=0, plane=H),
            AcousticMeasurement([30], [85], angle_deg=45, plane=H),
        ],
    )
    area = window.drivers.measurements
    d = area.response
    assert len(_levels(d)) == 1
    d.apply_view(DiagramView((9, 141), frequency=(0.5, 90000)))
    assert len(_levels(d)) == 2
    assert d.state.magnitude == (9, 141)
    assert d.state.frequency[0] < 1 and d.state.frequency[1] > 80000
    area.pages[0].table.setCurrentCell(1, 0)
    assert area.pages[0].selected() == {1}
    assert d.state.magnitude == (9, 141)
    d.apply_view(DiagramView((80, 90), frequency=(25, 35)))
    assert d.state.magnitude == (80, 90)
    assert 20 < d.state.frequency[0] < 30 < d.state.frequency[1] < 40
    d.controls.menu.actions()[1].trigger()
    assert d.state == d.defaults and area.impedance.state == area.impedance.defaults


def test_manual_extremes_and_no_automatic_fit(window: MainWindow) -> None:
    _load(window, [AcousticMeasurement([1e-320, 1e308], [-1e308, 1e308], plane=H)])
    d = window.drivers.measurements.response
    assert d.state == d.defaults and d.empty.text() == "Outside view"
    assert not hasattr(d, "fit")
    with pytest.raises(ValueError):
        DiagramView((-1, 10), impedance=True)
    # Reject the oversized view at construction, before a step can round away.
    with pytest.raises(ValueError, match="150 dB"):
        DiagramView((0, 1e16))
    for hz in (5e-324, 1e308):
        view = DiagramView((75, 85), frequency=(hz, hz * 2) if hz < 1 else (hz / 2, hz))
        assert 0 < view.frequency[0] <= hz <= view.frequency[1] < float("inf")
        d.apply_view(view)
        assert d.view.viewRange()[0] == list(view.log_frequency)
        assert d.phase_view.viewRange()[0] == list(view.log_frequency)
        assert d.frequency.logMode and not d.grab().isNull()


def test_extrema_beyond_display_limits(window: MainWindow) -> None:
    hz = [20, 200, 2000]
    acoustic = AcousticMeasurement(
        hz, [-220, 80, 170], [721, 0, -361], plane=H, angle_deg=0
    )
    impedance = ImpedanceMeasurement(hz, [5, 245, 8])
    project = _load(window, [acoustic], impedance)
    area = window.drivers.measurements
    a, z = area.response, area.impedance
    a.apply_view(DiagramView((-150, 150), show_phase=True))
    assert a.state.phase[0] < -361 and a.state.phase[1] > 721
    z.apply_view(DiagramView((0, 150), impedance=True))
    assert z.inspection.extrema.isChecked()
    z.grab()
    minimum, maximum = z.inspection.overlay.labels
    assert minimum[2] is not None and maximum[2] is None
    assert number(245) + " Ω" in maximum[0] and "Outside view" in maximum[0]
    assert z.inspection.overlay.extrema[1][1:3] == (200, 245)
    assert _levels(a) == {(-220, 80, 170)}
    assert _levels(z) == {(5, 245, 8)}
    np.testing.assert_array_equal(acoustic.spl_db, [-220, 80, 170])
    np.testing.assert_array_equal(impedance.magnitude_ohm, [5, 245, 8])
    assert window.session.project is project and not window.session.modified
