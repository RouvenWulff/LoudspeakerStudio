"""Shared Crossover view ranges. Only explicit navigation publishes changes."""

from collections.abc import Iterable
from dataclasses import replace
from functools import partial
from typing import TYPE_CHECKING

from PySide6.QtCore import QEvent, QObject, QSettings, QTimer
from PySide6.QtGui import QAction, QFontMetrics
from PySide6.QtWidgets import QMenu

from .diagram_axes import frequency_labels, tick_font
from .diagram_layout import Presentation, read_range, save_range
from .diagram_view import DiagramView, Limits
from .result_plots import Curve, SolvedDiagram, TraceDiagram, fitted_levels

if TYPE_CHECKING:
    from .diagram_workspace import DiagramWorkspace

_PREFIX = "diagrams/axes/"


class AxisLinks(QObject):
    """Own one frequency interval and one interval per compatible level scale."""

    def __init__(self, workspace: "DiagramWorkspace", store: QSettings) -> None:
        super().__init__(workspace)
        self.workspace = workspace
        self.store = store
        self.frequency = read_range(store, _PREFIX + "frequency", frequency=True)
        self.legacy = read_range(store, _PREFIX + "legacy")
        self._context: tuple[object, ...] = ()
        self.levels: dict[str, Limits] = {}
        self.defaults: dict[str, Limits] = {}
        self.frequency_enabled = self._action(
            "Synchronize Frequency Axes", "frequencyEnabled"
        )
        self.level_enabled = self._action("Synchronize SPL Axes", "levelEnabled")
        self._labels = QTimer(self)
        self._labels.setSingleShot(True)
        self._labels.timeout.connect(self.label)
        workspace.installEventFilter(self)

    def _action(self, title: str, key: str) -> QAction:
        action = QAction(title, self)
        action.setCheckable(True)
        action.setChecked(self.store.value(_PREFIX + key) not in (False, "false"))
        action.toggled.connect(partial(self._global, key))
        return action

    def add_menu(self, menu: QMenu) -> None:
        menu.addActions([self.level_enabled, self.frequency_enabled])

    def bind(self, panel: SolvedDiagram, prefs: Presentation, acoustic: bool) -> None:
        """Install once per shell, including dormant position/type combinations."""
        panel.axes = self
        panel.coordinated_ticks = True
        panel.preferences = prefs
        panel.view_changed.connect(partial(self._navigate, panel))
        menu = panel.controls.menu
        menu.addSeparator()
        panel.link_frequency = self._link(panel, "Link Frequency Axis", "linkFrequency")
        if acoustic:
            panel.link_level = self._link(panel, "Link Level Axis", "linkLevel")
        panel.view.sigResized.connect(self.schedule_labels)
        panel.installEventFilter(self)

    def _link(self, panel: SolvedDiagram, label: str, key: str) -> QAction:
        action = panel.controls.menu.addAction(label)
        action.setCheckable(True)
        name = panel.preferences.prefix + key
        action.setChecked(self.store.value(name) not in (False, "false"))
        action.toggled.connect(partial(self._toggle, panel, name))
        return action

    def initialize(self) -> None:
        """Migrate the first meaningful linked view in stable layout order."""
        self._initialized = self.store.contains(_PREFIX + "initialized")
        if not self._initialized:
            self._migrate()
            if self.frequency is not None or self.legacy is not None:
                self._mark_initialized()
        for panel in self.workspace.panels:
            self.mount(panel)

    def _mark_initialized(self) -> None:
        # Opening a fresh workspace should not create a preference file.
        if not self._initialized:
            self.store.setValue(_PREFIX + "initialized", True)
            self._initialized = True

    def _migrate(self) -> None:
        for panel in self.workspace.panels:
            state = panel.state
            if (
                self.frequency is None
                and panel.link_frequency.isChecked()
                and state.frequency != panel.defaults.frequency
            ):
                self.frequency = state.frequency
                save_range(self.store, _PREFIX + "frequency", self.frequency)
            if (
                panel.link_level
                and panel.link_level.isChecked()
                and state.magnitude != panel.defaults.magnitude
                and self.legacy is None
            ):
                self.legacy = state.magnitude
                save_range(self.store, _PREFIX + "legacy", self.legacy)

    def mount(self, panel: SolvedDiagram) -> None:
        panel.level_group = "empty" if panel.link_level else None
        self._adopt(panel)
        self.schedule_labels()

    def _linked(self, panel: SolvedDiagram) -> bool:
        return bool(
            self.frequency_enabled.isChecked() and panel.link_frequency.isChecked()
        )

    def _group(self, panel: SolvedDiagram) -> str | None:
        if (
            self.level_enabled.isChecked()
            and panel.link_level
            and panel.link_level.isChecked()
            and not panel.state.di_only
        ):
            return panel.level_group
        return None

    def _range(self, group: str) -> Limits:
        if group not in self.levels:
            key = _PREFIX + "level/" + group
            saved = read_range(self.store, key)
            self.levels[group] = (
                saved or self.legacy or self.defaults.get(group, (60, 110))
            )
            if group != "empty" and self.legacy:
                if not saved:
                    save_range(self.store, key, self.legacy)
                self.store.remove(_PREFIX + "legacy")
                self.legacy = None
        return self.levels[group]

    def context(self, project: object, version: object) -> None:
        """Re-evaluate automatic bounds on new inputs, retaining manual ranges."""
        if self._context != (project, version):
            self._context = project, version
            self.defaults.clear()
            self.levels.clear()

    def prepare(
        self,
        panel: SolvedDiagram,
        group: str | None,
        di_only: bool,
        curves: Iterable[Curve],
    ) -> None:
        """Resolve mode and reference before projection and the first plot draw."""
        action = panel.link_level
        if not action:
            return
        action.setVisible(not di_only)
        action.setEnabled(group is not None)
        panel.level_group = group
        if di_only or not group:
            return
        if group != "empty" and group not in self.defaults:
            bounds: Limits = (60, 110)
            fit = fitted_levels(curves, panel.defaults.vertical_limits)
            if fit and (fit[1] <= 60 or fit[0] >= 110):
                bounds = fit
            self.defaults[group] = bounds

        if self.level_enabled.isChecked() and action.isChecked():
            magnitude = self._range(group)
            if panel.state.magnitude != magnitude:
                panel.state = replace(panel.state, magnitude=magnitude)

    def reset_level(self, panel: SolvedDiagram) -> Limits:
        group = self._group(panel)
        if group:
            return self.defaults.get(group, (60, 110))
        return panel.defaults.magnitude

    def _save(self, panel: SolvedDiagram) -> None:
        self._mark_initialized()
        panel.preferences.save_view(
            panel.state, isinstance(panel, TraceDiagram) and panel.automatic
        )

    def _toggle(self, panel: SolvedDiagram, key: str, enabled: bool) -> None:
        self.store.setValue(key, enabled)
        if not enabled:
            if key.endswith("linkLevel") and isinstance(panel, TraceDiagram):
                panel.automatic = False
        else:
            self._adopt(panel)
        self._save(panel)
        self.schedule_labels()

    def _global(self, key: str, enabled: bool) -> None:
        self.store.setValue(_PREFIX + key, enabled)
        for panel in self.workspace.panels:
            if enabled:
                if not panel.isHidden():
                    self._adopt(panel)
            else:
                if (
                    key == "levelEnabled"
                    and isinstance(panel, TraceDiagram)
                    and panel.link_level
                ):
                    panel.automatic = False
                self._save(panel)
        self.schedule_labels()

    def _adopt(self, panel: SolvedDiagram) -> None:
        """Never emit a navigation signal from a receiving view."""
        state = panel.state
        frequency = (
            (self.frequency or panel.defaults.frequency)
            if self._linked(panel)
            else state.frequency
        )
        group = self._group(panel)
        magnitude = self._range(group) if group else state.magnitude
        if frequency != state.frequency or magnitude != state.magnitude:
            panel.state = replace(state, frequency=frequency, magnitude=magnitude)
            panel.update_display()

    def _navigate(self, source: SolvedDiagram, old: DiagramView) -> None:
        state = source.state
        self._save(source)
        freq = old.frequency != state.frequency
        publish = freq and self._linked(source)
        if publish:
            self.frequency = state.frequency
            save_range(self.store, _PREFIX + "frequency", self.frequency)
        group = self._group(source) if state.magnitude != old.magnitude else None
        if group:
            if group == "empty" and self.legacy:
                self.legacy = state.magnitude
                save_range(self.store, _PREFIX + "legacy", self.legacy)
            self.levels[group] = state.magnitude
            save_range(self.store, _PREFIX + "level/" + group, state.magnitude)
        if publish or group:
            for panel in self.workspace.panels:
                if (
                    panel is not source
                    and not panel.isHidden()
                    and (publish or (group and group == self._group(panel)))
                ):
                    self._adopt(panel)
        if freq:
            self.label()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        kind = event.type()
        if kind == QEvent.Type.Paint and self._labels.isActive():
            # A resize paint can be ahead of the timer. Resolve once before
            # any child captures the previous label density at its new size.
            self.label()
        if watched is self.workspace:
            return False
        if kind in (
            QEvent.Type.Show,
            QEvent.Type.Hide,
            QEvent.Type.FontChange,
            QEvent.Type.ScreenChangeInternal,
            QEvent.Type.DevicePixelRatioChange,
        ):
            if isinstance(watched, SolvedDiagram) and watched in self.workspace.panels:
                if kind == QEvent.Type.Show:
                    self._adopt(watched)
                elif kind != QEvent.Type.Hide:
                    watched.metrics = QFontMetrics(watched.font())
                    watched.overhang = watched.metrics.horizontalAdvance("20k") // 2 + 5
                    watched.axis_text_width = watched._reserve_ordinate("left")
                    if watched.phase_overlay:
                        watched.phase_text_width = watched._reserve_ordinate(
                            "right", "°"
                        )
                    watched._plot_margins(secondary=watched.state.show_phase)
                    watched.frequency.setStyle(
                        tickFont=watched.font(), hideOverlappingLabels=watched.overhang
                    )
                    watched.frequency_ticks = None
                    watched._label_ticks()
                    watched.inspection.cache.invalidate()
                self.schedule_labels()
        return False

    def schedule_labels(self) -> None:
        if not self._labels.isActive():
            self._labels.start(0)

    def label(self) -> None:
        self._labels.stop()
        groups: dict[Limits, list[SolvedDiagram]] = {}
        for panel in self.workspace.panels:
            if panel.isVisible():
                groups.setdefault(panel.state.frequency, []).append(panel)
        for panels in groups.values():
            first = panels[0]
            labels = frequency_labels(
                first.state.log_frequency,
                first.x_grid,
                min(p.view.width() for p in panels),
                {p.font().toString(): p.font() for p in panels}.values(),
            )
            for panel in panels:
                if panel.frequency_ticks != labels:
                    # Custom endpoints can require more digits than the outside
                    # margin. Keep their precision without changing plot width.
                    font = tick_font(
                        panel.font(), [labels[0], labels[-1]], 2 * panel.overhang - 4
                    )
                    if panel.frequency.style["tickFont"] != font:
                        panel.frequency.setStyle(tickFont=font)
                    panel.frequency_ticks = labels
                    panel.frequency.setTicks([labels])
                    panel.inspection.cache.invalidate()
