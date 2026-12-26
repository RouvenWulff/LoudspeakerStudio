"""Native input, projection, preferences and display safety."""

from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import QRectF, QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from test_cabinet import REFERENCE
from test_enclosure_ui import start, window

from loudspeakerstudio.ui.cabinet_drawing import projection


@pytest.mark.parametrize(
    ("view", "span", "near", "inside"),
    [(0, 340, 26, 295), (1, 235, 17, 195), (2, 235, 23, 195)],
)
@pytest.mark.parametrize("size", [(250, 220), (530, 612), (798, 860)])
def test_section_projection(
    view: int, span: int, near: int, inside: int, size: tuple[int, int]
) -> None:
    c = replace(REFERENCE, front=0.026, left=0.017, right=0.023)
    area = QRectF(0, 0, *size)
    data = projection(area, c, c.geometry(), view)
    r, a = data.outline, data.air
    assert area.adjusted(-0.01, -0.01, 0.01, 0.01).contains(r) and r.contains(a)
    scale = r.height() / 800
    assert r.width() == pytest.approx(scale * span, abs=1e-10)
    assert a.left() - r.left() == pytest.approx(scale * near, abs=1e-10)
    assert a.width() == pytest.approx(scale * inside, abs=1e-10)
    assert a.height() == pytest.approx(scale * 732, abs=1e-10)
    assert r.bottom() - data.floor == pytest.approx(scale * 30, abs=1e-10)
    assert data.floor - a.bottom() == pytest.approx(scale * 19, abs=1e-10)
    assert data.labels == (f"{span} mm", "800 mm", f"{inside} mm", "732 mm")


