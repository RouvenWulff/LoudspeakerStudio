"""Bidirectional vent edits keep the original focused numeric widget."""

from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from PySide6.QtCore import QRectF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from test_component_properties import wheel
from test_enclosure_recommendations import B
from test_enclosure_tuning import BOX, ROUND
from test_enclosure_ui import choose, window
from test_enclosure_v64 import type_value
from test_numeric_edit import scroll

from loudspeakerstudio.models import DriverDefinition
from loudspeakerstudio.models.ports import TuningMode, port_result
from loudspeakerstudio.models.volume import resolve_port
from loudspeakerstudio.simulation.alignments import _attempt
from loudspeakerstudio.simulation.port_design import BORES_MM, Mount, select_port
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.arrangements import Arrangement
from loudspeakerstudio.ui.curve_styles import driver
from loudspeakerstudio.ui.diagram_layout import Position
from loudspeakerstudio.ui.export_chart import capture, plan_chart
from loudspeakerstudio.ui.export_legend import AUTO


@pytest.mark.parametrize("key", ["target_hz", "length_m"])
def test_first_wheel_keeps_focus(qtbot: QtBot, tmp_path: Path, key: str) -> None:
    w = window(qtbot, tmp_path)
    w.session.add_from_library(DriverDefinition(thiele_small=B))
    w.enclosure_button.click()
    choose(w)
    e = w.enclosure
    e.principle.setCurrentIndex(1)
    w.raise_()
    w.activateWindow()
    if QApplication.platformName() == "cocoa" and not w.isActiveWindow():
        # A non-foreground test process can have no Qt active window.
        QApplication.setActiveWindow(w)
    qtbot.waitUntil(w.isActiveWindow)
    field = e.tuning.inputs[key]
    e.viewport_scroll.ensureWidgetVisible(field)
    QApplication.processEvents()
    QTest.mouseClick(field, Qt.MouseButton.LeftButton)
    assert field.hasFocus() and e.designs.chamber and e.designs.chamber.automatic
    old = field.text()
    wheel(field)
    assert e.designs.chamber and not e.designs.chamber.automatic
    assert e.tuning.inputs[key] is field
    assert QApplication.focusWidget() is field
    assert field.text() != old

    before = Decimal(field.text())
    step = Decimal(".1" if key == "target_hz" else "1")
    QTest.keyClick(field, Qt.Key.Key_Up, Qt.KeyboardModifier.ShiftModifier)
    assert Decimal(field.text()) == before + 10 * step
    assert scroll(field, mods=Qt.KeyboardModifier.ShiftModifier, dy=-120)
    assert Decimal(field.text()) == before
    field.setSelection(0, 2)
    for phase in (Qt.ScrollPhase.ScrollBegin, Qt.ScrollPhase.ScrollUpdate):
        assert scroll(field, dy=0, pixel=10, phase=phase)
    assert scroll(field, dy=0, phase=Qt.ScrollPhase.ScrollEnd)
    assert Decimal(field.text()) == before + step
    assert field.selectionStart() == 0 and len(field.selectedText()) == 2
    other = e.tuning.inputs["wall_m"]
    QTest.mouseClick(other, Qt.MouseButton.LeftButton)
    assert QApplication.focusWidget() is other and not scroll(field)


