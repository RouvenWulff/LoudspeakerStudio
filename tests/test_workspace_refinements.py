"""Simultaneous coherent sweeps, phase separation and local split preferences."""

import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal
from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QGridLayout, QMenu
from pytestqt.qtbot import QtBot
from test_active_network import H, V, measured, project, speaker
from test_component_properties import show
from test_native_corrections import settle
from test_network import A, B, circuit, r, source
from test_wiring import drawing, routed_network

from loudspeakerstudio import models as m
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import AcousticReference, elements
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.preferences import Side

pytestmark = pytest.mark.usefixtures("six_diagrams")

SWEEPS = {H: (-30, 0, 15, 30), V: (-30, -10, 0, 25)}


def sweep(*, gaps: bool = False) -> ProjectSession:
    """One direct load and one behind a series resistor. No angle symmetry."""
    # H and V share the on-axis measurement. Off axis the planes differ.
    drivers = []
    for i in range(3):
        d = measured(f"D{i}")
        records = []
        for plane, angles in SWEEPS.items():
            for angle in angles:
                level = 80 + angle / 10 + (2 if plane == V and angle != 0 else 0)
                phase = 0 if i == 0 else 90 + angle
                records.append(
                    m.AcousticMeasurement(
                        [20, 20000],
                        [level, level],
                        [phase, phase],
                        plane=plane,
                        angle_deg=angle,
                    )
                )
        if gaps:
            if i == 0:
                records.append(
                    m.AcousticMeasurement(
                        [20, 20000], [70, 70], [0, 0], plane=H, angle_deg=75
                    )
                )
            records.extend(
                [
                    m.AcousticMeasurement(
                        [100, 10000], [65, 65], [0, 0], plane=H, angle_deg=60
                    ),
                    m.AcousticMeasurement(
                        [20, 20000],
                        [65, 65],
                        None if i else [0, 0],
                        plane=H,
                        angle_deg=-75,
                    ),
                ]
            )
        drivers.append(
            replace(d, definition=replace(d.definition, acoustic_measurements=records))
        )
    spare = measured("D3", V, 89, low=300)
    net = circuit(
        source(),
        r("R", 8, A, B),
        replace(speaker(drivers[0]), positive_node_id=A),
        speaker(drivers[1]),
        m.DriverElement(reference="D3", driver_id=spare.driver_id),
    )
    return ProjectSession(project(net, *drivers, spare))


def check_sweep(w: MainWindow, gain: float) -> None:
    for side, angles in SWEEPS.items():
        panel = w.results.angular_panels[side]
        assert [c.angle for c in panel.curves] == list(angles)
        assert len(panel.traces) == len(angles)
        for angle, curve, item in zip(angles, panel.curves, panel.traces, strict=True):
            level = 80 + angle / 10 + (2 if side == V and angle != 0 else 0)
            ratio = 1 + gain * np.exp(1j * np.deg2rad(90 + angle))
            assert_allclose(
                item.getData()[1], level + 20 * np.log10(abs(ratio)), atol=2e-12, rtol=0
            )
            assert_allclose(curve.phase, np.angle(ratio, deg=True), atol=2e-12, rtol=0)
            assert_allclose(item.getData()[0], np.log10(curve.hz), rtol=1e-14)
            assert (curve.hz[0], curve.hz[-1]) == (20, 20000)
            assert curve.total == (angle == 0)
            assert (
                item.opts["pen"].widthF()
                == (1.8 if angle == 0 else 1.2 if panel.theme == DARK else 1.3)
                * panel.devicePixelRatioF()
            )


