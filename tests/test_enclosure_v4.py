"""Focused Alpha 7 V4 regressions with disposable projects and preferences."""

from dataclasses import replace
from math import pi
from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QMessageBox
from pytestqt.qtbot import QtBot
from test_cabinet import REFERENCE
from test_enclosure_ui import start, window

from loudspeakerstudio.models import DriverDefinition, ThieleSmallParameters
from loudspeakerstudio.models.derivations import suggestions
from loudspeakerstudio.models.drivers import ELECTRICAL
from loudspeakerstudio.models.enclosure import (
    Connection,
    Enclosures,
    Instance,
    Principle,
    Role,
)
from loudspeakerstudio.models.enclosure_inputs import chamber_inputs
from loudspeakerstudio.persistence._enclosure import (
    decode_enclosures,
    encode_enclosures,
)
from loudspeakerstudio.ui.diagram_layout import Position
from loudspeakerstudio.ui.enclosure_layout import DiagramType
from loudspeakerstudio.ui.quick_entry import ProjectPicker, QuickEntry


def test_independent_derivations() -> None:
    # omega = 100 rad/s, mechanical characteristic impedance = 4 kg/s.
    ts = ThieleSmallParameters(
        mms_kg=0.04, cms_m_per_n=0.0025, rms_kg_per_s=1, re_ohm=4, bl_n_per_a=8
    )
    result = suggestions(ts)
    assert not result.conflicts
    assert result.derived == pytest.approx(
        dict(fs_hz=50 / pi, qms=4, qes=0.25), rel=1e-13
    )
    assert "qts" not in result.derived
    assert "qts" in suggestions(replace(ts, qts=0.1)).conflicts
    complete = replace(ts, fs_hz=50 / pi, qms=4, qes=0.25, qts=4 / 17)
    assert not suggestions(complete).conflicts
    for key in (
        "qms",
        "qes",
        "qts",
        "fs_hz",
        "mms_kg",
        "cms_m_per_n",
        "rms_kg_per_s",
        "re_ohm",
        "bl_n_per_a",
    ):
        partial = replace(complete, **{key: None})
        result = suggestions(partial)
        assert not result.conflicts
        assert result.derived[key] == pytest.approx(getattr(complete, key), rel=1e-13)
    assert suggestions(replace(complete, fs_hz=20, qts=0.23)).conflicts >= {
        "fs_hz",
        "qts",
    }
    assert suggestions(ThieleSmallParameters(qms=2, qts=2)).conflicts == {"qts"}
    assert not suggestions(None).derived
    assert not suggestions(ThieleSmallParameters(qms=1, qts=2)).derived
    assert suggestions(
        ThieleSmallParameters(mms_kg=1e-310, cms_m_per_n=1e-310)
    ).conflicts
    inconsistent = suggestions(
        ThieleSmallParameters(mms_kg=0.04, qms=4, rms_kg_per_s=1, fs_hz=30)
    )
    assert (
        "cms_m_per_n" in inconsistent.conflicts
        and "cms_m_per_n" not in inconsistent.derived
    )


