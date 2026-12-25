"""Cabinet component rows use project identities and device-scale driver art."""

from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from test_enclosure_ui import window
from test_interactive_cabinet import example

from loudspeakerstudio.application.chambers import split
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import DriverDefinition, Project, ProjectDriver
from loudspeakerstudio.models.enclosure import Principle, Role
from loudspeakerstudio.models.ports import Shape
from loudspeakerstudio.models.specifications import Specifications
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.cabinet_components import Components
from loudspeakerstudio.ui.cabinet_tree import EDGE, ComponentRow
from loudspeakerstudio.ui.driver_images import picture
from loudspeakerstudio.ui.export_output import png


def cabinet(qtbot: QtBot, path: Path, project: Project) -> Components:
    w = window(qtbot, path.parent)
    w.resize(1366, 768)
    ProjectSession(project).save(path)
    assert w.session.open_project(path)
    w.enclosure_button.click()
    w.enclosure.tabs.setCurrentIndex(1)
    QApplication.processEvents()
    return w.enclosure.components


def pixel(image: QImage, x: int, y: int) -> QColor:
    ratio = image.devicePixelRatio()
    return image.pixelColor(round(x * ratio), round(y * ratio))


@pytest.mark.parametrize("photo", [False, True])
def test_art_and_single_line(qtbot: QtBot, tmp_path: Path, photo: bool) -> None:
    image = QImage(120, 80, QImage.Format.Format_RGB32)
    image.fill(QColor("#00ba67"))
    data = png(image) if photo else None
    long_name = "Synthetic/PR " + "1234567890" * 16
    driver = ProjectDriver(
        name="Project alias",
        definition=DriverDefinition(
            classification="Passive Radiator",
            model=long_name,
            specifications=Specifications(photo=data),
        ),
    )
    project = example().add_driver(driver)
    designs = (
        project.enclosures.configure(Principle.PASSIVE)
        .assign(driver.driver_id, Role.RADIATOR)
        .radiator_quantity(driver.driver_id, 2)
    )
    panel = cabinet(
        qtbot, tmp_path / "single.lss", replace(project, enclosures=designs)
    )
    tree = panel.tree
    assert not panel.roots and tree.topLevelItemCount() == 1
    root = panel.cabinet
    assert root and root.childCount() == 3 and root.symbol == "cabinet"
    assert tree.horizontalScrollBar().maximum() == 0
    assert panel.owner.viewport_scroll.horizontalScrollBar().maximum() == 0
    row = root.child(1)
    assert isinstance(row, ComponentRow)
    assert row.text(0).endswith(long_name + " · 1")
    assert long_name in row.toolTip(0)
    second = root.child(2)
    assert second and second.text(0).endswith(" · 2")
    rect = tree.visualItemRect(row)
    assert EDGE < rect.height() <= tree.fontMetrics().height() + 12
    assert tree.height() == 4 * rect.height()
    for theme in (DARK, LIGHT):
        panel.owner.apply_theme(theme)
        QApplication.processEvents()
        painted = tree.viewport().grab().toImage()
        pix = tree.photos[driver.driver_id, tree.devicePixelRatioF()]
        assert (
            pix.toImage()
            == picture(
                "Passive Radiator", data, EDGE, tree.devicePixelRatioF()
            ).toImage()
        )
        if photo:
            assert pixel(
                painted, tree.indentation() + 6 + EDGE // 2, rect.center().y()
            ) == QColor("#00ba67")
            assert pixel(painted, tree.indentation() + 6, rect.top() + 2) != QColor(
                "#00ba67"
            )
    assert not panel.owner.session.modified


