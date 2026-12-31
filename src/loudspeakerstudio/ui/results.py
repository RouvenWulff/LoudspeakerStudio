"""Bind SPL, impedance, phase and measured directions to one session."""

import logging
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from functools import partial
from time import monotonic_ns
from uuid import UUID

import numpy as np
from PySide6.QtCore import QCoreApplication, QEvent, QSettings, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup, QIcon, QPixmap
from PySide6.QtWidgets import QDialog, QMenu, QMessageBox, QToolButton

from loudspeakerstudio.application.extension import identity as extension_identity
from loudspeakerstudio.application.live import LiveAnalysis
from loudspeakerstudio.application.measurement_warnings import phase_warning
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import (
    Confirmation,
    Context,
    Direction,
    Results,
    direction_counts,
    effective_project,
    elements,
    reference_axis,
    scope,
)
from loudspeakerstudio.application.spatial import SpatialSettings, SpatialSnapshot
from loudspeakerstudio.models import (
    AcousticMeasurement,
    CrossoverVersion,
    DriverElement,
    MeasurementPlane,
    Project,
)
from loudspeakerstudio.simulation.quality import Reason
from loudspeakerstudio.simulation.spatial import Direction as Polar

from .appearance import Theme
from .comparison import Overlays
from .crossover import CrossoverWorkspace
from .curve_styles import IMPEDANCE_RANK, driver_ranks
from .delay_diagram import DelayDiagram
from .delay_results import DelayResults
from .diagram_layout import LEGACY_DEFAULTS, Kind, Position, Presentation
from .diagram_workspace import DiagramWorkspace
from .driver_measurements import DriverMeasurements
from .extension import TransitionOverlay
from .inspection_overlay import number
from .live_presentation import compatible_context, shared_forward
from .preferences import Preferences, Side
from .result_plots import (
    Curve,
    ResultDiagram,
    SolvedDiagram,
    SpinoramaDiagram,
    TraceDiagram,
    sample_batch,
)
from .simulation_feedback import electrical_advice, electrical_issue
from .sonogram import SonogramDiagram
from .sonogram_jobs import SonogramJobs
from .spatial_details import (
    GROUPS,
    INDEX,
    METRICS,
    NAMES,
    curve_hint,
    details,
    unavailable_reason,
)
from .submenus import add_submenu, clear_commands
from .tolerance_menu import add_tolerances
from .tolerance_results import ToleranceResults
from .update_indicator import UPDATING, UpdateIndicator

PLANES = {
    Kind.HORIZONTAL: MeasurementPlane.HORIZONTAL,
    Kind.VERTICAL: MeasurementPlane.VERTICAL,
}

_MESSAGES = {
    "unconfirmed_repeated_driver": "Confirm separate radiators in the curve menu.",
    "incompatible_timing": "Incompatible timing references.",
    "incompatible_amplitude": "Incompatible level references.",
    "missing_direction": "Missing measurements for this direction.",
    "missing_measurement": "Import acoustic measurements in Drivers.",
    "missing_phase": "Import acoustic measurements with phase.",
    "undefined_phase": "Check phase data and frequency spacing.",
    "ambiguous_direction": "Conflicting direction. Review angles in Drivers.",
    "incompatible_distance": "Conflicting distances. Check data in Drivers.",
    "incompatible_recordings": "Different setups. Check references in Drivers.",
    "unsupported_distance": "Clear the unsupported target distance in Drivers.",
    "insufficient_coverage": "Check shared frequency range.",
    "incompatible_excitation": "Measurement excitation voltages differ.",
    "mixed_scales": "Cannot sum absolute and relative levels.",
    "disconnected_branch": "Connect every driver across a complete circuit path.",
    "invalid_response": "Check acoustic data and adjustments.",
    "numerical_range": "Acoustic values exceed the numerical range.",
}


def feedback(result: Results) -> str:
    advice = _measurement_advice(result)
    return " ".join(filter(None, (_status(result), advice)))


def _measurement_advice(result: Results) -> str:
    messages = [result.load_advice]
    if result.acoustic:
        for response in result.acoustic.individuals.values():
            if response.frequency_interpolated:
                messages.append(
                    phase_warning(response.measurement, response.reference.phase_mode)
                )
    return " ".join(dict.fromkeys(filter(None, messages)))


def _status(result: Results) -> str:
    if result.failure:
        return electrical_advice(result.failure)
    prefix = "Electrical result available. " if result.electrical else ""
    if result.problem:
        return prefix + result.problem
    a = result.acoustic
    assert a
    if a.total:
        return "Active paths only" if result.inactive else ""
    codes = {n.code for n in a.diagnostics}
    if "insufficient_coverage" in codes and not result.reduction:
        return prefix + "No shared acoustic range. Check measurement coverage."
    return prefix + next(
        (value for key, value in _MESSAGES.items() if key in codes),
        "Check measurements and phase references.",
    )


def _diagnostic(result: Results, version: CrossoverVersion) -> str:
    """Reserve schematic space only for issues the user can act on."""
    if result.extension_warning:
        return " ".join(
            filter(None, (result.extension_warning, _measurement_advice(result)))
        )
    if not version.circuit.components:
        return ""
    if result.failure and result.failure.code == "open_terminal":
        # The default design starts with a grounded source and no wiring.
        if version.layout is not None and not version.layout.routes:
            return ""
    if result.failure:
        return electrical_advice(result.failure, version.circuit)
    if result.electrical and not result.acoustic:
        # A passive-only design has no acoustic result to diagnose.
        drivers = [
            c for c in version.circuit.components if isinstance(c, DriverElement)
        ]
        if not drivers:
            return ""
        if all(c.component_id in result.inactive for c in drivers):
            return "Connect a driver across a complete circuit path."
    if result.acoustic and result.acoustic.total:
        if result.inactive:
            for c in version.circuit.components:
                if isinstance(c, DriverElement) and c.component_id in result.inactive:
                    return f"Active paths only. Check the connections to {c.reference}."
        return _measurement_advice(result)
    return feedback(result)


def _reason(result: Results) -> str:
    """Short overlay for small plots. Keep full advice in the status area."""
    if result.failure:
        return electrical_issue(result.failure)[0]
    if result.problem:
        if result.reduction and not result.electrical:
            return "Check range"
        if result.problem.startswith("Passive Radiator in "):
            return "Review assignments"
        if "0°" in result.problem:
            return "Missing 0° data"
        if result.problem == "Empty circuit":
            return "Empty circuit"
        if "impedance" in result.problem:
            return "Check impedance"
        if "Assign" in result.problem:
            return "Assign driver"
        return "No active drivers"
    if result.acoustic:
        codes = {d.code for d in result.acoustic.diagnostics}
        for code, reason in (
            ("missing_phase", "Missing phase"),
            ("undefined_phase", "Ambiguous phase"),
            ("unconfirmed_repeated_driver", "Check driver reuse"),
            ("incompatible_excitation", "Conflicting drives"),
            ("mixed_scales", "Mixed scales"),
            ("insufficient_coverage", "Check range"),
            ("missing_direction", "Missing angle"),
            ("missing_measurement", "Missing recording"),
            ("ambiguous_direction", "Conflicting direction"),
            ("incompatible_distance", "Check distances"),
            ("incompatible_recordings", "Check references"),
            ("unsupported_distance", "Check distance"),
            ("numerical_range", "Numerical limit"),
        ):
            if code in codes:
                return reason
    return "Check response"


