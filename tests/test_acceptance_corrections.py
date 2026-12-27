"""Independent dimensional checks and integrated acceptance workflows."""

import json
from dataclasses import replace
from decimal import Decimal as D
from math import pi
from pathlib import Path
from random import Random
from unittest.mock import patch
from zipfile import ZipFile

import pytest
from acceptance_examples import generate
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication, QMenu, QStyle, QStyleOption
from pytestqt.qtbot import QtBot
from simulation_examples import example
from test_braces import LAYOUT, REF, ROOM, B
from test_enclosure_ui import window

from loudspeakerstudio.application.bracing import default_brace
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models.braces import assemble
from loudspeakerstudio.models.partitions import interior
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.check_style import CheckStyle
from loudspeakerstudio.ui.diagram_layout import Position
from loudspeakerstudio.ui.graphics_dialog import GraphicsDialog
from loudspeakerstudio.ui.marker_rows import rows

TOP = Position.TOP_LEFT


def test_material_and_offsets() -> None:
    rng = Random(861)
    for t in (19, 22, 25):
        box = replace(REF, thickness=t / 1000)
        for kind in ("Cross", "T", "Bar"):
            b = default_brace(ROOM, interior(box), box, kind, 1, B.point)
            assert (b.width, b.thickness) == (t, 50)
    for axis in range(3):
        for turn in range(4):
            for _ in range(8):
                w = rng.randint(9, 24)
                dx, dy = rng.randint(-25, 25), rng.randint(-25, 25)
                b = replace(B, axis=axis, kind="T", turn=turn, width=w, dx=dx, dy=dy)
                stock = assemble((b,), LAYOUT).stock[b.id]
                u, v = b.plane
                lengths = LAYOUT.cells[ROOM].bounds
                x, y = [float(lengths[i][1] - lengths[i][0]) for i in (u, v)]
                area = (
                    w * (x + (y - w) / 2 + (dy if turn == 0 else -dy))
                    if turn % 2 == 0
                    else w * (y + (x - w) / 2 + (dx if turn == 3 else -dx))
                )
                assert float(stock.volume) * 1e9 == pytest.approx(area * 19, abs=1e-8)
    for pattern, nx, ny in (("1", 1, 1), ("2H", 1, 2), ("2V", 2, 1), ("4", 2, 2)):
        plate = replace(B, pattern=pattern, web=18, radius=5, edges=(17, 23, 26, 32))
        s = assemble((plate,), LAYOUT).stock[plate.id]
        area = (
            252 * 297
            - (212 - 18 * (nx - 1)) * (239 - 18 * (ny - 1))
            + nx * ny * (4 - pi) * 25
        )
        assert float(s.volume) * 1e9 == pytest.approx(area * 19, abs=1e-8)
        assert len(s.openings) == nx * ny
        for hole in s.openings:
            block = (
                (hole.x[0] + 5, hole.x[1] - 5),
                (D(160), D(180)),
                (hole.y[0] + 5, hole.y[1] - 5),
            )
            assert not s.collides(block)
            assert s.collides(((D(20), D(45)), block[1], block[2]))
    assert assemble((replace(B, pattern="4", web=300),), LAYOUT).error


def test_constructed_files(tmp_path: Path) -> None:
    for number, path in generate(tmp_path).items():
        with ZipFile(path) as archive:
            assert json.loads(archive.read("manifest.json"))["schema"] == (
                16 if number == 33 else 17
            )
        reader = ProjectSession()
        assert reader.open_project(path)
        v = reader.project.enclosures.variant
        assert v
        if number in (30, 31):
            assert len(v.braces) == 1
            before = reader.project
            reader.edit_enclosure(
                before.enclosures.add_variant(duplicate=True), "Duplicate"
            )
            after = reader.project
            for _ in range(3):
                reader.undo()
                assert reader.project == before
                reader.redo()
                assert reader.project == after
            clone = tmp_path / f"{number}.lss"
            reader.save(clone)
            assert reader.open_project(clone) and reader.project == after