@pytest.mark.parametrize("theme", [DARK, LIGHT])
def test_sweep_and_phase(qtbot: QtBot, theme: Theme) -> None:
    s = sweep()
    w = show(qtbot, s)
    for side in (H, V):
        w.results.preferences.set_side(side, Side.BOTH)
    w.apply_theme(theme)
    settle()
    d = w.diagrams
    layout = d.layout()
    assert isinstance(layout, QGridLayout)
    expected = [d.response, d.phase, d.impedance, d.power, d.horizontal, d.vertical]
    for index, panel in enumerate(expected):
        cell = layout.itemAtPosition(*divmod(index, 2))
        assert cell and cell.widget() is panel
    assert abs(d.response.width() - d.phase.width()) <= 1
    assert not hasattr(d.response, "phase_view") and not hasattr(d.response, "right")
    assert not hasattr(d.response.controls, "phase")
    assert all("Phase" not in a.text() for a in d.response.controls.menu.actions())
    assert all(right is None for left, right in d.response.layers)
    assert d.impedance.controls.phase.isEnabled()
    check_sweep(w, 0.5)
    assert len(d.phase.traces) == 3
    for curve, item, left, phase in zip(
        d.phase.curves,
        d.phase.traces,
        d.response.layers,
        [0, 90, np.degrees(np.arctan(0.5))],
        strict=True,
    ):
        assert_allclose(item.getData()[1], phase, rtol=0, atol=2e-12)
        assert (
            item.opts["pen"].color()
            == left[0].opts["pen"].color()
            == curve.color(theme)
        )
        assert item.opts["pen"].widthF() == left[0].opts["pen"].widthF()
    # Palette A separates the system sum from the protected 0° reference.
    system, on_axis = (
        ("#e8edf2", "#f0f3f6") if theme == DARK else ("#202832", "#202832")
    )
    assert d.phase.curves[-1].color(theme).name() == system
    for plane, menu in w.results.angle_menus.items():
        assert len({c.color(theme).name() for c in menu.available.values()}) == len(
            {abs(a) for a in SWEEPS[plane]}
        )
        assert menu.available[0].color(theme).name() == on_axis
    assert w.results.angle_menus[H].available[-30].color(
        theme
    ) == w.results.angle_menus[V].available[-30].color(theme)
    assert not s.modified


def test_refresh_all_directions(qtbot: QtBot) -> None:
    s = sweep()
    w = show(qtbot, s)
    for side in (H, V):
        w.results.preferences.set_side(side, Side.BOTH)
    resistor = s.project.active_version.circuit.components[1]
    a, b, loose = elements(s.project)
    s.edit_component(resistor.component_id, "resistance_ohm", "24")
    check_sweep(w, 0.25)
    s.set_component_polarity(b.component_id, m.Polarity.INVERTED)
    check_sweep(w, -0.25)
    assert a.driver_id
    s.assign_driver(loose.component_id, a.driver_id)
    check_sweep(w, -0.25)
    s.assign_driver(b.component_id, s.project.drivers[2].driver_id)
    check_sweep(w, -0.25)
    s.assign_driver(b.component_id, a.driver_id)
    assert not w.diagrams.horizontal.traces and not w.diagrams.vertical.traces
    assert len(w.diagrams.phase.traces) == 2 and not any(
        c.total for c in w.diagrams.phase.curves
    )
    assert b.driver_id
    s.assign_driver(b.component_id, b.driver_id)
    check_sweep(w, -0.25)


def test_independent_curve_controls_without_recalculation(qtbot: QtBot) -> None:
    s = sweep()
    w = show(qtbot, s)
    for side in (H, V):
        w.results.preferences.set_side(side, Side.BOTH)
    ctrl = w.results
    model = ctrl.model
    before = s.project, model.current, ctrl.angular
    with (
        patch(
            "loudspeakerstudio.application.simulation.solve_network",
            side_effect=AssertionError,
        ),
        patch(
            "loudspeakerstudio.application.simulation.coherent_sum",
            side_effect=AssertionError,
        ),
    ):
        for plane in [H, V]:
            menu = ctrl.angle_menus[plane].button.menu()
            menu.aboutToShow.emit()
            actions = {a.text(): a for a in menu.actions()}
            assert actions["0°"].isChecked()
            actions["0°"].trigger()
            assert len(ctrl.angular_panels[plane].traces) == 3
            if plane == H:
                assert len(w.diagrams.vertical.traces) == 4
            assert "Hide All" not in actions
            for action in actions.values():
                if action.isChecked() and action.text().endswith("°"):
                    action.trigger()
            assert not ctrl.angular_panels[plane].traces
            assert ctrl.angular_panels[plane].empty.text() == "Curves hidden"
            menu.aboutToShow.emit()
            assert [a.text() for a in menu.actions() if a.isChecked()] == ["Both"]
            next(a for a in menu.actions() if a.text() == "Show All").trigger()
            check_sweep(w, 0.5)
        phase = ctrl.phase_menu.button.menu()
        phase.aboutToShow.emit()
        phase_actions = [a for a in phase.actions() if a.isCheckable()]
        assert len(phase_actions) == 3 and all(a.isChecked() for a in phase_actions)
        phase_actions[0].trigger()
        phase_actions[-1].trigger()
        assert len(ctrl.phase.traces) == 1 and len(ctrl.spl.curves) == 3
        assert_array_equal(ctrl.phase.traces[0].getData()[1], ctrl.spl.curves[1].phase)
        w.apply_theme(LIGHT)
        w.resize(1310, 890)
        settle()
        assert not s.modified and s.project is before[0] and model.current is before[1]
        assert all(ctrl.angular[k] is v for k, v in before[2].items())