def _sum(result: Results) -> Curve | None:
    if result.acoustic and result.acoustic.total:
        t = result.acoustic.total
        return Curve("Sum", t.frequency_hz, t.level_db, t.phase_deg, total=True)
    return None


def _angle(value: float) -> str:
    return f"{number(value, significant=6)}°"


def curves_button(label: str, menu_type: type[QMenu] = QMenu) -> QToolButton:
    button = QToolButton()
    button.setText("Curves")
    button.setAccessibleName(label)
    button.setToolTip(label)
    button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
    button.setMenu(menu_type(button))
    return button


def _entry(
    menu: QMenu,
    curve: Curve,
    theme: Theme,
    checked: bool,
    toggle: Callable[[bool], None],
) -> QAction:
    color = QPixmap(16, 5 if curve.total else 3)
    color.fill(curve.color(theme))
    action = menu.addAction(QIcon(color), curve.name.replace("&", "&&"))
    action.setCheckable(True)
    action.setChecked(checked)
    if curve.origin:
        action.setToolTip(curve.origin)
        menu.setToolTipsVisible(True)
    action.toggled.connect(toggle)
    return action


def _show_all[K](
    menu: QMenu,
    available: tuple[K, ...],
    hidden: set[K],
    redraw: Callable[[], None],
    *,
    grouped: bool = False,
) -> None:
    """Restore available curves without resetting other visibility preferences."""

    def restore() -> None:
        hidden.difference_update(available)
        redraw()

    if available:
        menu.addAction("Show All", restore)
        if not grouped:
            menu.addSeparator()


def _level_group(
    scales: set[bool], records: Iterable[AcousticMeasurement]
) -> str | None:
    """Only unnormalized system levels from the common measurement setup."""
    if not scales:
        return "empty"
    if len(scales) != 1:
        return None
    distances = {m.metadata.distance_m if m.metadata else None for m in records}
    if len(distances) > 1:
        return None
    quantity = "absolute" if True in scales else "relative"
    return f"{quantity}/{next(iter(distances), None)}"


class TraceMenu[K, P: SolvedDiagram]:
    """A plot-local selection. Menu actions only change the rendering."""

    def __init__(self, panel: P, flush: Callable[[], None] = lambda: None) -> None:
        self.flush = flush
        self.tolerances: ToleranceResults | None = None
        self.panel = panel
        self.button = curves_button(f"Choose visible {panel.accessibleName()} curves")
        self.directions: QActionGroup | None = None
        self._menu_key: tuple[object, ...] | None = None
        self._action_count = 0
        self.hidden: set[K] = set()
        self.save_selection: Callable[[set[K]], None] | None = None
        self.available: dict[K, Curve] = {}
        self.group: str | None = None
        self.reference: tuple[str, str | None] | None = None
        # Only selection keys and names survive a compatible withdrawal.
        self._pending: dict[K, str] = {}
        self.details: Callable[[], None] | None = None
        self.problems: list[str] = []
        self.button.menu().aboutToShow.connect(panel.inspection.clear)
        self.button.menu().aboutToShow.connect(self._populate)

    def update(
        self,
        available: dict[K, Curve],
        unit: str,
        empty: str,
        problems: list[str],
        group: str | None = None,
        *,
        interrupted: bool = False,
        actions: bool = False,
    ) -> None:
        if available and self.panel.link_level:
            self.reference = unit, group
        elif interrupted and self.reference:
            unit, group = self.reference
        self.group = group
        keep_limits = isinstance(self.panel, SpinoramaDiagram) and (
            bool(self._pending) or self.panel.state.di_only
        )
        if self._pending or not available:
            self.button.menu().close()
            if not available:
                self._clear_menu()
            self._pending.clear()
        if isinstance(self.panel, TraceDiagram) and not keep_limits:
            self.panel.fit_levels(list(available.values()), absolute=unit == "dB SPL")
        self.available = available
        self.unit = unit
        self.empty = empty
        self.problems = problems
        self.button.setEnabled(bool(available or problems or actions))
        self._display()

    def suspend(self, generation: int | None = None) -> None:
        assert isinstance(self.panel, TraceDiagram)
        menu = self.button.menu()
        if generation is not None and (self.available or self._pending):
            if self._pending:
                return
            menu.close()
            self._pending = {k: c.name for k, c in self.available.items()}
            self.available = {}
            self.problems = []
            if self.panel.curves:
                self.panel.suspend(generation)
            return
        self.clear()
        self.button.setEnabled(False)
        unit, group = self.reference or ("dB", None)
        self.panel.level_group = group
        if not self.panel.state.di_only:
            self.panel.unit.setText(unit)
        self.panel.suspend(None)

    def clear(self) -> None:
        self.button.setEnabled(False)
        self.button.menu().close()
        self._clear_menu()
        self.available.clear()
        self._pending.clear()
        self.problems.clear()

    def _clear_menu(self) -> None:
        self._menu_key = None
        menu = self.button.menu()
        if self.directions:
            for action in self.directions.actions():
                menu.removeAction(action)
        clear_commands(menu)

    def _populate(self) -> None:
        menu = self.button.menu()
        # Keep only display metadata. Never retain samples via the menu.
        key = (
            self.panel.theme,
            tuple((k, c.name, c.style, c.origin) for k, c in self.available.items()),
            tuple(self._pending.items()),
            tuple(self.problems),
            frozenset(self.hidden),
            self.tolerances.options if self.tolerances else None,
            bool(self.tolerances and self.tolerances.experiment),
        )
        # Exceptional permission actions are appended after this callback.
        # Always rebuild those from the current circuit and measurement scope.
        if self._menu_key == key and len(menu.actions()) == self._action_count:
            return
        self._clear_menu()
        if self.directions:
            menu.addSection("Direction")
            menu.addActions(self.directions.actions())
            menu.addSeparator()
        self._entries(menu)
        if self.tolerances:
            owner = self.tolerances
            add_tolerances(menu, lambda: owner.options, owner.configure)
        self._menu_key = key
        self._action_count = len(menu.actions())

    def _entries(self, menu: QMenu) -> None:
        if self._pending:
            menu.addSection("Visibility for next result")
            _show_all(menu, tuple(self._pending), self.hidden, self._selection_changed)
            for key, name in self._pending.items():
                action = menu.addAction(name.replace("&", "&&"))
                action.setCheckable(True)
                action.setChecked(key not in self.hidden)
                action.toggled.connect(partial(self._toggle, key))
            return
        _show_all(
            menu,
            tuple(self.available),
            self.hidden,
            self._selection_changed,
            grouped=self.details is not None,
        )
        section = ""
        for key, curve in self.available.items():
            if self.details:
                group = next(
                    title for title, names in GROUPS.items() if str(key) in names
                )
                if group != section:
                    menu.addSection(group)
                    section = group
            reference = bool(
                curve.total and self.tolerances and self.tolerances.experiment
            )
            action = _entry(
                menu,
                curve,
                self.panel.theme,
                reference or key not in self.hidden,
                partial(self._toggle, key),
            )
            if reference:
                # Preserve the user's ordinary visibility while overlays
                # temporarily require the nominal response.
                action.setEnabled(False)
                action.setToolTip("Reference for the active tolerance overlays.")
        if self.details:
            if self.available:
                menu.addSeparator()
            menu.addAction("Result details…", self.details)
            if self.problems:
                menu = add_submenu(menu, "Unavailable")
        elif self.problems and self.available:
            menu.addSeparator()
        for problem in self.problems:
            menu.addAction(problem.replace("&", "&&")).setEnabled(False)

    def _toggle(self, key: K, visible: bool) -> None:
        if visible:
            self.hidden.discard(key)
        else:
            self.hidden.add(key)
        self._selection_changed()

    def _selection_changed(self) -> None:
        self.flush()
        self._menu_key = None
        if self.save_selection:
            self.save_selection(self.hidden)
        if not self._pending:
            self._display()

    def _display(self) -> None:
        self.panel.hidden_roles = frozenset(self.hidden)
        shown = [c for k, c in self.available.items() if k not in self.hidden]
        assert isinstance(self.panel, (ResultDiagram, TraceDiagram))
        if self.panel.axes and self.panel.link_level:
            di_only = all(c.index for c in shown) if shown else self.panel.state.di_only
            self.panel.axes.prepare(
                self.panel, self.group, di_only, self.available.values()
            )
        self.panel.display(
            self.tolerances.decorate(shown) if self.tolerances else shown,
            message="Curves hidden" if self.available else self.empty,
            unit=self.unit,
        )


