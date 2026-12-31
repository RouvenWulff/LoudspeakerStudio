"""Component endpoint presentation and Curves overlay controls."""

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QEvent, QSettings, Qt
from PySide6.QtGui import QAction
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu, QToolButton
from pytestqt.qtbot import QtBot
from test_component_properties import enter, show
from test_results_workspace import confirm
from test_wheel_frames import drain, wired
from test_wiring import routed_network

from loudspeakerstudio import models as m
from loudspeakerstudio.application.component_fields import component, tolerance_values
from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.ui.diagram_layout import Kind, Position, assignment
from loudspeakerstudio.ui.diagram_workspace import DiagramWorkspace
from loudspeakerstudio.ui.tolerance_menu import Options, add_tolerances


@pytest.mark.parametrize(
    ("part", "expected"),
    [
        (
            m.Inductor(reference="Lm", inductance_h=0.00033, tolerance_percent=5),
            ("0.3135", "0.3465", "mH"),
        ),
        (
            m.Capacitor(reference="C", capacitance_f=22e-6, tolerance_percent=10),
            ("19.8", "24.2", "µF"),
        ),
        (
            m.Resistor(reference="R", resistance_ohm=8, tolerance_percent=0),
            ("8", "8", "Ω"),
        ),
    ],
)
def test_engineering_endpoints(
    part: m.Resistor | m.Inductor | m.Capacitor, expected: tuple[str, str, str]
) -> None:
    assert tolerance_values(part) == expected


def test_endpoint_updates_and_switching(qtbot: QtBot) -> None:
    s = ProjectSession()
    uid = s.place_symbol(Tool.L, (10, 6))
    window = show(qtbot, s)
    left = window.crossover
    left.canvas.symbols[uid].setSelected(True)
    props = left.properties
    enter(props.nominal, "0.33")
    props.tolerance.activated.emit(props.tolerance.findText("±5%"))
    assert props.limits.isVisible()
    assert props.limits.text().replace(",", ".") == "0.3135 – 0.3465 mH"
    props.tolerance.activated.emit(0)
    assert not props.limits.isVisible()
    props.tolerance.activated.emit(props.tolerance.count() - 1)
    enter(props.custom, "0")
    assert props.limits.isVisible()
    assert props.limits.text().replace(",", ".") == "0.33 – 0.33 mH"
    before = left.splitter.sizes()
    left.toggle.click()
    assert not left.properties_area.isVisible()
    left.toggle.click()
    QApplication.processEvents()
    assert left.properties.isVisible()
    assert left.splitter.sizes() == before
    assert props.limits.text().replace(",", ".") == "0.33 – 0.33 mH"


def test_custom_tolerance_edits_use_properties_and_refresh_analysis(
    qtbot: QtBot,
) -> None:
    session, _ = routed_network(2)
    window = show(qtbot, session)
    confirm(window)
    left = window.crossover
    coil = next(
        p
        for p in session.project.active_version.circuit.components
        if isinstance(p, m.Inductor)
    )
    uid = coil.component_id
    left.canvas.symbols[uid].setSelected(True)
    props = left.properties
    assert props.tolerance.findText("±3%") >= 0
    props.tolerance.activated.emit(props.tolerance.findText("±5%"))
    before = component(session.project.active_version, uid)
    assert isinstance(before, m.Inductor) and before.tolerance_percent == 5
    window.diagrams.select(Position.TOP_LEFT, Kind.SENSITIVITY)
    plot = window.diagrams.plots[Position.TOP_LEFT]
    qtbot.waitUntil(lambda: not window.results.busy, timeout=10000)
    first = next(c for c in plot.curves if c.path == uid)
    assert first.emphasis
    nominal = window.results.model.current.acoustic
    props.tolerance.activated.emit(props.tolerance.count() - 1)
    enter(props.custom, "1,25", confirm=False)
    assert component(session.project.active_version, uid) == before
    props.finish()
    qtbot.waitUntil(lambda: not window.results.busy, timeout=10000)
    after = component(session.project.active_version, uid)
    assert isinstance(after, m.Inductor) and after.tolerance_percent == 1.25
    assert after.dcr_ohm == before.dcr_ohm
    assert window.results.model.current.acoustic is nominal
    second = next(c for c in plot.curves if c.path == uid)
    assert "±1.25%" in second.name and second.emphasis
    assert np.nanmax(second.magnitude) < np.nanmax(first.magnitude)
    enter(props.custom, "100")
    assert component(session.project.active_version, uid) == after
    left.canvas.view.clear_selection()
    qtbot.waitUntil(lambda: not any(c.emphasis for c in plot.curves))
    session.undo()
    assert component(session.project.active_version, uid) == before
    session.redo()
    assert component(session.project.active_version, uid) == after