def test_direction_and_custom_bore(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    s, e = w.session, w.enclosure
    s.add_from_library(DriverDefinition(thiele_small=B))
    w.enclosure_button.click()
    choose(w)
    t = e.tuning
    fb, length = t.inputs["target_hz"], t.inputs["length_m"]
    assert t.bore.isEditable() and not t.mode.isVisible()
    assert (
        sum(
            t.bore.itemData(i, Qt.ItemDataRole.AccessibleDescriptionRole)
            == "Recommended"
            for i in range(t.bore.count())
        )
        == 1
    )
    original = e.designs
    for field in [fb, length]:
        type_value(field, field.text())
        assert e.designs == original
    t.bore.setCurrentIndex(BORES_MM.index(60))
    t.bore.activated.emit(t.bore.currentIndex())
    assert e.designs.chamber and e.designs.chamber.port.diameter_m == 0.06
    type_value(t.inputs["diameter_m"], "62,5")
    assert e.designs.chamber.automatic and not e.designs.chamber.port.auto_size
    type_value(fb, "35")
    c = e.designs.chamber
    assert c and c.port.mode == TuningMode.TARGET and c.port.target_hz == 35
    assert resolve_port(c, s.project).fb_hz != 35
    first = length.text()
    type_value(e.inputs.inputs["net_volume"], "24")
    assert length.text() != first and fb.text() == "35.00"
    before = e.designs
    QTest.keyClick(length, Qt.Key.Key_Up)
    fixed = e.designs
    assert fixed.chamber and fixed.chamber.port.mode == TuningMode.FIXED
    s.undo()
    assert e.designs == before
    s.redo()
    assert e.designs == fixed
    value = length.text()
    target = fb.text()
    type_value(t.inputs["diameter_m"], "64")
    assert length.text() == value and fb.text() != target
    for i in [1, 2, 0]:
        e.tabs.setCurrentIndex(i)
        assert length.text() == value and t.inputs["length_m"] is length
    e.principle.setCurrentIndex(0)
    e.principle.setCurrentIndex(1)
    c = e.designs.chamber
    assert c and c.port.mode == TuningMode.FIXED
    path = tmp_path / "direction.lss"
    s.save(path)
    e.browser.buttons["duplicate"].click()
    assert e.designs.chamber.port == c.port
    assert s.open_project(path)
    assert e.designs.chamber == c
    t.alignment.setCurrentIndex(0)
    assert e.designs.chamber.automatic and e.designs.chamber.port.diameter_m == 0.064


def test_signal_history(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    s, e = w.session, w.enclosure
    uid = s.add_from_library(DriverDefinition(thiele_small=B))
    w.enclosure_button.click()
    choose(w)
    sig = e.signal
    rs = sig.resistance
    assert rs.isVisible() and rs.text() == "0.5"
    old = e.designs.chamber
    assert old
    type_value(rs, "0,1")
    assert e.designs.variant and e.designs.variant.resistance_ohm == 0.1
    assert e.designs.chamber and old.volume != e.designs.chamber.volume
    first = e.designs.chamber
    QTest.keyClick(rs, Qt.Key.Key_Up)
    assert e.designs.chamber.volume != first.volume
    assert e.designs.chamber.port.target_hz != first.port.target_hz
    QTest.keyClick(rs, Qt.Key.Key_Down)
    assert e.designs.chamber == first
    QTest.keyClick(rs, Qt.Key.Key_Up, Qt.KeyboardModifier.ShiftModifier)
    assert rs.text() == "1.1"
    type_value(rs, "0")
    QTest.keyClick(rs, Qt.Key.Key_Down)
    assert rs.text() == "0"
    type_value(rs, "0.5")
    e.tuning.alignment.setCurrentIndex(1)
    manual = e.designs.chamber
    type_value(rs, "1.2")
    assert e.designs.chamber == manual
    s.undo()
    assert rs.text() == "0.5"
    s.redo()
    assert rs.text() == "1.2"
    misses = select_port.cache_info().misses, _attempt.cache_info().misses
    sig.enabled.click()
    assert sig.capacitance.text() == "390" and sig.esr.text() == "0.0"
    type_value(sig.capacitance, "680")
    sig.enabled.click()
    sig.enabled.click()
    assert sig.capacitance.text() == "680"
    type_value(sig.field, "5.66")
    assert misses == (select_port.cache_info().misses, _attempt.cache_info().misses)
    sig.capacitance.setFocus()
    sig.capacitance.selectAll()
    QTest.keyClick(sig.capacitance, Qt.Key.Key_Backspace)
    QTest.keyClick(sig.capacitance, Qt.Key.Key_Tab)
    sig.enabled.click()
    sig.enabled.click()
    assert not sig.capacitance.text() and not e.graphs.result.prediction
    assert s.project.get_driver(uid).definition.thiele_small == B
    path = tmp_path / "rs.lss"
    s.save(path)
    e.browser.buttons["duplicate"].click()
    assert e.designs.variant.resistance_ohm == 1.2
    assert s.open_project(path)
    assert e.designs.variant.resistance_ohm == 1.2 and not sig.capacitance.text()


@pytest.mark.parametrize("direct", [False, True])
def test_adjacent_candidates(direct: bool) -> None:
    net = Decimal(".035")
    for hz in range(34, 50):
        p = replace(ROUND, mode=TuningMode.TARGET, target_hz=hz)
        precise = port_result(p, BOX, net, direct=direct)
        assert precise.physical_m
        low = int(precise.physical_m * 1000)
        actual = port_result(replace(p, whole_mm=True), BOX, net, direct=direct)
        candidates = [
            port_result(replace(ROUND, length_m=n / 1000), BOX, net, direct=direct)
            for n in (low, low + 1)
        ]
        assert all(g.fb_hz for g in candidates)
        assert actual == min(candidates, key=lambda g: abs((g.fb_hz or 0) - hz))
        assert actual.physical_m != precise.physical_m and actual.fb_hz != hz
        assert (candidates[0].net_m3 == candidates[1].net_m3) == direct


def test_constrained_design() -> None:
    p = replace(ROUND, target_hz=38, mode=TuningMode.TARGET)
    mount = Mount(BOX, "height", Decimal(0))
    pick = select_port(
        replace(B, xmax_m=0.004), 50, 1, 1, 0.5, Decimal(".035"), p, mount
    )
    assert pick and pick.geometry.fits and pick.geometry.net_m3 == Decimal(".035")
    assert pick.geometry.physical_m and pick.geometry.physical_m * 1000 % 1 == 0
    short = select_port(
        B,
        None,
        1,
        1,
        0,
        Decimal(".035"),
        p,
        Mount(replace(BOX, depth=0.04), "height", Decimal(0)),
    )
    assert short and "Rear clearance below one bore." in short.notes
    assert (
        select_port(
            B,
            None,
            1,
            1,
            0,
            Decimal(".035"),
            p,
            Mount(replace(BOX, depth=0.038), "height", Decimal(0)),
        )
        is None
    )
    limited = select_port(B, None, 1, 1, 0, Decimal(".035"), p)
    assert limited and limited.rating.basis == "reference only" and limited.notes


def test_limit_export(qtbot: QtBot, tmp_path: Path) -> None:
    from loudspeakerstudio.models.specifications import Specifications

    w = window(qtbot, tmp_path)
    e = w.enclosure
    w.session.add_from_library(
        DriverDefinition(
            thiele_small=replace(B, xmax_m=0.02),
            specifications=Specifications(xmech_m=0.04),
        )
    )
    w.enclosure_button.click()
    choose(w)
    e.tabs.setCurrentIndex(0)
    e.graphs.arrange(Arrangement.FOUR)
    for theme in (LIGHT, DARK):
        w.apply_theme(theme)
        QApplication.processEvents()
        for pos, n in [(Position.MIDDLE_LEFT, 3), (Position.MIDDLE_RIGHT, 2)]:
            panel = e.graphs.plots[pos]
            plan = plan_chart(
                capture(panel, "Limits", theme, set(range(n))),
                QRectF(0, 0, 900, 450),
                AUTO,
                True,
                True,
            )
            assert len(plan.annotations) == n - 1
            for i in range(1, n):
                pen = panel.layers[i][0].opts["pen"]
                assert pen.color() == driver(2 - i, theme)
                assert pen.dashPattern() == ([4.0, 2.0] if i == 1 else [8.0, 3.0])
                assert pen.widthF() == 1.5 * panel.devicePixelRatioF()
                assert plan.strokes[i].key.pen().dashPattern() == pen.dashPattern()


def test_legacy_settings() -> None:
    from loudspeakerstudio.models.enclosure import Enclosures, Principle
    from loudspeakerstudio.persistence._enclosure import (
        decode_enclosures,
        encode_enclosures,
    )

    designs = Enclosures().add_variant().set_resistance(0).configure(Principle.REFLEX)
    assert designs.chamber
    designs = designs.set_tuning(
        replace(
            designs.chamber, port=replace(ROUND, length_m=0.12642, diameter_m=0.06123)
        )
    )
    raw = encode_enclosures(designs)
    assert "resistance_ohm" not in str(raw)
    restored = decode_enclosures(raw)
    assert restored == designs
    assert restored.variant and restored.variant.resistance_ohm == 0
    assert restored.chamber and restored.chamber.port.length_m == 0.12642
    assert not restored.chamber.port.whole_mm and not restored.chamber.port.auto_size
    with pytest.raises(ValueError):
        restored.set_resistance(-0.1)


def test_port_screen_and_topology() -> None:
    import numpy as np

    from loudspeakerstudio.simulation.bass_reflex import Vent
    from loudspeakerstudio.simulation.closed_box import Drive, predict

    motor = replace(B, xmax_m=0.005)
    for s, p in [(1, 1), (1, 2), (2, 1), (2, 3)]:
        pick = select_port(
            motor, 40, s, p, 0.5, Decimal(".02") * s * p, replace(ROUND, target_hz=42)
        )
        assert pick
        g = pick.geometry
        assert g.fb_hz and g.area_m2
        data = predict(
            motor,
            Drive(0.02 * s * p, 1, s, p, resistance_ohm=0.5),
            Vent(g.fb_hz, float(g.area_m2), pick.port.count),
        ).spectrum
        assert data and data.reflex and data.excursion_peak is not None
        assert pick.rating.speed_per_volt == pytest.approx(
            data.reflex.speed_peak.max(), rel=0.0001
        )
        band = data.hz >= g.fb_hz
        watts = data.input_w - 0.5 * abs(data.current) ** 2
        assert pick.rating.rms == pytest.approx(
            min(
                0.005 / np.max(data.excursion_peak[band]),
                (40 * s * p / np.max(watts[band])) ** 0.5,
            ),
            rel=0.0001,
        )