@dataclass
class _Binding:
    """Controls are wired once. Only active bindings receive publications."""

    sensitivity: TraceMenu[UUID, TraceDiagram] | None = None
    transition: TransitionOverlay | None = None
    spl: TraceMenu[UUID | None, ResultDiagram] | None = None
    phase: TraceMenu[UUID | None, TraceDiagram] | None = None
    spin: TraceMenu[str, TraceDiagram] | None = None
    angles: TraceMenu[float, TraceDiagram] | None = None
    side: Side | None = None

    def clear(self) -> None:
        for menu in (self.spl, self.phase, self.spin, self.angles, self.sensitivity):
            if menu:
                menu.clear()


class _WheelTurn(QTimer):
    """Let one pending solve replace stale pixels before Qt's next update."""

    priority = Signal()
    _posted = False
    _request = QEvent.Type(QEvent.registerEventType())

    def request(self) -> None:
        if self._posted or self.interval() > 0:
            return
        self._posted = True
        QCoreApplication.postEvent(
            self, QEvent(self._request), Qt.EventPriority.HighEventPriority.value
        )

    def customEvent(self, event: QEvent) -> None:
        if event.type() == self._request:
            self._posted = False
            # The initial turn may already have yielded to the input timer.
            # A late priority event must not cut that bounded slice short.
            if self.isActive() and self.interval() == 0:
                self.priority.emit()
        else:
            super().customEvent(event)


