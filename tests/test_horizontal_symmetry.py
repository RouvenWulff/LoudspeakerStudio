"""Per-driver angular evidence, legacy files and live publications."""

import json
from dataclasses import replace
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pytest
from numpy.testing import assert_array_equal
from PySide6.QtGui import QAccessible, QColor
from pytestqt.qtbot import QtBot
from shiboken6.Shiboken import invalidate, isValid
from test_comparison import wait
from test_component_properties import show
from test_export_selection import ready
from test_live_spatial import ALL, AX, FRONT, SP, H, V, sample, system

from loudspeakerstudio.application.live import Request
from loudspeakerstudio.application.measurement_import import ImportPlan
from loudspeakerstudio.application.measurement_target import Group
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import WorkspaceSimulation
from loudspeakerstudio.application.sonogram import directional_field
from loudspeakerstudio.application.spatial import SpatialSettings
from loudspeakerstudio.models import (
    DriverDefinition,
    DriverSimulationSettings,
    Project,
    ProjectDriver,
)
from loudspeakerstudio.models import HorizontalSymmetry as Mode
from loudspeakerstudio.simulation.directional import horizontal_mirrors
from loudspeakerstudio.simulation.quality import Origin
from loudspeakerstudio.simulation.spatial import Direction
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.graphics_dialog import GraphicsDialog
from loudspeakerstudio.ui.preferences import Side


def policy(p: Project, *modes: Mode) -> Project:
    return replace(
        p,
        drivers=[
            replace(d, settings=replace(d.settings, horizontal_symmetry=mode))
            for d, mode in zip(p.drivers, modes, strict=True)
        ],
    )


@pytest.mark.parametrize(
    ("angles", "expected"),
    [
        ([], []),
        ([0], []),
        ([0, 15, 30, 45, 60, 75, 90], [-15, -30, -45, -60, -75, -90]),
        ([5, 22.5, 53.75], [-5, -22.5, -53.75]),
        ([-30, -10], []),
        ([0, -15, 15, 30], []),
        ([-30, -15, 0, 15, 30], []),
        ([0, 15, 345], []),
        ([0, 360, 180, -180], []),
        ([-0.0, 10, 180, -180], [-10]),
        ([370, 45, 180], [-10, -45]),
        ([0, 10, 370], []),
    ],
)
@pytest.mark.parametrize("vertical", [False, True])
def test_normalized_inventory(
    angles: list[float], expected: list[float], vertical: bool
) -> None:
    series = [sample(Direction(H, a)) for a in angles]
    if vertical:
        series += [sample(Direction(V, a)) for a in (-60, 0, 15)]
    driver = ProjectDriver(
        name="D", definition=DriverDefinition(acoustic_measurements=series)
    )
    assert driver.settings.horizontal_symmetry is Mode.AUTOMATIC
    mirrors = horizontal_mirrors(driver)
    assert set(mirrors) == set(expected)
    assert all(m in series and m.plane is H for m in mirrors.values())
    assert not horizontal_mirrors(
        replace(
            driver, settings=DriverSimulationSettings(horizontal_symmetry=Mode.DISABLED)
        )
    )


def test_no_forward_or_rear_invention() -> None:
    p = policy(system([sample(Direction(H, a)) for a in (5, 10, 90)]), Mode.AUTOMATIC)
    owner = WorkspaceSimulation()
    r = owner.spatial(p)
    assert not r.directions[AX.key].spectrum
    assert not r.directions[Direction(H, 180).key].spectrum
    assert not r.quality[SP].available
    assert r.directions[Direction(H, -90).key].method == "driver_symmetry"
    assert not r.directions[Direction(H, -100).key].spectrum
    assert not r.directions[Direction(V, -10).key].spectrum


