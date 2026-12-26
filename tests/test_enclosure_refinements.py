"""Direct controls, provenance and in-plot engineering annotations."""

from dataclasses import replace
from math import log10
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
from PySide6.QtCore import QRectF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QInputDialog, QPushButton
from pytestqt.qtbot import QtBot
from test_closed_box import T
from test_enclosure_ui import window
from test_enclosure_v64 import type_value

from loudspeakerstudio.models import DriverDefinition
from loudspeakerstudio.models.enclosure import Capacitor, Enclosures, Principle
from loudspeakerstudio.models.proposals import proposals
from loudspeakerstudio.models.specifications import Specifications
from loudspeakerstudio.models.volume import resolve_port
from loudspeakerstudio.persistence.library import Library
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.arrangements import Arrangement
from loudspeakerstudio.ui.curve_styles import IMPEDANCE_RANK, driver
from loudspeakerstudio.ui.diagram_layout import Position
from loudspeakerstudio.ui.enclosure_layout import EnclosureDiagram
from loudspeakerstudio.ui.export_chart import capture, plan_chart
from loudspeakerstudio.ui.export_legend import AUTO

TOP, Z, CONE, PORT = tuple(Position)[:4]


def test_empty_recess_and_direct_controls(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    s, e = w.session, w.enclosure
    s.add_from_library(DriverDefinition(thiele_small=T))
    w.enclosure_button.click()
    field = e.inputs.inputs["recess"]
    c = e.designs.chamber
    assert c and c.cabinet.recess == 0 and not field.text()
    assert c.cabinet.geometry() == replace(c.cabinet, recess=0.0).geometry()
    options = proposals(c, e.edits.project)
    assert len(options) == 3 and all(
        option.cabinet and option.cabinet.recess == 0 for option in options
    )
    for page in (0, 2, 1):
        e.tabs.setCurrentIndex(page)
        assert not e.inputs.adjust.isVisible()
        assert e.inputs.expand.isHidden() and e.inputs.dimensions.isHidden()
        assert not any("Fit cabinet" in b.text() for b in e.findChildren(QPushButton))
        assert not hasattr(e, "tuning_caption") and not hasattr(e.signal, "info")
        assert (
            "20 µPa" in e.signal.title.toolTip() and "Fc" in e.closed.resonance.text()
        )
    e.inputs.volume_mode.setCurrentIndex(0)
    assert (
        e.inputs.axis.isVisible() and e.inputs.expand.isChecked() and field.isVisible()
    )
    initial = e.designs.chamber
    assert initial
    type_value(field, "30")
    explicit = e.designs.chamber
    assert explicit and explicit.cabinet.recess == 0.03
    assert e.view.drawing.geometry_data == explicit.cabinet.geometry()
    s.save(tmp_path / "recess.lss")
    field.setFocus()
    field.selectAll()
    QTest.keyClick(field, Qt.Key.Key_Backspace)
    QTest.keyClick(field, Qt.Key.Key_Return)
    assert not field.text() and e.designs.chamber == initial
    s.undo()
    assert field.text() == "30"
    s.redo()
    assert not field.text()
    assert s.open_project(tmp_path / "recess.lss")
    w.enclosure_button.click()
    assert e.designs.chamber == explicit and field.text() == "30"


def test_reuse_by_origin_only(qtbot: QtBot, tmp_path: Path) -> None:
    db = Library(tmp_path / "test.db")
    source = DriverDefinition(model="Twin", manufacturer="Test", thiele_small=T)
    db.save(source)
    w = window(qtbot, tmp_path)
    s, e = w.session, w.enclosure
    other = s.add_from_library(
        DriverDefinition(model="Twin", manufacturer="Test", thiele_small=T)
    )
    w.enclosure_button.click()
    s.edit_enclosure(Enclosures().add_variant().configure(Principle.REFLEX), "Empty")
    before = s.project
    with patch.object(QInputDialog, "getItem", side_effect=AssertionError):
        e.drivers.library.click()
        lib = w.library
        assert lib
        lib.add.click()
        now = s.project
        uid = now.drivers[-1].driver_id
        c = now.enclosures.chamber
        assert (
            len(now.drivers) == 2
            and uid != other
            and c
            and c.drivers[0].driver_id == uid
        )
        assert c.principle == Principle.REFLEX
        assert now.crossover_versions == before.crossover_versions
        s.undo()
        assert s.project == before
        s.redo()
        assert s.project == now
        s.edit_driver_field(uid, "fs_hz", "37")
        saved = s.project
        s.save(tmp_path / "driver.lss")
        w.files.settings.sync()
        reopened = window(qtbot, tmp_path)
        assert reopened.session.open_project(tmp_path / "driver.lss")
        reopened.enclosure_button.click()
        reopened.enclosure.browser.from_library.click()
        assert reopened.library
        reopened.library.add.click()
        assert reopened.enclosure.selection.driver == uid
        assert reopened.session.project == saved and not reopened.session.modified
        reopened.enclosure.browser.buttons["duplicate"].click()
        assert reopened.session.project.drivers == saved.drivers
        assert db.load(db.entries()[0]) == source


def check_markers(panel: EnclosureDiagram, count: int = 3) -> None:
    assert panel.published and panel.published.prediction
    data = panel.published.prediction.spectrum
    assert data
    QApplication.processEvents()
    panel.grab()
    overlay = panel.inspection.overlay
    assert len(overlay.annotations) == len(overlay.labels) == count
    rectangles: list[QRectF] = []
    for mark, (text, rect, pos), hz in zip(
        overlay.annotations, overlay.labels, data.cutoffs[:count], strict=True
    ):
        assert hz and mark.hz == hz and text == mark.text
        i = np.searchsorted(data.hz, hz)
        assert mark.value is not None
        assert data.hz[i] == hz and mark.value == data.spl[i]
        assert pos == overlay.point(log10(hz), mark.value)
        assert not rect.isEmpty() and QRectF(overlay.rect()).contains(rect)
        assert not any(rect.intersects(r) for r in rectangles)
        rectangles.append(rect)
        if hasattr(panel, "plot_legend") and panel.plot_legend.isVisible():
            legend = QRectF(panel.plot_legend.geometry().translated(-overlay.pos()))
            assert not rect.intersects(legend) and not legend.contains(pos)


@pytest.mark.parametrize("vented", [False, True])
def test_total_cutoffs(qtbot: QtBot, tmp_path: Path, vented: bool) -> None:
    w = window(qtbot, tmp_path)
    s, e = w.session, w.enclosure
    uid = s.add_from_library(DriverDefinition(thiele_small=T))
    w.enclosure_button.click()
    if e.edits.transient:
        e._command("new")
    e.principle.setCurrentIndex(int(vented))
    e.tabs.setCurrentIndex(0)
    plots = e.graphs
    panel = plots.plots[TOP]
    check_markers(panel, 1)
    actions = plots.cutoffs.actions
    assert [a.isChecked() for a in actions.values()] == [True, False, False]
    assert panel.picker
    menu = panel.picker.button.menu()
    menu.aboutToShow.emit()
    assert all(a in menu.actions() for a in actions.values())
    original = s.project
    revision = s.history.revision
    result = plots.result
    with patch("loudspeakerstudio.ui.enclosure.response", side_effect=AssertionError):
        actions[6].trigger()
        actions[10].trigger()
        check_markers(panel)
        if vented:
            total = next(a for a in menu.actions() if a.text() == "Total")
            total.trigger()
            assert len(panel.curves) == 2 and not panel.inspection.overlay.annotations
            total.trigger()
            check_markers(panel)
        actions[3].trigger()
        assert len(panel.inspection.overlay.annotations) == 2
        assert (
            plots.result is result
            and s.project is original
            and s.history.revision == revision
        )
    w.files.settings.sync()
    other = window(qtbot, tmp_path)
    assert [a.isChecked() for a in other.enclosure.graphs.cutoffs.actions.values()] == [
        False,
        True,
        True,
    ]
    actions[3].trigger()
    for page in (1, 2, 0):
        e.tabs.setCurrentIndex(page)
        check_markers(e.graphs.plots[Position.TOP_RIGHT if page == 2 else TOP])
    for cap in (220, 680, 1000):
        s.edit_enclosure(
            e.designs.set_capacitor(Capacitor(True, cap * 1e-6, 0.1)), "Filter"
        )
        check_markers(panel)
    plots.toggle_maximum(TOP)
    check_markers(panel)
    plots.restore()
    panel.apply_view(replace(panel.state, frequency=(300.0, 900.0)))
    panel.grab()
    assert all(
        pos is None and "Outside view" in label
        for label, _, pos in panel.inspection.overlay.labels
    )
    s.edit_driver_field(uid, "qts", "0.8")
    assert not panel.curves and not panel.inspection.overlay.annotations
    assert not panel.inspection.overlay.labels


def test_limits_colors_and_fixed_heights(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    s, e = w.session, w.enclosure
    s.add_from_library(
        DriverDefinition(
            thiele_small=replace(T, xmax_m=0.004),
            specifications=Specifications(xmech_m=0.008),
        )
    )
    w.enclosure_button.click()
    e.principle.setCurrentIndex(1)
    e.tabs.setCurrentIndex(0)
    plots = e.graphs
    cone = plots.plots[CONE]
    z = plots.plots[Z]
    for theme in (DARK, LIGHT):
        w.apply_theme(theme)
        color = driver(IMPEDANCE_RANK, theme)
        assert z.layers[0][0].opts["pen"].color() == color
        assert all(m[-1] == color for m in z.inspection.overlay.extrema)
    QApplication.processEvents()
    height = z.view.height()
    original = plots.result
    p = original.prediction
    assert p and p.spectrum and p.spectrum.excursion_peak is not None
    peak = float(p.spectrum.excursion_peak.max())
    layers = tuple(cone.layers)
    for mult, expected in [(3.0, ""), (1.5, "Xmax"), (0.5, "Xmech"), (2.0, "")]:
        plots.publish(replace(original, xmax=peak * mult / 2, xmech=peak * mult))
        QApplication.processEvents()
        cone.grab()
        marks = cone.inspection.overlay.annotations
        assert len(marks) == 2 and all(m.hz is None for m in marks)
        warnings = [m.text.split()[0] for m in marks if "exceeded" in m.text]
        assert warnings == ([expected] if expected else [])
        assert (
            height == z.view.height() == cone.view.height()
            and not cone.feedback.isVisible()
        )
        assert tuple(cone.layers) == layers
    plots.publish(replace(original, xmax=None, xmech=None))
    assert not cone.inspection.overlay.annotations and len(cone.curves) == 1
    plots.arrange(Arrangement.FOUR)
    port = plots.plots[PORT]
    QApplication.processEvents()
    height = port.view.height()
    for guide in (0.1, 100.0, 0.1):
        plots.publish(replace(original, velocity_limit=guide))
        QApplication.processEvents()
        port.grab()
        assert port.view.height() == height and not port.feedback.isVisible()
        (mark,) = port.inspection.overlay.annotations
        assert mark.value == guide and mark.exceeded == (guide == 0.1)
        plan = plan_chart(
            capture(port, "Port Velocity", LIGHT, {0, 1}),
            QRectF(0, 0, 800, 400),
            AUTO,
            True,
            True,
        )
        assert plan.annotations and plan.annotations[0].peak.text == mark.text
        assert not port.inspection.overlay.labels[0][1].isEmpty()


def test_sections_retain_construction_and_share_style(
    qtbot: QtBot, tmp_path: Path
) -> None:
    w = window(qtbot, tmp_path)
    s, e = w.session, w.enclosure
    s.add_from_library(DriverDefinition(thiele_small=T))
    w.enclosure_button.click()
    e.principle.setCurrentIndex(1)
    form = e.inputs
    form.volume_mode.setCurrentIndex(0)
    form.panels.click()
    form.displacement.click()
    for name, value in (("front", "22"), ("bracing", "0.4"), ("recess", "17")):
        assert form.inputs[name].isVisible()
        type_value(form.inputs[name], value)
    c = e.designs.chamber
    assert c
    for theme in (DARK, LIGHT):
        w.apply_theme(theme)
        QApplication.processEvents()
        advanced = e.tuning.advanced
        for button in (form.expand, form.panels, form.displacement, advanced):
            assert button.isVisible() and button.font() == form.expand.font()
            assert button.palette().buttonText() == form.expand.palette().buttonText()
            assert button.focusPolicy() == form.expand.focusPolicy()
            assert button.toolButtonStyle() == form.expand.toolButtonStyle()
            assert button.autoRaise() == form.expand.autoRaise()
            assert button.height() == form.expand.height()
            assert (
                button.mapTo(e.editor, button.rect().topLeft()).x()
                == form.expand.mapTo(e.editor, form.expand.rect().topLeft()).x()
            )
        assert advanced.arrowType() == Qt.ArrowType.RightArrow
        advanced.click()
        assert advanced.arrowType() == Qt.ArrowType.DownArrow
        assert e.tuning.inputs["ql"].isVisible()
        advanced.click()
    form.volume_mode.setCurrentIndex(1)
    for page in (1, 2, 0):
        e.tabs.setCurrentIndex(page)
        assert not form.expand.isVisible() and not form.dimensions.isVisible()
        assert not form.inputs["bracing"].isVisible()
        assert e.tuning.advanced.isVisible() == (page != 2)
    form.volume_mode.setCurrentIndex(0)
    assert e.designs.chamber and e.designs.chamber.cabinet == c.cabinet
    assert form.expand.isChecked() and form.inputs["front"].text() == "22"
    assert (
        form.inputs["bracing"].text() == "0.40" and form.inputs["recess"].text() == "17"
    )
    form.expand.click()
    e.tabs.setCurrentIndex(1)
    assert not form.expand.isChecked() and not form.dimensions.isVisible()


def test_contributions_legend_export_and_rounding(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    s, e = w.session, w.enclosure
    s.add_from_library(DriverDefinition(thiele_small=T))
    w.enclosure_button.click()
    e.principle.setCurrentIndex(1)
    c = e.designs.chamber
    assert c
    port = resolve_port(c, e.edits.project)
    assert port.area_m2 and port.correction_m
    assert e.tuning.readout.cells[0][1].text() == f"{port.area_m2 * 10000:.2f} cm²"
    assert e.tuning.readout.cells[1][1].text() == f"{port.correction_m * 1000:.2f} mm"
    assert port.area_m2 * 10000 != round(port.area_m2 * 10000, 2)
    result = e.graphs.result
    panel = e.graphs.plots[TOP]
    for theme in (DARK, LIGHT):
        w.apply_theme(theme)
        QApplication.processEvents()
        traces = capture(panel, "Frequency Response", theme, {0, 1, 2})
        plan = plan_chart(traces, QRectF(0, 0, 900, 450), AUTO, True, True)
        assert plan.legend
        assert len(plan.annotations) == 1 and plan.annotations[0].peak.text.startswith(
            "F3"
        )
        assert [stroke.key for stroke in plan.strokes] == list(panel.plot_legend.items)
        pens = [layer.opts["pen"] for layer, _ in panel.layers]
        assert [p.dashPattern() for p in pens] == [[4.0, 2.0], [8.0, 3.0], []]
        assert pens[0].color() == driver(1, theme) and pens[1].color() == driver(
            0, theme
        )
        assert pens[0].widthF() == pens[1].widthF() < pens[2].widthF()
        for pen, stroke in zip(pens, plan.strokes, strict=True):
            assert stroke.key.pen().dashPattern() == pen.dashPattern()
            assert stroke.key.pen().color() == pen.color()
            assert pen.widthF() == stroke.key.width * panel.devicePixelRatioF()
        assert e.graphs.result is result
        assert resolve_port(c, e.edits.project) == port
