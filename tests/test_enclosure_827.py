"""Regression checks for the shared port editor and orthographic drawing."""

from dataclasses import replace
from decimal import Decimal, localcontext
from math import pi
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, QRectF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel
from pytestqt.qtbot import QtBot
from test_cabinet import REFERENCE
from test_enclosure_tuning import BOX, RECT, ROUND
from test_enclosure_tuning_ui import enter
from test_enclosure_ui import window

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import DriverDefinition, ThieleSmallParameters
from loudspeakerstudio.models.cabinet import Cabinet
from loudspeakerstudio.models.enclosure import (
    Enclosures,
    Principle,
    Role,
    VolumeDefinition,
    VolumeMode,
)
from loudspeakerstudio.models.ports import Ends, TuningMode
from loudspeakerstudio.models.volume import balance, effective_volume, resolve_port
from loudspeakerstudio.ui.appearance import LIGHT
from loudspeakerstudio.ui.enclosure_form import litres
from loudspeakerstudio.ui.quick_entry import QuickEntry


def test_design_ports_and_history(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    w.enclosure_button.click()
    e = w.enclosure
    e.tabs.setCurrentIndex(1)
    t = e.tuning
    s = w.session
    s.edit_enclosure(Enclosures().add_variant().set_cabinet(BOX), "Box")
    assert not t.isVisible()
    e.principle.setCurrentIndex(1)
    assert t.isVisible()
    e.inputs.displacement.click()
    assert e.inputs.port_volume.isVisible() and e.inputs.port_volume.text() == "—"
    assert not t.shape.isVisible()
    e.components.select(e.components.scene.parts[0].id)
    assert not t.mode.isVisible() and t.shape.isVisible()
    for key, text in [("diameter_m", "60"), ("wall_m", "2"), ("length_m", "160")]:
        enter(t.inputs[key], text)
    c = e.designs.chamber
    assert c and c.port == ROUND
    assert (
        e.inputs.port_volume.text() == "0.45"
        and "geometry" in e.inputs.port_volume.toolTip()
    )
    assert e.view.values[2].text() == "0.5 L" and e.view.values[-1].text() == "34.5 L"
    assert "34.68 Hz" in e.view.values[4].text()
    assert t.inputs["count"].isReadOnly()
    # Load an existing identical pair. Individual edits now require propagation.
    s.edit_enclosure(
        e.designs.set_tuning(replace(c, port=replace(c.port, count=2))), "Pair"
    )
    c = e.designs.chamber
    assert c and c.port.count == 2
    b = balance(c, s.project)
    occupied = 2 * pi * 32**2 * 141 / 1e9
    assert float(b.net or 0) == pytest.approx(0.035 - occupied, abs=1e-14)
    assert e.inputs.port_volume.text() == "0.91"
    e.tabs.setCurrentIndex(0)
    assert not e.view.isVisible() and not t.mode.isVisible()
    assert t.inputs["count"].text() == "2" and t.readout.cells[-1][1].text() == "0.91 L"
    enter(t.inputs["length_m"], "180")
    e.tabs.setCurrentIndex(1)
    assert t.inputs["length_m"].text() == "180"
    s.undo()
    assert e.designs.chamber == c
    s.redo()
    assert t.inputs["length_m"].text() == "180"
    t.shape.setCurrentIndex(1)
    t.apply_ports.click()
    assert e.inputs.port_volume.text() == "—" and e.view.values[-1].text() == "35.0 L"
    enter(t.inputs["width_m"], "45")
    enter(t.inputs["height_m"], "40")
    enter(t.inputs["length_m"], "160")
    t.apply_ports.click()
    assert e.designs.chamber and e.designs.chamber.port == RECT
    assert e.inputs.port_volume.text() == "0.61"
    assert (
        balance(e.designs.chamber, s.project).net
        == Decimal(".035") - Decimal(2 * 49 * 44 * 141) / 10**9
    )
    t.ends.setCurrentIndex(3)
    enter(t.inputs["correction_m"], "35,123")
    t.apply_ports.click()
    saved = e.designs
    assert (
        saved.chamber
        and saved.chamber.port.ends == Ends.MANUAL
        and saved.chamber.port.correction_m == 0.035123
    )
    s.edit_enclosure(saved.add_variant(duplicate=True), "Duplicate")
    e.components.select(e.components.scene.parts[0].id)
    enter(t.inputs["length_m"], "177")
    t.apply_ports.click()
    assert e.designs.variants[0] == saved.variant
    modified = e.designs
    e.components.select(None)
    for index in (0, 2):
        e.principle.setCurrentIndex(index)
        assert not e.inputs.port_volume.isVisible()
        assert t.isVisible() == (index == 2)
        assert not t.shape.isVisible() if index == 0 else "diameter_m" not in t.inputs
    e.principle.setCurrentIndex(1)
    assert e.designs == modified
    s.save(tmp_path / "ports.lss")
    restored = ProjectSession()
    assert (
        restored.open_project(tmp_path / "ports.lss")
        and restored.project.enclosures == modified
    )


def test_design_target_length(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    w.enclosure_button.click()
    s = w.session
    e = w.enclosure
    e.tabs.setCurrentIndex(1)
    t = e.tuning
    d = Enclosures().add_variant().configure(Principle.REFLEX).set_cabinet(BOX)
    assert d.chamber
    s.edit_enclosure(d.set_tuning(replace(d.chamber, port=ROUND)), "Duct")
    e.tabs.setCurrentIndex(0)
    enter(t.inputs["target_hz"], "38")
    e.tabs.setCurrentIndex(1)
    e.components.select(e.components.scene.parts[0].id)
    assert t.hardware.isVisible()
    assert not t.mode.isVisible() and "target_hz" in t.inputs and "length_m" in t.inputs
    length = t.inputs["length_m"]
    assert length.text() == "126" and not length.isReadOnly()
    original = e.designs
    enter(t.inputs["diameter_m"], "65")
    assert length.text() not in ("—", "126")
    c = e.designs.chamber
    assert c and c.port.mode == TuningMode.TARGET and c.port.target_hz == 38
    assert original.chamber and c.port.length_m == original.chamber.port.length_m
    r = resolve_port(c, s.project)
    assert (
        r.fb_hz
        and r.fb_hz != 38
        and t.readout.cells[2][1].text() == f"{r.fb_hz:.2f} Hz"
        and r.net_m3 == effective_volume(c, s.project).net_m3
    )
    assert length.text() == str(round(float(r.physical_m or 0) * 1000))
    enter(t.inputs["diameter_m"], "500")
    assert length.text() == "" and t.message.text() and t.message.isVisible()
    assert e.designs.chamber and e.designs.chamber.port.target_hz == 38
    s.undo()
    assert e.designs.chamber == c
    e.tabs.setCurrentIndex(0)
    assert (
        t.inputs["target_hz"].text() == "38.00"
        and t.inputs["diameter_m"].text() == "65"
    )
    e.inputs.volume_mode.setCurrentIndex(1)
    manual = Decimal(".035123456789123456789123456789")
    s.edit_enclosure(
        e.designs.set_volume(VolumeDefinition(VolumeMode.NET, manual)), "Manual"
    )
    e.tabs.setCurrentIndex(1)
    assert not e.inputs.port_row.isVisible() and t.isVisible()
    enter(t.inputs["wall_m"], "3")
    assert (
        e.designs.chamber
        and resolve_port(e.designs.chamber, s.project).net_m3 == manual
    )
    assert e.manual_view.target.text() == "Target 35.1 L · H × W × D (mm)"
    assert e.designs.chamber.port.target_hz == 38


def test_radiator_controls(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    w.enclosure_button.click()
    s = w.session
    e = w.enclosure
    e.tabs.setCurrentIndex(1)
    uid = s.add_from_library(
        DriverDefinition(
            classification="Passive Radiator",
            thiele_small=ThieleSmallParameters(
                mms_kg=0.04, cms_m_per_n=0.001, sd_m2=0.015
            ),
        )
    )
    d = (
        Enclosures()
        .add_variant()
        .set_cabinet(BOX)
        .configure(Principle.PASSIVE)
        .assign(uid, Role.RADIATOR)
        .assign(uid, Role.RADIATOR)
    )
    assert d.chamber
    first, second = d.chamber.instances
    s.edit_enclosure(d.override(second.id, 0.00014), "Radiators")
    assert "(2)" in e.radiators.title.text() and e.view.values[2].text() == "0.1 L"
    assert not e.radiators.isVisible() and not e.tuning.hardware.isVisible()
    e.components.select(second.id)
    assert e.tuning.isVisible() and e.tuning.hardware.isVisible()
    assert e.components.isVisible()
    assert not e.radiators.isVisible()
    enter(e.tuning.inputs["added_kg"], "12.5")
    e.tuning.mode.setCurrentIndex(1)
    enter(e.tuning.inputs["radiator_target_hz"], "28")
    before = e.designs
    e.tabs.setCurrentIndex(1)
    assert e.tuning.isVisible() and e.inputs.inputs[second.id].text() == "0.14"
    e.tabs.setCurrentIndex(0)
    assert e.empty.isVisible()
    e.tabs.setCurrentIndex(1)
    assert (
        e.designs == before
        and e.tuning.mass_line
        and "each" in e.tuning.mass_line.text()
    )


@pytest.mark.parametrize(
    ("m3", "result"),
    [
        (".043549608", "43.5 L"),
        (".041799608", "41.8 L"),
        (".00014", "0.1 L"),
        (".05", "50.0 L"),
        (".000000002", "0.000002 L"),
        (".012344999999999999999999999999999999", "12.3 L"),
    ],
)
def test_volume_format(m3: str, result: str) -> None:
    assert litres(Decimal(m3)) == result
    with localcontext(prec=12):
        assert Decimal(litres(Decimal(m3), full=True).split()[0]) / 1000 == +Decimal(m3)


def test_precision_survives_focus_history_and_reload(
    qtbot: QtBot, tmp_path: Path
) -> None:
    w = window(qtbot, tmp_path)
    w.enclosure_button.click()
    s = w.session
    e = w.enclosure
    e.tabs.setCurrentIndex(1)
    uid = s.add_driver()
    value = Decimal(".04354960812345678901234567890123456789")
    d = (
        Enclosures()
        .add_variant()
        .set_cabinet(replace(REFERENCE, bracing=0.00000000123))
        .assign(uid, Role.DRIVER)
    )
    assert d.chamber
    key = d.chamber.drivers[0].id
    d = d.override(key, 0.00014000042).set_volume(
        VolumeDefinition(VolumeMode.NET, value)
    )
    s.edit_enclosure(d, "Precise")
    f = e.inputs.inputs["net_volume"]
    assert (
        e.manual_view.target.text() == "Target 43.5 L · H × W × D (mm)"
        and e.manual_view.target.toolTip() == "43.5496081235 L"
    )
    for _ in range(5):
        e.inputs.volume_mode.setCurrentIndex(0)
        e.inputs.displacement.setChecked(True)
        assert (
            e.inputs.inputs[key].text() == "0.14"
            and e.inputs.inputs["bracing"].text() == "0.00000123"
        )
        for field in (e.inputs.inputs[key], e.inputs.inputs["bracing"]):
            field.setFocus()
            e.design_box.setFocus()
        e.tabs.setCurrentIndex(0)
        e.inputs.volume_mode.setCurrentIndex(1)
        e.tabs.setCurrentIndex(1)
        f.setFocus()
        e.design_box.setFocus()
        assert e.designs == d
    path = tmp_path / "exact.lss"
    s.save(path)
    restored = ProjectSession()
    assert restored.open_project(path)
    assert restored.project.enclosures == d


def test_quick_entry_displacement(qtbot: QtBot) -> None:
    parent = QLabel()
    qtbot.addWidget(parent)
    dialog = QuickEntry(parent, Role.DRIVER, LIGHT)
    dialog.show()
    dialog.advanced.click()
    QApplication.processEvents()
    field = dialog.fields["displacement_m3"]
    field.setFocus()
    QTest.keyClicks(field, "0,00123")
    dialog.fields["model"].setFocus()
    assert field.text() == "0.00123"
    dialog.fields["model"].setText("Second edit")
    assert dialog.definition.specifications.displacement_m3 == 0.00000123
    field.setFocus()
    assert field.text() == "0,00123"
    dialog.reject()


@pytest.mark.parametrize("size", [(820, 600), (1440, 900), (1920, 1080)])
def test_three_views(qtbot: QtBot, tmp_path: Path, size: tuple[int, int]) -> None:
    w = window(qtbot, tmp_path)
    w.resize(*size)
    w.enclosure_button.click()
    e = w.enclosure
    e.tabs.setCurrentIndex(1)
    e.create_button.click()
    e.closed.mode.setCurrentIndex(0)
    e.inputs.volume_mode.setCurrentIndex(0)
    v = e.view
    assert [v.views.itemText(i) for i in range(4)] == [
        "Combined",
        "Front",
        "Side Section",
        "Rear",
    ]
    for h, width, depth in [
        (800, 235, 340),
        (380, 245, 275),
        (480, 320, 105),
        (220, 880, 320),
        (350, 200, 950),
    ]:
        cabinet = Cabinet(
            height=h / 1000,
            width=width / 1000,
            depth=depth / 1000,
            thickness=0.019,
            recess=0.030,
            front=0.026,
            left=0.017,
            right=0.023,
        )
        w.session.edit_enclosure(e.designs.set_cabinet(cabinet), "Geometry")
        QApplication.processEvents()
        before = w.session.project
        labels = []
        bodies = []
        keys = set()
        factor = None
        for drawing, span, near, inside in zip(
            v.strip.drawings,
            (width, depth, width),
            (17, 26, 23),
            (width - 40, depth - 45, width - 40),
            strict=True,
        ):
            drawing.repaint()
            projection = drawing.layout_data()
            assert projection and drawing.isVisible()
            rect, air = projection.outline, projection.air
            if factor is None:
                factor = rect.height() / h
            assert rect.width() == pytest.approx(span * factor, abs=1e-9)
            assert air.width() == pytest.approx(inside * factor, abs=1e-9)
            assert air.left() - rect.left() == pytest.approx(near * factor, abs=1e-9)
            assert air.height() == pytest.approx((h - 68) * factor, abs=1e-9)
            assert rect.bottom() - projection.floor == pytest.approx(
                30 * factor, abs=1e-9
            )
            origin = drawing.mapTo(v, QPoint())
            bodies.append(rect.translated(origin))
            for target, key, internal in drawing.targets:
                assert QRectF(drawing.rect()).contains(target)
                labels.append(target.translated(origin))
                keys.add((key, internal))
        assert len(keys) == len(labels) == 6
        assert all(sum(a.intersects(b) for b in labels) == 1 for a in labels)
        assert not any(a.intersects(b) for a in labels for b in bodies)
        front, side, rear = bodies
        assert front.top() == side.top() == rear.top()
        assert front.bottom() == side.bottom() == rear.bottom()
        assert front.right() < side.left() and side.right() < rear.left()
        assert side.left() - front.right() == pytest.approx(
            rear.left() - side.right(), abs=1e-9
        )
        for index in (1, 2, 3, 0):
            v.views.setCurrentIndex(index)
            QApplication.processEvents()
            v.drawing.repaint()
            full = v.drawing.layout_data()
            assert full and full.outline.height() >= front.height() - 1e-8
            if index:
                assert not v.rear.isVisible() and not v.side.isVisible()
                assert len(v.drawing.targets) == 4
                assert all(
                    QRectF(v.drawing.rect()).contains(r)
                    for r, _, _ in v.drawing.targets
                )
        assert w.session.project is before


def test_dimension_links(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    w.enclosure_button.click()
    e = w.enclosure
    e.tabs.setCurrentIndex(1)
    w.session.edit_enclosure(Enclosures().add_variant().set_cabinet(REFERENCE), "Box")
    for index in (0, 1, 2, 3, 0):
        e.view.views.setCurrentIndex(index)
        QApplication.processEvents()
        for drawing in e.view.strip.drawings:
            if not drawing.isVisible():
                continue
            drawing.repaint()
            for rect, key, internal in drawing.targets.copy():
                QTest.mouseDClick(
                    drawing, Qt.MouseButton.LeftButton, pos=rect.center().toPoint()
                )
                assert e.inputs.internal == internal
                field = e.inputs.inputs[key]
                assert field.selectedText() == field.text() != ""
    rear = e.view.rear
    rear.repaint()
    target = next(r for r, k, inside in rear.targets if k == "width" and inside)
    QTest.mouseDClick(rear, Qt.MouseButton.LeftButton, pos=target.center().toPoint())
    field = e.inputs.inputs["width"]
    QTest.keyClicks(field, "205")
    assert all(
        d.geometry_data.clear == (0.732, 0.205, 0.302) for d in e.view.strip.drawings
    )
    QTest.keyClick(field, Qt.Key.Key_Return)
    assert e.designs.chamber and e.designs.chamber.cabinet.width == 0.243
    w.session.undo()
    assert e.designs.chamber.cabinet == REFERENCE


def test_narrow_drawing_keeps_selector(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    w.resize(820, 600)
    w.enclosure_button.click()
    e = w.enclosure
    e.tabs.setCurrentIndex(1)
    w.session.edit_enclosure(Enclosures().add_variant().set_cabinet(REFERENCE), "Box")
    e.panes.moveSplitter(340, 2)
    view = e.view
    bar = view.drawing_scroll.horizontalScrollBar()
    qtbot.waitUntil(lambda: bar.maximum() > 0)
    bar.setValue(bar.maximum())
    QApplication.processEvents()
    assert view.views.visibleRegion().boundingRect() == view.views.rect()
    assert view.rear.visibleRegion().boundingRect() == view.rear.rect()
    view.views.setCurrentIndex(3)
    qtbot.waitUntil(lambda: bar.maximum() == 0)
    assert view.drawing.view == 2
    view.views.setCurrentIndex(0)
    w.resize(1440, 900)
    e.panes.moveSplitter(320, 2)
    qtbot.waitUntil(lambda: bar.maximum() == 0)
