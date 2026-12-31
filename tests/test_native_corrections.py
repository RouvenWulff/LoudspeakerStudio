"""Offscreen acceptance checks through the actual editor, plots and project session."""

from dataclasses import replace
from math import ceil
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal
from PySide6.QtCore import QPoint, QPointF
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox
from pytestqt.qtbot import QtBot
from test_active_network import H, V, measured, project, speaker
from test_component_properties import show
from test_network import A, circuit, source
from test_wiring import drawing, pin, routed_network

from loudspeakerstudio import models as m
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import elements
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.preferences import Side
from loudspeakerstudio.ui.schematic_symbols import oriented_path

pytestmark = pytest.mark.usefixtures("six_diagrams")


def settle() -> None:
    for _ in range(3):
        QApplication.processEvents()


@pytest.mark.parametrize("theme", [DARK, LIGHT])
def test_phase_sum_angles_and_visibility(qtbot: QtBot, theme: Theme) -> None:
    drivers = []
    for i, phase in enumerate([0, 90]):
        d = measured(f"D{i}", phase=phase)
        records = [
            *d.definition.acoustic_measurements,
            m.AcousticMeasurement(
                [20, 20000], [60, 60], [phase, phase], plane=H, angle_deg=30
            ),
            m.AcousticMeasurement(
                [20, 20000], [70, 70], [-phase, -phase], plane=V, angle_deg=-15
            ),
        ]
        drivers.append(
            replace(d, definition=replace(d.definition, acoustic_measurements=records))
        )
    s = ProjectSession(
        project(
            circuit(
                source(), *(replace(speaker(d), positive_node_id=A) for d in drivers)
            ),
            *drivers,
        )
    )
    w = show(qtbot, s)
    w.results.preferences.set_side(V, Side.BOTH)
    w.apply_theme(theme)
    settle()
    ctrl = w.results
    model = ctrl.model
    result = model.current
    assert model.direction == (H, 0) and not model.confirmed and not model.metadata
    assert (
        result.acoustic and result.acoustic.total and not result.acoustic.total.absolute
    )
    assert {"assumed_timing", "assumed_amplitude", "assumed_excitation"} <= {
        x.code for x in result.acoustic.diagnostics
    }
    assert_allclose(
        result.acoustic.total.values, 10000 + 10000j, rtol=3e-12, atol=1e-12
    )
    qtbot.waitUntil(lambda: not ctrl.busy)
    plots = w.diagrams
    for panel, expected in [
        (plots.horizontal, 60 + 10 * np.log10(2)),
        (plots.vertical, 70 + 10 * np.log10(2)),
        (plots.phase, 45),
    ]:
        assert panel.traces
        # The physical forward axis now also appears on the vertical sweep.
        index = (
            [c.angle for c in panel.curves].index(-15)
            if panel is plots.vertical
            else -1
        )
        assert_allclose(
            panel.traces[index].getData()[0],
            np.log10(result.acoustic.total.frequency_hz),
            rtol=1e-14,
        )
        assert_allclose(panel.traces[index].getData()[1], expected, atol=2e-12, rtol=0)
        assert not panel.empty.isVisible()
    assert ctrl.snapshot is not None
    assert len({c.color(theme).name() for c in ctrl.spl.curves}) == 3
    assert (
        ctrl.curves[None].color(theme).lightness() > 200
        if theme == DARK
        else ctrl.curves[None].color(theme).lightness() < 60
    )
    assert (
        ctrl.spl.layers[-1][0].opts["pen"].widthF()
        > ctrl.spl.layers[0][0].opts["pen"].widthF()
    )
    ctrl._legend()
    items = ctrl.legend.menu().actions()
    divider = next(i for i, a in enumerate(items) if a.text() == "Component Tolerances")
    actions = [a for a in items[:divider] if a.isCheckable()]
    assert [a.isChecked() for a in actions] == [True] * 3 and actions[
        -1
    ].text() == "Sum"
    actions[0].trigger()
    assert ctrl.spl.curves[-1].total and len(ctrl.spl.curves) == 2
    actions[-1].trigger()
    assert len(ctrl.spl.curves) == 1 and len(plots.phase.traces) == 3
    assert result is model.current and not s.modified


@pytest.mark.parametrize("plane", [H, V])
def test_only_off_axis(qtbot: QtBot, plane: m.MeasurementPlane) -> None:
    d = measured("D", plane, 30)
    s = ProjectSession(
        project(circuit(source(), replace(speaker(d), positive_node_id=A)), d)
    )
    w = show(qtbot, s)
    assert w.results.model.direction is None
    assert w.results.spl.empty.text() == "Missing 0° data" and not w.results.curves
    assert not w.diagrams.phase.traces and w.diagrams.impedance.curves
    for side, panel in w.results.angular_panels.items():
        assert bool(panel.traces) == (side == plane)
        if side != plane:
            assert panel.empty.text() == "No angles measured"
    assert not s.modified


def test_missing_phase_is_actionable(qtbot: QtBot) -> None:
    d = measured("D", phase=None)
    w = show(
        qtbot,
        ProjectSession(
            project(circuit(source(), replace(speaker(d), positive_node_id=A)), d)
        ),
    )
    assert not w.results.curves.get(None)
    assert w.diagrams.phase.empty.text() == "Missing phase"
    assert w.diagrams.impedance.curves