@pytest.mark.parametrize("shape", [Shape.ROUND, Shape.RECT])
def test_port_and_board_symbols(qtbot: QtBot, tmp_path: Path, shape: Shape) -> None:
    p = example()
    d = p.enclosures.configure(Principle.REFLEX)
    c = d.chamber
    assert c
    d = d.set_tuning(replace(c, port=replace(c.port, shape=shape)))
    s = ProjectSession(replace(p, enclosures=d))
    s.edit_enclosure(split(s.project, True), "Horizontal")
    s.edit_enclosure(split(s.project, False), "Vertical")
    panel = cabinet(qtbot, tmp_path / "boards.lss", s.project)
    symbols = [
        i.symbol
        for i in panel.items.values()
        if isinstance(i, ComponentRow) and i.symbol
    ]
    assert symbols == [
        "horizontal-partition",
        "vertical-partition",
        "round-port" if shape == Shape.ROUND else "slot-port",
    ]
    assert len(panel.roots) == 3
    for theme in (DARK, LIGHT):
        panel.owner.apply_theme(theme)
        tree = panel.tree
        tree.verticalScrollBar().setValue(tree.verticalScrollBar().maximum())
        tree.viewport().grab()
        assert (
            tree.icons["vertical-partition"].pixmap(20, 20).toImage()
            != tree.icons["horizontal-partition"].pixmap(20, 20).toImage()
        )


def test_selection_and_scroll(qtbot: QtBot, tmp_path: Path) -> None:
    p = example()
    p = replace(p, enclosures=p.enclosures.quantity(10).rename_chamber("Woofer"))
    panel = cabinet(qtbot, tmp_path / "selection.lss", p)
    tree = panel.tree
    panel.owner.apply_theme(LIGHT)
    tree.setFocus()
    QApplication.processEvents()
    cab = panel.cabinet
    assert cab and cab.name == "Cabinet" and cab.childCount() == 10
    first = cab.child(0)
    assert first
    rect = tree.visualItemRect(first)
    assert tree.height() == 8 * rect.height()
    assert tree.verticalScrollBar().maximum() == 3
    assert panel.owner.viewport_scroll.height() > tree.height() * 2
    QTest.mouseClick(tree.viewport(), Qt.MouseButton.LeftButton, pos=rect.center())
    assert panel.scene.uid == panel.scene.parts[0].id
    view = tree.viewport().grab().toImage()
    y = rect.center().y()
    assert pixel(view, 2, y) == QColor(LIGHT.accent)
    assert pixel(view, tree.viewport().width() - 3, y) == QColor(LIGHT.hover)
    second = cab.child(1)
    assert second
    QTest.mouseMove(tree.viewport(), tree.visualItemRect(second).center())
    hovered = tree.viewport().grab().toImage()
    assert pixel(
        hovered, tree.viewport().width() - 3, tree.visualItemRect(second).center().y()
    ) not in (QColor(LIGHT.canvas), QColor(LIGHT.hover))
    QTest.keyClick(tree, Qt.Key.Key_Down)
    assert panel.scene.uid == panel.scene.parts[1].id
    panel.scene.selected.emit(panel.scene.parts[-1].id)
    QApplication.processEvents()
    assert tree.currentItem() == cab.child(9)
    assert tree.verticalScrollBar().value() == 3
    panel.scene.selected.emit(panel.scene.parts[-2].id)
    QApplication.processEvents()
    assert tree.verticalScrollBar().value() == 3
    assert not panel.owner.session.modified
    panel.structures.add(True, None)
    QApplication.processEvents()
    tree.scrollToTop()
    root = next(
        r
        for r in panel.roots.values()
        if isinstance(r, ComponentRow) and r.name == "Woofer"
    )
    assert isinstance(root, ComponentRow) and root.chamber and root.name == "Woofer"
    assert "Closed Box" in root.detail and " L" in root.detail
    y = tree.visualItemRect(root).center().y()
    QTest.mouseClick(
        tree.viewport(),
        Qt.MouseButton.LeftButton,
        pos=QPoint(tree.indentation() + 9, y),
    )
    assert not root.isExpanded()
    assert tree.height() < 8 * rect.height()
    panel.scene.selected.emit(panel.scene.parts[-1].id)
    assert root.isExpanded() and tree.currentItem() == root.child(9)
    assert tree.height() == 8 * rect.height()
