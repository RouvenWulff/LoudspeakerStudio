"""Verify what reaches the Drivers plots independently of the importer."""

from collections.abc import Iterator
from math import log10
from typing import Any

import numpy as np
import pytest
from PySide6.QtCore import Qt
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
