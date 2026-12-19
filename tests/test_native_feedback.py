"""Native review regressions for the combined 7.3-A.1 and A.2 workspace."""

from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import QEvent, QObject, QPoint, Qt
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QStyle,
    QStyleOptionGraphicsItem,
    QToolButton,
)
from pytestqt.qtbot import QtBot
from test_component_properties import show
from test_live_presentation import delayed
from test_live_spatial import AA, FRONT, H, V, changed, fixture
from test_native_corrections import settle
from test_network import A, circuit, source
from test_spatial_workspace import ready
from test_wiring import drawing, pin

from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.dev_schematic import example
from loudspeakerstudio.models import DriverElement, Project
from loudspeakerstudio.simulation.partial import AVAILABLE_DI, HORIZONTAL_DI
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.curve_styles import angular
from loudspeakerstudio.ui.diagram_layout import Kind, Position
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.result_plots import SpinoramaDiagram
from loudspeakerstudio.ui.schematic_symbols import SymbolItem
from loudspeakerstudio.ui.spatial_details import INDEX

pytestmark = pytest.mark.usefixtures("six_diagrams")


@pytest.fixture
def seven(qtbot: QtBot) -> MainWindow:
    w = show(qtbot, ProjectSession(fixture(2, FRONT[:7])))
    w.resize(1440, 900)
    ready(qtbot, w)
    settle()
    return w


@pytest.mark.parametrize(
    "theme,colors",
    [
        (LIGHT, ("#175BC4", "#D41468", "#7035B8")),
        (DARK, ("#599FFF", "#FF609D", "#BA8CFF")),
    ],
)
def test_spatial_inks_and_keys(
    seven: MainWindow, theme: Theme, colors: tuple[str, ...]
) -> None:
    c = seven.results
    snapshot = c.snapshot
    m = c.spin_menu
    seven.apply_theme(theme)
    for indices in (False, True):
        m.hidden = {k for k in m.available if indices and k not in INDEX}
        m._selection_changed()
        m._populate()
        panel = m.panel
        assert panel.state.di_only == indices
        for key, ink in zip((AA, AVAILABLE_DI, HORIZONTAL_DI), colors, strict=True):
            action = next(a for a in m.button.menu().actions() if a.text() == key)
            assert action.icon().pixmap(16, 3).toImage().pixelColor(0, 0) == QColor(ink)
            if indices and key == AA:
                continue
            index = panel.curves.index(m.available[key])
            pen = panel.traces[index].opts["pen"]
            assert pen.color() == panel.inspection.series[index].color == QColor(ink)
            assert pen.style() == (
                Qt.PenStyle.SolidLine if key == AA else Qt.PenStyle.DashLine
            )
    assert c.snapshot is snapshot and not seven.session.modified


@pytest.mark.parametrize(
    "theme,palette,width",
    [
        (LIGHT, "202832 2535C8 AC159D CC1746 C45B00 598000 00814C", 1.3),
        (DARK, "F0F3F6 9393EC D979E7 E87D98 E4B567 A7E467 67E495", 1.2),
    ],
)
def test_directivity_pens(
    seven: MainWindow, theme: Theme, palette: str, width: float
) -> None:
    seven.apply_theme(theme)
    panel = seven.diagrams.horizontal
    for angle, hex_value in zip(range(0, 91, 15), palette.split(), strict=True):
        c = seven.results.angle_menus[H].available[angle]
        item = panel.traces[panel.curves.index(c)]
        assert (
            item.opts["pen"].color()
            == QColor("#" + hex_value)
            == angular(-angle, theme)
        )
        assert (
            item.opts["pen"].widthF()
            == (width if angle else 1.8) * panel.devicePixelRatioF()
        )
    for a in (2.5, 11.7, 37, 91, 123.5, 178, 180):
        assert angular(a, theme) == angular(-a, theme)
        assert angular(a, theme) != angular(a + 1, theme)
    assert len({angular(a, theme).name() for a in range(0, 181, 5)}) == 37


def test_both_planes_and_hidden_angles(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession(fixture(2, FRONT)))
    ready(qtbot, w)
    w.apply_theme(LIGHT)
    for plane in (H, V):
        m = w.results.angle_menus[plane]
        m.hidden = {15, 45}
        m._selection_changed()
        assert m.available[30].color(LIGHT) == QColor("#AC159D")
        assert m.panel.traces[m.panel.curves.index(m.available[30])].opts[
            "pen"
        ].color() == QColor("#AC159D")
    assert not w.session.modified


