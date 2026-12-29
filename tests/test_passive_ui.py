"""Passive workflow, direct edits, layout, independent loss data and history."""

from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import QRectF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox
from pytestqt.qtbot import QtBot
from test_component_properties import wheel
from test_enclosure_tuning import DIRECT
from test_enclosure_tuning_ui import enter
from test_enclosure_ui import window
from test_passive import TSP

from loudspeakerstudio.models import DriverDefinition, ThieleSmallParameters
from loudspeakerstudio.models.enclosure import Enclosures, Principle, Role
from loudspeakerstudio.models.ports import TuningMode
from loudspeakerstudio.models.specifications import Specifications
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.arrangements import Arrangement
from loudspeakerstudio.ui.diagram_layout import Position
from loudspeakerstudio.ui.enclosure_layout import DiagramType
from loudspeakerstudio.ui.export_chart import capture, plan_chart
from loudspeakerstudio.ui.export_legend import AUTO


def test_live_radiators(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    s, e = w.session, w.enclosure
    uid = s.add_from_library(DriverDefinition(model="Active", thiele_small=TSP))
    pr = s.add_from_library(
        DriverDefinition(
            model="Passive",
            classification="Passive Radiator",
            thiele_small=ThieleSmallParameters(
                mms_kg=0.04,
                cms_m_per_n=0.001,
                sd_m2=0.015,
                rms_kg_per_s=1.0,
                xmax_m=0.0005,
            ),
            specifications=Specifications(xmech_m=0.001),
        )
    )
    design = (
        Enclosures()
        .add_variant()
        .configure(Principle.PASSIVE)
        .set_volume(DIRECT)
        .assign(uid, Role.DRIVER)
        .assign(pr, Role.RADIATOR)
    )
    s.edit_enclosure(design, "Start")
    w.enclosure_button.click()
    e.tabs.setCurrentIndex(0)
    QApplication.processEvents()
    assert e.signal.isVisible() and e.graphs.arrangement == Arrangement.ONE_TWO
    e.tabs.setCurrentIndex(0)
    t = e.tuning
    assert t.mode.itemText(2).startswith("Balanced")
    assert s.project.enclosures == design
    t.mode.setCurrentIndex(2)
    e.radiator_quantity.setValue(2)
    c = e.designs.chamber
    assert c
    assert len(c.radiators) == 2 and e.radiators.rows.count() == 1
    target = t.inputs["radiator_target_hz"]
    a = t.inputs["added_kg"]
    QApplication.processEvents()
    original_rows = (a.geometry(), target.geometry())
    enter(target, "28")
    QApplication.processEvents()
    assert original_rows == (a.geometry(), target.geometry())
    current = e.designs.chamber
    assert current and current.radiator_mode == TuningMode.TARGET
    assert t.inputs["added_kg"] is a
    previous = a.text()
    with patch(
        "loudspeakerstudio.application.enclosure_response.balanced_mass"
    ) as optimizer:
        w.activateWindow()
        qtbot.waitUntil(w.isActiveWindow)
        e.viewport_scroll.ensureWidgetVisible(a)
        QTest.mouseClick(a, Qt.MouseButton.LeftButton)
        QApplication.processEvents()
        wheel(a)
        assert a.hasFocus() and t.inputs["added_kg"] is a
        updated = e.designs.chamber
        assert updated and updated.radiator_mode == TuningMode.FIXED
        assert a.text() != previous and target.isEnabled()
        assert len({i.added_kg for i in updated.radiators}) == 1
        assert not optimizer.called
    enter(a, "35")
    e.graphs.arrange(Arrangement.FOUR)
    right = Position.MIDDLE_RIGHT
    assert e.graphs.kinds[right] == DiagramType.RADIATOR
    panel = e.graphs.plots[right]
    assert "exceeded" in panel.inspection.overlay.accessibleDescription()
    assert [x.name for x in panel.curves] == ["Peak per radiator", "Xmax", "Xmech"]
    main = e.graphs.plots[Position.TOP_LEFT]
    assert [x.name for x in main.curves] == [
        "Driver",
        "Passive radiator",
        "Total",
    ]
    for theme in (DARK, LIGHT):
        w.apply_theme(theme)
        QApplication.processEvents()
        for chart in (panel, main):
            traces = capture(chart, "PR", theme, set(range(len(chart.curves))))
            assert plan_chart(traces, QRectF(0, 0, 1000, 600), AUTO, True, True).strokes
    t.advanced.click()
    enter(t.inputs["radiator_ql"], "12")
    enter(t.inputs["radiator_qa"], "20")
    assert e.designs.chamber and e.designs.chamber.port.ql == 7
    before = e.designs
    path = tmp_path / "test.lss"
    s.save(path)
    e.principle.setCurrentIndex(1)
    assert e.designs.chamber and e.designs.chamber.radiator_qa == 20
    s.undo()
    assert e.designs == before
    s.redo()
    assert e.designs.chamber and e.designs.chamber.principle == Principle.REFLEX
    assert s.open_project(path)
    w.enclosure_button.click()
    assert e.designs == before
    answer = e.graphs.result.prediction
    assert answer and answer.spectrum and answer.spectrum.passive
    assert answer.spectrum.passive.load.ql == 12
    assert answer.spectrum.passive.load.unit.mass == pytest.approx(0.075)
    assert answer.spectrum.passive.load.count == 2
    other = s.add_from_library(
        DriverDefinition(classification="Passive Radiator", model="Alternate")
    )
    with pytest.raises(ValueError, match="Confirm"):
        e.designs.assign(other, Role.RADIATOR)
    active = e.designs.chamber
    assert active
    old = replace(
        active,
        instances=(
            *active.drivers,
            active.radiators[0],
            replace(active.radiators[1], added_kg=0.01),
        ),
    )
    with pytest.raises(ValueError, match="common mass"):
        e.designs.set_tuning(old)
    # Construct historical data directly, including two distinct model IDs.
    for model in (pr, other):
        legacy = replace(
            old,
            instances=(
                *old.instances[:-1],
                replace(old.instances[-1], driver_id=model),
            ),
        )
        v = before.variant
        assert v
        historic = replace(before, variants=(replace(v, chambers=(legacy,)),))
        s.edit_enclosure(historic, "Open legacy")
        s.save(path)
        assert s.open_project(path)
        w.enclosure_button.click()
        assert e.designs == historic
        assert (
            "added_kg" not in t.inputs
            and not t.inputs["radiator_target_hz"].isEnabled()
        )
        assert "Legacy" in e.graphs.result.message and not e.graphs.result.prediction
        assert e.radiators.rows.count() == (1 if model == pr else 2)
        with pytest.raises(ValueError):
            historic.radiator_quantity(pr, 3)
        with patch.object(
            QMessageBox, "exec", return_value=QMessageBox.StandardButton.Cancel
        ):
            assert not e.assign_existing(pr, Role.RADIATOR)
        assert e.designs == historic
        with patch.object(
            QMessageBox, "exec", return_value=QMessageBox.StandardButton.Yes
        ):
            assert e.assign_existing(pr, Role.RADIATOR)
        cleaned = e.designs.chamber
        assert cleaned and not cleaned.legacy_radiators
        assert [(i.driver_id, i.added_kg) for i in cleaned.radiators] == [(pr, 0)] * 2
        assert cleaned.drivers == active.drivers and e.graphs.result.prediction
        s.undo()
        assert e.designs == historic
        s.redo()
        assert e.designs.chamber == cleaned