def test_context_and_curves(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    s, e = w.session, w.enclosure
    path = tmp_path / "comparison.lss"
    example(27).save(path)
    assert s.open_project(path)
    w.enclosure_button.click()
    g = e.graphs.plots[TOP]
    assert [g.legend_name(i) for i in range(5)] == [v.name for v in e.designs.variants]
    assert e.designs.chamber and e.designs.chamber.sealed.axis == "depth"
    original_view = g.state
    g.apply_view(replace(original_view, frequency=(20.0, 45.0)))
    QApplication.processEvents()
    g.grab()
    labels = g.inspection.overlay.labels
    assert sum(pos is None for _, _, pos in labels) == 1
    assert all("Outside view" in label for label, _, pos in labels if pos is None)
    boxes = [r for _, r, pos in labels if pos is not None]
    assert all(not r.isEmpty() for r in boxes)
    assert not any(a.intersects(b) for i, a in enumerate(boxes) for b in boxes[:i])
    g.apply_view(original_view)
    drivers = s.project.drivers
    before = e.live
    with patch("loudspeakerstudio.ui.enclosure.response", side_effect=AssertionError):
        e.simulation_name.selectAll()
        e.simulation_name.insert("Compact")
        e.simulation_name.editingFinished.emit()
        assert len({g.legend_name(i) for i in range(5)}) == 5
        assert e.live is before and s.project.drivers == drivers
        s.undo()
        assert e.simulation_name.text() == "Twin radiators"
        s.redo()
        assert e.simulation_name.text() == "Compact"
    long = "Long variant name " * 6
    e.simulation_name.selectAll()
    e.simulation_name.insert(long)
    e.simulation_name.editingFinished.emit()
    assert long.strip() in g.plot_legend.toolTip()
    assert max(map(len, [g.legend_name(i) for i in range(5)])) < 32
    picker = g.picker
    assert picker
    picker._populate()
    menu = picker.button.menu()
    groups = {a.text(): a.menu() for a in menu.actions() if a.menu()}
    compact = groups["Compact"]
    assert isinstance(compact, QMenu)
    assert [a.text() for a in compact.actions()] == [
        "Total",
        "Driver",
        "Port",
    ]
    compact.actions()[2].trigger()
    assert sum(c.slot == 2 for c in g.curves) == 1
    assert "Compact · Port" in [g.legend_name(i) for i in range(len(g.curves))]
    compact.actions()[0].trigger()
    assert sum(c.total for c in g.curves) == 4
    row = list(e.browser.rows.values())[1]
    row.setCheckState(0, Qt.CheckState.Unchecked)
    assert not any(c.slot == 2 for c in g.curves)
    list(e.browser.rows.values())[1].setCheckState(0, Qt.CheckState.Checked)
    assert sum(c.slot == 2 for c in g.curves) == 1
    assert sum(c.total for c in g.curves) == 4
    s.save(path)
    assert s.open_project(path)
    w.enclosure_button.click()
    g = e.graphs.plots[TOP]
    assert (
        sum(c.slot == 2 for c in g.curves) == 1 and sum(c.total for c in g.curves) == 4
    )
    assert e.simulation_name.text() == long.strip()
    action = next(
        a for a in g.controls.menu.actions() if a.text() == "Export Graphics…"
    )
    action.trigger()
    dialog = w.findChild(GraphicsDialog)
    assert dialog and dialog.external is g and dialog.format.currentText() == "PNG"
    dialog.format.setCurrentIndex(1)
    assert dialog.composition().encode(True).startswith(b"%PDF")
    dialog.reject()
    drawing = GraphicsDialog(w, w.crossover.canvas.view)
    assert drawing.content.currentIndex() == 0 and drawing.format.currentText() == "PDF"
    drawing.reject()


def test_legacy_selections(qtbot: QtBot, tmp_path: Path) -> None:
    p = example(27).project
    ds = p.enclosures
    first, second = [replace(v, simulation=None) for v in ds.variants[:2]]
    legacy = replace(
        ds, variants=(first, second), selected=first.id, simulation_voltage=None
    )
    path = tmp_path / "legacy.lss"
    ProjectSession(replace(p, enclosures=legacy)).save(path)
    w = window(qtbot, tmp_path)
    assert w.session.open_project(path)
    w.enclosure_button.click()
    e = w.enclosure
    assert e.designs.selected == first.id
    e.tabs.setCurrentIndex(1)
    e.design_box.setCurrentIndex(1)
    for index in (2, 0, 1, 0, 2):
        e.tabs.setCurrentIndex(index)
        assert e.designs.selected == (first.id if index == 0 else second.id)
    assert not w.session.modified


def test_single_system(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    assert w.session.open_project(generate(tmp_path)[33])
    w.enclosure_button.click()
    e = w.enclosure
    before = e.browser.visible.copy()
    e.tabs.setCurrentIndex(2)
    r = e.resonances
    plot = e.graphs.plots[TOP].mode_plot
    assert plot
    assert [round(f, 4) for f, k in plot.roots if k != "Port"] == [
        348.7805,
        697.561,
        1046.3415,
        1395.122,
        871.066,
        568.2119,
        1136.4238,
    ]
    assert len(plot.roots) == 8
    for f, _ in plot.roots:
        a, z = plot.panel.state.frequency
        assert a <= f <= z
    last = e.designs.variants[-1]
    assert last.chamber
    r.browser.activate(r.browser.rows[last.chamber.id])
    assert e.designs.variant == last and r.browser.visible == {last.chamber.id}
    assert plot.roots[0][0] == pytest.approx(343.2 / (2 * 0.542))
    e.tabs.setCurrentIndex(1)
    assert e.designs.variant == last
    e.tabs.setCurrentIndex(0)
    assert e.browser.visible == before
    e.tabs.setCurrentIndex(2)
    assert e.designs.variant == last and not hasattr(r, "snapshots")
    assert not hasattr(w, "study_actions")
    w.workspace.click()
    assert w.compare_entry.isVisible()


@pytest.mark.parametrize("scale", [1, 2])
def test_check_ink(qapp: QApplication, scale: int) -> None:
    style = CheckStyle()
    flags = QStyle.StateFlag
    for theme in (DARK, LIGHT):
        for kind in (
            QStyle.PrimitiveElement.PE_IndicatorCheckBox,
            QStyle.PrimitiveElement.PE_IndicatorItemViewItemCheck,
        ):
            states = set()
            for state in (
                flags.State_Enabled,
                flags.State_Enabled | flags.State_On,
                flags.State_Enabled | flags.State_NoChange,
                flags.State_Enabled | flags.State_MouseOver,
                flags.State_None,
            ):
                image = QImage(18 * scale, 18 * scale, QImage.Format.Format_ARGB32)
                image.setDevicePixelRatio(scale)
                image.fill(theme.palette().base().color())
                option = QStyleOption()
                option.palette = theme.palette()
                option.state = state
                option.rect.setRect(1, 1, 16, 16)
                with QPainter(image) as painter:
                    style.drawPrimitive(kind, option, painter)
                states.add(bytes(image.bits()))
            assert len(states) == 5


@pytest.mark.parametrize("n", range(1, 11))
def test_dense_markers(n: int) -> None:
    points = [QPointF(217 + i * 0.1, 210) for i in range(n)]
    area = QRectF(0, 0, 500, 340)
    for y in (210, 24):
        boxes = rows(
            area, [QPointF(p.x(), y) for p in points], 68, 34, lambda r: r.right() > 440
        )
        assert all(area.contains(r) and r.right() <= 440 for r in boxes)
        assert all(r.bottom() < y for r in boxes) or all(r.top() > y for r in boxes)
        assert not any(a.intersects(b) for i, a in enumerate(boxes) for b in boxes[:i])


def test_export_sources(qtbot: QtBot, tmp_path: Path) -> None:
    from PySide6.QtCore import QPoint

    from loudspeakerstudio.application.measurement_target import Group
    from loudspeakerstudio.models import AcousticMeasurement
    from loudspeakerstudio.ui.bom_dialog import BillDialog
    from loudspeakerstudio.ui.measurement_plots import MeasurementDiagram

    w = window(qtbot, tmp_path)
    panel = w.findChildren(MeasurementDiagram)[0]
    panel.display(
        Group.HORIZONTAL,
        {0: AcousticMeasurement([25, 100, 200], [80, 85, 87], angle_deg=0)},
        frozenset(),
    )
    assert any(a.text() == "Export Graphics…" for a in panel.controls.menu.actions())
    dialog = GraphicsDialog(w, panel)
    assert dialog.external is panel and dialog.composition().options.charts[0].traces
    assert dialog.composition().encode(True).startswith(b"%PDF")
    dialog.reject()
    view = w.crossover.canvas.view
    view._menu(None, QPoint(15, 15))
    actions = {a.text(): a for a in view.menu.actions()}
    view.menu.close()
    assert "Export Graphics…" in actions
    actions["Export Bill of Materials…"].trigger()
    bill = w.findChild(BillDialog)
    assert (
        bill
        and bill.format.currentText() == "PDF"
        and bill.active == bill.version.currentIndex()
    )
    bill.reject()
    assert w.session.open_project(generate(tmp_path)[31])
    w.enclosure_button.click()
    e = w.enclosure
    e.tabs.setCurrentIndex(1)
    v = e.designs.variant
    assert v
    e.components.select(v.braces[0].id)
    e.components.brace_form.detail.click()
    dialog = GraphicsDialog(w, e.view.detail)
    assert dialog.stock == e.view.detail.stock and dialog.stock
    assert dialog.composition().encode(True).startswith(b"%PDF")
    assert dialog.composition().encode(False).startswith(b"\x89PNG")
    dialog.reject()
