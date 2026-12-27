"""Diagram-owned settings, calibrated pressure axes and ordered crossing labels."""

from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from acceptance_examples import generate
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from simulation_examples import example
from test_component_properties import wheel
from test_enclosure_ui import window

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models.enclosure import VolumeDefinition, VolumeMode
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.diagram_controls import AxisDialog
from loudspeakerstudio.ui.diagram_layout import Position
from loudspeakerstudio.ui.graphics_dialog import GraphicsDialog
from loudspeakerstudio.ui.interactive_diagram import InteractiveDiagram
from loudspeakerstudio.ui.marker_rows import rows

TOP = Position.TOP_LEFT


def pair(litres: str) -> ProjectSession:
    """Synthetic sealed systems, in reverse drawing order."""
    p = example(27).project
    driver = p.drivers[0]
    definition = driver.definition
    assert definition.thiele_small
    driver = replace(
        driver,
        definition=replace(
            definition, thiele_small=replace(definition.thiele_small, fs_hz=27)
        ),
    )
    ds = p.enclosures
    ds = replace(ds, selected=ds.variants[0].id).set_volume(
        VolumeDefinition(VolumeMode.NET, Decimal(litres) / 1000)
    )
    ds = ds.add_variant(duplicate=True).set_volume(
        VolumeDefinition(VolumeMode.NET, Decimal("0.009425066"))
    )
    one, six = ds.variants[0], ds.variants[-1]
    assert one.simulation and six.simulation
    one = replace(one, name="Blue", simulation=replace(one.simulation, color="#185bd2"))
    six = replace(
        six, name="Yellow", simulation=replace(six.simulation, color="#d49d00")
    )
    return ProjectSession(
        replace(
            p,
            drivers=(driver, *p.drivers[1:]),
            enclosures=replace(ds, variants=(six, one), selected=one.id),
        )
    )


@pytest.mark.parametrize(
    ("litres", "hz"), [("12.85136", 50.72), ("15.17779", 49.50), ("8.819516", 55.0)]
)
def test_ordered_cutoffs(qtbot: QtBot, tmp_path: Path, litres: str, hz: float) -> None:
    path = tmp_path / "pair.lss"
    pair(litres).save(path)
    w = window(qtbot, tmp_path)
    assert w.session.open_project(path)
    w.enclosure_button.click()
    g = w.enclosure.graphs.plots[TOP]
    for theme in (LIGHT, DARK):
        w.apply_theme(theme)
        QApplication.processEvents()
        g.grab()
        overlay = g.inspection.overlay
        marks = overlay.annotations
        assert {m.text[0]: round(float(m.hz or 0), 2) for m in marks} == {
            "1": hz,
            "6": 54.09,
        }
        for m in marks:
            assert m.color == QColor("#185bd2" if m.text.startswith("1") else "#d49d00")
        assert len(overlay.labels) == 2
        a, b = sorted(overlay.labels, key=lambda item: item[1].left())
        assert a[2] and b[2] and a[2].x() < b[2].x()
        assert a[1].right() + 5 <= b[1].left() and a[1].top() == b[1].top()
        assert a[1].bottom() < min(a[2].y(), b[2].y())
    dialog = GraphicsDialog(w, g)
    doc = dialog.composition()
    for pdf in (False, True):
        plan = doc.layout(pdf)[1][0]
        left, right = sorted(plan.annotations, key=lambda m: m.rect.left())
        assert left.peak.hz < right.peak.hz and left.point.x() < right.point.x()
        assert left.rect.right() < right.rect.left()
        assert left.ink != right.ink
        assert doc.encode(pdf).startswith(b"%PDF" if pdf else b"\x89PNG")
    dialog.reject()


def test_continuous_order() -> None:
    bounds = QRectF(0, 0, 500, 280)

    def arrange(x: float) -> list[QRectF]:
        return rows(
            bounds,
            [QPointF(x, 150), QPointF(250, 150), QPointF(250.001, 150)],
            70,
            30,
            lambda _: False,
        )

    before = arrange(249.99)
    same = arrange(250)
    after = arrange(250.01)
    assert before[0].right() < before[1].left() < before[2].left()
    assert same == arrange(250)
    assert after[1].right() < after[2].left() < after[0].left()
    assert (
        max(
            abs(a - b)
            for a, b in zip(
                sorted(r.x() for r in before), sorted(r.x() for r in after), strict=True
            )
        )
        < 0.01
    )