def test_repeated_radiator_consent_and_tolerance_cache(
    qtbot: QtBot, tmp_path: Path
) -> None:
    s, _ = routed_network(2)
    a, b = elements(s.project)
    assert a.driver_id
    s.assign_driver(b.component_id, a.driver_id)
    w = show(qtbot, s)
    ctrl = w.results
    assert None not in ctrl.curves and len(ctrl.curves) == 2
    ctrl._legend()
    action = ctrl.legend.menu().actions()[-1]
    assert "separate radiators" in action.text() and not action.isChecked()
    action.trigger()
    assert None in ctrl.curves and not ctrl.model.confirmed
    assert list(ctrl.angle_menus[H].available) == [0]
    menu = ctrl.angle_menus[H].button.menu()
    menu.aboutToShow.emit()
    options = next(a.menu() for a in menu.actions() if a.text() == "15° options")
    assert isinstance(options, QMenu)
    options.actions()[-1].trigger()
    assert list(ctrl.angle_menus[H].available) == [0, 15]
    before = ctrl.model.current.acoustic
    uid = next(
        c.component_id
        for c in s.project.active_version.circuit.components
        if isinstance(c, m.Capacitor)
    )
    with patch(
        "loudspeakerstudio.application.simulation.coherent_sum",
        side_effect=AssertionError,
    ):
        s.edit_component(uid, "tolerance_percent", "5")
        assert ctrl.model.current.acoustic is before
    path = tmp_path / "repeated.lss"
    s.save(path)
    s.open_project(path)
    assert None in ctrl.curves and len(w.diagrams.horizontal.traces) == 2


@pytest.mark.parametrize(
    "rotation,first,second",
    [
        (0, (-19, -7), (19, -7)),
        (90, (7, -19), (7, 19)),
        (180, (19, 7), (-19, 7)),
        (270, (-7, 19), (-7, -19)),
    ],
)
@pytest.mark.parametrize("inverted", [False, True])
def test_upright_polarity(
    rotation: int, first: tuple[int, int], second: tuple[int, int], inverted: bool
) -> None:
    path = oriented_path(m.DriverElement, rotation, inverted)
    points = [
        path.elementAt(i) for i in range(path.elementCount() - 6, path.elementCount())
    ]
    lines = {
        (a.x, a.y, b.x, b.y) for a, b in zip(points[::2], points[1::2], strict=True)
    }
    for x, y in (first, second):
        assert (x - 3.5, y, x + 3.5, y) in lines
    x, y = second if inverted else first
    assert (x, y - 3.5, x, y + 3.5) in lines


def test_menu_and_properties_share_polarity(qtbot: QtBot, tmp_path: Path) -> None:
    s, _ = routed_network(2)
    s.save(tmp_path / "driver.lss")
    w = show(qtbot, s)
    v = w.crossover.canvas.view
    a, b = elements(s.project)
    uid = a.component_id
    item = v.canvas.symbols[uid]
    initial = item.path()
    name = item.value
    item.setSelected(True)
    layout = drawing(s)
    before = s.simulation.current
    v._menu(uid, QPoint(40, 40))
    fit, separator, *actions = v.menu.actions()
    assert fit.text() == "Zoom to Fit" and separator.isSeparator()
    assert [a.text() for a in actions] == [
        "Rotate",
        "Invert",
        "",
        "Delete",
        "",
        "Export Graphics…",
        "Export Bill of Materials…",
    ]
    assert not actions[1].isChecked() and actions[2].isSeparator()
    v.menu.close()
    actions[1].trigger()
    changed = s.simulation.current
    assert s.modified and w.crossover.properties.polarity.currentIndex() == 1
    assert drawing(s) == layout and elements(s.project) == (
        replace(a, polarity=m.Polarity.INVERTED),
        b,
    )
    assert (
        v.canvas.symbols[uid].value == name and v.canvas.symbols[uid].path() != initial
    )
    assert before.electrical and changed.electrical
    assert_array_equal(
        changed.electrical.input_impedance_ohm, before.electrical.input_impedance_ohm
    )
    assert before.acoustic and changed.acoustic and changed.acoustic.total
    assert_allclose(
        changed.acoustic.total.values,
        before.acoustic.individuals[b.component_id].values
        - before.acoustic.individuals[uid].values,
        rtol=3e-12,
        atol=1e-12,
    )
    v._menu(uid, QPoint(40, 40))
    assert v.menu.actions()[3].isChecked()
    v.menu.close()
    w.crossover.properties.polarity.activated.emit(0)
    assert v.canvas.symbols[uid].path() == initial
    s.set_component_polarity(uid, m.Polarity.INVERTED)
    s.transform_symbol(uid)
    assert (
        s.project.active_version.element_polarity(elements(s.project)[0])
        is m.Polarity.INVERTED
    )