def test_angular_failures_and_scoped_range(qtbot: QtBot) -> None:
    s = sweep(gaps=True)
    w = show(qtbot, s)
    for side in (H, V):
        w.results.preferences.set_side(side, Side.BOTH)
    ctrl = w.results
    check_sweep(w, 0.5)
    menu = ctrl.angle_menus[H].button.menu()
    menu.aboutToShow.emit()
    diagnostics = [a.text() for a in menu.actions() if not a.isEnabled()]
    assert any("75°" in x and "Missing angle" in x for x in diagnostics)
    assert any("75°" in x and "Missing phase" in x for x in diagnostics)
    assert any("60°" in x and "range" in x for x in diagnostics)
    assert not ctrl.angle_menus[V].problems
    sub = next(a.menu() for a in menu.actions() if a.text() == "60° options")
    assert isinstance(sub, QMenu)
    sub.actions()[0].trigger()
    added = ctrl.angle_menus[H].available[60]
    assert (added.hz[0], added.hz[-1]) == (100, 10000)
    assert_allclose(added.magnitude, 65 + 20 * np.log10(1.5), rtol=0, atol=2e-12)
    assert set(ctrl.angle_menus[V].available) == set(SWEEPS[V])
    assert not ctrl.model.current.reduction


def test_independent_angular_metadata_and_conflict(qtbot: QtBot) -> None:
    s = sweep()
    w = show(qtbot, s)
    ctrl = w.results
    ctrl.preferences.set_side(H, Side.BOTH)
    before = ctrl.angular
    records = [
        next(
            rec
            for rec in d.definition.acoustic_measurements
            if (rec.plane, rec.angle_deg) == (H, 15)
        )
        for d in s.project.drivers[:2]
    ]
    for i, rec in enumerate(records):
        s.simulation.declare([rec], AcousticReference(voltage_rms_v=1 + i))
    assert set(ctrl.angle_menus[H].available) == {-30, 0, 30}
    invalid = ctrl.angular[H, 15].acoustic
    assert invalid and not invalid.total
    assert all(before[k] is ctrl.angular[k] for k in before if k != (H, 15))
    s.simulation.declare(
        records, AcousticReference(voltage_rms_v=2.83, calibration="absolute")
    )
    calibrated = ctrl.angular[H, 15].acoustic
    assert calibrated and calibrated.total and calibrated.total.absolute
    assert "SPL" in ctrl.angle_menus[H].available[15].name
    assert (
        w.diagrams.horizontal.unit.text() == "dB"
        and w.diagrams.vertical.unit.text() == "dB rel."
    )


def test_exact_cancellation_has_no_sum_phase(qtbot: QtBot) -> None:
    a, b = measured("D0"), measured("D1")
    net = circuit(
        source(),
        replace(speaker(a), positive_node_id=A),
        replace(speaker(b), positive_node_id=A, polarity=m.Polarity.INVERTED),
    )
    w = show(qtbot, ProjectSession(project(net, a, b)))
    assert np.isneginf(w.results.curves[None].magnitude).all()
    assert np.isnan(w.results.curves[None].phase).all()
    assert len(w.diagrams.phase.traces) == 2
    assert None not in w.results.phase_menu.available
    assert w.diagrams.horizontal.empty.text() == "−∞ dB"