def test_complex_equivalence_with_explicit_signed_copies() -> None:
    def dataset(complete: bool) -> Project:
        groups = []
        for i in range(2):
            records = []
            for d in ALL:
                if not complete and d.plane is H and d.angle_deg < 0:
                    continue
                a = abs(d.angle_deg) if d.plane is H else d.angle_deg
                records.append(
                    sample(d, 81 + i * 3 - a / 22, 27 + i * 37 - a / 8, count=6 + i)
                )
            groups.append(records)
        p = policy(
            system(*groups, filtered=True),
            *([Mode.DISABLED if complete else Mode.AUTOMATIC] * 2),
        )
        first_driver = p.drivers[0]
        return p.update_driver(
            replace(
                first_driver,
                settings=replace(first_driver.settings, time_offset_s=0.00027),
            )
        )

    auto, full = dataset(False), dataset(True)
    a, sa = Request(WorkspaceSimulation(), auto, SpatialSettings(), None).calculate()
    b, sb = Request(WorkspaceSimulation(), full, SpatialSettings(), None).calculate()
    assert (
        a.quality[SP].available and Origin.HORIZONTAL_SYMMETRY in a.quality[SP].origins
    )
    assert set(sa) == set(sb)
    for d in ALL:
        x, y = a.directions[d.key], b.directions[d.key]
        assert x.spectrum and y.spectrum and x.values is not None
        assert_array_equal(x.values, y.values)
        assert_array_equal(x.phase_deg, y.phase_deg)
        assert_array_equal(x.spectrum.level_db, y.spectrum.level_db)
        assert x.spectrum.source and y.spectrum.source
        left = {u.driver_id: u for u in x.spectrum.source.individuals.values()}
        right = {u.driver_id: u for u in y.spectrum.source.individuals.values()}
        for driver, peer in zip(auto.drivers, full.drivers, strict=True):
            u, v = left[driver.driver_id], right[peer.driver_id]
            assert_array_equal(u.values, v.values)
            assert_array_equal(u.frequency_hz, v.frequency_hz)
    for name, q in a.quality.items():
        other = b.quality[name]
        assert q.available == other.available
        if q.available:
            assert_array_equal(q.curve.level_db, other.curve.level_db)
            assert_array_equal(q.curve.frequency_hz, other.curve.frequency_hz)
    for plane in (H, V):
        first, second = directional_field(plane, sa, a), directional_field(plane, sb, b)
        hz = np.geomspace(20, 20000, 51)
        angles = np.arange(-180.0, 181.0, 2.5)
        for normalize in (False, True):
            assert_array_equal(
                first.levels(hz, angles, normalized=normalize, interpolate=True),
                second.levels(hz, angles, normalized=normalize, interpolate=True),
            )
        support = first.support(-10, True)
        assert support and support.mirrored == (plane is H)


def test_mixed_paths_asymmetry_and_cache() -> None:
    groups = [[sample(d, 80 + i, 26 + i) for d in FRONT] for i in range(2)]
    real = sample(Direction(H, -15), 65, -93)
    groups[1].append(real)
    p = policy(system(*groups), Mode.AUTOMATIC, Mode.ENABLED)
    model = WorkspaceSimulation()
    a = model.spatial(p)
    target = Direction(H, -15).key
    response = a.directions[target].spectrum
    assert response and response.source
    paths = {v.driver_id: v for v in response.source.individuals.values()}
    first, second = (paths[d.driver_id] for d in p.drivers)
    assert first.mirrored and first.measurement is groups[0][1]
    assert not second.mirrored and second.measurement is real
    assert a.directions[Direction(H, -30).key].spectrum
    assert not a.quality[SP].available
    assert model.spatial(p) is a
    for mode in (Mode.AUTOMATIC, Mode.DISABLED):
        other = policy(p, Mode.AUTOMATIC, mode)
        b = model.spatial(other, SpatialSettings(horizontal=True))
        assert not b.directions[Direction(H, -30).key].spectrum
        assert_array_equal(a.directions[target].values, b.directions[target].values)
    assert model.spatial(p).directions[Direction(H, -30).key].spectrum


def test_import_history_and_persistence(tmp_path: Path) -> None:
    s = ProjectSession()
    uid = s.add_driver()

    def driver() -> ProjectDriver:
        return s.project.get_driver(uid)

    def add(a: int) -> None:
        path = tmp_path / f"H_{a}.frd"
        path.write_text("20 88 17\n20000 82 -45\n")
        s.import_measurements(
            ImportPlan(s.measurement_target(uid), Group.HORIZONTAL, [path])
        )

    add(15)
    assert set(horizontal_mirrors(driver())) == {-15}
    add(-30)
    assert not horizontal_mirrors(driver())
    s.remove_measurements(s.measurement_target(uid), frozenset({1}))
    assert set(horizontal_mirrors(driver())) == {-15}
    s.undo()
    assert not horizontal_mirrors(driver())
    s.undo(True)
    assert horizontal_mirrors(driver())
    for mode in Mode:
        s.set_horizontal_symmetry(uid, mode)
        add(-30)
        assert driver().settings.horizontal_symmetry is mode
        assert bool(horizontal_mirrors(driver())) == (mode is Mode.ENABLED)
        s.remove_measurements(s.measurement_target(uid), frozenset({1}))
        path = tmp_path / (mode.value + ".lss")
        s.save(path)
        with ZipFile(path) as archive:
            assert json.loads(archive.read("manifest.json"))["schema"] == 5
            assert len(json.loads(archive.read("project.json"))["measurements"]) == 1
        s.open_project(path)
        assert driver().settings.horizontal_symmetry is mode
        assert not s.modified