def test_independent_toggles_and_conditional_settings(qtbot: QtBot) -> None:
    state = Options()

    def apply(options: Options) -> None:
        nonlocal state
        state = options

    menu = QMenu()
    qtbot.addWidget(menu)
    add_tolerances(menu, lambda: state, apply)
    switches = [a for a in menu.actions() if a.isCheckable()]
    assert [a.text() for a in switches] == [
        "Selected Component",
        "Monte Carlo",
        "Estimated Worst Case",
    ]
    assert not any(a.menu() for a in menu.actions())
    assert all(not a.isChecked() and a.toolTip() for a in switches)
    for switch in switches:
        switch.trigger()
    assert state == Options(selected=True, monte=True, worst=True)
    enabled = QMenu()
    qtbot.addWidget(enabled)
    add_tolerances(enabled, lambda: state, apply)
    settings = next(a.menu() for a in enabled.actions() if "1,000 samples" in a.text())
    assert isinstance(settings, QMenu)
    items = {a.text(): a for a in settings.actions()}
    assert [a.text() for a in items.values() if a.isChecked()] == [
        "1,000",
        "Uniform",
        "95%",
    ]
    assert all(label in items for label in ("100", "500", "1,000", "5,000", "10,000"))
    items["95%"].trigger()
    assert items["95%"].isChecked()
    for name in ("500", "Truncated normal", "Sample Min/Max"):
        items[name].trigger()
    assert [a.text() for a in items.values() if a.isChecked()] == [
        "500",
        "Truncated normal",
        "Sample Min/Max",
    ]
    assert state == Options(
        selected=True, monte=True, worst=True, samples=500, normal=True, display=100
    )
    for label, display in [("50%", 50), ("95%", 95), ("Individual curves", 0)]:
        items[label].trigger()
        assert state.display == display
    previous = state
    items["New sample"].trigger()
    assert state.seed != previous.seed
    assert state == replace(previous, seed=state.seed)
    switches[1].trigger()
    assert not state.monte and state.selected and state.worst


def test_legacy_choices_preserve_parameters_without_starting_search(
    tmp_path: Path,
) -> None:
    store = QSettings(str(tmp_path / "choices.ini"), QSettings.Format.IniFormat)
    key = "diagrams/tolerances/p/v"
    saved = Options(samples=5000, normal=True, display=50, seed=99)
    for shown, selected, monte in [
        (True, True, True),
        (True, False, True),
        (True, False, False),
        (False, True, False),
    ]:
        old = json.dumps(
            dict(
                shown=shown,
                selected=selected,
                monte=monte,
                fill=True,
                samples=5000,
                normal=True,
                display=50,
                seed=99,
            )
        )
        store.setValue(key, old)
        assert Options.load(store, key) == replace(
            saved, selected=shown and selected, monte=shown and not selected and monte
        )
        assert store.value(key) == old
    for invalid in (
        "[]",
        "{",
        '{"monte":1}',
        '{"worst":true,"samples":999}',
        '{"shown":"yes","monte":true}',
    ):
        store.setValue(key, invalid)
        assert Options.load(store, key) == Options()
    combined = replace(saved, selected=True, monte=True, worst=True)
    combined.save(store, key)
    assert Options.load(store, key) == combined
    assert set(json.loads(str(store.value(key)))) == {
        "selected",
        "worst",
        "monte",
        "samples",
        "seed",
        "display",
        "normal",
    }


def test_spl_curves_preserve_hidden_sum_and_refresh_settings(qtbot: QtBot) -> None:
    window = wired(qtbot)
    owner = window.results
    panel = owner.spl
    assert not panel.findChild(QToolButton, "tolerancePicker")
    control = owner.tolerances
    owner_menu = owner.legend.menu()
    uid = next(iter(window.crossover.canvas.view.selected()))
    window.session.edit_component(uid, "tolerance_percent", "5")
    control.configure(Options(samples=100))

    def commands() -> dict[str, QAction]:
        owner_menu.aboutToShow.emit()
        return {a.text(): a for a in owner_menu.actions()}

    commands()["Sum"].trigger()
    assert not any(c.total for c in panel.curves)
    owner_menu.popup(panel.mapToGlobal(panel.rect().center()))
    selected = next(a for a in owner_menu.actions() if a.text() == "Selected Component")
    owner_menu.setActiveAction(selected)
    QTest.keyClick(owner_menu, Qt.Key.Key_Return)
    drain(qtbot, window)
    assert control.options.selected
    reference = commands()["Sum"]
    assert reference.isChecked() and not reference.isEnabled()
    assert any(c.total for c in panel.curves)
    commands()["Monte Carlo"].trigger()
    drain(qtbot, window)
    assert control.options.monte and control.options.selected
    settings = commands()["Monte Carlo · 100 samples"].menu()
    assert isinstance(settings, QMenu)
    next(a for a in settings.actions() if a.text() == "50%").trigger()
    drain(qtbot, window)
    assert control.options.display == 50
    commands()["Monte Carlo"].trigger()
    commands()["Selected Component"].trigger()
    drain(qtbot, window)
    final = commands()
    assert final["Sum"].isEnabled() and not final["Sum"].isChecked()
    assert not any(c.total for c in panel.curves)
    assert "Monte Carlo · 100 samples" not in final
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert not owner_menu.findChildren(QMenu)


def test_old_analysis_assignment_keeps_position(qtbot: QtBot, tmp_path: Path) -> None:
    store = QSettings(str(tmp_path / "position.ini"), QSettings.Format.IniFormat)
    key = assignment(Position.TOP_LEFT)
    store.setValue(key, "sensitivity")
    workspace = DiagramWorkspace(store)
    qtbot.addWidget(workspace)
    plot = workspace.plots[Position.TOP_LEFT]
    assert plot.accessibleName() == "Tolerance Analysis"
    assert workspace.kinds[Position.TOP_LEFT] == Kind.SENSITIVITY
    assert store.value(key) == "sensitivity"
    assert not plot.findChild(QToolButton, "tolerancePicker")
