"""Cabinet menu lifetime, accessible controls and exact dense resonance data."""

import gc
import weakref
from fractions import Fraction
from itertools import product
from math import sqrt
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, Qt
from PySide6.QtGui import QAccessible, QAction
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu
from pytestqt.qtbot import QtBot
from shiboken6.Shiboken import invalidate, isValid
from test_enclosure_ui import window
from test_interactive_cabinet import example

from loudspeakerstudio.application.chambers import split
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models.enclosure import Role
from loudspeakerstudio.models.ports import SOUND_SPEED
from loudspeakerstudio.simulation.modes import modes
from loudspeakerstudio.simulation.resonances import cabinet_bands


def test_cabinet_commands_expire(qtbot: QtBot, tmp_path: Path) -> None:
    path = tmp_path / "designer.lss"
    ProjectSession(example()).save(path)
    w = window(qtbot, tmp_path)
    assert w.session.open_project(path)
    w.enclosure_button.click()
    e = w.enclosure
    e.tabs.setCurrentIndex(1)
    c = e.components
    t = c.tools
    initial = w.session.project
    for menu in (c.menu, t.menu):
        first: list[QMenu] = []
        root_action = menu.menuAction()
        retired: list[weakref.ReferenceType[QObject]] = []
        with (
            patch.object(e, "request_component") as request,
            patch.object(t, "pick") as pick,
        ):
            for n in range(12):
                if menu is c.menu:
                    menu.popup(QPoint(10, 10))
                else:
                    t.buttons["driver"].click()
                QApplication.processEvents()
                assert menu.isVisible()
                QTest.keyClick(menu, Qt.Key.Key_Escape)
                QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
                assert not menu.isVisible()
                children = menu.findChildren(QMenu)
                assert children
                counts = (
                    len(menu.findChildren(QObject)),
                    len(menu.findChildren(QAction)),
                )
                if n == 0:
                    first = children
                    expected = counts
                else:
                    assert counts == expected and not any(map(isValid, first))
                    if n == 1:
                        # Keep the first generation for the native lifetime
                        # assertion, then track the second without owning it.
                        retired = [
                            weakref.ref(item)
                            for item in [*children, *menu.findChildren(QAction)]
                            if item is not root_action
                        ]
                    elif n == 2:
                        gc.collect()
                        assert menu.menuAction() is root_action and isValid(root_action)
                        assert retired and all(ref() is None for ref in retired)
            child = next(m for m in children if "sealed-back" in m.title().lower())
            child.actions()[0].trigger()
            if menu is c.menu:
                request.assert_called_once_with("new", Role.DRIVER, True)
                pick.assert_not_called()
            else:
                pick.assert_called_once_with("new", Role.DRIVER, True)
                request.assert_not_called()
                t.choose("brace")
                QTest.keyClick(menu, Qt.Key.Key_Escape)
                QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
                assert not isValid(child) and not menu.findChildren(QMenu)
    assert w.session.project is initial and not w.session.modified


def test_accessible_fit_buttons(qtbot: QtBot, tmp_path: Path) -> None:
    path = tmp_path / "views.lss"
    ProjectSession(example()).save(path)
    w = window(qtbot, tmp_path)
    assert w.session.open_project(path)
    w.enclosure_button.click()
    e = w.enclosure
    for tab, button, drawing in (
        (1, e.components.tools.fit, e.view.strip.drawings[0]),
        (2, e.resonances.drawing.fit, e.resonances.drawing.field),
    ):
        e.tabs.setCurrentIndex(tab)
        QApplication.processEvents()
        assert button.isVisible() and button.isEnabled()
        interface = QAccessible.queryAccessibleInterface(button)
        assert interface is not None
        try:
            assert interface.text(QAccessible.Text.Name) == "Fit to View"
            assert interface.role() == QAccessible.Role.Button
        finally:
            # Qt owns the accessible object. Discard only the borrowed wrapper.
            invalidate(interface)
        drawing.zoom = 2.0
        drawing.pan = QPointF(13, -17)
        QTest.keyClick(button, Qt.Key.Key_Space)
        assert drawing.zoom == 1 and drawing.pan.isNull()