class ResultsController:
    """No simulation inputs depend on plot visibility, theme or viewport."""

    def __init__(
        self,
        session: ProjectSession,
        diagrams: DiagramWorkspace,
        crossover: CrossoverWorkspace | None,
        measurements: DriverMeasurements | None,
        settings: QSettings,
    ) -> None:
        self.session = session
        self.model = session.simulation
        self.workspace = diagrams
        self.canvas = crossover.canvas if crossover else None
        self._extension = crossover.properties.extension if crossover else None
        self.angular: dict[Direction, Results] = {}
        self.live = LiveAnalysis()
        self.maps = SonogramJobs(diagrams)
        self.delays = DelayResults(diagrams)
        self.timer = QTimer(diagrams)
        self.timer.setInterval(3)
        self.active = True
        self._retained: tuple[object, ...] | None = None
        self.queued = False
        self._coalesced = False
        self._wheel_project: Project | None = None
        self._wheel_origin: tuple[int, bool] | None = None
        self._last_input = 0
        self._yield_frame = False
        self._skipped_directional = False
        self._turn = _WheelTurn(diagrams)
        self._turn.priority.connect(self._prioritize)
        self._turn.setSingleShot(True)
        self._turn.timeout.connect(self._finish_turn)
        self._frame = QTimer(diagrams)
        self._frame.setSingleShot(True)
        self._frame.timeout.connect(self._advance)
        self.maps.after_display = self._pause_intermediate
        self.timer.timeout.connect(self._publish)
        diagrams.destroyed.connect(self.live.shutdown)
        self._working = False
        self.generation = 0
        self._visual_generation: int | None = None
        self._context: tuple[object, ...] | None = None
        self._forward = False
        self._axes_pending: set[float] = set()
        self._forward_only: set[MeasurementPlane] = set()
        self.snapshot: SpatialSnapshot | None = None
        self._inputs: tuple[object, ...] = ()
        self._reference_context: tuple[object, ...] = ()
        self._blocked = ""
        self._requested: SpatialSettings | None = None
        # None means full Spinorama, an empty set means no spatial consumer.
        self._planes: frozenset[MeasurementPlane] | None = frozenset()
        self.preferences = Preferences(settings, self._schedule, self._mode)
        self._spatial_message = "No spatial data"
        self.ranks: dict[UUID, int] = {}
        self.curves: dict[UUID | None, Curve] = {}
        self._shown: tuple[object, ...] = ()
        self._message = ""
        self.unit = "dB"
        self._bound: dict[SolvedDiagram, _Binding] = {}
        self._active: dict[Position, _Binding] = {}
        if measurements is not None:
            key = "diagrams/measuredImpedanceExtrema"
            measured = measurements.impedance.inspection.extrema
            legacy = settings.value("diagrams/impedanceExtrema", True)
            measured.setChecked(settings.value(key, legacy) in (True, "true"))
            measured.toggled.connect(lambda checked: settings.setValue(key, checked))
        self.tolerances = ToleranceResults(self, crossover, settings)
        for pos in diagrams.plots:
            self._bind(pos)
        self.overlays = Overlays(self)
        diagrams.replaced = self._replace

    def _bind(self, pos: Position) -> None:
        """Attach only plot-owned actions. The worker never references a plot."""
        panel = self.workspace.plots[pos]
        kind = self.workspace.kinds[pos]
        if panel in self._bound:
            binding = self._bound[panel]
            self._active[pos] = binding
            if binding.side is not None:
                self._filter(
                    pos,
                    self.preferences.sides[PLANES[kind]]
                    if LEGACY_DEFAULTS[pos] == kind
                    else binding.side,
                )
            return
        binding = _Binding()
        self._bound[panel] = self._active[pos] = binding
        prefs = Presentation(self.preferences.store, pos, kind)
        if isinstance(panel, DelayDiagram):
            panel.bind(
                curves_button("Choose visible delay curves"), self.delays.request
            )
            return
        if isinstance(panel, SonogramDiagram):
            panel.switch = partial(self.maps.switch, panel)
            panel.changed = partial(self.maps.request, panel)
            panel.geometry_changed.connect(self.maps.resized)
            panel.spatial_action.triggered.connect(
                partial(self.preferences.edit, panel)
            )
            return
        if kind == Kind.IMPEDANCE:
            return
        if kind == Kind.SPL:
            assert isinstance(panel, ResultDiagram)
            spl = TraceMenu[UUID | None, ResultDiagram](panel, self.flush)
            binding.spl = spl
            if self._extension is not None:
                binding.transition = TransitionOverlay(panel, self._extension)
            spl.hidden = prefs.drivers()
            spl.save_selection = prefs.save_hidden
            spl.button.menu().aboutToShow.connect(
                partial(self._spl_permissions, spl.button.menu())
            )
            panel.selector.install(spl.button)
            spl.tolerances = self.tolerances
            return
        if kind == Kind.SENSITIVITY:
            assert isinstance(panel, TraceDiagram)
            ranking = TraceMenu[UUID, TraceDiagram](panel, self.flush)
            binding.sensitivity = ranking
            panel.selector.install(ranking.button)
            return
        assert isinstance(panel, TraceDiagram)
        if kind == Kind.PHASE:
            phase = TraceMenu[UUID | None, TraceDiagram](panel, self.flush)
            binding.phase = phase
            phase.hidden = prefs.drivers()
            phase.save_selection = prefs.save_hidden
            panel.selector.install(phase.button)
        elif kind == Kind.SPINORAMA:
            spin = TraceMenu[str, TraceDiagram](panel, self.flush)
            binding.spin = spin
            prefix = "" if prefs.original else prefs.prefix
            spin.hidden = self.preferences.spinorama_selection(prefix)
            spin.save_selection = partial(
                self.preferences.save_spinorama_selection, prefix=prefix
            )
            spin.details = partial(self._details, pos)
            assert isinstance(panel, SpinoramaDiagram)
            panel.settings_action.triggered.connect(
                partial(self.preferences.edit, panel)
            )
            panel.selector.install(spin.button)
        else:
            plane = PLANES[kind]
            angles = TraceMenu[float, TraceDiagram](panel, self.flush)
            binding.angles = angles
            angles.hidden = prefs.angles()
            angles.save_selection = prefs.save_hidden
            angles.button.menu().aboutToShow.connect(
                partial(self._angular_permissions, plane, angles.button.menu())
            )
            group = angles.directions = QActionGroup(angles.button)
            for side in (Side.POSITIVE, Side.NEGATIVE, Side.BOTH):
                # Own the three actions independently of the dynamic angle list.
                action = QAction(side.value, group)
                action.setCheckable(True)
                group.addAction(action)
                action.triggered.connect(partial(self._choose_side, pos, angles, side))
            panel.selector.install(angles.button)
            self._filter(
                pos, self.preferences.sides[plane] if prefs.original else prefs.side()
            )

    @property
    def spl_menus(self) -> dict[Position, TraceMenu[UUID | None, ResultDiagram]]:
        return {p: b.spl for p, b in self._active.items() if b.spl}

    @property
    def phase_menus(self) -> dict[Position, TraceMenu[UUID | None, TraceDiagram]]:
        return {p: b.phase for p, b in self._active.items() if b.phase}

    @property
    def spin_menus(self) -> dict[Position, TraceMenu[str, TraceDiagram]]:
        return {p: b.spin for p, b in self._active.items() if b.spin}

    @property
    def direction_menus(self) -> dict[Position, TraceMenu[float, TraceDiagram]]:
        return {p: b.angles for p, b in self._active.items() if b.angles}

    @property
    def sides(self) -> dict[Position, Side]:
        return {p: b.side for p, b in self._active.items() if b.side}

    @sample_batch()
    def _replace(self) -> None:
        """Publish the current generation only to newly visible bindings."""
        plots = self.workspace.plots
        for pos, binding in list(self._active.items()):
            if pos not in plots or self._bound.get(plots[pos]) is not binding:
                binding.clear()
                del self._active[pos]
        added = [pos for pos in plots if pos not in self._active]
        for pos in added:
            self._bind(pos)
        self._active = {pos: self._active[pos] for pos in plots}
        if not self.active:
            return
        if self.queued:
            # Retired panels already released their frames. Keep compatible
            # pixels on panels that stayed mounted while resolving the edit.
            self._shown = self._inputs = ()
            self.refresh()
        if (added and self._planes is not None) or self.live.pending:
            self._schedule()
        self._delays()
        self.maps.publish(
            self.angular,
            self.snapshot,
            self._blocked or (UPDATING if self._working else ""),
        )
        for pos in added:
            if pos in self.spin_menus:
                self._spinorama(self._spatial_message, pos)
            elif pos in self.direction_menus:
                self._directional(pos)
            else:
                self._ordinary(pos)
        self.tolerances.refresh()
        self.overlays.refresh()

    def _ordinary(self, pos: Position) -> None:
        result = self.model.current
        binding = self._active[pos]
        if spl := binding.spl:
            if binding.transition:
                binding.transition.sync()
            a = result.acoustic
            responses = list(a.individuals.values()) if a else []
            group = _level_group(
                {r.reference.absolute for r in responses},
                (m for r in responses for m in r.measurements),
            )
            spl.update(
                self.curves.copy(),
                self.unit,
                _reason(result),
                [],
                group,
                interrupted=bool(self._blocked),
                actions=bool(result.reduction),
            )
            for button, verb in (
                (spl.panel.controls.minus, "Decrease"),
                (spl.panel.controls.plus, "Increase"),
            ):
                hint = f"{verb} upper level limit by 5 dB"
                button.setAccessibleName(hint)
                button.setToolTip(hint)
        elif phase := binding.phase:
            phase.panel.setToolTip(self._message)
            self._phase_curves(result, phase)
        elif self.workspace.kinds[pos] == Kind.IMPEDANCE:
            panel = self.workspace.plots[pos]
            assert isinstance(panel, ResultDiagram)
            e = result.electrical
            panel.display(
                [
                    Curve(
                        "System",
                        e.frequency_hz,
                        e.impedance_magnitude_ohm,
                        e.impedance_phase_deg,
                        rank=IMPEDANCE_RANK,
                    )
                ]
                if e
                else [],
                "Ω",
                _reason(result) if not e else "No data",
            )

    # Single-instance accessors keep the original first-plot commands available.
    @property
    def spl(self) -> ResultDiagram:
        return self.workspace.response

    @property
    def phase(self) -> TraceDiagram:
        return self.workspace.phase

    @property
    def legend(self) -> QToolButton:
        return next(iter(self.spl_menus.values())).button

    @property
    def spin_menu(self) -> TraceMenu[str, TraceDiagram]:
        return next(iter(self.spin_menus.values()))

    @property
    def phase_menu(self) -> TraceMenu[UUID | None, TraceDiagram]:
        return next(iter(self.phase_menus.values()))

    @property
    def angle_menus(self) -> dict[MeasurementPlane, TraceMenu[float, TraceDiagram]]:
        return {
            PLANES[self.workspace.kinds[pos]]: m
            for pos, m in self.direction_menus.items()
        }

    @property
    def angular_panels(self) -> dict[MeasurementPlane, TraceDiagram]:
        return {plane: m.panel for plane, m in self.angle_menus.items()}

    def _legend(self) -> None:
        self.legend.menu().aboutToShow.emit()

    def _toggle(self, key: UUID | None, shown: bool) -> None:
        next(iter(self.spl_menus.values()))._toggle(key, shown)

    def _spl_permissions(self, menu: QMenu) -> None:
        self._permissions(menu, self.model.direction, self.model.current)

    def _permissions(
        self, menu: QMenu, direction: Direction | None, result: Results
    ) -> None:
        """Only exceptional choices require consent. Never infer it from assignment."""
        key = scope(self.session.project, direction)
        if direction is not None and not key.recordings:
            return
        choice = self.model.context_choices.get(key, Confirmation())
        ids = [
            c.driver_id
            for c in key.circuit.components
            if isinstance(c, DriverElement) and c.driver_id
        ]
        actions = []
        if len(set(ids)) < len(ids):
            actions.append(
                ("Repeated drivers are separate radiators", "repeated", choice.repeated)
            )
        if result.reduction:
            low, high = result.reduction
            actions.append((f"Use {low:g} – {high:g} Hz", "reduced", choice.reduced))
        if actions and not menu.isEmpty():
            menu.addSeparator()
        for label, field, checked in actions:
            action = menu.addAction(label)
            action.setCheckable(True)
            action.setChecked(checked)
            action.toggled.connect(partial(self._permit, key, field))

    def _permit(self, key: Context, field: str, enabled: bool) -> None:
        p = self.session.project
        if key != scope(p, key.direction):
            return
        old = self.model.context_choices.get(key, Confirmation())
        choice = (
            replace(old, repeated=enabled)
            if field == "repeated"
            else replace(old, reduced=enabled)
        )
        try:
            self.model.set_decision(p, key.direction, choice)
        except ValueError as exc:
            QMessageBox.warning(self.workspace, "Change rejected", str(exc))

    def _angular_permissions(self, plane: MeasurementPlane, menu: QMenu) -> None:
        """Keep exceptional permissions scoped to the labelled angle."""
        ids = [
            c.driver_id
            for c in elements(effective_project(self.session.project))
            if c.driver_id
        ]
        repeated = len(ids) != len(set(ids))
        for direction, result in self.angular.items():
            if direction[0] == plane and (repeated or result.reduction):
                child = add_submenu(menu, f"{_angle(direction[1])} options")
                self._permissions(child, direction, result)

    def _choose_side(
        self, pos: Position, choices: TraceMenu[float, TraceDiagram], side: Side
    ) -> None:
        self.flush()
        if self.direction_menus.get(pos) is not choices or self.sides[pos] == side:
            return
        kind = self.workspace.kinds[pos]
        if LEGACY_DEFAULTS[pos] == kind:
            self.preferences.set_side(PLANES[kind], side)
        elif self.sides[pos] != side:
            Presentation(self.preferences.store, pos, kind).save_side(side)
            self._filter(pos, side)
            self._directional(pos)
            self.overlays.display()

    def _mode(self, plane: MeasurementPlane) -> None:
        self.flush()
        for pos in self.direction_menus:
            if (
                self.workspace.kinds[pos] == LEGACY_DEFAULTS[pos]
                and PLANES[LEGACY_DEFAULTS[pos]] == plane
            ):
                self._filter(pos, self.preferences.sides[plane])
                self._directional(pos)
        self.overlays.display()

    def _filter(self, pos: Position, side: Side) -> None:
        choices = self.direction_menus[pos]
        if choices.panel.retained_generation is not None:
            choices.panel.release_results()
        self._active[pos].side = side
        assert choices.directions
        for action in choices.directions.actions():
            action.setChecked(action.text() == side.value)
        choices.button.setToolTip(f"Choose visible curves · {side.value} directions")

    def _directional(self, pos: Position) -> None:
        plane = PLANES[self.workspace.kinds[pos]]
        choices = self.direction_menus[pos]
        side = self.sides[pos]

        def included(a: float) -> bool:
            return (
                a in (0, 180) or side == Side.BOTH or (a > 0) == (side == Side.POSITIVE)
            )

        if self._blocked and not any(
            r.acoustic and r.acoustic.total
            for (p, _), r in self.angular.items()
            if p == plane
        ):
            choices.update(
                {},
                "dB",
                self._blocked,
                [],
                "empty",
                interrupted=True,
                actions=any(
                    r.reduction for (p, _), r in self.angular.items() if p == plane
                ),
            )
            choices.panel.setToolTip(feedback(self.model.current))
            return
        records: dict[float, Curve] = {}
        problems: list[str] = []
        empty = "No angles measured"
        references: dict[float, bool] = {}
        sources: list[AcousticMeasurement] = []
        angles = {
            Polar(p, a).key[1]: r for (p, a), r in self.angular.items() if p == plane
        }
        if self._working:
            if (not self.angular and plane not in self._forward_only) or any(
                c.origin
                in ("System symmetry", "Driver symmetry", "Shared measured axis")
                and c.angle != 0
                for c in choices.panel.curves
            ):
                choices.suspend(self._visual_generation)
                return
            if 0 not in angles and self._forward:
                forward = _sum(self.model.current.measured)
                assert (
                    forward
                    and self.model.current.measured.acoustic
                    and self.model.current.measured.acoustic.total
                )
                references[0] = self.model.current.measured.acoustic.total.absolute
                sources.extend(
                    m
                    for r in self.model.current.measured.acoustic.individuals.values()
                    for m in r.measurements
                )
                records[0] = replace(
                    forward, name=_angle(0), angle=0, origin="Shared measured axis"
                )
            elif not angles and self._axes_pending:
                choices.suspend(self._visual_generation)
                return
        for angle, result in sorted(angles.items()):
            if not included(angle):
                continue
            t = result.acoustic.total if result.acoustic else None
            if t is None:
                if not problems:
                    empty = _reason(result)
                problems.append(f"{_angle(angle)} · {_reason(result)}")
                continue
            references[angle] = t.absolute
            if result.acoustic:
                sources.extend(
                    m
                    for r in result.acoustic.individuals.values()
                    for m in r.measurements
                )
            records[angle] = Curve(
                _angle(angle),
                t.frequency_hz,
                t.level_db,
                t.phase_deg,
                total=angle == 0,
                angle=angle,
                origin="Driver symmetry"
                if result.acoustic
                and any(path.mirrored for path in result.acoustic.individuals.values())
                else "Measured direction · system sum",
            )
        if self.snapshot:
            for a in {0.0, 180.0, *(-a for a in angles)}:
                if a in angles or not included(a) or a == -180:
                    continue
                q = self.snapshot.directions.get(Polar(plane, a).key)
                if (
                    not q
                    or not q.spectrum
                    or (a not in (0, 180) and q.method != "symmetry")
                ):
                    continue
                if a in (0, 180) and q.method != "measured":
                    continue
                s = q.spectrum
                references[a] = s.reference.absolute
                if s.source:
                    sources.extend(
                        m for r in s.source.individuals.values() for m in r.measurements
                    )
                records[a] = Curve(
                    _angle(a),
                    s.frequency_hz,
                    s.level_db,
                    q.phase_deg
                    if q.phase_deg is not None
                    else np.full_like(s.level_db, np.nan),
                    angle=a,
                    total=a == 0,
                    origin="System symmetry"
                    if q.method == "symmetry"
                    else "Shared measured axis",
                )
        available = {
            a: replace(
                c, plane=plane.value.capitalize(), dashed=side == Side.BOTH and a < 0
            )
            for a, c in sorted(records.items())
        }
        scales = set(references.values())
        if len(scales) > 1:
            for a, c in available.items():
                reference = "SPL" if references[a] else "relative"
                available[a] = replace(c, name=f"{c.name} ({reference})")
        unit = (
            "dB SPL" if scales == {True} else "dB rel." if scales == {False} else "dB"
        )
        if not angles and not available and self._axes_pending:
            empty = "Shared axis unavailable"
        if angles and not available and not problems:
            empty = f"No {side.value.lower()} angles"
        # A filter may exclude every measurement. Keep access to the other
        # directions even when the current side has no selectable curves.
        choices.update(
            available,
            unit,
            empty,
            problems,
            _level_group(scales, sources),
            actions=bool(angles),
        )
        choices.panel.setToolTip(
            "\n".join(problems)
            if angles or available
            else f"Import {plane.value} measurements for each active driver."
        )

    def _spinorama(self, message: str, position: Position | None = None) -> None:
        self._spatial_message = message
        if not self.spin_menus:
            return
        targets = (
            [self.spin_menus[position]] if position else list(self.spin_menus.values())
        )
        if (
            self._working
            or (self.snapshot is not None and self.snapshot.planes is not None)
        ) and not self._blocked:
            for menu in targets:
                menu.suspend(self._visual_generation)
            return
        available: dict[str, Curve] = {}
        absolute = set()
        problems = []
        # A directional pass has no aggregate metrics. A blocked solve
        # bypasses the pending state above to show its diagnostic at once.
        if self.snapshot and self.snapshot.planes is None:
            for name in METRICS:
                q = self.snapshot.quality[name]
                c = q.curve
                hz, db = c.frequency_hz, c.level_db
                if not q.available or hz is None or db is None:
                    if not any(d.code == Reason.SUPERSEDED for d in q.diagnostics):
                        problems.append(
                            NAMES.get(name, name) + " · " + unavailable_reason(q)
                        )
                    continue
                if name not in INDEX and c.reference:
                    absolute.add(c.reference.absolute)
                available[name] = Curve(
                    NAMES.get(name, name),
                    hz,
                    db,
                    np.empty(0),
                    metric=name,
                    total=name == "On Axis",
                    index=name in INDEX,
                    dashed=name in INDEX,
                    origin=curve_hint(q),
                )
        unit = (
            "dB SPL"
            if absolute == {True}
            else "dB rel."
            if absolute == {False}
            else "dB"
        )
        group = _level_group(
            absolute,
            (m for series in self.snapshot.originals.values() for m in series)
            if self.snapshot
            else (),
        )
        failure = self.snapshot.failure if self.snapshot else None
        issue = self._blocked or (electrical_issue(failure)[0] if failure else "")
        for menu in targets:
            if issue and not available:
                menu.update({}, "dB", issue, [], "empty", interrupted=True)
            else:
                menu.update(available.copy(), unit, message, problems.copy(), group)

    @property
    def busy(self) -> bool:
        """Include an unsubmitted final wheel state and pending Spinorama."""
        return self._working or self.queued or self.tolerances.busy

    def _display_inputs(self) -> tuple[object, ...]:
        session = self.session
        state = session.state()
        return (
            session.simulation,
            state.project.crossover_versions,
            extension_identity(state.project),
            tuple(
                extension_identity(state.project.activate_version(uid))
                for uid in session.comparisons
            ),
            state.project.drivers,
            state.metadata,
            state.confirmed,
            state.choices,
            session.comparisons,
            session.reference,
            tuple(self.workspace.plots.values()),
        )

    def set_active(self, active: bool, *, retain: bool = False) -> None:
        """Withdraw demand. A settled display can survive an enclosure-only edit."""
        if self.live.closed:
            return
        if self.active == active and (self._retained is None or retain):
            return
        previous, self._retained = self._retained, None
        self.active = active
        if active:
            if previous is None or previous != self._display_inputs():
                self.refresh()
            else:
                self.tolerances.refresh()
            return
        self.tolerances.suspend()
        if retain and not (
            self.busy or self.live.pending or self.maps.busy or self.overlays.running
        ):
            self._retained = self._display_inputs()
            return
        self.queued = self._coalesced = False
        self._wheel_project = None
        self._wheel_origin = None
        self._turn.stop()
        self._frame.stop()
        self.live.invalidate()
        self.live.release_cache()
        self._working = False
        self._inputs = self._shown = ()
        self._visual_generation = self.snapshot = None
        self.angular = {}
        self.curves.clear()
        self.delays.clear()
        self.overlays.jobs.clear()
        self.maps.suspend(False, "No data")
        for pos, panel in self.workspace.plots.items():
            self._active[pos].clear()
            panel.release_results()
            panel.inspection.cache.release()
        self.maps.set_reference(False, {}, False)

    def _indicators(self) -> Iterable[UpdateIndicator]:
        for pos, panel in self.workspace.plots.items():
            if isinstance(panel, SonogramDiagram):
                if panel.mode != "Reference":
                    yield panel.pending
            elif (
                isinstance(panel, TraceDiagram)
                and self.workspace.kinds[pos] != Kind.PHASE
            ):
                yield panel.pending

    def step(self) -> None:
        """Keep all edits, with at most one waiting request for visible plots."""
        if not self.active or self.live.closed:
            return
        # Include every step, even one coalesced within this Qt turn or
        # waiting behind an in-flight directional or image frame.
        start = monotonic_ns()
        elapsed = start - self._last_input
        self._last_input = start
        self._wheel_project = self.session.project
        if self.tolerances.busy:
            self.tolerances.invalidate()
        for indicator in self._indicators():
            indicator.restart(start)
        # Keep the first response of each gesture and input source immediate.
        # Both property fields and the viewport can coalesce within one turn.
        # Primary-only plots have no worker to pace them. At short intervals
        # a solve per event can block the delivery of later wheel steps.
        # Allow one bounded input slice, never restarted by subsequent edits.
        history = self.session.history
        wheeling = self.canvas is not None and self.canvas.view.wheeling
        origin = (
            (history.past[-1].revision, wheeling)
            if history.gesture is not None and history.past
            else None
        )
        continuing = origin is not None and origin == self._wheel_origin
        self._wheel_origin = origin
        if not continuing or not self._turn.isActive():
            self._yield_frame = (
                continuing
                and wheeling
                and (
                    self._working
                    or bool(self.maps.pending)
                    or (self._planes == frozenset() and elapsed < 45_000_000)
                )
            )
            self._turn.start(0)
            if not self._yield_frame:
                self.refresh(interactive=True)
                return
        # The editor already committed each relative step. Retain the newest
        # plot request, without extending its deadline on subsequent input.
        # Preempt an obsolete paint only when a second edit has already
        # overtaken the waiting solve. Preempting on every input can starve
        # delivery of subsequent wheel events under sustained load.
        if self._coalesced and self._planes != frozenset():
            self._turn.request()
        self.queued = self._coalesced = True
        self._pause_intermediate()

    def _prioritize(self) -> None:
        # A cancelled turn has no inputs of its own. Always consume only the
        # current model. A zero timer still bounds latency in nested loops.
        if self._coalesced:
            self._turn.stop()
            self._yield_frame = False
            self._finish_turn()

    def _finish_turn(self) -> None:
        if self._coalesced:
            if self._yield_frame:
                # Give continuing spatial gestures the original 8 ms to
                # collect wheel steps while the worker is preparing a frame.
                # No step restarts this deadline or waits for a worker.
                self._yield_frame = False
                self._turn.start(3 if self._planes == frozenset() else 8)
                return
            self._inputs = ()
            self.refresh(interactive=True)

    def _advance(self) -> None:
        if not self.queued or self._coalesced or self.live.closed:
            return
        # Finish presenting the current directional frame, including its
        # images. Primary curves already have the latest electrical result.
        if self._working or self.maps.pending:
            self._frame.start(3)
            return
        self.queued = False
        # A reversal may land on the just-completed frame. Re-enable its
        # readings through the normal publication path in that case too.
        self._inputs = ()
        self._schedule(interactive=True)

    def _pause_intermediate(self) -> None:
        # The last completed frame can paint while the next is being solved.
        # It cannot provide cursor readings for the new component values.
        if self.queued:
            for spin in self.spin_menus.values():
                spin.suspend(self.generation)
            for indicator in self._indicators():
                indicator.intermediate = True
                indicator.wait()
            for menu in self.direction_menus.values():
                menu.suspend(self.generation)
            for panel in self.maps.panels():
                if panel.mode != "Reference":
                    panel.inspection.pause()

    def flush(self) -> None:
        """Resolve the latest model before changing any presentation choices."""
        if self.queued:
            self._inputs = ()
            self.refresh()

    def _schedule(
        self, *, interactive: bool = False, started: int | None = None
    ) -> None:
        if self.live.closed or not self.active:
            return
        if self.queued:
            self.flush()
            return
        p = self.session.project
        self.overlays.refresh()
        active = effective_project(p)
        key = self.model.spatial_identity(active)
        changed = key != self._inputs
        # A visible Spinorama consumes both planes. Compute it from the
        # same revision as the directional traces, even during a gesture.
        planes = (
            None
            if self.spin_menus
            else frozenset(
                [PLANES[self.workspace.kinds[pos]] for pos in self.direction_menus]
                + [panel.plane for panel in self.maps.panels()]
            )
        )
        expanding = not changed and self._requested == self.preferences.spatial
        if expanding and self.live.pending:
            # A waiting replacement has no results to preserve. Restrict it
            # to current demand, or withdraw it if its last consumer left.
            if planes == self._planes:
                return
        elif expanding:
            # Keep current results (including a running superset) across
            # layout changes. Only newly required directions justify a job.
            if self._planes is None or (planes is not None and planes <= self._planes):
                return
            if planes is not None:
                planes |= self._planes
        # A flush can submit a queued wheel edit during a layout or menu
        # change. It still belongs to the original input deadline.
        renewed = (
            not expanding
            and not interactive
            and (
                self._wheel_project is not p
                or self._requested != self.preferences.spatial
            )
        )
        self._wheel_project = None
        for indicator in self._indicators():
            indicator.intermediate = False
            if renewed:
                indicator.restart(started if started is not None else monotonic_ns())
        demand_changed = planes != self._planes
        self._planes = planes
        # A failed solve carries no new calibration evidence. Retain only
        # presentation metadata, scoped to the original driver assignments
        # and recordings even if a temporary open lead removes an active path.
        version = p.active_version
        reference_context = (
            self.model,
            p.project_id,
            version.version_id,
            tuple((c.component_id, c.driver_id) for c in elements(p)),
            tuple((d.driver_id, d.definition.acoustic_measurements) for d in p.drivers),
            tuple(self.model.metadata.items()),
        )
        if reference_context != self._reference_context:
            self._reference_context = reference_context
            for binding in self._bound.values():
                for menu in (binding.spl, binding.angles, binding.spin):
                    if menu:
                        menu.reference = None
        self.workspace.axes.context(p.project_id, version.version_id)
        result = self.model.current
        self._blocked = _reason(result) if not result.electrical else ""
        if result.electrical and not elements(active) and elements(p):
            self._blocked = "No active drivers"
        if self._blocked:
            self.workspace.panels[0].inspection.clear()
        self._inputs = key
        self._requested = self.preferences.spatial
        self.live.invalidate()
        if self.snapshot:
            for menu in self.spin_menus.values():
                for dialog in menu.panel.findChildren(QDialog, "spatialDetails"):
                    dialog.close()
        self.snapshot = None
        if not expanding:
            self.generation += 1
        context = compatible_context(p, self.model, self._requested)
        if context is None or context != self._context or self._blocked:
            self._visual_generation = None
        self._context = context
        if planes is not None and not planes:
            self.angular = {}
            self._working = False
            self._visual_generation = None
            self._spinorama("No spatial data")
            self.live.release_cache()
            self.maps.suspend(False, "No spatial data")
            return
        # Invalid restored assignments have no electrical or directional
        # result. Do not schedule work even when their measurements survive.
        counts = (
            {} if p.electrical_problem(version.version_id) else direction_counts(active)
        )
        directions_count = len(counts)
        self._axes_pending = {
            Polar(*d).key[1] for d in counts if Polar(*d).key[0] == "axis"
        }
        self._forward = shared_forward(active, self.model, counts)
        self._forward_only = (
            set(PLANES.values()) - {plane for plane, _ in counts}
            if self._forward and self._axes_pending == {0}
            else set()
        )
        # Keep the existing immediate small sweep. Larger sweeps use the
        # worker's coherent sums instead of repeating them on the GUI thread.
        # A common electrical failure cannot yield a directional sum on
        # the same grid. Preserve independently approved reduced sweeps.
        common_failure = bool(
            self._blocked
            and not result.reduction
            and not any(c.reduced for c in self.model.context_choices.values())
        )
        if changed or demand_changed:
            self.angular = (
                self.model.angular_results(p, planes=planes)
                if directions_count <= 11 and not common_failure
                else {}
            )
        self._working = bool(directions_count)
        if not expanding:
            self.maps.suspend(
                self._visual_generation is not None and not self._blocked,
                self._blocked or (UPDATING if self._working else "No angles measured"),
            )
        if self._working:
            self.live.submit(
                self.model,
                p,
                self._requested,
                self.angular if common_failure else self.angular or None,
                planes,
            )
            self.timer.start()
            self._spinorama("No supported results")
        else:
            self.live.release_cache()
            self._spinorama("No spatial data")
        for pos in self.direction_menus:
            self._directional(pos)

    @sample_batch()
    def _publish(self) -> None:
        try:
            result = self.live.poll()
        except Exception:
            logging.exception("Spatial analysis failed")
            self._visual_generation = None
            self._working = False
            self.timer.stop()
            self._spinorama("Spatial calculation failed")
            self.maps.suspend(False, "Spatial calculation failed")
            for pos in self.direction_menus:
                self._directional(pos)
            return
        if self.live.future is None:
            self.timer.stop()
        if result is None:
            return
        self._working = False
        # A newer wheel request already owns the next frame. Avoid painting
        # and rasterizing a superseded sweep. Publish at least every other
        # completed sweep even if the gesture continues indefinitely.
        if self.queued and not self._skipped_directional:
            self._skipped_directional = True
            return
        self._skipped_directional = False
        self.snapshot, sweep = result
        refresh = sweep is not self.angular
        self.angular = sweep
        # Only the panels that actually received a picture can retain it.
        # The worker may also have returned mirrors or incomplete directions.
        self._visual_generation = (
            self.generation
            if self._context and not self.snapshot.failure and not self.snapshot.problem
            else None
        )
        self._spinorama("No supported results")
        self.maps.publish(sweep, self.snapshot, self._blocked)
        for pos in self.direction_menus:
            plane = PLANES[self.workspace.kinds[pos]]
            mirror = (
                self.snapshot.settings.horizontal
                if plane == MeasurementPlane.HORIZONTAL
                else self.snapshot.settings.vertical
            )
            shared = any(
                (plane, a) not in sweep
                and (query := self.snapshot.directions.get(("axis", a)))
                and query.spectrum
                and not (
                    a == 0
                    and self._forward
                    and query.spectrum.source is self.model.current.measured.acoustic
                )
                for a in (0, 180)
            )
            if (
                (refresh and plane not in self._forward_only)
                or (mirror and plane not in self._forward_only)
                or shared
                or self.direction_menus[pos].panel.inspection.paused
                or (self._axes_pending and not self._forward)
            ):
                self._directional(pos)
        self._pause_intermediate()

    def shutdown(self) -> None:
        self.queued = self._coalesced = False
        self._wheel_project = None
        self._wheel_origin = None
        self._turn.stop()
        self._frame.stop()
        self.timer.stop()
        self.tolerances.shutdown()
        self.overlays.shutdown()
        self.live.shutdown()
        self.maps.suspend(False, "No data")
        self.maps.shutdown()
        self.delays.shutdown()
        self._working = False
        self._visual_generation = self._context = self.snapshot = None
        self.angular = {}
        self._shown = self._inputs = self._reference_context = ()
        self.curves.clear()
        for pos, panel in self.workspace.plots.items():
            self._active[pos].clear()
            panel.release_results()
            panel.inspection.cache.release()

    def _details(self, pos: Position | None = None) -> None:
        if self.snapshot and self.spin_menus and not self.queued:
            menu = self.spin_menus[pos] if pos else self.spin_menu
            if not menu.panel.pending.waiting:
                details(menu.panel, self.snapshot)

    def _phase_curves(
        self, result: Results, menu: TraceMenu[UUID | None, TraceDiagram]
    ) -> None:
        available = {k: c for k, c in self.curves.items() if np.isfinite(c.phase).any()}
        problems = [
            f"{c.name} · Undefined phase"
            for k, c in self.curves.items()
            if k not in available
        ]
        if result.acoustic and not result.acoustic.total and available:
            problems.append(f"Sum · {_reason(result)}")
        reason = (
            "Undefined phase"
            if result.acoustic and result.acoustic.total
            else _reason(result)
        )
        menu.update(available, "°", reason, problems)

    def _delays(self) -> None:
        self.delays.update(
            self.session.project,
            self.model.current,
            self.ranks,
            _reason(self.model.current),
        )

    @sample_batch()
    def refresh(self, *, interactive: bool = False) -> None:
        started = monotonic_ns()
        self.queued = self._coalesced = False
        if not interactive:
            self._wheel_origin = None
            self._turn.stop()
            self._frame.stop()
        p = self.session.project
        if self.model is not self.session.simulation:
            self.model = self.session.simulation
            self._shown = ()
            self.ranks.clear()
            if not self.active:
                self._reference_context = ()
                self._context = None
                if self.canvas:
                    self.canvas.hint.clear()
                    self.canvas.hint.hide()
                for menu in self.spl_menus.values():
                    menu.panel.unit.setText("dB")
                    menu.panel.level_group = "empty"
        if not self.active:
            self.overlays.refresh()
            return
        active = effective_project(p)
        self.model.direction = reference_axis(active)
        self.model.refresh(p)
        # A failed solve or loss of permission must invalidate an older
        # in-flight frame immediately, even during a sequence of wheel steps.
        if (
            interactive
            and (self._working or self.maps.pending)
            and self._context is not None
            and compatible_context(p, self.model, self.preferences.spatial)
            == self._context
        ):
            # SPL, phase, impedance and delay remain independent of a slower
            # directional or image frame. No queue of past edits is retained.
            self.queued = True
            self._pause_intermediate()
            if not self._frame.isActive():
                self._frame.start(3)
        else:
            self._schedule(interactive=interactive, started=started)
        result = self.model.current
        key = (
            result,
            self._reference_context,
            self.model.direction,
            tuple(d.name for d in p.drivers),
            tuple(self.model.context_choices.items()),
        )
        version = p.active_version
        diagnostic = _diagnostic(result, version)
        if self.canvas is not None:
            hint = self.canvas.hint
            if hint.text() != diagnostic:
                hint.setText(diagnostic)
                hint.setVisible(bool(diagnostic))
        if self._shown == key:
            self.tolerances.refresh(interactive=interactive)
            return
        message = [diagnostic or feedback(result)]
        if version.circuit.components and version.layout is None:
            message.insert(0, "Unrouted symbols")
        if result.reduction and result.electrical:
            hz = result.electrical.frequency_hz
            if (hz[0], hz[-1]) == result.reduction:
                message.append(f"{hz[0]:g} – {hz[-1]:g} Hz")
        self._shown = key
        self._message = " · ".join(filter(None, message))
        if self.canvas is not None:
            self.canvas.view.setAccessibleDescription(self._message)
        self.curves = {}
        self.ranks = driver_ranks(elements(p), self.ranks)
        self.unit = "dB"
        a = result.acoustic
        if a:
            scales = {r.reference.absolute for r in a.individuals.values()}
            self.unit = (
                "dB SPL"
                if scales == {True}
                else "dB rel."
                if scales == {False}
                else "dB"
            )
            for c in elements(active):
                r = a.individuals.get(c.component_id)
                if r:
                    d = p.get_driver(r.driver_id)
                    label = f"{c.reference} · {d.name}"
                    if len(scales) > 1:
                        label += " (SPL)" if r.reference.absolute else " (relative)"
                    self.curves[c.component_id] = Curve(
                        label,
                        r.frequency_hz,
                        r.level_db,
                        r.phase_deg,
                        self.ranks[c.component_id],
                        path=c.component_id,
                    )
            if summed := _sum(result):
                self.curves[None] = summed
        for pos in self._active:
            self._ordinary(pos)
        self.tolerances.refresh(interactive=interactive)
        self._delays()