def test_compact_assumption_coverage(qtbot: QtBot, tmp_path: Path) -> None:
    s = ProjectSession()
    uid = s.add_driver()
    w = show(qtbot, s)
    w.drivers_button.click()
    measurements = w.drivers.measurements
    page = measurements.pages[0]
    hint = page.assumption
    assert hint.isHidden()
    baseline = measurements.tabs.minimumHeight()

    def import_angle(angle: int) -> None:
        path = tmp_path / f"H_{angle}.frd"
        path.write_text("20 88 17\n20000 82 -45\n")
        s.import_measurements(
            ImportPlan(s.measurement_target(uid), Group.HORIZONTAL, [path])
        )
        w.drivers.refresh(uid)

    import_angle(15)
    explanation = (
        "Negative horizontal angles are mirrored from the corresponding "
        "positive measurements. Original measurement data remains unchanged."
    )
    assert hint.text() == "ⓘ Negative angles are mirrored."
    assert hint.toolTip() == explanation
    interface = QAccessible.queryAccessibleInterface(hint)
    assert interface is not None
    try:
        assert interface.text(QAccessible.Text.Description) == explanation
    finally:
        # Qt owns the cache entry. Retire only the Python wrapper before the
        # label dies, even when pytest retains this frame for a failed assertion.
        invalidate(interface)
    assert not isValid(interface)
    assert hint.font().pointSizeF() < page.font().pointSizeF()
    w.resize(1600, 1000)
    for theme in (DARK, LIGHT):
        w.apply_theme(theme)
        qtbot.wait(30)
        assert hint.isVisible()
        label = page.mirror_label
        control = page.symmetry
        assert (
            label.text() == control.accessibleName() == "Mirror Horizontal Measurements"
        )
        assert label.buddy() is control
        assert label.geometry().right() < control.geometry().left()
        assert label.geometry().intersects(control.geometry()) is False
        assert abs(label.geometry().center().y() - control.geometry().center().y()) <= 1
        assert label.contentsRect().width() >= label.fontMetrics().horizontalAdvance(
            label.text()
        )
        assert not control.indicator.isNull()
        assert control.styleSheet() == w.crossover.versions.styleSheet()
        assert theme.canvas in control.styleSheet()
        assert theme.disabled in control.styleSheet()
        assert hint.palette().color(hint.foregroundRole()) == QColor(theme.muted)
        # The information glyph can use a taller fallback font on Windows.
        # Measure the complete label at a width that cannot force a wrap.
        text_width = hint.fontMetrics().horizontalAdvance(hint.text())
        assert hint.contentsRect().width() >= text_width
        single_line = hint.heightForWidth(2 * text_width)
        assert hint.heightForWidth(hint.width()) == single_line
        assert hint.height() >= single_line
        assert measurements.tabs.minimumHeight() == baseline + hint.heightForWidth(
            measurements.width()
        )
        assert hint.grab().devicePixelRatio() == hint.devicePixelRatioF()
    # Force the label narrower than a single line even on a large desktop.
    hint.setFixedWidth(hint.fontMetrics().horizontalAdvance("ⓘ Negative angles") + 12)
    qtbot.wait(30)
    assert hint.contentsRect().width() < text_width
    assert hint.heightForWidth(hint.width()) > single_line
    assert hint.height() >= hint.heightForWidth(hint.width())
    import_angle(-30)
    assert hint.isHidden() and measurements.tabs.minimumHeight() == baseline
    s.remove_measurements(s.measurement_target(uid), frozenset({1}))
    w.drivers.refresh(uid)
    assert hint.isVisible()
    for mode in (Mode.ENABLED, Mode.DISABLED, Mode.AUTOMATIC):
        s.set_horizontal_symmetry(uid, mode)
        w.drivers.refresh(uid)
        assert hint.isVisible() == (mode is Mode.AUTOMATIC)


