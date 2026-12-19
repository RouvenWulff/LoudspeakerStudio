"""Exercise partial Spinorama results across actual publication and rendering."""

import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
from pytestqt.qtbot import QtBot
from test_component_properties import show
from test_curve_highlight import move, point
from test_live_spatial import AA, ALL, BOTH, EST, FRONT, LW, ON, SP, H, fixture
from test_native_corrections import settle
from test_spatial_workspace import ready

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.simulation.partial import (
    AVAILABLE_DI,
    HORIZONTAL,
    HORIZONTAL_DI,
    LW_PARTIAL,
    PARTIAL_NAMES,
    REAR,
    REAR_DI,
)
from loudspeakerstudio.simulation.spatial import Direction
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.inspection_overlay import number
from loudspeakerstudio.ui.spatial_details import describe, unavailable_reason

pytestmark = pytest.mark.usefixtures("six_diagrams")


def test_seven_angles_and_persistence(qtbot: QtBot) -> None:
    p = fixture(2, FRONT[:7])
    s = ProjectSession(p)
    w = show(qtbot, s)
    c = w.results
    snap = ready(qtbot, w)
    menu = c.spin_menu
    assert set(menu.available) == {
        ON,
        AA,
        LW_PARTIAL,
        AVAILABLE_DI,
        HORIZONTAL,
        HORIZONTAL_DI,
    }
    assert {line.name for line in menu.panel.curves} == {ON, AA, LW_PARTIAL}
    body = describe(snap.quality[HORIZONTAL])
    for text in (
        "Partial coverage",
        "H15°",
        "H10°",
        "Interpolated",
        "No symmetry",
        "90° boundary",
        "floor",
        "ceiling",
        "180°",
    ):
        assert text in body
    for name, cause in [
        (SP, "70 directions"),
        ("SPDI", SP),
        ("Early Reflections", "Floor"),
        ("ERDI", "Early Reflections"),
        ("PIR", SP),
    ]:
        assert cause in unavailable_reason(snap.quality[name])
    with patch.object(c.live, "submit") as submit:
        menu._populate()
        for name in (HORIZONTAL_DI, LW_PARTIAL):
            next(
                action
                for action in menu.button.menu().actions()
                if action.text() == name
            ).trigger()
        assert {line.name for line in menu.panel.curves} == {ON, AA, HORIZONTAL_DI}
        assert s.project is p and not s.modified and c.snapshot is snap
        submit.assert_not_called()
    original = p.active_version.version_id
    s.duplicate_version()
    assert ready(qtbot, w).version_id != original
    s.activate_version(original)
    assert ready(qtbot, w).version_id == original
    s._apply(fixture(2, ALL))
    ready(qtbot, w)
    assert set(menu.available).isdisjoint(PARTIAL_NAMES)
    assert LW in menu.available and LW not in menu.hidden
    menu._toggle(LW, False)
    menu._populate()
    s._apply(p)
    ready(qtbot, w)
    assert {line.name for line in menu.panel.curves} == {ON, AA, HORIZONTAL_DI}
    restored = show(qtbot, ProjectSession(p))
    ready(qtbot, restored)
    resumed = restored.results.spin_menu
    assert {line.name for line in resumed.panel.curves} == {ON, AA, HORIZONTAL_DI}
    resumed._populate()
    resumed.button.menu().actions()[0].trigger()
    assert len(resumed.panel.curves) == 6 and LW in resumed.hidden


def test_existing_visibility_and_process_restart(tmp_path: Path) -> None:
    program = """
import sys
from PySide6.QtCore import QSettings
from loudspeakerstudio.ui.preferences import Preferences
from loudspeakerstudio.simulation.partial import AVAILABLE_DI,LW_PARTIAL,REAR
store=QSettings(sys.argv[1],QSettings.Format.IniFormat)
p=Preferences(store,lambda:None,lambda _:None)
if sys.argv[2]=='first':
    store.setValue('spinorama/hidden',['Available-Angle Energy Average'])
    hidden=p.spinorama_selection()
    assert REAR in hidden and AVAILABLE_DI in hidden and LW_PARTIAL not in hidden
    p.save_spinorama_selection((hidden-{AVAILABLE_DI})|{LW_PARTIAL})
else:
    hidden=p.spinorama_selection()
    assert {'Available-Angle Energy Average',LW_PARTIAL,REAR}<=hidden
    assert AVAILABLE_DI not in hidden
store.sync()
"""
    for mode in ("first", "read"):
        subprocess.run(
            [
                sys.executable,
                "-W",
                "error",
                "-c",
                program,
                str(tmp_path / "prefs.ini"),
                mode,
            ],
            check=True,
        )


@pytest.mark.parametrize("theme", [DARK, LIGHT])
@pytest.mark.parametrize("name", [AVAILABLE_DI, HORIZONTAL_DI, REAR_DI])
def test_partial_index_cursor_and_cache(qtbot: QtBot, theme: Theme, name: str) -> None:
    ds = (
        FRONT
        if name == REAR_DI
        else [*FRONT[:7], *[Direction(H, -x) for x in range(15, 91, 15)]]
    )
    s = ProjectSession(fixture(3, ds))
    w = show(qtbot, s)
    c = w.results
    w.apply_theme(theme)
    if name == REAR_DI:
        c.preferences.set_spatial(BOTH)
    snap = ready(qtbot, w)
    menu = c.spin_menu
    panel = w.diagrams.power
    assert name in menu.hidden
    if name == REAR_DI:
        assert REAR in menu.hidden and REAR in menu.available
        assert EST in menu.available and LW_PARTIAL not in menu.available
    with patch.object(c.live, "submit") as submit:
        for key in menu.available:
            menu._toggle(key, key == name)
        settle()
        assert not panel.plot.getAxis("right").isVisible()
        assert len(panel.curves) == 1 and panel.curves[0].index
        info = panel.inspection
        line = info.series[0]
        j = len(line.hz) // 2
        w.diagrams.grab()
        saved = [p.cache.image.cacheKey() for p in info.group]
        move(panel, point(panel, float(np.log10(line.hz[j])), float(line.values[j])))
        settle()
        assert info.overlay.highlight.current is panel.traces[0]
        info.cursor.trigger()
        settle()
        db = snap.quality[name].curve.level_db
        assert db is not None
        assert (
            name in info.overlay.text
            and number(float(db[j])) + " dB" in info.overlay.text
        )
        assert "rel." not in info.overlay.text
        assert w.diagrams.response.inspection.overlay.hz == info.overlay.hz
        assert saved == [p.cache.image.cacheKey() for p in info.group]
        assert c.snapshot is snap and not s.modified
        submit.assert_not_called()