def test_diagram_controls(qtbot: QtBot, tmp_path: Path) -> None:
    path = generate(tmp_path)[33]
    w = window(qtbot, tmp_path)
    assert w.session.open_project(path)
    w.enclosure_button.click()
    e = w.enclosure
    e.tabs.setCurrentIndex(2)
    top = e.graphs.plots[TOP]
    options = e.resonances.options
    assert top.mode_plot and top.selector.curves is top.mode_plot.button
    assert options.link in top.controls.menu.actions()
    assert list(options.groups.values()) == top.mode_plot.button.menu().actions()
    assert [a.isChecked() for a in options.groups.values()] == [
        True,
        True,
        True,
        False,
        False,
        True,
    ]
    for theme in (DARK, LIGHT):
        w.apply_theme(theme)
        for c in top.curves:
            icon = options.groups[c.name].icon().pixmap(16, 3)
            assert icon.toImage().pixelColor(1, 1) == c.color(theme)
    options.groups["Height"].trigger()
    assert all(c.name != "Height" for c in top.curves)
    top.controls.menu.actions()[0].trigger()
    dialog = top.findChild(AxisDialog)
    assert dialog and dialog.upper and dialog.upper.value() == 1500
    dialog.upper.setValue(1000)
    dialog.reject()
    assert options.limit == 1500
    QApplication.processEvents()
    top.settings()
    dialog = next(d for d in top.findChildren(AxisDialog) if d.isVisible())
    assert dialog.upper
    dialog.upper.setValue(980)
    dialog.fields[0].setText("120")
    dialog.fields[1].setText("2200")
    dialog.accept()
    assert top.state.frequency == (120, 2200)
    assert top.mode_plot.roots and max(x for x, _ in top.mode_plot.roots) <= 980
    options.link.trigger()
    assert options.link.isChecked()
    w.files.settings.sync()
    other = window(qtbot, tmp_path)
    assert other.session.open_project(path)
    other.enclosure_button.click()
    other.enclosure.tabs.setCurrentIndex(2)
    saved = other.enclosure.resonances.options
    assert saved.limit == 980 and saved.link.isChecked()
    assert not saved.groups["Height"].isChecked()
    assert saved.groups["Port"].isVisible()
    assert other.session.open_project(next(tmp_path.glob("30 -*")))
    other.enclosure_button.click()
    other.enclosure.tabs.setCurrentIndex(2)
    assert not saved.groups["Port"].isVisible() and saved.groups["Port"].isChecked()


def scale(panel: InteractiveDiagram) -> None:
    assert panel.state.magnitude == (60, 110) and panel.state.step == 5
    freq = panel.state.frequency
    port = panel.plot.viewport()
    wheel(port)
    assert panel.state.magnitude == (65, 115)
    wheel(port, 120, Qt.KeyboardModifier.ShiftModifier)
    assert panel.state.magnitude == (65, 120) and panel.state.frequency == freq
    panel.controls.minus.click()
    assert panel.state.magnitude == (65, 115)
    panel.controls.menu.actions()[1].trigger()
    assert panel.state.magnitude == (60, 110)
    panel.adjust(-1, False)


def test_spl_navigation(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    path = generate(tmp_path)[33]
    assert w.session.open_project(path)
    w.drivers_button.click()
    scale(w.drivers.measurements.response)
    w._library()
    assert w.library
    scale(w.library.measurements.response)
    scale(w.library.compare.response)
    w.enclosure_button.click()
    e = w.enclosure
    for i in range(3):
        e.tabs.setCurrentIndex(i)
        pos = TOP if i != 2 else Position.TOP_RIGHT
        g = e.graphs.plots[pos]
        scale(g)
        for t in (DARK, LIGHT):
            w.apply_theme(t)
            e.graphs.toggle_maximum(pos)
            QApplication.processEvents()
            assert e.graphs.plots[pos].state.magnitude == (55, 105)
    assert e.graphs.plots[TOP].state.magnitude == (0, 1)
    w.files.settings.sync()
    other = window(qtbot, tmp_path)
    assert other.drivers.measurements.response.state.magnitude == (55, 105)
    assert other.session.open_project(path)
    other.enclosure_button.click()
    e = other.enclosure
    g = e.graphs.plots[TOP]
    assert g.state.magnitude == (55, 105)
    other.session.select_enclosure(e.designs.variants[1].id)
    g = e.graphs.plots[TOP]
    assert g.state.magnitude == (55, 105)
    g.reset()
    assert g.state.magnitude == (60, 110)
    assert any(min(c.magnitude) < 60 for c in g.curves)