def test_numeric_draft_and_navigation(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    w.enclosure_button.click()
    e = w.enclosure
    e.tabs.setCurrentIndex(1)
    e.create_button.click()
    fields = e.inputs.inputs
    s = w.session
    e.closed.mode.setCurrentIndex(0)
    e.inputs.volume_mode.setCurrentIndex(0)
    s.edit_enclosure(e.designs.set_cabinet(REFERENCE), "Dimensions")
    path = tmp_path / "draft.lss"
    s.save(path)
    view = e.view
    d = view.drawing
    initial = d.layout_data()
    assert initial and initial.labels[-1] == "732 mm"
    old = s.project
    with patch.object(s.simulation, "refresh", wraps=s.simulation.refresh) as refresh:
        for i in range(40):
            e.inputs.mode.setCurrentIndex(1)
            assert fields["height"].text() == "732"
            e.inputs.mode.setCurrentIndex(0)
            assert fields["height"].text() == "800"
            view.views.setCurrentIndex(i % 3)
        assert s.project is old and not s.modified
        f = fields["height"]
        f.setFocus()
        f.selectAll()
        QTest.keyClicks(f, "810,5")
        QTest.keyClick(f, Qt.Key.Key_Return)
        assert s.project is old and e.inputs.error.isVisible()
        f.selectAll()
        QTest.keyClicks(f, "811")
        assert d.geometry_data.clear == (0.743, 0.197, 0.302)
        assert s.project is old
        QTest.keyClick(f, Qt.Key.Key_Return)
        assert (
            s.modified
            and e.designs.chamber
            and e.designs.chamber.cabinet.height == 0.811
        )
        w.undo_action.trigger()
        assert not s.modified and d.geometry_data.gross == Decimal(".043549608")
        w.redo_action.trigger()
        assert f.text() == "811" and f.toolTip() == "811"
        QTest.keyClick(f, Qt.Key.Key_Up)
        assert f.text() == "812"
        QTest.keyClick(f, Qt.Key.Key_Down, Qt.KeyboardModifier.ShiftModifier)
        assert f.text() == "802"
        e.inputs.mode.setCurrentIndex(1)
        assert f.text() == "734"
        g = fields["thickness"]
        g.setFocus()
        QTest.keyClick(g, Qt.Key.Key_Up, Qt.KeyboardModifier.ShiftModifier)
        assert g.text() == "24" and f.text() == "734"
        assert e.designs.chamber.cabinet.height == 0.812
        e.inputs.panels.click()
        fields["front"].stepped.emit(1, False)
        assert fields["front"].text() == "25"
        assert fields["depth"].text() == "302"
        e.inputs.mode.setCurrentIndex(0)
        assert fields["depth"].text() == "351"
        assert d.geometry_data.clear == (0.734, 0.197, 0.302)
        g.selectAll()
        QTest.keyClicks(g, "nan")
        assert d.layout_data() is None
        QTest.keyClick(g, Qt.Key.Key_Return)
        assert g.text() == "24" and e.inputs.error.isVisible()
        g.selectAll()
        QTest.keyClicks(g, "420")
        assert d.layout_data() is None and "thickness" in d.geometry_data.error
        w.save_action.trigger()
        assert e.designs.chamber.cabinet.thickness == 0.42
        refresh.assert_not_called()


def test_override_and_driver_navigation(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    s = w.session
    uid = s.add_driver()
    s.add_driver()
    w.enclosure_button.click()
    e = w.enclosure
    e.tabs.setCurrentIndex(1)
    e.create_button.click()
    e.closed.mode.setCurrentIndex(0)
    e.inputs.volume_mode.setCurrentIndex(0)
    s.edit_enclosure(e.designs.set_cabinet(REFERENCE), "Dimensions")
    assert uid == e.selection.driver
    assert e.designs.chamber
    key = e.designs.chamber.instances[0].id
    e.inputs.displacement.click()
    field = e.inputs.inputs[key]
    assert field.placeholderText() == "Unknown"
    assert e.view.values[-1].text() == "43.5 L *"
    assert (
        "driver" in e.view.values[-1].toolTip() and e.view.values[1].text() == "0.0 L"
    )
    field.setFocus()
    QTest.keyClicks(field, "0")
    # The live draft is a known zero before Return commits it.
    assert e.view.values[-1].text() == "43.5 L"
    assert e.designs.chamber.instances[0].displacement_m3 is None
    QTest.keyClick(field, Qt.Key.Key_Return)
    assert e.designs.chamber.instances[0].displacement_m3 == 0
    assert (
        "driver" not in e.view.values[-1].toolTip()
        and "—" not in e.view.values[1].text()
    )
    field.stepped.emit(1, True)
    assert e.designs.chamber.instances[0].displacement_m3 == 0.0001
    assert s.project.get_driver(uid).definition.specifications.displacement_m3 is None
    e.parameter_buttons[key].click()
    assert w.pages.currentWidget() is w.drivers and w.drivers.editor.driver_id == uid
    w.enclosure_button.click()
    assert e.inputs.inputs[key].text() == "0.10"
    e.remove_buttons[key].click()
    assert key not in e.inputs.inputs and s.project.get_driver(uid)


def test_pane_preferences_and_resize_cycles(qtbot: QtBot, tmp_path: Path) -> None:
    prefs = QSettings(str(tmp_path / "local.ini"), QSettings.Format.IniFormat)
    prefs.setValue("workspace/enclosure", "412 755")
    prefs.sync()
    w = window(qtbot, tmp_path)
    w.enclosure_button.click()
    e = w.enclosure
    start(w)
    QApplication.processEvents()
    panes = e.panes
    assert panes.widths.preferred is None
    panes.moveSplitter(392, 1)
    sizes = panes.sizes()
    old = w.session.project
    for _ in range(4):
        w.resize(820, 600)
        QApplication.processEvents()
        assert panes.sizes()[1] >= 300
        assert e.browser.buttons["new"].isVisible()
        e.tabs.setCurrentIndex(0)
        QApplication.processEvents()
        assert len(e.graphs.plots) == 3
        for plot in e.graphs.plots.values():
            assert plot.empty.isVisible() and not tuple(plot.samples())
            plot.adjust(1, False)
            assert plot.empty.text() == e.graphs.result.message and plot.empty.text()
        e.tabs.setCurrentIndex(0)
        w.resize(1440, 900)
        QApplication.processEvents()
        assert panes.sizes() == pytest.approx(sizes, abs=1)
    assert w.session.project is old
    w._reset_layout()
    assert panes.widths.preferred is None