def check_ink(item: SymbolItem, ink: str, width: float, hover: bool) -> None:
    option = QStyleOptionGraphicsItem()
    if hover:
        option.state |= QStyle.StateFlag.State_MouseOver
    pixmap = QPixmap(80, 80)
    with QPainter(pixmap) as painter:
        item.paint(painter, option)
        assert painter.pen().widthF() == width
        assert painter.pen().color() == QColor(ink)
    for caption, normal in item.captions:
        assert caption.brush().color() == QColor(
            ink if hover or item.isSelected() else normal
        )


@pytest.mark.parametrize("theme,accent", [(LIGHT, "#0055D4"), (DARK, "#65CCE3")])
def test_schematic_hover_selection(qtbot: QtBot, theme: Theme, accent: str) -> None:
    project = example()
    s = ProjectSession(project)
    s.place_symbol(Tool.R, (-12, -6), series=True)
    w = show(qtbot, s)
    w.resize(1440, 900)
    w.apply_theme(theme)
    settle()
    canvas = w.crossover.canvas
    view = canvas.view
    view.scene().clearSelection()
    before = s.project, s.simulation.current, s.modified, view.view_state()
    resistor = next(item for item in canvas.symbols.values() if item.label == "R1")

    def hover(item: SymbolItem | None) -> None:
        pos = view.mapFromScene(item.pos()) if item else QPoint(4, 4)
        if item and item.label == "Ground":
            pos += QPoint(0, 8)
        QTest.mouseMove(view.viewport(), pos)
        settle()

    with patch.object(w.results, "refresh") as refresh:
        for item in canvas.symbols.values():
            hover(item)
            check_ink(item, accent, 1.8, True)
            hover(None)
            check_ink(item, theme.text, 1.5, False)
            hover(item)
            item.setSelected(True)
            hover(None)
            check_ink(item, accent, 2.5, False)
            if item is not resistor:
                hover(resistor)
                check_ink(resistor, accent, 1.8, True)
                check_ink(item, accent, 2.5, False)
            item.setSelected(False)
            check_ink(item, theme.text, 1.5, False)
        refresh.assert_not_called()
    assert s.project is before[0] and s.simulation.current is before[1]
    assert (s.modified, view.view_state()) == before[2:]


def counts(w: MainWindow, drivers: int, components: int) -> None:
    assert w.counts.text().split() == [
        "Drivers",
        str(drivers),
        "·",
        "Components",
        str(components),
    ]


def test_counts_across_sessions_and_versions(qtbot: QtBot, tmp_path: Path) -> None:
    s = ProjectSession(example())
    w = show(qtbot, s)
    counts(w, 2, 4)
    for i, tool in enumerate([Tool.R] * 4 + [Tool.C] * 2 + [Tool.L] * 2):
        s.place_symbol(tool, (-16 + i * 7, 19))
    counts(w, 2, 12)
    version = s.project.active_version
    s.add_driver()
    counts(w, 2, 12)
    s.duplicate_version()
    counts(w, 2, 12)
    driver = s.place_symbol(Tool.D, (30, 30), driver_id=s.project.drivers[0].driver_id)
    counts(w, 3, 12)
    s.delete_symbol(driver)
    r = s.place_symbol(Tool.R, (11, 27))
    counts(w, 2, 13)
    s.delete_symbol(r)
    counts(w, 2, 12)
    s.create_version()
    counts(w, 0, 0)
    s.activate_version(version.version_id)
    counts(w, 2, 12)
    path = tmp_path / "counts.lss"
    s.save(path)
    s.new_project()
    counts(w, 0, 0)
    assert w.crossover.canvas.hint.isHidden()
    s.open_project(path)
    counts(w, 2, 12)
    assert not s.modified


def test_count_uses_types_and_ignores_wiring(qtbot: QtBot) -> None:
    s = ProjectSession()
    w = show(qtbot, s)
    source_id = drawing(s).parts[0].owner
    uid = s.place_symbol(Tool.R, (12, 3))
    assert w.crossover.canvas.hint.isHidden()
    counts(w, 0, 1)
    s.connect_wire(pin(source_id), pin(uid))
    counts(w, 0, 1)
    s.place_symbol(Tool.G, (17, 9))
    counts(w, 0, 1)
    s.delete_wire(drawing(s).routes[0].route_id)
    counts(w, 0, 1)
    part = DriverElement(reference="L1", positive_node_id=None, negative_node_id=None)
    p = Project()
    s._apply(p.set_circuit(p.active_version.version_id, circuit(part)))
    counts(w, 1, 0)
    s._apply(
        p.set_circuit(p.active_version.version_id, circuit(source(label="R1"), part))
    )
    counts(w, 1, 0)