def test_global_split_height_and_selection(qtbot: QtBot, tmp_path: Path) -> None:
    s, _ = routed_network(2)
    s.save(tmp_path / "sizing.lss")
    w = show(qtbot, s)
    c = w.crossover
    w.resize(1350, 1000)
    settle()
    initial = c.panel.height()
    assert initial == c.default_height() < 0.3 * c.splitter.height()
    current = s.simulation.current
    c.splitter.moveSplitter(c.splitter.height() - c.splitter.handleWidth() - 146, 1)
    settle()
    assert c.panel.height() == 146
    viewport = c.canvas.view.viewport().size()
    for symbol in c.canvas.symbols.values():
        symbol.setSelected(True)
        settle()
        assert c.panel.height() == 146 and c.canvas.view.viewport().size() == viewport
        c.canvas.view.clear_selection()
        settle()
        assert c.canvas.view.viewport().size() == viewport
    c.toggle.click()
    settle()
    assert c.panel.height() == c.toggle.height()
    c.toggle.click()
    settle()
    assert (
        c.panel.height() == 146 and s.simulation.current is current and not s.modified
    )
    second = show(qtbot, ProjectSession())
    settle()
    assert second.crossover.panel.height() == 146


@pytest.mark.parametrize("zoom", [1.0, 1.73])
def test_reopen_geometry_and_logical_view(
    qtbot: QtBot, tmp_path: Path, zoom: float
) -> None:
    s, _ = routed_network(2)
    s.connect_wire(pin(drawing(s).parts[0].owner), (3, 1), open_end=True)
    w = show(qtbot, s)
    v = w.crossover.canvas.view
    if zoom != 1:
        v.zoom(QPoint(135, 104), zoom)
        v._pan(QPoint(-150, -56))
    first = s.project.active_version
    assert first.layout and first.layout.junctions
    transform = v.viewportTransform()
    corner = v.mapToScene(QPoint())
    before = s.simulation.current
    s.duplicate_version()
    second = s.project.active_version
    v.zoom(QPoint(60, 40), 1.25)
    v._pan(QPoint(-67, -81))
    other = v.viewportTransform()
    assert other != transform
    path = tmp_path / "two_way.lss"
    s.save(path)
    saved = path.read_bytes()
    w.crossover.versions.setCurrentIndex(0)
    settle()
    assert (
        not w.isWindowModified()
        and not s.modified
        and v.viewportTransform() == transform
    )
    assert path.read_bytes() == saved
    assert s.open_project(path, lambda: pytest.fail("Unexpected save prompt"))
    settle()
    assert (
        not s.modified
        and s.project.active_version == second
        and v.viewportTransform() == other
    )
    s.activate_version(first.version_id)
    settle()
    assert drawing(s) == first.layout and s.project.active_version == first
    assert v.canvas.anchors == first.layout.anchors(first.circuit)
    assert v.viewportTransform() == transform and v.mapToScene(QPoint()) == corner
    after = s.simulation.current
    assert before.electrical and after.electrical and before.acoustic and after.acoustic
    assert before.acoustic.total and after.acoustic.total
    assert_array_equal(
        after.electrical.input_impedance_ohm, before.electrical.input_impedance_ohm
    )
    assert_array_equal(after.acoustic.total.values, before.acoustic.total.values)
    with patch.object(QMessageBox, "exec", side_effect=AssertionError):
        assert w.close()
    fresh = ProjectSession()
    fresh.open_project(path)
    new = show(qtbot, fresh)
    port = new.crossover.canvas.view
    new.resize(1330, 930)
    settle()
    assert port.viewportTransform() == other
    fresh.activate_version(first.version_id)
    new.crossover.toggle.click()
    new.resize(1190, 810)
    settle()
    assert port.viewportTransform() == transform and port.mapToScene(QPoint()) == corner
    assert not fresh.modified
    uid = elements(fresh.project)[0].component_id
    fresh.set_component_polarity(uid, m.Polarity.INVERTED)
    edited = fresh.project.active_version
    fresh.activate_version(second.version_id)
    assert fresh.modified and fresh.project.active_version == second
    fresh.save()
    fresh.open_project(path)
    assert not fresh.modified and fresh.project.active_version == second
    fresh.activate_version(first.version_id)
    assert fresh.project.active_version == edited and not fresh.modified
    fresh.new_project()
    assert port.transform().m11() == 0.9 and port.mapToScene(QPoint()).isNull()


@pytest.mark.parametrize(
    "invalid", ["", "nan 10 2", "0 0 -3", "bad preference", "1e99 1 4"]
)
def test_without_valid_view_preference(
    qtbot: QtBot, tmp_path: Path, invalid: str
) -> None:
    s, _ = routed_network(2)
    path = tmp_path / "older.lss"
    s.save(path)
    w = show(qtbot, ProjectSession())
    w.files.settings.setValue(
        f"schematic/views/{s.project.project_id}/{s.project.active_version.version_id}",
        invalid,
    )
    w.session.open_project(path)
    settle()
    v = w.crossover.canvas.view
    assert v.transform().m11() == 0.9
    corner = v.sceneRect().topLeft() * 0.9
    assert v.mapToScene(QPoint()) == QPointF(ceil(corner.x()), ceil(corner.y())) / 0.9
    assert not w.session.modified