def test_dense_degenerate_modes_retain_every_order() -> None:
    lengths = (0.3, 0.3, 0.3)
    scale = (Fraction(str(SOUND_SPEED)) / Fraction("0.6")) ** 2
    reference = []
    for order in product(range(18), repeat=3):
        hz = sqrt(float(scale * sum(n**2 for n in order)))
        if 0 < hz <= 10000:
            reference.append((hz, order))
    reference.sort()
    assert len(reference) > 2500
    assert [(m.hz, m.order) for m in modes(lengths, 10000)] == reference
    groups: dict[str, list[float]] = {}
    for hz, order in reference:
        axes = [i for i, n in enumerate(order) if n]
        name = (
            ("Width", "Height", "Depth")[axes[0]]
            if len(axes) == 1
            else "Tangential"
            if len(axes) == 2
            else "Oblique"
        )
        groups.setdefault(name, []).append(hz)
    assert {b.group: list(b.hz) for b in cabinet_bands(lengths, 10000)} == groups


def test_switch_room_refreshes_selection_once(qtbot: QtBot, tmp_path: Path) -> None:
    path = tmp_path / "rooms.lss"
    session = ProjectSession(example())
    session.edit_enclosure(split(session.project, True, position=230), "Divide")
    session.save(path)
    w = window(qtbot, tmp_path)
    assert w.session.open_project(path)
    w.enclosure_button.click()
    e = w.enclosure
    e.tabs.setCurrentIndex(1)
    panel = e.components
    initial = e.designs.variant
    assert initial
    rooms = [c.id for c in initial.chambers if c.id != initial.selected]
    assert initial.selected and len(rooms) == 1
    for target in [rooms[0], initial.selected] * 3:
        with patch.object(panel, "highlight", wraps=panel.highlight) as highlight:
            panel.select(target)
            QApplication.processEvents()
            highlight.assert_called_once_with()
        assert e.designs.chamber and e.designs.chamber.id == target
        assert panel.tree.currentItem() is panel.roots.get(target, panel.cabinet)
        assert not w.session.modified and not w.session.history.past
    assert e.designs.variant == initial


def test_mode_overview_restores_only_identical_pixels(
    qtbot: QtBot, tmp_path: Path
) -> None:
    from dataclasses import replace

    from PySide6.QtGui import QPixmap

    from loudspeakerstudio.ui.appearance import DARK, LIGHT
    from loudspeakerstudio.ui.diagram_layout import Position

    path = tmp_path / "repeated.lss"
    ProjectSession(example()).save(path)
    w = window(qtbot, tmp_path)
    assert w.session.open_project(path)
    w.enclosure_button.click()
    e = w.enclosure
    e.tabs.setCurrentIndex(2)
    opts = e.resonances.options
    top = e.graphs.plots[Position.TOP_LEFT]
    modes = top.mode_plot
    assert modes
    cache = top.inspection.cache
    for action in opts.groups.values():
        action.setChecked(True)

    def frame(limit: int) -> QPixmap:
        opts.set_limit(limit)
        QApplication.processEvents()
        top.grab()
        assert not cache.image.isNull()
        return cache.image

    def fresh(image: QPixmap) -> None:
        cache.invalidate()
        QApplication.processEvents()
        top.grab()
        assert not cache.image.isNull()
        assert cache.image.cacheKey() != image.cacheKey()
        assert cache.image.toImage() == image.toImage()

    original = frame(10000)
    roots = tuple(modes.roots)
    assert len(roots) > 1000
    frame(1500)
    assert len(modes.roots) < len(roots)
    restored = frame(10000)
    assert tuple(modes.roots) == roots
    if original.width() * original.height() * original.depth() <= 4 * 1024**2 * 8:
        assert restored.cacheKey() == original.cacheKey()
    fresh(restored)
    frame(1500)
    top.apply_theme(LIGHT if top.theme == DARK else DARK)
    themed = frame(10000)
    assert themed.toImage() != original.toImage()
    fresh(themed)
    frame(1500)
    top.apply_view(replace(top.state, frequency=(50.0, 900.0)))
    zoomed = frame(10000)
    assert zoomed.toImage() != themed.toImage()
    fresh(zoomed)
    opts.groups["Oblique"].setChecked(False)
    reduced = frame(10000)
    assert not any(name == "Oblique" for _, name in modes.roots)
    fresh(reduced)
    w.resize(1024, 768)
    QApplication.processEvents()
    fresh(frame(1500))
    e.tabs.setCurrentIndex(1)
    assert modes._previous is None
