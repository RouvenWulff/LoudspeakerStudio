"""Offscreen results integration with real session events and synthetic inputs."""

from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QLocale, QSettings
from PySide6.QtWidgets import QApplication, QToolButton
from pytestqt.qtbot import QtBot
from test_acoustic import CAL, crossover

from loudspeakerstudio.application.measurement_import import ImportPlan
from loudspeakerstudio.application.measurement_target import Group
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import (
    AcousticReference,
    Confirmation,
    WorkspaceSimulation,
    calculate,
)
from loudspeakerstudio.dev_crossover import validation_project
from loudspeakerstudio.models import (
    ImpedanceMeasurement,
    MeasurementPlane,
    Polarity,
)
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.diagram_view import DiagramView
from loudspeakerstudio.ui.inspection import link_extrema
from loudspeakerstudio.ui.inspection_overlay import frequency, number
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.result_plots import Curve, ResultDiagram

pytestmark = pytest.mark.usefixtures("six_diagrams")

H = MeasurementPlane.HORIZONTAL


@pytest.fixture
def window(qtbot: QtBot) -> Iterator[MainWindow]:
    previous = QApplication.palette()
    p, _ = crossover(2)
    w = MainWindow(ProjectSession(p))
    qtbot.addWidget(w, before_close_func=lambda _: w.session.new_project())
    w.resize(820, 600)
    w.show()
    QApplication.processEvents()
    yield w
    QApplication.setPalette(previous)


def confirm(w: MainWindow) -> None:
    p = w.session.project
    model = w.results.model
    model.declare(
        [m for d in p.drivers for m in d.definition.acoustic_measurements], CAL
    )
    model.confirm(p, Confirmation(compatible=True))
    w.results.refresh()


@pytest.mark.parametrize("theme", [DARK, LIGHT])
def test_display_samples_and_controls(
    window: MainWindow, theme: Theme, tmp_path: Path
) -> None:
    w = window
    p = w.session.project
    confirm(w)
    w.session.save(tmp_path / "references.lss")
    result = w.results.model.current
    assert result.acoustic and result.acoustic.total and result.electrical
    total = result.acoustic.total
    w.apply_theme(theme)
    a, z = w.diagrams.response, w.diagrams.impedance
    assert (
        a.unit.text() == "dB SPL"
        and w.results.model.direction == (H, 0)
        and not hasattr(w.results, "direction")
    )
    assert len(a.curves) == 3 and a.curves[-1].total
    for d, levels, phases in [
        (a, total.level_db, total.phase_deg),
        (
            z,
            result.electrical.impedance_magnitude_ohm,
            result.electrical.impedance_phase_deg,
        ),
    ]:
        left, right = d.layers[-1]
        if d is z:
            d.controls.phase.trigger()
            assert right is not None and right.isVisible()
        else:
            assert right is None and not hasattr(d, "phase_view")
            right = w.diagrams.phase.traces[-1]
        for item, expected in [(left, levels), (right, phases)]:
            x, y = item.getData()
            np.testing.assert_allclose(x, np.log10(total.frequency_hz), rtol=1e-14)
            np.testing.assert_array_equal(y, expected)
        assert not any(
            action.text() == "Fit to Data" for action in d.controls.menu.actions()
        )
        d.controls.plus.click()
        d.inspection.cursor.setChecked(True)
        d.inspection.inspect(3, 8 if d.state.impedance else 85)
        assert "Hz" in d.inspection.overlay.text
        assert not d.grab().isNull()
    w.results.legend.menu().aboutToShow.emit()
    next(a for a in w.results.legend.menu().actions() if a.isCheckable()).trigger()
    assert len(a.curves) == 2 and a.curves[-1].total
    np.testing.assert_array_equal(a.curves[-1].magnitude, total.level_db)
    assert w.results.model.current is result
    assert w.session.project is p and not w.session.modified


def test_session_and_direction_invalidation(window: MainWindow) -> None:
    w = window
    confirm(w)
    p = w.session.project
    model = w.results.model
    v = p.active_version.version_id
    before = model.current
    assert before.acoustic and before.acoustic.total
    w.session.rename_project("Monitor")
    assert model.current is before
    angles = w.results.angle_menus[H]
    assert list(angles.available) == [0, 15, 30] and model.direction == (H, 0)
    menu = angles.button.menu()
    menu.aboutToShow.emit()
    action = next(a for a in menu.actions() if a.text() == "30°")
    action.trigger()
    assert [c.angle for c in w.diagrams.horizontal.curves] == [0, 15]
    assert model.current is before
    action.trigger()
    assert len(w.diagrams.horizontal.traces) == 3 and model.current is before
    d = p.drivers[0]
    w.session.edit_driver_field(d.driver_id, "level_adjustment_db", "-6")
    changed = model.current.acoustic
    assert changed and changed.total
    assert not np.array_equal(before.acoustic.total.values, changed.total.values)
    w.session.create_version()
    assert not w.diagrams.response.curves and not w.diagrams.impedance.curves
    w.session.activate_version(v)
    assert w.diagrams.response.curves[-1].total
    target = w.session.measurement_target(d.driver_id)
    w.session.remove_measurements(target, frozenset({0}))
    assert not any(c.total for c in w.diagrams.response.curves)
    assert w.diagrams.impedance.curves
    w.session.new_project()
    assert w.results.model is not model
    model = w.results.model
    assert not model.metadata and not model.confirmed and not model.context_choices
    assert not w.diagrams.impedance.curves and not w.session.modified


