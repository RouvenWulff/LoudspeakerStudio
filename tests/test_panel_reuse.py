"""Panel identity, live solver dependencies and native history forwarding."""

from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QApplication, QGridLayout, QWidget
from pytestqt.qtbot import QtBot
from simulation_examples import example
from test_enclosure_ui import window

from loudspeakerstudio.application import study
from loudspeakerstudio.application.enclosure_response import response
from loudspeakerstudio.models.enclosure import VolumeDefinition, VolumeMode
from loudspeakerstudio.ui.diagram_layout import Position
from loudspeakerstudio.ui.enclosure_layout import DiagramType

TOP = Position.TOP_LEFT


def test_selection_reuses_matching_slots_and_published_solves(
    qtbot: QtBot, tmp_path: Path
) -> None:
    w = window(qtbot, tmp_path)
    path = tmp_path / "systems.lss"
    example(27).save(path)
    assert w.session.open_project(path)
    w.enclosure_button.click()
    e = w.enclosure
    g = e.graphs
    panels = g.plots.copy()
    top = panels[TOP]
    view = replace(top.state, frequency=(21.0, 340.0))
    top.apply_view(view)
    expected = g.traces
    assert expected and len(expected) == 5
    with patch.object(study, "response", wraps=response) as solve:
        for index in (1, 4, 0) * 4:
            e._select_design(index)
            QApplication.processEvents()
            assert e.designs.variant == e.designs.variants[index]
            assert g.plots == panels and top.state == view
            assert g.traces == expected
            assert e.live is expected[index].result
            assert top.available == tuple(g.options)
            choices = top.selector.title.choices.actions()
            assert [a.text() for a in choices] == [kind.value for kind in g.options]
            assert [a.text() for a in choices if a.isChecked()] == [
                DiagramType.RESPONSE.value
            ]
            assert len(top.choices.actions()) == len(choices)
            assert (DiagramType.PORT in g.options) == (index == 1)
            assert (DiagramType.RADIATOR in g.options) == (index == 4)
        solve.assert_not_called()
        layer = top.layers[-1][0]
        with patch.object(layer, "setData", wraps=layer.setData) as unchanged:
            e._edit(
                "Test volume",
                lambda: e.designs.set_volume(
                    VolumeDefinition(VolumeMode.NET, Decimal("0.045678"))
                ),
            )
            unchanged.assert_not_called()
        assert solve.call_count == 1
        changed = g.traces
        assert changed and changed[0].result is not expected[0].result
        assert changed[1:] == expected[1:]
        solve.reset_mock()
        e.signal.step(1, False)
        assert solve.call_count == len(changed)
        assert g.traces and all(
            t.result is not u.result for t, u in zip(g.traces, changed, strict=True)
        )
        w.session.undo()
        w.session.undo()
        assert g.traces
        for trace, old in zip(g.traces, expected, strict=True):
            assert trace.result.prediction and old.result.prediction
            assert trace.result.prediction.spectrum and old.result.prediction.spectrum
            assert (
                trace.result.prediction.spectrum.pressure.tobytes()
                == old.result.prediction.spectrum.pressure.tobytes()
            )
        w.session.redo()
        assert e.designs.chamber and e.designs.chamber.volume
        assert e.designs.chamber.volume.manual_m3 == Decimal("0.045678")
    e._select_design(1)
    next(
        a
        for a in top.selector.title.choices.actions()
        if a.text() == DiagramType.PORT.value
    ).trigger()
    assert g.kinds[TOP] == DiagramType.PORT
    assert g.plots[TOP] is not top
    e._select_design(0)
    assert g.kinds[TOP] == DiagramType.RESPONSE and g.plots[TOP].state == view
    e._select_design(1)
    assert g.kinds[TOP] == DiagramType.PORT