def test_split_preferences_do_not_edit(qtbot: QtBot, tmp_path: Path) -> None:
    s, _ = routed_network(2)
    s.duplicate_version()
    path = tmp_path / "view.lss"
    s.save(path)
    w = show(qtbot, s)
    w.resize(1450, 980)
    settle()
    assert w.splitter.sizes()[0] / sum(w.splitter.sizes()) == pytest.approx(
        0.4, abs=0.002
    )
    v = w.crossover.canvas.view

    v.zoom(QPoint(90, 60), 1.6)
    v._pan(QPoint(-150, -35))
    before = (
        s.project,
        drawing(s),
        v.viewportTransform(),
        s.simulation.current,
        path.read_bytes(),
    )
    with (
        patch(
            "loudspeakerstudio.application.simulation.calculate",
            side_effect=AssertionError,
        ),
        patch(
            "loudspeakerstudio.application.simulation.coherent_sum",
            side_effect=AssertionError,
        ),
    ):
        w.splitter.moveSplitter(900, 1)
        w.crossover.splitter.moveSplitter(195, 1)
        sizes = w.splitter.sizes(), w.crossover.splitter.sizes()
        w.crossover.toggle.click()
        w.crossover.toggle.click()
        w.apply_theme(LIGHT)
        w.drivers_button.click()
        w.workspace.click()
        settle()
        assert (w.splitter.sizes(), w.crossover.splitter.sizes()) == sizes
        w.resize(w.minimumSize())
        settle()
        assert w.splitter.sizes()[0] < 500 and w.crossover.panel.height() < sizes[1][1]
        assert abs(w.diagrams.horizontal.width() - w.diagrams.vertical.width()) <= 1
        w.resize(1450, 980)
        settle()
        assert (w.splitter.sizes(), w.crossover.splitter.sizes()) == sizes
        assert (
            s.project is before[0]
            and drawing(s) == before[1]
            and v.viewportTransform() == before[2]
        )
        assert s.simulation.current is before[3]
    for version in s.project.crossover_versions.versions:
        s.activate_version(version.version_id)
        settle()
        assert (w.splitter.sizes(), w.crossover.splitter.sizes()) == sizes
    assert (
        v.viewportTransform() == before[2]
        and not s.modified
        and path.read_bytes() == before[4]
    )
    s.new_project()
    w.workspace.click()
    settle()
    assert (w.splitter.sizes(), w.crossover.splitter.sizes()) == sizes
    s.open_project(path)
    settle()
    assert (w.splitter.sizes(), w.crossover.splitter.sizes()) == sizes
    assert v.viewportTransform() == before[2] and not s.modified
    w._reset_layout()
    assert not w.files.settings.contains("workspace/crossover")
    assert not w.files.settings.contains("schematic/propertiesHeight")


@pytest.mark.parametrize(
    "bad", ["", "0 1", "-1 200", "400 2 300", "nan inf", "1 99999999999"]
)
def test_invalid_proportion_falls_back(qtbot: QtBot, bad: str) -> None:
    first = show(qtbot, ProjectSession())
    first.files.settings.setValue("workspace/crossover", bad)
    second = show(qtbot, ProjectSession())
    settle()
    sizes = second.splitter.sizes()
    assert sizes[0] / sum(sizes) == pytest.approx(0.40, abs=0.005)


def test_splitter_process_restarts(tmp_path: Path) -> None:
    """An isolated settings file is the only state shared by these Qt processes."""
    program = """
import sys
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication
from loudspeakerstudio.ui import project_actions
from loudspeakerstudio.ui.main_window import MainWindow

app=QApplication([])
path,stage=sys.argv[1:]
project_actions.QSettings=lambda *_:QSettings(path,QSettings.Format.IniFormat)
w=MainWindow()
w.resize(1450,980) if stage!="small" else w.resize(w.minimumSize())
w.show()
def settle():
    for _ in range(3):
        app.processEvents()
settle()
d=w.drivers
m=d.measurements.splitter
if stage=="write":
    d.moveSplitter(320,1)
    d.moveSplitter(800,2)
    m.moveSplitter(400,1)
elif stage=="small":
    w.resize(1450,980)
    settle()
assert d.sizes()==[320,474,644],d.sizes()
assert m.sizes()[0]==400,m.sizes()
w.workspace.click()
settle()
if stage=="write":
    w.splitter.moveSplitter(900,1)
    w.crossover.splitter.moveSplitter(195,1)
elif stage=="small":
    w.resize(w.minimumSize())
    settle()
    assert w.splitter.sizes()[0]<500
    w.resize(1450,980)
    settle()
assert w.splitter.sizes()==[900,544],w.splitter.sizes()
assert w.crossover.splitter.sizes()[0]==195,w.crossover.splitter.sizes()
w.crossover.toggle.click()
w.crossover.toggle.click()
settle()
assert w.crossover.splitter.sizes()[0]==195
w.resize(1580,980)
settle()
sizes=w.splitter.sizes()
assert abs(sizes[0]/sum(sizes)-900/1444)<0.002
assert not w.session.modified
assert w.close()
w.files.settings.sync()
"""
    for stage, scale in [("write", "1"), ("small", "2"), ("read", "1")]:
        subprocess.run(
            [sys.executable, "-I", "-c", program, str(tmp_path / "local.ini"), stage],
            check=True,
            cwd=tmp_path,
            timeout=45,
            env={
                **os.environ,
                "QT_QPA_PLATFORM": "offscreen",
                "QT_SCALE_FACTOR": scale,
            },
        )