def test_quick_assignment_and_history(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    w.enclosure_button.click()
    e = w.enclosure
    s = w.session
    e.tabs.setCurrentIndex(1)
    assert e.create_button.isVisible() and not s.modified
    e.create_button.click()
    before = s.project

    def fill() -> None:
        q = QApplication.activeModalWidget()
        assert isinstance(q, QuickEntry)
        q.fields["nominal_ohm"].setText("8")
        q.fields["qms"].setText("4")
        q.fields["qes"].setText("0,25")
        q.fields["le_h"].setText("0")
        q.fields["rated_w"].setText("40")
        q.advanced.click()
        q.fields["mms_kg"].setText("40")
        q.fields["fs_hz"].setText(str(50 / pi))
        assert q.fields["cms_m_per_n"].placeholderText().startswith("≈ 2.5")
        q.fields["displacement_m3"].setText("0")
        q.use.click()
        q.buttons.button(QDialogButtonBox.StandardButton.Ok).click()

    QTimer.singleShot(0, fill)
    e.drivers.tools["quick"].click()
    created = s.project
    assert len(created.drivers) == 1 and e.designs.chamber
    d = created.drivers[0]
    assert (
        d in created.electrical_drivers
        and d.driver_id == e.designs.chamber.drivers[0].driver_id
    )
    ts = d.definition.thiele_small
    assert ts and ts.le_h == 0 and ts.vas_m3 is None and ts.qts == pytest.approx(4 / 17)
    assert d.definition.notes and "Qts" in d.definition.notes
    assert ts.cms_m_per_n == pytest.approx(0.0025)
    assert (
        d.definition.specifications.rated_w == 40
        and d.definition.specifications.displacement_m3 == 0
    )
    s.undo()
    assert s.project == before
    s.redo()
    assert s.project == created
    e.tabs.setCurrentIndex(0)
    e._command("new")
    e.quantity.setValue(3)
    assert not e.designs.chamber.connection
    e.connection.setCurrentIndex(1)
    assert e.connection.currentText() == "Series — 24.00 Ω"
    e.connection.setCurrentIndex(0)
    assert e.connection.currentText() == "Parallel — 2.67 Ω"
    c = e.designs.chamber
    assert c and c.nominal(8) == pytest.approx(8 / 3)
    assert chamber_inputs(c, s.project).connection == Connection.PARALLEL
    assert len(set(i.id for i in c.drivers)) == 3
    assert {i.driver_id for i in c.drivers} == {d.driver_id}
    s.edit_enclosure(e.designs.override(c.drivers[1].id, 0.001), "Local")
    e.quantity.setValue(2)
    assert e.designs.chamber.drivers[1].displacement_m3 == 0.001
    original = s.project
    with patch.object(
        QMessageBox, "exec", return_value=QMessageBox.StandardButton.Cancel
    ):
        assert not e.create_copy(DriverDefinition(), Role.DRIVER, "Quick Entry")
    assert s.project is original
    with patch.object(QMessageBox, "exec", return_value=QMessageBox.StandardButton.Yes):
        assert e.create_copy(DriverDefinition(), Role.DRIVER, "Quick Entry")
    after = s.project
    assert len({d.name for d in after.drivers}) == 2
    assert all(
        i.displacement_m3 is None and i.driver_id == after.drivers[-1].driver_id
        for i in e.designs.chamber.drivers
    )
    assert [i.id for i in e.designs.chamber.drivers] == [i.id for i in c.drivers[:2]]
    s.undo()
    assert s.project == original
    s.redo()
    assert s.project == after
    p = tmp_path / "test.lss"
    s.save(p)
    s.open_project(p)
    assert e.designs == after.enclosures
    assert not (tmp_path / "test.db").exists()
    assert not e.designs.chamber.nominal(None)
    s.edit_driver_field(d.driver_id, "rated_w", "80")
    assert s.project.get_driver(d.driver_id).definition.specifications.rated_w == 80


def test_quick_cancel_and_passive(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    w.enclosure_button.click()
    e = w.enclosure
    start(w)
    e.principle.setCurrentIndex(2)
    before = w.session.project

    def cancel() -> None:
        dialog = QApplication.activeModalWidget()
        assert isinstance(dialog, QuickEntry)
        dialog.reject()

    QTimer.singleShot(0, cancel)
    e.radiators.tools["quick"].click()
    assert w.session.project is before
    q = QuickEntry(e, Role.RADIATOR, e.theme)
    assert not ELECTRICAL.intersection(q.fields) and "added_kg" not in q.fields
    q.fields["mms_kg"].setText("-1")
    assert not q.buttons.button(QDialogButtonBox.StandardButton.Ok).isEnabled()
    q.fields["mms_kg"].setText("40")
    q.fields["cms_m_per_n"].setText("1")
    q.fields["fs_hz"].setText("60")
    assert "conflict" in q.message.text() and not q.use.isEnabled()
    assert q.definition.thiele_small and q.definition.thiele_small.fs_hz == 60
    assert e.create_copy(q.definition, Role.RADIATOR, "Quick Entry")
    assert e.designs.chamber and e.designs.chamber.radiators[0].role == Role.RADIATOR
    assert len(w.session.project.electrical_drivers) == 1
    previous = w.session.project
    new = DriverDefinition(classification="Passive Radiator")
    with patch.object(
        QMessageBox, "exec", return_value=QMessageBox.StandardButton.Cancel
    ):
        assert not e.create_copy(new, Role.RADIATOR, "Quick Entry")
    assert w.session.project is previous
    with patch.object(QMessageBox, "exec", return_value=QMessageBox.StandardButton.Yes):
        assert e.create_copy(new, Role.RADIATOR, "Quick Entry")
    assert len(e.designs.chamber.radiators) == 1 and len(e.designs.chamber.drivers) == 1
    assert len(w.session.project.drivers) == 3
    assert (
        e.designs.chamber.radiators[0].driver_id
        == w.session.project.drivers[-1].driver_id
    )
    w.session.undo()
    assert len(w.session.project.drivers) == 2
    assert not (tmp_path / "test.db").exists()


def test_legacy_volume_repair(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    s = w.session
    a, b = s.add_driver(), s.add_driver()
    clean = Enclosures().add_variant().add_chamber().assign(a, Role.DRIVER)
    with pytest.raises(ValueError, match="replacement"):
        clean.assign(b, Role.DRIVER)
    variant = clean.variant
    assert variant and clean.chamber
    other = variant.chambers[0]
    mixed = replace(
        clean.chamber,
        instances=(
            *clean.chamber.instances,
            Instance(b, Role.DRIVER, displacement_m3=0.004),
        ),
    )
    legacy = replace(clean, variants=(replace(variant, chambers=(other, mixed)),))
    s.edit_enclosure(legacy, "Import")
    path = tmp_path / "legacy.lss"
    s.save(path)
    s.open_project(path)
    assert s.project.enclosures == legacy
    w.enclosure_button.click()
    e = w.enclosure
    e.tabs.setCurrentIndex(1)
    assert (
        e.legacy.isVisible()
        and e.legacy.count() == 2
        and e.compatibility.isVisible()
        and e.drivers.rows.count() == 2
    )
    assert not e.batch.isVisible()
    assert chamber_inputs(mixed, s.project).mixed_models
    e.legacy.setCurrentIndex(0)
    assert e.designs.chamber == other and not e.compatibility.isVisible()
    e.legacy.setCurrentIndex(1)
    with patch.object(
        QMessageBox, "exec", return_value=QMessageBox.StandardButton.Cancel
    ):
        e.assign_existing(a, Role.DRIVER)
    assert e.designs == legacy
    with patch.object(QMessageBox, "exec", return_value=QMessageBox.StandardButton.Yes):
        e.assign_existing(b, Role.DRIVER)
    assert e.designs.chamber and not e.designs.chamber.mixed
    assert e.designs.chamber.drivers[1] == mixed.drivers[1]
    assert e.designs.variant and e.designs.variant.chambers[0] == other
    s.undo()
    assert e.designs == legacy
    e.remove_buttons[mixed.drivers[0].id].click()
    assert e.designs.chamber.drivers == (mixed.drivers[1],)
    bad = encode_enclosures(legacy)
    bad["variants"][0]["chambers"][0]["connection"] = "bridge"
    with pytest.raises(ValueError):
        decode_enclosures(bad)


@pytest.mark.parametrize("size", [(820, 600), (1440, 900), (1920, 1080)])
def test_shared_views_and_charts(
    qtbot: QtBot, tmp_path: Path, size: tuple[int, int]
) -> None:
    w = window(qtbot, tmp_path)
    w.resize(*size)
    w.enclosure_button.click()
    e = w.enclosure
    s = w.session
    uid = s.add_driver()
    e.tabs.setCurrentIndex(1)
    # Exercise first-time volume seeding on a legacy dimensional design.
    s.edit_enclosure(Enclosures().add_variant(), "Existing design")

    def choose() -> None:
        picker = QApplication.activeModalWidget()
        assert isinstance(picker, ProjectPicker)
        picker.list.itemClicked.emit(picker.list.item(0))

    QTimer.singleShot(0, choose)
    e.drivers.tools["new"].click()
    assert e.designs.chamber and e.designs.chamber.drivers[0].driver_id == uid
    e.closed.mode.setCurrentIndex(0)
    e.inputs.volume_mode.setCurrentIndex(0)
    s.edit_enclosure(e.designs.set_cabinet(REFERENCE), "Box")
    QApplication.processEvents()
    d = e.view.side
    assert d.isVisible() and e.view.views.width() > 125
    assert e.view.views.visibleRegion().boundingRect() == e.view.views.rect()
    for drawing in (d, e.view.drawing, e.view.rear):
        drawing.repaint()
        assert len(drawing.targets) == 2
        for rect, _, _ in drawing.targets:
            assert drawing.rect().contains(rect.toRect())
            assert sum(r.intersects(rect) for r, _, _ in drawing.targets) == 1
    front, side = e.view.drawing.layout_data(), d.layout_data()
    assert (
        front
        and side
        and front.outline.height() == pytest.approx(side.outline.height())
    )
    rect, key, internal = d.targets[1]
    QTest.mouseDClick(
        d,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        rect.center().toPoint(),
    )
    field = e.inputs.inputs[key]
    assert internal and key == "depth" and field.selectedText() == "302"
    QTest.keyClicks(field, "305")
    QTest.keyClick(field, Qt.Key.Key_Return)
    assert e.designs.chamber.cabinet.depth == pytest.approx(0.343)
    s.undo()
    assert e.designs.chamber.cabinet == REFERENCE
    physical = s.project.enclosures.variant
    e.tabs.setCurrentIndex(0)
    assert e.empty.isVisible()
    e._command("new")
    before = s.project
    QApplication.processEvents()
    g = e.graphs
    assert w.layout_picker.isVisible() and w.layout_picker.diagrams is g
    assert w.layout_picker.visibleRegion().boundingRect() == w.layout_picker.rect()
    assert len(g.plots) == 3
    assert not e.panes.viewport_scroll.isVisible() and e.parameter_title.isVisible()
    assert e.viewport_scroll.isAncestorOf(e.inputs)
    assert e.inputs.isVisible() and not e.resonances.drawing.isVisible()
    assert not e.view.isVisible() and e.inputs.inputs["net_volume"].isVisible()
    assert not e.inputs.definition.isVisible()
    assert g.kinds[Position.MIDDLE_RIGHT] == DiagramType.DELAY
    original = g.plots[Position.TOP_LEFT]
    original.adjust(1, False)
    limits = original.state.magnitude
    assert limits != original.defaults.magnitude
    g.select(Position.TOP_LEFT, DiagramType.CONE)
    g.select(Position.TOP_LEFT, DiagramType.RESPONSE)
    assert g.plots[Position.TOP_LEFT].state.magnitude == limits
    g.select(Position.TOP_LEFT, DiagramType.CONE)
    g.plots[Position.TOP_LEFT].max_action.trigger()
    assert len(g.plots) == 1
    g.plots[Position.TOP_LEFT].max_action.trigger()
    assert len(g.plots) == 3
    e.tabs.setCurrentIndex(0)
    assert s.project is before
    e.tabs.setCurrentIndex(0)
    for index, last in enumerate(
        (DiagramType.DELAY, DiagramType.PORT, DiagramType.RADIATOR)
    ):
        e.tabs.setCurrentIndex(0)
        e.principle.setCurrentIndex(index)
        e.tabs.setCurrentIndex(0)
        assert g.kinds[Position.MIDDLE_RIGHT] == last
        assert g.kinds[Position.TOP_LEFT] == (
            DiagramType.RESPONSE if index else DiagramType.CONE
        )
    e.tabs.setCurrentIndex(0)
    e.principle.setCurrentIndex(0)
    e.tabs.setCurrentIndex(0)
    assert g.kinds[Position.TOP_LEFT] == DiagramType.CONE
    assert physical and physical.chamber and physical.chamber.cabinet == REFERENCE
    assert physical in e.designs.variants
    net = e.inputs.inputs["net_volume"]
    net.setFocus()
    net.selectAll()
    QTest.keyClicks(net, "22,5")
    QTest.keyClick(net, Qt.Key.Key_Return)
    e.create_cabinet()
    assert (
        e.manual_view.target.text() == "Target 22.5 L · H × W × D (mm)"
        and not e.view.isVisible()
    )
    assert e.designs.chamber.principle == Principle.CLOSED