def test_diagnostics_restore_view_and_space(seven: MainWindow) -> None:
    s = seven.session
    canvas = seven.crossover.canvas
    v = canvas.view
    v.zoom(QPoint(50, 50), 1.25)
    p = s.project
    d = p.drivers[0]
    assert canvas.hint.isHidden() and not canvas.hint.text()
    assert seven.statusBar().isVisible()
    size, anchor = v.height(), v.view_state()
    bad = p.update_driver(
        replace(d, definition=replace(d.definition, impedance_measurement=None))
    )
    s._apply(bad)
    settle()
    assert canvas.hint.isVisible() and "Import impedance" in canvas.hint.text()
    assert v.height() < size and v.view_state() == anchor
    s._apply(p)
    settle()
    assert canvas.hint.isHidden() and v.height() == size and v.view_state() == anchor
    assert seven.diagrams.response.unit.text() == "dB rel."
    assert "Complete simulation" not in seven.diagrams.phase.toolTip()


def test_source_error_and_missing_driver(qtbot: QtBot) -> None:
    s = ProjectSession()
    w = show(qtbot, s)
    p = Project()
    p = p.set_circuit(p.active_version.version_id, circuit(source(n=A)))
    s._apply(p)
    assert "shorted" in w.crossover.canvas.hint.text()
    part = DriverElement(
        reference="D7", positive_node_id=A, negative_node_id=source().negative_node_id
    )
    s._apply(p.set_circuit(p.active_version.version_id, circuit(source(), part)))
    assert "Assign a driver to D7" in w.crossover.canvas.hint.text()


class Events(QObject):
    def __init__(self) -> None:
        super().__init__()
        self.changes: list[QEvent.Type] = []

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() in (QEvent.Type.Show, QEvent.Type.Hide, QEvent.Type.Resize):
            self.changes.append(event.type())
        return False


def test_pending_edits_leave_schematic_stable(seven: MainWindow, qtbot: QtBot) -> None:
    w = seven
    canvas = w.crossover.canvas
    view = canvas.view
    initial = view.geometry(), view.view_state()
    observer = Events()
    view.installEventFilter(observer)
    canvas.hint.installEventFilter(observer)
    original = w.session.project
    with delayed() as started:
        for i in range(6):
            w.session._apply(changed(original, 0.0011 + i * 0.0001))
            settle()
        assert started.wait(5)
        assert w.results.busy
        settings(w.diagrams.power)
    ready(qtbot, w)
    settle()
    assert not observer.changes
    assert (view.geometry(), view.view_state()) == initial


def settings(panel: SpinoramaDiagram) -> None:
    assert set(panel.selector.findChildren(QToolButton)) == {
        panel.title,
        panel.selector.curves,
        panel.controls.minus,
        panel.controls.plus,
    }
    action = panel.settings_action
    assert action.isEnabled() and action.isVisible()
    entries = panel.controls.menu.actions()
    i = entries.index(action)
    assert entries[i - 1].isSeparator() and entries[i + 1].isSeparator()
    action.trigger()
    dialog = panel.findChild(QDialog)
    assert dialog and dialog.isVisible()
    dialog.findChildren(QCheckBox)[0].click()
    dialog.reject()
    settle()


def test_settings_survive_replacement_and_no_data(seven: MainWindow) -> None:
    w = seven
    w.diagrams.select(Position.TOP_LEFT, Kind.SPINORAMA)
    controller = w.results
    original = controller.preferences.spatial
    snapshot = controller.snapshot
    with patch.object(controller.live, "submit") as submit:
        for m in controller.spin_menus.values():
            p = m.panel
            assert isinstance(p, SpinoramaDiagram)
            for hidden in (set(), set(m.available) - INDEX, set(m.available)):
                m.hidden = hidden
                m._selection_changed()
                settings(p)
            assert not p.curves
        submit.assert_not_called()
    assert (
        controller.snapshot is snapshot and controller.preferences.spatial == original
    )
    assert not w.session.modified
    w.session.new_project()
    settings(w.diagrams.power)
    w.diagrams.select(Position.TOP_LEFT, Kind.SPL)
    w.diagrams.select(Position.TOP_LEFT, Kind.SPINORAMA)
    settings(w.diagrams.power)