def test_driver_control_reference_and_export(qtbot: QtBot) -> None:
    p = policy(system([sample(d, 81, 35) for d in FRONT]), Mode.AUTOMATIC)
    s = ProjectSession(p)
    w = show(qtbot, s)
    w.drivers_button.click()
    page = w.drivers.measurements.pages[0]
    font = w.font()
    font.setPointSizeF(font.pointSizeF() * 1.25)
    w.setFont(font)
    w.resize(w.minimumSize())
    for theme in (DARK, LIGHT):
        w.apply_theme(theme)
        qtbot.wait(30)
        assert (
            page.symmetry.currentText() == "Automatic" and page.assumption.isVisible()
        )
        assert page.table.rowCount() == 7
        assert page.assumption.height() >= page.assumption.heightForWidth(
            page.assumption.width()
        )
        assert page.symmetry.width() >= page.symmetry.minimumSizeHint().width()
    s.set_reference()
    page.symmetry.setCurrentIndex(2)
    page.symmetry.activated.emit(2)
    assert not page.assumption.isVisible() and s.reference
    assert s.reference.project.drivers[0].settings.horizontal_symmetry is Mode.AUTOMATIC
    w.workspace.click()
    position, menu = next(iter(w.results.direction_menus.items()))
    w.results._choose_side(position, menu, Side.BOTH)
    wait(qtbot, w)
    assert -15 not in w.results.angle_menus[H].available
    s.restore_reference()
    wait(qtbot, w)
    assert -15 in w.results.angle_menus[H].available
    s.clear_reference()
    dialog = GraphicsDialog(w)
    dialog.content.setCurrentIndex(1)
    dialog.diagram.setCurrentText("Horizontal Directivity")
    chart = ready(qtbot, dialog).options.charts[0]
    assert len(chart.traces) == 13
    assert dialog.encode().startswith(b"\x89PNG")
    dialog.reject()


def test_version_assignments_and_recovery(tmp_path: Path) -> None:
    from loudspeakerstudio.application.recovery import Journal
    from loudspeakerstudio.application.simulation import elements
    from loudspeakerstudio.ui.comparison import Demand, calculate
    from loudspeakerstudio.ui.diagram_layout import Kind

    p = policy(system([sample(d) for d in FRONT]), Mode.AUTOMATIC)
    s = ProjectSession(p)
    uid = s.duplicate_driver(p.drivers[0].driver_id)
    s.set_horizontal_symmetry(uid, Mode.DISABLED)
    first = s.project.active_version.version_id
    s.duplicate_version()
    s.assign_driver(elements(s.project)[0].component_id, uid)
    demand = Demand(
        frozenset({Kind.HORIZONTAL}), SpatialSettings(), None, "", (-15, 15)
    )
    second = calculate(s.state(), demand)
    assert [c.angle for c in second.curves[Kind.HORIZONTAL]] == [15]
    journal = Journal(tmp_path / "session-test")
    journal.write(s.state(), None)
    point = journal.latest()
    assert (
        point
        and point.state.project.get_driver(uid).settings.horizontal_symmetry
        is Mode.DISABLED
    )
    s.activate_version(first)
    curves = calculate(s.state(), demand).curves[Kind.HORIZONTAL]
    assert [c.angle for c in curves] == [-15, 15]
    assert curves[0].origin == "Driver symmetry"


def test_real_import_supersedes_pending_reflection(
    qtbot: QtBot, tmp_path: Path
) -> None:
    from test_live_presentation import delayed

    p = policy(system([sample(d) for d in FRONT]), Mode.DISABLED)
    uid = p.drivers[0].driver_id
    s = ProjectSession(p)
    window = show(qtbot, s)
    wait(qtbot, window)
    path = tmp_path / "H_-15.frd"
    path.write_text("20 67 22\n20000 71 -12\n")
    with delayed() as started:
        s.set_horizontal_symmetry(uid, Mode.AUTOMATIC)
        qtbot.waitUntil(started.is_set)
        s.import_measurements(
            ImportPlan(s.measurement_target(uid), Group.HORIZONTAL, [path])
        )
    wait(qtbot, window)
    sweep = window.results.angular
    assert (H, -30) not in sweep
    actual = sweep[H, -15].acoustic
    assert actual and actual.total
    assert not any(path.mirrored for path in actual.individuals.values())
    s.remove_measurements(s.measurement_target(uid), frozenset({len(FRONT)}))
    wait(qtbot, window)
    mirrored = window.results.angular[H, -30].acoustic
    assert mirrored and mirrored.total
    assert all(path.mirrored for path in mirrored.individuals.values())