def test_source_scope_follows_principle(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    e = w.enclosure
    g = e.graphs
    from loudspeakerstudio.models.enclosure import Principle

    g.set_principle(Principle.REFLEX)
    panel = g.plots[TOP]
    picker = panel.picker
    assert picker and picker.save_selection
    picker.save_selection({"Port"})
    g.set_principle(Principle.PASSIVE)
    assert g.plots[TOP] is panel and picker.hidden == set()
    assert picker.save_selection is not None
    picker.save_selection({"Passive radiator"})
    g.set_principle(Principle.CLOSED)
    assert picker.save_selection is None and not picker.hidden
    g.set_principle(Principle.REFLEX)
    assert picker.hidden == {"Port"}
    g.set_principle(Principle.PASSIVE)
    assert picker.hidden == {"Passive radiator"}


def test_dynamic_history_delivery(qtbot: QtBot, tmp_path: Path) -> None:
    panel = window(qtbot, tmp_path).enclosure.inputs
    spy = QSignalSpy(panel.history_changed)
    for index in range(12):
        host = QWidget(panel)
        key = uuid4()
        panel._field(QGridLayout(host), 0, key, "Displacement")
        panel.inputs.pop(key).history_changed.emit()
        host.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        assert spy.count() == index + 1


def test_identical_mass_inputs_and_drive_changes(qtbot: QtBot, tmp_path: Path) -> None:
    from loudspeakerstudio.application import enclosure_response
    from loudspeakerstudio.simulation.passive import balanced_mass

    path = tmp_path / "duplicate.lss"
    example(27).save(path)
    w = window(qtbot, tmp_path)
    assert w.session.open_project(path)
    w.enclosure_button.click()
    e = w.enclosure
    e._select_design(4)
    t = e.tuning
    assert t.request and t.suggested is not None
    original = t.request
    expected = t.suggested
    with patch.object(
        enclosure_response, "balanced_mass", wraps=balanced_mass
    ) as search:
        e._command("duplicate")
        assert len(e.designs.variants) == 6 and t.request
        independent = replace(original, model=replace(original.model))
        assert independent.model is not original.model
        assert t.request.same_balance_inputs(independent)
        assert t.request.same_balance_inputs(original)
        assert not t.request.same_balance_inputs(
            replace(original, original=original.original + 0.001)
        )
        assert not t.request.same_balance_inputs(replace(original, xmax=0))
        assert not t.request.same_balance_inputs(replace(original, xmech=0))
        assert t.suggested == expected and t.last_request == t.request
        search.assert_not_called()
        e.signal.step(1, False)
        assert t.request and not t.request.same_balance_inputs(original)
        assert t.suggested is None
        e._select_design(4)
        search.assert_called_once()
        assert t.suggested == t.request.suggest()


def test_dynamic_tuning_history_delivery(qtbot: QtBot) -> None:
    from loudspeakerstudio.application.session import ProjectSession
    from loudspeakerstudio.ui.enclosure_selection import EnclosureEdits
    from loudspeakerstudio.ui.tuning import TuningInputs

    panel = TuningInputs(EnclosureEdits(ProjectSession()))
    qtbot.addWidget(panel)
    spy = QSignalSpy(panel.history_changed)
    for index in range(12):
        host = QWidget(panel)
        panel.grid = QGridLayout(host)
        panel._field("length_m", "Length", "mm")
        panel.inputs.pop("length_m").history_changed.emit()
        host.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        assert spy.count() == index + 1


def test_cabinet_rebinds_response_legend(qtbot: QtBot, tmp_path: Path) -> None:
    from shiboken6 import isValid

    from loudspeakerstudio.models.enclosure import Principle

    w = window(qtbot, tmp_path)
    g = w.enclosure.pages[1]
    g.set_principle(Principle.REFLEX)
    panel = g.plots[TOP]
    picker = panel.picker
    assert picker and picker.save_selection is not None
    picker.save_selection({"Port"})
    panel.plot_legend.toggle(False)
    menu = panel.controls.menu
    labels = [a.text() for a in menu.actions()]
    assert labels.count("Legend") == 1
    for _ in range(4):
        old = panel.plot_legend
        previous = old.menu
        g.set_principle(Principle.PASSIVE)
        assert panel is g.plots[TOP] and not picker.hidden
        assert panel.plot_legend.mode == "auto"
        assert [a.text() for a in menu.actions()] == labels
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        assert not isValid(old) and not isValid(previous)
        g.set_principle(Principle.CLOSED)
        assert not hasattr(panel, "plot_legend")
        assert not any(a.text() == "Legend" for a in menu.actions())
        assert not picker.hidden and picker.save_selection is None
        g.set_principle(Principle.REFLEX)
        assert g.plots[TOP] is panel and picker.hidden == {"Port"}
        assert panel.plot_legend.mode == "hide"
        assert [a.text() for a in menu.actions()] == labels


def test_reserved_paths_match_full_clearance_mask(qtbot: QtBot) -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage, QPainter, QPainterPath, QPen

    from loudspeakerstudio.ui.inspection_overlay import _ReservedPaths

    cache = _ReservedPaths()
    paths = []
    for i in range(8):
        line = QPainterPath()
        line.moveTo(5, 20 + i * 15)
        line.cubicTo(58, i * 24, 101, 70, 168, 90)
        line.moveTo(100, i * 13)
        line.lineTo(170, i * 8)
        paths.append(line)

    def draw(lines: list[QPainterPath], width: int = 240, height: int = 176) -> None:
        images = []
        for reuse in [False, True]:
            image = QImage(width, height, QImage.Format.Format_Grayscale8)
            image.fill(0)
            with QPainter(image) as painter:
                painter.setPen(QPen(Qt.GlobalColor.white, 9))
                painter.fillRect(20, 30, 31, 44, Qt.GlobalColor.white)
                if reuse:
                    cache.draw(painter, image, lines)
                else:
                    for path in lines:
                        painter.drawPath(path)
                painter.drawEllipse(78, 36, 22, 22)
            images.append(image)
        assert images[0] == images[1]

    draw(paths)
    draw(paths[::-1])
    assert len(cache.stable) == 8
    key = cache.mask.cacheKey()
    draw(paths + [paths[0]])
    assert cache.mask.cacheKey() == key
    draw([*paths[:-1], paths[-1].translated(3, -9)])
    assert len(cache.stable) == 7
    draw(paths, 151, 134)
    draw(paths[:3])
    assert cache.mask.isNull() and not cache.previous
    draw(paths, 2100, 1024)
    assert cache.mask.isNull() and not cache.previous


def test_hidden_editor_does_not_change_visible_sources(
    qtbot: QtBot, tmp_path: Path
) -> None:
    from PySide6.QtCore import Qt

    path = tmp_path / "visibility.lss"
    example(27).save(path)
    w = window(qtbot, tmp_path)
    assert w.session.open_project(path)
    w.enclosure_button.click()
    e = w.enclosure
    e._select_design(1)
    rows = list(e.browser.rows.values())
    for i, row in enumerate(rows):
        if i != 1:
            row.setCheckState(0, Qt.CheckState.Unchecked)
    panel = e.graphs.plots[TOP]
    picker = panel.picker
    assert picker and "Port" in picker.available
    picker._toggle("Port", False)
    e._select_design(4)
    assert e.graphs.traces and len(e.graphs.traces) == 1
    assert "Port" in picker.hidden and "Port" not in {
        line.name for line in panel.curves
    }
    rows[4].setCheckState(0, Qt.CheckState.Checked)
    rows[1].setCheckState(0, Qt.CheckState.Unchecked)
    assert not picker.hidden and "Passive radiator" in picker.available
    picker._toggle("Driver", False)
    rows[1].setCheckState(0, Qt.CheckState.Checked)
    rows[4].setCheckState(0, Qt.CheckState.Unchecked)
    assert picker.hidden == {"Port"}