def test_version_polarity() -> None:
    p, parts = crossover(2)
    v = p.active_version.version_id
    second = p.duplicate_version(v)
    other = second.active_version.version_id
    second = second.set_polarity(other, p.drivers[0].driver_id, Polarity.INVERTED)
    model = WorkspaceSimulation()
    model.refresh(second)
    model.declare(
        [m for d in p.drivers for m in d.definition.acoustic_measurements], CAL
    )
    first = second.activate_version(v)
    model.confirm(first, Confirmation(compatible=True))
    a = model.refresh(first).acoustic
    b = model.refresh(second).acoustic
    assert a and b and a.total and b.total
    for part, sign in zip(parts, [-1, 1], strict=True):
        k = part.component_id
        np.testing.assert_array_equal(
            a.individuals[k].values, sign * b.individuals[k].values
        )


def test_automatic_reference_workflow(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    w = window
    w.drivers_button.click()
    area = w.drivers.measurements
    model = w.results.model

    # Known metadata remains usable through the application model.
    ref = AcousticReference(calibration="relative", phase_mode="unwrapped")
    for row, driver in enumerate(w.session.project.drivers):
        w.drivers.list.setCurrentRow(row)
        assert not any(
            button.text().startswith("Advanced")
            or button.accessibleName() == "Acoustic measurement settings"
            for button in area.findChildren(QToolButton)
        )
        model.declare(list(driver.definition.acoustic_measurements), ref)
    assert len(model.metadata) == 6

    w.workspace.click()
    assert not hasattr(w.results, "references") and not model.confirmed
    assert model.current.acoustic and model.current.acoustic.total
    assert (
        not model.current.acoustic.total.absolute
        and w.diagrams.response.unit.text() == "dB rel."
    )

    with pytest.raises(ValueError):
        replace(ref, voltage_rms_v=0)
    record = w.session.project.drivers[1].definition.acoustic_measurements[0]
    model.declare([record], replace(ref, voltage_rms_v=2.83))
    w.results.refresh()
    assert sum(m.voltage_rms_v == 2.83 for m in model.metadata.values()) == 1
    assert not model.confirmation(w.session.project).compatible and w.session.modified
    assert model.current.acoustic and model.current.acoustic.total
    assert not model.current.acoustic.total.absolute


def test_validation_entry_and_import(tmp_path: Path) -> None:
    p = validation_project(["--low-mh", "1.2", "--high-uf", "8.2", "--invert-tweeter"])
    session = ProjectSession(p)
    assert not session.modified and not calculate(p, None, {}).electrical
    for d in p.drivers:
        for group, name, data in [
            (Group.IMPEDANCE, "load.zma", "20 6 0\n20000 8 20"),
            (Group.HORIZONTAL, "response_0.frd", "20 80 0\n20000 90 -45"),
        ]:
            path = tmp_path / name
            path.write_text(data)
            session.import_measurements(
                ImportPlan(session.measurement_target(d.driver_id), group, [path])
            )
    result = calculate(session.project, (H, 0), {})
    assert result.electrical and result.acoustic and not result.acoustic.total
    assert len(result.acoustic.individuals) == 2
    assert not ProjectSession().project.drivers


def test_coverage_consent_and_missing_phase() -> None:
    p, _ = crossover(2)
    d = p.drivers[0]
    for phase in (None, [0, 0]):
        m = ImpedanceMeasurement([100, 10000], [6, 6], phase)
        updated = p.update_driver(
            replace(d, definition=replace(d.definition, impedance_measurement=m))
        )
        result = calculate(updated, (H, 0), {})
        assert not result.electrical
        if phase is None:
            assert "phase" in result.problem
        else:
            assert result.reduction == (100, 10000)
            reduced = calculate(updated, (H, 0), {}, reduce_range=True)
            assert reduced.electrical
            np.testing.assert_array_equal(
                reduced.electrical.frequency_hz[[0, -1]], [100, 10000]
            )


def test_nonfinite_and_extrema(qtbot: QtBot, tmp_path: Path) -> None:
    path = str(tmp_path / "prefs.ini")

    def pair() -> tuple[ResultDiagram, ResultDiagram]:
        a = ResultDiagram("Z", "Ω", (0, 40, 5))
        b = ResultDiagram("Z", "Ω", (0, 40, 5))
        qtbot.addWidget(a)
        qtbot.addWidget(b)
        link_extrema(
            a.inspection, b.inspection, QSettings(path, QSettings.Format.IniFormat)
        )
        return a, b

    z, b = pair()
    info = z.inspection
    assert info.extrema.isChecked()
    f = np.array([20.0, 100.0, 200.0, 300.0])
    values = np.array([4.0, 4.0, np.inf, 5.0])
    phase = np.array([20.0, 10.0, np.nan, -20.0])
    z.display([Curve("System", f, values, phase)], "Ω")
    info.extrema.trigger()
    assert not b.inspection.extrema.isChecked()
    assert not pair()[0].inspection.extrema.isChecked()
    info.extrema.trigger()
    assert b.inspection.extrema.isChecked() and pair()[0].inspection.extrema.isChecked()
    z.resize(500, 300)
    z.show()
    z.grab()
    minimum, maximum = info.overlay.labels
    assert (
        minimum[0] == f"Min: {number(4)} Ω\n{frequency(20)}" and minimum[2] is not None
    )
    assert (
        maximum[0] == f"Max: ∞ Ω\n{frequency(200)}\nOutside view" and maximum[2] is None
    )
    assert z.state == z.defaults
    z.toggle_phase(True)
    info.cursor.setChecked(True)
    info.inspect(np.log10(200.0), 5.0)
    assert "∞ Ω" in info.overlay.text and "°" not in info.overlay.text
    info.inspect(3.0, 5.0)
    assert info.overlay.hz == 1000 and info.overlay.dot is None
    assert "Ω" not in info.overlay.text
    z.apply_view(DiagramView((10, 20), impedance=True))
    z.grab()
    assert z.empty.text() == "Outside view"
    assert all(pos is None for _, _, pos in info.overlay.labels)
    assert frequency(20) in info.overlay.labels[0][0] and np.isinf(values[2])
    z.display([], "Ω")
    assert z.empty.text() == "No data" and not info.overlay.extrema


def test_measured_samples(window: MainWindow) -> None:
    w = window
    w.drivers_button.click()
    w.drivers.list.setCurrentRow(0)
    area = w.drivers.measurements
    for diagram in (area.impedance, area.response):
        info = diagram.inspection
        info.cursor.setChecked(True)
        info.inspect(3.0, 8 if diagram.state.impedance else 90.0)
        assert "Hz" in info.overlay.text
    z = area.impedance
    z.inspection.extrema.setChecked(True)
    m = w.session.project.drivers[0].definition.impedance_measurement
    assert m
    for label, index in zip(
        z.inspection.overlay.extrema,
        (np.argmin(m.magnitude_ohm), np.argmax(m.magnitude_ohm)),
        strict=True,
    ):
        assert label[1:3] == (m.frequency_hz[index], m.magnitude_ohm[index])
    assert not w.session.modified


def test_mouse_move_and_silent_samples(qtbot: QtBot) -> None:
    from PySide6.QtCore import QEvent, QPointF, Qt
    from PySide6.QtGui import QMouseEvent

    d = ResultDiagram("SPL", "dB SPL", (60, 110, 5))
    qtbot.addWidget(d)
    d.resize(580, 310)
    d.apply_theme(DARK)
    f = np.array([100.0, 500.0, 1000.0, 2000.0, 5000.0])
    level = np.array([85.0, 80.0, -np.inf, 80.0, 85.0])
    phase = np.array([179.0, -179.0, np.nan, 20.0, 30.0])
    d.display([Curve("Total", f, level, phase, total=True)], "dB SPL")
    d.show()
    d.toggle_phase(True)
    info = d.inspection
    info.cursor.setChecked(True)
    QApplication.processEvents()
    point = d.plot.mapFromScene(d.view.mapViewToScene(QPointF(3, 80)))
    # Deliver a viewport event independently of the offscreen global cursor
    # position and window stacking left by earlier tests.
    viewport = d.plot.viewport()
    event = QMouseEvent(
        QEvent.Type.MouseMove,
        QPointF(point),
        QPointF(viewport.mapToGlobal(point)),
        Qt.MouseButton.NoButton,
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )
    QApplication.sendEvent(viewport, event)
    assert "−∞" in info.overlay.text and "°" not in info.overlay.text
    left, right = d.layers[0]
    assert np.isnan(left.getData()[1][2]) and right is None
    from loudspeakerstudio.ui.result_plots import TraceDiagram

    dedicated = TraceDiagram("Acoustic Phase", "°", (-180, 180, 45))
    qtbot.addWidget(dedicated)
    dedicated.display(d.curves, "", "°")
    right = dedicated.traces[0]
    np.testing.assert_array_equal(
        right.opts["connect"], [False, False, False, True, False]
    )
    assert np.isneginf(level[2]) and np.isnan(phase[2])
    assert not d.grab().isNull()
    info.cursor.trigger()
    assert info.overlay.hz is None


def test_invalid_circuit_and_missing_assignment() -> None:
    from loudspeakerstudio.models import DriverElement, Project
    from loudspeakerstudio.ui.results import feedback

    p, _ = crossover(2)
    v = p.active_version
    assert feedback(calculate(Project(), None, {})) == "Empty circuit"
    for assigned in (False, True):
        parts = [
            replace(c, driver_id=None)
            if not assigned and isinstance(c, DriverElement)
            else replace(c, positive_node_id=None)
            if assigned
            else c
            for c in v.circuit.components
        ]
        updated = p.set_circuit(v.version_id, replace(v.circuit, components=parts))
        result = calculate(updated, (H, 0), {})
        assert not result.electrical and not result.acoustic
        assert ("open terminals" if assigned else "Assign a driver") in feedback(result)
        assert str(v.version_id) not in feedback(result)


def test_ordinary_import_automatic_sum(tmp_path: Path) -> None:
    """No measurement settings needed for conventional compatible recordings."""
    session = ProjectSession(validation_project(["--volts", "8"]))
    for d in session.project.drivers:
        for group, name, data in [
            (Group.IMPEDANCE, "load.zma", "20 6 0\n20000 8 20"),
            (Group.HORIZONTAL, "response_0.frd", "20 80 170\n20000 80 -170"),
            (Group.HORIZONTAL, "response_30.frd", "20 75 0\n20000 75 -45"),
        ]:
            path = tmp_path / name
            path.write_text(data)
            session.import_measurements(
                ImportPlan(session.measurement_target(d.driver_id), group, [path])
            )
    p = session.project
    model = WorkspaceSimulation()
    initial = model.refresh(p)
    assert initial.electrical and initial.acoustic and initial.acoustic.total
    assert not model.confirmed
    model.confirm(p, Confirmation(compatible=True))
    for project, angle in [
        (p, 0),
        (p, 30),
        (p.duplicate_version(p.active_version.version_id), 0),
    ]:
        model.direction = (H, angle)
        result = model.refresh(project)
        a = result.acoustic
        assert result.electrical and a and a.total and not a.total.absolute
        assert a.total.pressure_pa is None and not model.metadata
        assert {"assumed_amplitude", "assumed_excitation", "assumed_timing"} <= {
            d.code for d in a.diagnostics
        }
        for key, response in a.individuals.items():
            assert "shortest_arc_assumed" in response.issues
            transfer = result.electrical.drivers[key]
            np.testing.assert_allclose(
                response.level_db,
                (75 if angle else 80) + transfer.magnitude_db,
                rtol=0,
                atol=1e-12,
            )
    driver = p.drivers[0]
    path = tmp_path / "response_0.frd"
    path.write_text("20 91 0\n20000 88 0")
    plan = ImportPlan(
        session.measurement_target(driver.driver_id), Group.HORIZONTAL, [path]
    )
    plan.replace_existing(0, True)
    session.import_measurements(plan)
    replaced = model.refresh(session.project)
    assert replaced.electrical and replaced.acoustic and replaced.acoustic.total
    assert not model.confirmation(session.project).compatible
    model.direction = (H, 30)
    unchanged = model.refresh(session.project)
    assert unchanged.acoustic and unchanged.acoustic.total


def test_project_confirmation_cannot_override_conflicting_drives(
    window: MainWindow,
) -> None:
    p = window.session.project
    model = window.results.model
    a, b = [d.definition.acoustic_measurements[0] for d in p.drivers]
    for m, volts in [(a, 1.0), (b, 2.0)]:
        model.declare(
            [m], AcousticReference(voltage_rms_v=volts, phase_mode="unwrapped")
        )
    model.confirm(p, Confirmation(compatible=True))
    result = model.refresh(p)
    assert result.acoustic and not result.acoustic.total
    assert "incompatible_excitation" in {d.code for d in result.acoustic.diagnostics}
    model.declare([a], CAL)
    model.confirm(p, Confirmation(compatible=True))
    mixed = model.refresh(p)
    assert mixed.acoustic and not mixed.acoustic.total
    assert "mixed_scales" in {d.code for d in mixed.acoustic.diagnostics}


def test_no_dialog_or_per_record_configuration(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    w = window

    assert not hasattr(w.results, "references")
    assert w.diagrams.response.unit.text() == "dB rel."
    assert w.diagrams.response.curves[-1].total
    assert not w.session.modified and not w.results.model.confirmed
    menu = w.results.angle_menus[H].button.menu()
    menu.aboutToShow.emit()
    next(a for a in menu.actions() if a.text() == "0°").trigger()
    w.session.duplicate_version()
    assert w.diagrams.response.curves[-1].total and not w.results.model.metadata


def test_optional_voltage_preserves_standard_relative_levels() -> None:
    p, parts = crossover(2)
    model = WorkspaceSimulation()
    model.refresh(p)
    model.declare(
        [d.definition.acoustic_measurements[0] for d in p.drivers],
        AcousticReference(
            calibration="relative", voltage_rms_v=1.0, phase_mode="unwrapped"
        ),
    )
    model.confirm(p, Confirmation(compatible=True))
    result = model.refresh(p)
    assert result.electrical and result.acoustic and result.acoustic.total
    assert not result.acoustic.total.absolute
    for i, part in enumerate(parts):
        key = part.component_id
        a = result.acoustic.individuals[key]
        assert a.reference.voltage_rms_v == 1 and a.pressure_pa is None
        np.testing.assert_allclose(
            a.level_db,
            88
            + i
            + 2 * np.log2(a.frequency_hz / 1000)
            + result.electrical.drivers[key].magnitude_db,
            atol=2e-13,
            rtol=0,
        )


def test_synchronized_grids_and_interpolation(window: MainWindow) -> None:
    a, z = window.diagrams.response, window.diagrams.impedance
    f = np.array([100.0, 400.0])
    level = np.array([80.0, 100.0])
    phase = np.array([-30.0, -120.0])
    a.display([Curve("Bass", f, level, phase)], "dB rel.")
    z.display(
        [
            Curve(
                "System",
                np.array([200.0, 800.0]),
                np.array([5.0, 9.0]),
                np.array([179.0, -179.0]),
            )
        ],
        "Ω",
    )
    z.apply_view(DiagramView((0, 20), impedance=True, frequency=(100, 1000)))
    a.toggle_phase(True)
    z.toggle_phase(True)
    QApplication.processEvents()
    ai, zi = a.inspection, z.inspection
    ai.cursor.trigger()
    assert zi.cursor.isChecked()
    x = np.log10(200.0)
    zi.inspect(x, 5.0)
    assert ai.overlay.hz == zi.overlay.hz == 200
    assert ai.overlay.dot and ai.overlay.dot[0] == pytest.approx(90, abs=1e-12)
    assert zi.overlay.dot and zi.overlay.dot[0] == 5
    assert not ai.overlay.text
    assert zi.overlay.text.splitlines() == [
        frequency(200),
        "System",
        f"{number(5)} Ω",
        f"{number(179)}°",
    ]
    assert ai.overlay.point(x, 90).x() != zi.overlay.point(x, 5).x()
    ai.inspect(np.log10(400.0), 99)
    assert ai.overlay.hz == zi.overlay.hz == 400
    assert (
        f"{number(100)} dB rel." in ai.overlay.text and "-120°" not in ai.overlay.text
    )
    assert "Ω" not in ai.overlay.text and ai.overlay.text.count("°") == 0
    assert (
        not zi.overlay.text and zi.overlay.dot and zi.overlay.dot[0] == pytest.approx(7)
    )
    zi.inspect(np.log10(400.0), 7)
    assert f"{number(7)} Ω" in zi.overlay.text and "°" not in zi.overlay.text
    ai.inspect(np.log10(150.0), 85)
    assert zi.overlay.hz == pytest.approx(150) and zi.overlay.dot is None
    assert "Ω" not in ai.overlay.text
    ai.inspect(np.log10(50.0), 85)
    assert zi.overlay.hz is None and "dB" not in ai.overlay.text
    z.display([], "Ω")
    ai.inspect(x, 90)
    assert "Ω" not in ai.overlay.text and zi.overlay.dot is None
    a.toggle_phase(False)
    ai.inspect(x, 90)
    assert "°" not in ai.overlay.text
    zi.cursor.trigger()
    assert not ai.cursor.isChecked() and ai.overlay.hz is zi.overlay.hz is None
    np.testing.assert_array_equal(level, [80.0, 100.0])
    np.testing.assert_array_equal(phase, [-30.0, -120.0])


def test_cursor_prefers_visible_curve_and_retains_selection(window: MainWindow) -> None:
    confirm(window)
    a, z = window.diagrams.response, window.diagrams.impedance
    ai, zi = a.inspection, z.inspection
    zi.cursor.trigger()
    zi.inspect(3, 8)
    assert "System" in zi.overlay.text and "Sum" not in zi.overlay.text
    assert ai.overlay.dot and ai.overlay.dot[1] == a.curves[-1].color(a.theme)
    first = a.curves[0]
    i = 400
    x = np.log10(first.hz[i])
    ai.inspect(x, float(first.magnitude[i]))
    assert first.name.split(" · ")[0] in ai.overlay.text
    assert ai.overlay.dot and ai.overlay.dot[1] == first.color(a.theme)
    ai.clear()
    zi.inspect(x, 8)
    assert first.name not in zi.overlay.text and "System" in zi.overlay.text
    assert ai.overlay.dot and ai.overlay.dot[1] == first.color(a.theme)
    menu = window.results.legend.menu()
    menu.aboutToShow.emit()
    next(a for a in menu.actions() if a.isCheckable()).trigger()
    zi.inspect(x, 8)
    assert first.name not in zi.overlay.text and "Sum" not in zi.overlay.text
    assert ai.overlay.dot and ai.overlay.dot[1] == a.curves[-1].color(a.theme)
    a.display([a.curves[0]], "dB SPL")
    zi.inspect(x, 8)
    assert a.curves[0].name not in zi.overlay.text
    assert ai.overlay.dot and ai.overlay.dot[1] == a.curves[0].color(a.theme)
    a.display([], "dB SPL")
    zi.inspect(x, 8)
    assert "dB" not in zi.overlay.text and ai.overlay.dot is None


def test_angle_inspection(window: MainWindow) -> None:
    window.drivers_button.click()
    window.drivers.list.setCurrentRow(0)
    area = window.drivers.measurements
    ai, zi = area.response.inspection, area.impedance.inspection
    zi.cursor.trigger()
    zi.inspect(3, 6)
    assert zi.overlay.text.startswith(f"{frequency(1000)}\nDriver\n")
    assert "0°" not in zi.overlay.text.splitlines()
    assert ai.overlay.dot and ai.overlay.dot[1] == ai.series[0].color
    ai.inspect(3, 87)
    assert ai.overlay.text.startswith(f"{frequency(1000)}\n30°\n")
    selected = ai.overlay.dot
    zi.inspect(3, 6)
    assert zi.overlay.text.startswith(f"{frequency(1000)}\nDriver\n")
    assert selected is not None and ai.overlay.dot == selected and not ai.overlay.text
    assert not window.diagrams.impedance.inspection.cursor.isChecked()


@pytest.mark.parametrize("drivers", [True, False])
def test_analysis_layout_and_state(
    window: MainWindow, drivers: bool, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    confirm(window)
    window.session.save(tmp_path / "confirmed.lss")
    window.drivers_button.click()
    window.drivers.list.setCurrentRow(0)
    QApplication.processEvents()
    if not drivers:
        window.workspace.click()
    measurements = window.drivers.measurements
    area = measurements if drivers else window.diagrams
    a, z = area.response, area.impedance

    def layout() -> tuple[object, ...]:
        QApplication.processEvents()
        return (
            a.geometry(),
            z.geometry(),
            a.plot.geometry(),
            z.plot.geometry(),
            a.state,
            z.state,
            window.splitter.sizes(),
            measurements.splitter.sizes(),
        )

    layout()
    initial = layout()
    current = window.results.model.current
    with monkeypatch.context() as guard:
        guard.setattr(
            "loudspeakerstudio.application.simulation.calculate",
            lambda *args, **kwargs: pytest.fail("unexpected simulation"),
        )
        z.inspection.cursor.setChecked(True)
        z.inspection.extrema.setChecked(True)
        assert layout() == initial
        overlay = z.inspection.overlay
        for x in z.state.log_frequency:
            for y in z.state.magnitude:
                z.inspection.inspect(x, y)
                z.grab()
                assert overlay.text and not overlay.panel.isEmpty()
                assert overlay.rect().contains(overlay.panel.toAlignedRect())
                assert len(overlay.labels) == 2
                assert all(
                    overlay.rect().contains(box.toAlignedRect())
                    for _, box, _ in overlay.labels
                )
        assert layout() == initial
        z.inspection.extrema.setChecked(False)
        assert z.inspection.cursor.isChecked() and layout() == initial
        a.inspection.cursor.trigger()
        assert layout() == initial
        assert window.results.model.current is current and not window.session.modified


def test_extrema_projection_coincident_and_outside(qtbot: QtBot) -> None:
    z = ResultDiagram("Z", "Ω", (0, 40, 5))
    qtbot.addWidget(z)
    z.resize(550, 340)
    z.show()
    f = np.array([20.0, 100.0, 1000.0])
    z.display([Curve("System", f, np.full(3, 8.0), np.zeros(3))], "Ω")
    z.inspection.extrema.setChecked(True)
    z.inspection.cursor.trigger()
    overlay = z.inspection.overlay
    for width in (550, 710):
        z.resize(width, 340)
        QApplication.processEvents()
        z.inspection.inspect(3, 14)
        z.grab()
        minimum, maximum = overlay.labels
        assert minimum[2] == maximum[2] == overlay.point(np.log10(20.0), 8.0)
        assert not minimum[1].intersects(maximum[1])
        assert all(not overlay.panel.intersects(box) for _, box, _ in overlay.labels)
    z.display([Curve("System", f, np.array([4.0, 7.0, 35.0]), np.zeros(3))], "Ω")
    z.apply_view(DiagramView((0, 20), impedance=True, frequency=(50, 2000)))
    z.grab()
    minimum, maximum = overlay.labels
    assert (
        f"{number(4)} Ω\n{frequency(20)}" in minimum[0]
        and f"{number(35)} Ω\n{frequency(1000)}" in maximum[0]
    )
    assert all(
        "Outside view" in label and pos is None for label, _, pos in overlay.labels
    )
    z.reset()
    z.grab()
    assert overlay.labels[1][2] == overlay.point(3.0, 35.0)
    assert all("Outside view" not in label for label, _, _ in overlay.labels)


@pytest.mark.parametrize(
    ("hz", "de", "us"),
    [
        (35.83, "35,8", "35.8"),
        (353.01, "353,0", "353.0"),
        (999.84, "999,8", "999.8"),
        (999.99, "1.000,0", "1,000.0"),
        (1000.0, "1.000,0", "1,000.0"),
        (1000.06, "1.000,1", "1,000.1"),
        (1486.88, "1.486,9", "1,486.9"),
        (10000.0, "10.000,0", "10,000.0"),
        (20000.0, "20.000,0", "20,000.0"),
    ],
)
def test_local_frequency(hz: float, de: str, us: str) -> None:
    assert frequency(hz, QLocale("de_DE")) == de + " Hz"
    assert frequency(hz, QLocale("en_US")) == us + " Hz"


def test_display_rounding_keeps_cursor_precision(window: MainWindow) -> None:
    a, z = window.diagrams.response, window.diagrams.impedance
    f = np.array([100.0, 1486.88, 2000.0])
    z.display([Curve("Z", f, np.array([8.0, 3.0, 7.0]), np.zeros(3))], "Ω")
    a.display([Curve("Bass", f[::2], np.array([80.0, 100.0]), np.zeros(2))], "dB rel.")
    zi = z.inspection
    zi.cursor.setChecked(True)
    zi.extrema.setChecked(True)
    zi.inspect(np.log10(1486.88), 3.0)
    z.grab()
    assert (
        zi.overlay.hz == a.inspection.overlay.hz == zi.overlay.extrema[0][1] == 1486.88
    )
    expected = 80 + 20 * np.log(1486.88 / 100) / np.log(20)
    assert a.inspection.overlay.dot
    assert a.inspection.overlay.dot[0] == pytest.approx(expected, abs=1e-12)
    reading = a.inspection.series[0].read(1486.88, False)
    assert (
        reading
        and not reading.exact
        and reading.magnitude == a.inspection.overlay.dot[0]
    )
    assert "≈" not in zi.overlay.text
    for text in (zi.overlay.text, zi.overlay.labels[0][0], z.unit.toolTip()):
        assert frequency(1486.88) in text and "kHz" not in text
    assert not window.session.modified


def test_labels_clear_segments_and_follow_phase(qtbot: QtBot) -> None:
    from PySide6.QtCore import QPointF

    z = ResultDiagram("Z", "Ω", (0, 40, 5))
    qtbot.addWidget(z)
    z.resize(620, 380)
    z.show()
    f = np.array([20.0, 100.0, 200.0, 2000.0, 20000.0])
    values = np.array([12.0, 6.0, 12.0, 24.0, 16.0])
    phase = np.full(5, -90.0)
    z.display([Curve("System", f, values, phase)], "Ω")
    z.inspection.extrema.setChecked(True)
    QApplication.processEvents()
    z.grab()
    overlay = z.inspection.overlay
    for _, box, point in overlay.labels:
        assert point and not box.isEmpty()
        assert box.bottom() < point.y() - 5
    # A centered label immediately above the minimum would cover
    # the rising segment. Verify that placement cleared that segment.
    minimum = overlay.labels[0][1]
    x = np.log10(130.0)
    y = np.interp(x, np.log10(f), values)
    assert not minimum.contains(overlay.point(x, y))
    z.toggle_phase(True)
    for width in (620, 440):
        z.resize(width, 380)
        QApplication.processEvents()
        z.grab()
        old = [box for _, box, _ in overlay.labels]
        for box in old:
            assert not box.isEmpty()
            for hz in np.geomspace(20, 20000, 600):
                x = np.log10(hz)
                y = np.interp(x, np.log10(f), values)
                assert not box.adjusted(-2, -2, 2, 2).contains(overlay.point(x, y))
                pos = z.plot.mapFromScene(z.phase_view.mapViewToScene(QPointF(x, -90)))
                assert not box.adjusted(-2, -2, 2, 2).contains(QPointF(pos))
        z.inspection.cursor.setChecked(True)
        z.inspection.inspect(3, 8)
        z.grab()
        assert [box for _, box, _ in overlay.labels] == old
        assert overlay.text and not overlay.panel.isEmpty()
    z.apply_view(DiagramView((0, 40), impedance=True, frequency=(300.0, 1500.0)))
    z.grab()
    for label, box, point in overlay.labels:
        assert point is None and "Outside view" in label
        assert box.top() == overlay.point(np.log10(300.0), 40.0).y() + 2
    z.reset()
    z.grab()
    assert all(point is not None for _, _, point in overlay.labels)


def test_no_clear_area_keeps_extrema_accessible(qtbot: QtBot) -> None:
    z = ResultDiagram("Z", "Ω", (0, 40, 5))
    qtbot.addWidget(z)
    z.resize(300, 160)
    z.show()
    f = np.geomspace(20, 20000, 200)
    z.display([Curve("Z", f, np.tile([0.0, 40.0], 100), np.zeros(200))], "Ω")
    z.inspection.extrema.setChecked(True)
    z.grab()
    assert len(z.inspection.overlay.labels) == 2
    for text, box, point in z.inspection.overlay.labels:
        assert point is not None and box.isEmpty()
        assert text.replace("\n", " · ") in z.unit.toolTip()
    assert z.unit.accessibleDescription() == z.unit.toolTip()
    z.inspection.extrema.setChecked(False)
    assert not z.unit.toolTip()


@pytest.mark.parametrize(
    ("region", "decimal", "group"), [("de_DE", ",", "."), ("en_US", ".", ",")]
)
@pytest.mark.parametrize("unit", ["dB SPL", "dB rel."])
def test_regional_readout_and_sample_transition(
    window: MainWindow,
    monkeypatch: pytest.MonkeyPatch,
    region: str,
    decimal: str,
    group: str,
    unit: str,
) -> None:

    monkeypatch.setattr(QLocale, "system", lambda: QLocale(region))
    a, z = window.diagrams.response, window.diagrams.impedance
    f = np.array([342.0, 1486.88, 3000.0])
    level = np.array([62.82, 62.82, 62.82])
    phase = np.full(3, -45.6789)
    a.display([Curve("Total", f, level, phase, total=True)], unit)
    z.display(
        [Curve("System", f, np.array([3.27, 5.86, 3.27]), np.full(3, 1234.0))], "Ω"
    )
    a.toggle_phase(True)
    z.toggle_phase(True)
    ai, zi = a.inspection, z.inspection
    ai.cursor.setChecked(True)
    zi.extrema.setChecked(True)
    QApplication.processEvents()
    sizes = []
    for hz, exact in ((1486.88, True), (1486.89, False)):
        ai.inspect(np.log10(hz), 65)
        a.grab()
        assert ai.overlay.hz is not None
        reading = ai.series[0].read(ai.overlay.hz, True)
        assert reading and reading.exact is exact
        assert reading.magnitude == pytest.approx(62.82, abs=1e-12)
        assert reading.phase is None
        assert a.curves[0].phase[1] == pytest.approx(-45.6789, abs=1e-12)
        assert ai.overlay.text.splitlines() == [
            f"1{group}486{decimal}9 Hz",
            "Total",
            f"62{decimal}82 {unit}",
        ]
        assert not ai.overlay.panel.isEmpty()
        sizes.append(ai.overlay.panel.size())
        zi.inspect(np.log10(hz), 5)
        assert zi.overlay.text.splitlines() == [
            f"1{group}486{decimal}9 Hz",
            "System",
            f"5{decimal}86 Ω",
            f"1{group}234{decimal}00°",
        ]
    assert sizes[0] == sizes[1]
    z.grab()
    minimum, maximum = zi.overlay.labels
    assert minimum[0] == f"Min: 3{decimal}27 Ω\n342{decimal}0 Hz"
    assert maximum[0] == f"Max: 5{decimal}86 Ω\n1{group}486{decimal}9 Hz"
    assert maximum[2] == zi.overlay.point(np.log10(1486.88), 5.86)
    assert number(1234.5) == f"1{group}234{decimal}50"
    assert number(90) == f"90{decimal}00"
    assert number(90, significant=4) == "90"
    assert not window.session.modified


def test_analysis_special_numbers() -> None:
    assert number(np.nan) == "—"
    assert number(np.inf) == "∞"
    assert number(-np.inf) == "−∞"
    assert number(np.nan, significant=4) == "—"


@pytest.mark.parametrize(
    ("data", "problem"),
    [
        ("20 80 170\n20000 90 -170", None),
        ("20 80 0\n20000 90 180", "undefined_phase"),
        ("20 80\n20000 90", "missing_phase"),
    ],
)
def test_imported_phase_assumptions(
    qtbot: QtBot,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    data: str,
    problem: str | None,
) -> None:
    session = ProjectSession(validation_project([]))
    for driver in session.project.drivers:
        for group, name, source in (
            (Group.IMPEDANCE, "load.zma", "20 6 0\n20000 8 20"),
            (Group.HORIZONTAL, "response_0.frd", data),
        ):
            path = tmp_path / name
            path.write_text(source)
            target = session.measurement_target(driver.driver_id)
            session.import_measurements(ImportPlan(target, group, [path]))
    project = session.project
    w = MainWindow(ProjectSession(project))
    qtbot.addWidget(w, before_close_func=lambda _: w.session.new_project())
    model = w.results.model
    result = model.current
    assert result.electrical and result.acoustic and not model.metadata
    assert not model.confirmation(project).compatible
    assert w.session.project is project and not w.session.modified
    assert not hasattr(w.results, "references")
    if problem:
        assert result.acoustic.total is None
        assert problem in {d.code for d in result.acoustic.diagnostics}
    else:
        assert result.acoustic.total and not result.acoustic.total.absolute
        assert w.diagrams.response.unit.text() == "dB rel."
        for response in result.acoustic.individuals.values():
            assert "shortest_arc_assumed" in response.issues
