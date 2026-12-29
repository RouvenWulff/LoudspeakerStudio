"""A normalized frequency overview with exact root tooltips."""

from functools import lru_cache, partial
from math import log10
from typing import TYPE_CHECKING

import numpy as np
from PySide6.QtCore import QEvent, QObject, QSettings, Signal
from PySide6.QtGui import QAction, QHelpEvent, QIcon, QPainter, QPaintEvent, QPixmap
from PySide6.QtWidgets import QMenu, QToolTip

from loudspeakerstudio.simulation.resonances import GROUPS, Band, envelope

from .appearance import Theme
from .curve_styles import driver
from .diagram_controls import AxisDialog
from .diagram_view import DiagramView
from .result_plots import Curve
from .results import curves_button

if TYPE_CHECKING:
    from .enclosure_layout import EnclosureDiagram, Trace


class ModeCurve(Curve):
    def width(self, theme: Theme) -> float:
        return 1.8


@lru_cache(maxsize=48)
def peak_curve(band: Band, low: float, high: float) -> ModeCurve:
    f, values = envelope(band.hz, low, high)
    return ModeCurve(
        band.group,
        f,
        values,
        np.zeros_like(f),
        rank=GROUPS.index(band.group),
    )


class ModeSettings(QObject):
    """Persist diagram choices across panel recreation, independent of the project."""

    changed = Signal()
    prefix = "enclosure/resonances/"

    def __init__(self, store: QSettings, parent: QObject) -> None:
        super().__init__(parent)
        self.store = store
        raw = str(store.value(self.prefix + "upperHz", 1500))
        self.limit = (
            int(raw)
            if raw.isdecimal() and len(raw) <= 5 and 1 <= int(raw) <= 20000
            else 1500
        )
        self.groups: dict[str, QAction] = {}
        for name in GROUPS:
            action = self.action(
                name if name != "Port" else "Port resonances",
                "groups/" + name,
                name not in ("Tangential", "Oblique"),
            )
            action.toggled.connect(lambda _: self.changed.emit())
            self.groups[name] = action
        self.link = self.action("Link frequency axes", "linked", False)

    def action(self, label: str, key: str, default: bool) -> QAction:
        action = QAction(label, self)
        action.setCheckable(True)
        action.setChecked(bool(self.store.value(self.prefix + key, default, type=bool)))
        action.toggled.connect(partial(self.store.setValue, self.prefix + key))
        return action

    def set_limit(self, value: int) -> None:
        if value != self.limit:
            self.limit = value
            self.store.setValue(self.prefix + "upperHz", value)
            self.changed.emit()

    def apply_theme(self, theme: Theme) -> None:
        for i, action in enumerate(self.groups.values()):
            pix = QPixmap(16, 3)
            pix.fill(driver(i, theme))
            action.setIconVisibleInMenu(False)
            action.setIcon(QIcon(pix))


class GroupMenu(QMenu):
    """Keep the native check column even on systems that hide menu icons."""

    def reserve_samples(self) -> None:
        self.setMinimumWidth(0)
        self.setMinimumWidth(self.sizeHint().width() + 24)

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        with QPainter(self) as painter:
            for action in self.actions():
                rect = self.actionGeometry(action)
                if action.isVisible() and not rect.isEmpty():
                    action.icon().paint(
                        painter, rect.right() - 24, rect.center().y() - 1, 16, 3
                    )


class ModePlot(QObject):
    def __init__(self, panel: "EnclosureDiagram", options: ModeSettings) -> None:
        super().__init__(panel)
        self.panel = panel
        self.options = options
        self.button = curves_button("Choose visible resonance groups", GroupMenu)
        menu = self.button.menu()
        assert isinstance(menu, GroupMenu)
        menu.aboutToShow.connect(menu.reserve_samples)
        menu.addActions(list(options.groups.values()))
        menu.setToolTipsVisible(True)
        menu.aboutToShow.connect(panel.inspection.clear)
        panel.selector.install(self.button)
        panel.controls.menu.addAction(options.link)
        self.roots: list[tuple[float, str]] = []
        self._bands: tuple[Band, ...] = ()
        self._limit = 0
        self._previous: tuple[tuple[object, ...], QPixmap] | None = None
        panel.plot.viewport().installEventFilter(self)

    def _raster_key(self) -> tuple[object, ...]:
        # The panel's ceiling may already refer to the NEXT publication.
        # Pair pixels with the complete bands and limit that produced them.
        p = self.panel
        return (
            self._bands,
            self._limit,
            p.state,
            p.theme,
            p.plot.geometry(),
            p.plot.viewportTransform(),
            p.view.sceneBoundingRect(),
            p.plot.devicePixelRatioF(),
            p.plot.font(),
        )

    def settings(self) -> None:
        state = self.panel.state

        def apply(draft: DiagramView) -> None:
            assert dialog.upper is not None
            self.options.set_limit(dialog.upper.value())
            # A limit edit alone leaves automatic horizontal scaling active.
            if draft != state:
                self.panel.apply_view(draft)

        dialog = AxisDialog(
            self.panel, state, apply, self.panel.unit.text(), upper=self.options.limit
        )
        dialog.open()

    def render(self, traces: tuple["Trace", ...], limit: int) -> None:
        cache = self.panel.inspection.cache
        image = cache.image
        # Keep one prior raster up to 4 MiB for alternating groups or limits.
        # The live model, inspection samples and export data are rebuilt below.
        prior = None
        if (
            self._bands
            and not image.isNull()
            and image.width() * image.height() * image.depth() <= 4 * 1024**2 * 8
        ):
            prior = self._raster_key(), image
        self.roots = []
        self._bands = tuple(b for line in traces for b in line.bands if b.hz)
        self._limit = limit
        low = min((b.hz[0] for b in self._bands), default=100.0) * 0.78
        high = max(
            float(limit),
            max((b.hz[-1] for b in self._bands), default=1.0) * 1.04,
            low * 1.1,
        )
        low = float(f"{low:.2g}")
        high = float(np.ceil(high))
        curves: list[Curve] = []
        for b in self._bands:
            curves.append(peak_curve(b, low, high))
            self.roots.extend((f, b.group) for f in b.hz)
        self.panel.auto_span((low, high))
        self.panel.display(
            curves,
            "Normalized",
            "No frequencies in this range. Check geometry, groups and upper frequency.",
        )

        if (
            self._previous
            and cache.image.isNull()
            and self._previous[0] == self._raster_key()
        ):
            cache.image = self._previous[1]
        self._previous = prior if self._bands else None

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if event.type() in (
            QEvent.Type.Hide,
            QEvent.Type.Resize,
            QEvent.Type.FontChange,
            QEvent.Type.StyleChange,
            QEvent.Type.PaletteChange,
            QEvent.Type.LayoutDirectionChange,
            QEvent.Type.DevicePixelRatioChange,
            QEvent.Type.ScreenChangeInternal,
        ):
            self._previous = None
        if isinstance(event, QHelpEvent) and event.type() == QEvent.Type.ToolTip:
            v = self.panel.view
            lo, hi = self.panel.state.log_frequency
            target = lo + (hi - lo) * (
                event.pos().x() - v.sceneBoundingRect().left()
            ) / max(1, v.width())
            near = sorted(
                (abs(log10(f) - target), name, f)
                for f, name in self.roots
                if abs(log10(f) - target) * v.width() <= 8 * (hi - lo)
            )
            if near:
                QToolTip.showText(
                    event.globalPos(),
                    "\n".join(f"{name} · {f:.2f} Hz" for _, name, f in near[:10]),
                    self.panel,
                )
                return True
        return super().eventFilter(obj, event)
