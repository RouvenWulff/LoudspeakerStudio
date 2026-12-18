"""Bind SPL, impedance, phase and measured directions to one session."""

import logging
from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import partial
from uuid import UUID

import numpy as np
from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtGui import QActionGroup, QIcon, QPixmap
from PySide6.QtWidgets import QDialog, QMenu, QToolButton

from loudspeakerstudio.application.live import LiveAnalysis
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
from loudspeakerstudio.models import DriverElement, MeasurementPlane
from loudspeakerstudio.simulation.quality import Reason
from loudspeakerstudio.simulation.spatial import Direction as Polar

from .appearance import Theme
from .crossover import CrossoverWorkspace
from .diagram_layout import DEFAULTS, Kind, Position, Presentation
from .diagram_workspace import DiagramWorkspace
from .driver_measurements import DriverMeasurements
from .inspection_overlay import number
from .live_presentation import compatible_context, measured, shared_forward
from .preferences import Preferences, Side
from .result_plots import (
    Curve,
    ResultDiagram,
    SolvedDiagram,
    SpinoramaDiagram,
    TraceDiagram,
    sample_batch,
)
from .spatial_details import (
    GROUPS,
    INDEX,
    NAMES,
    RANKS,
    curve_hint,
    details,
    unavailable_reason,
)

PLANES = {
    Kind.HORIZONTAL: MeasurementPlane.HORIZONTAL,
    Kind.VERTICAL: MeasurementPlane.VERTICAL,
}

_MESSAGES = {
    "open_terminal": "Connect the source’s open terminals.",
    "shorted_source": "Voltage source shorted. Check both terminals.",
    "unconfirmed_repeated_driver": "Confirm separate radiators in the curve menu.",
    "incompatible_timing": "Incompatible timing references.",
    "incompatible_amplitude": "Incompatible level references.",
    "floating_network": "Connect isolated branches to the circuit.",
    "missing_ground": "Set a ground reference.",
    "single_source_required": "Use one AC source.",
    "zero_input_voltage": "Set a nonzero source voltage.",
    "zero_driver_impedance": "Check the zero driver impedance.",
    "missing_direction": "Missing measurements for this direction.",
    "missing_measurement": "Import acoustic measurements in Drivers.",
    "missing_phase": "Import acoustic measurements with phase.",
    "undefined_phase": "Check phase data and frequency spacing.",
    "unsupported_distance": "Clear the unsupported target distance in Drivers.",
    "insufficient_coverage": "Check shared frequency range.",
    "incompatible_excitation": "Measurement excitation voltages differ.",
    "mixed_scales": "Cannot sum absolute and relative levels.",
    "disconnected_branch": "Connect every driver across a complete circuit path.",
    "invalid_response": "Check acoustic data and adjustments.",
    "numerical_range": "Acoustic values exceed the numerical range.",
}


def feedback(result: Results) -> str:
    if result.failure:
        return _MESSAGES.get(
            result.failure.code, "Invalid or unstable circuit. Check wiring and values."
        )
    prefix = "Electrical result available. " if result.electrical else ""
    if result.problem:
        return prefix + result.problem
    a = result.acoustic
    assert a
    if a.total:
        state = "Active paths only" if result.inactive else "Complete simulation"
        return (
            state + " · " + ("absolute SPL" if a.total.absolute else "relative levels")
        )
    codes = {n.code for n in a.diagnostics}
    if "insufficient_coverage" in codes and not result.reduction:
        return prefix + "No shared acoustic range. Check measurement coverage."
    return prefix + next(
        (value for key, value in _MESSAGES.items() if key in codes),
        "Check measurements and phase references.",
    )


def _reason(result: Results) -> str:
    """Short overlay for small plots. Keep full advice in the status area."""
    if result.failure:
        return {
            "shorted_source": "Source shorted",
            "open_terminal": "Source open",
            "missing_ground": "Missing ground",
            "floating_network": "No ground path",
            "zero_input_voltage": "Zero drive",
        }.get(result.failure.code, "Check circuit")
    if result.problem:
        if result.reduction and not result.electrical:
            return "Check range"
        if "0°" in result.problem:
            return "Missing 0° data"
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


def _button(label: str) -> QToolButton:
    button = QToolButton()
    button.setText("Curves")
    button.setAccessibleName(label)
    button.setToolTip(label)
    button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
    button.setStyleSheet("QToolButton::menu-indicator {image: none;}")
    button.setMenu(QMenu(button))
    return button


def _entry(
    menu: QMenu,
    curve: Curve,
    theme: Theme,
    checked: bool,
    toggle: Callable[[bool], None],
) -> None:
    color = QPixmap(16, 5 if curve.total else 3)
    color.fill(curve.color(theme))
    action = menu.addAction(QIcon(color), curve.name.replace("&", "&&"))
    action.setCheckable(True)
    action.setChecked(checked)
    if curve.origin:
        action.setToolTip(curve.origin)
        menu.setToolTipsVisible(True)
    action.toggled.connect(toggle)


def _show_all[K](
    menu: QMenu, available: tuple[K, ...], hidden: set[K], redraw: Callable[[], None]
) -> None:
    """Restore available curves without resetting other visibility preferences."""

    def restore() -> None:
        hidden.difference_update(available)
        redraw()

    if available:
        menu.addAction("Show All", restore)
        menu.addSeparator()


class TraceMenu[K, P: SolvedDiagram]:
    """A plot-local selection. Menu actions only change the rendering."""

    def __init__(self, panel: P) -> None:
        self.panel = panel
        self.button = _button(f"Choose visible {panel.accessibleName()} curves")
        self.hidden: set[K] = set()
        self.save_selection: Callable[[set[K]], None] | None = None
        self.available: dict[K, Curve] = {}
        # Only selection keys and names survive a compatible withdrawal.
        self._pending: dict[K, str] = {}
        self.details: Callable[[], None] | None = None
        self.problems: list[str] = []
        self.button.menu().aboutToShow.connect(self._populate)

    def update(
        self, available: dict[K, Curve], unit: str, empty: str, problems: list[str]
    ) -> None:
        keep_limits = bool(self._pending) and isinstance(self.panel, SpinoramaDiagram)
        if self._pending:
            self.button.menu().close()
            self._pending.clear()
        if isinstance(self.panel, TraceDiagram) and not keep_limits:
            self.panel.fit_levels(list(available.values()))
        self.available = available
        self.unit = unit
        self.empty = empty
        self.problems = problems
        visible = bool(available or problems)
        if self.button.isHidden() == visible:
            self.button.setVisible(visible)
            self.panel.selector.arrange()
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
        self.button.hide()
        self.panel.suspend(None)

    def clear(self) -> None:
        self.button.menu().close()
        self.button.menu().clear()
        self.available.clear()
        self._pending.clear()
        self.problems.clear()

    def _populate(self) -> None:
        menu = self.button.menu()
        menu.clear()
        if self._pending:
            menu.addSection("Updating… · Visibility for next result")
            _show_all(menu, tuple(self._pending), self.hidden, self._selection_changed)
            for key, name in self._pending.items():
                action = menu.addAction(name.replace("&", "&&"))
                action.setCheckable(True)
                action.setChecked(key not in self.hidden)
                action.toggled.connect(partial(self._toggle, key))
            return
        _show_all(menu, tuple(self.available), self.hidden, self._selection_changed)
        section = ""
        for key, curve in self.available.items():
            if self.details:
                group = next(
                    title for title, names in GROUPS.items() if str(key) in names
                )
                if group != section:
                    menu.addSection(group)
                    section = group
            _entry(
                menu,
                curve,
                self.panel.theme,
                key not in self.hidden,
                partial(self._toggle, key),
            )
        if self.details:
            menu.addSeparator()
            menu.addAction("Result details…", self.details)
            if self.problems:
                menu = menu.addMenu("Unavailable")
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
        if self.save_selection:
            self.save_selection(self.hidden)
        if not self._pending:
            self._display()

    def _display(self) -> None:
        shown = [c for k, c in self.available.items() if k not in self.hidden]
        assert isinstance(self.panel, (ResultDiagram, TraceDiagram))
        self.panel.display(
            shown,
            message="Curves hidden" if self.available else self.empty,
            unit=self.unit,
        )


@dataclass
class _Binding:
    """Controls are wired once. Only active bindings receive publications."""

    spl: TraceMenu[UUID | None, ResultDiagram] | None = None
    phase: TraceMenu[UUID | None, TraceDiagram] | None = None
    spin: TraceMenu[str, TraceDiagram] | None = None
    angles: TraceMenu[float, TraceDiagram] | None = None
    gear: QToolButton | None = None
    mode: QToolButton | None = None
    side: Side | None = None

    def clear(self) -> None:
        for menu in (self.spl, self.phase, self.spin, self.angles):
            if menu:
                menu.clear()


class ResultsController:
    """No simulation inputs depend on plot visibility, theme or viewport."""

    def __init__(
        self,
        session: ProjectSession,
        diagrams: DiagramWorkspace,
        crossover: CrossoverWorkspace,
        measurements: DriverMeasurements,
        settings: QSettings,
    ) -> None:
        self.session = session
        self.model = session.simulation
        self.workspace = diagrams
        self.canvas = crossover.canvas
        self.canvas.hint.setTextFormat(Qt.TextFormat.PlainText)
        self.angular: dict[Direction, Results] = {}
        self.live = LiveAnalysis()
        self.timer = QTimer(diagrams)
        self.timer.setInterval(8)
        self.timer.timeout.connect(self._publish)
        diagrams.destroyed.connect(self.live.shutdown)
        self.busy = False
        self.generation = 0
        self._published: int | None = None
        self._context: tuple[object, ...] | None = None
        self._forward = False
        self._axes_pending: set[float] = set()
        self._forward_only: set[MeasurementPlane] = set()
        self.snapshot: SpatialSnapshot | None = None
        self._inputs: tuple[object, ...] = ()
        self._requested: SpatialSettings | None = None
        self.preferences = Preferences(settings, self._schedule, self._mode)
        self._spatial_message = "No spatial data"
        self.ranks: dict[UUID, int] = {}
        self.curves: dict[UUID | None, Curve] = {}
        self._shown: tuple[object, ...] = ()
        self._message = ""
        self.unit = "dB SPL"
        self._bound: dict[SolvedDiagram, _Binding] = {}
        self._active: dict[Position, _Binding] = {}
        key = "diagrams/measuredImpedanceExtrema"
        measured = measurements.impedance.inspection.extrema
        legacy = settings.value("diagrams/impedanceExtrema")
        measured.setChecked(settings.value(key, legacy) in (True, "true"))
        measured.toggled.connect(lambda checked: settings.setValue(key, checked))
        for pos in Position:
            self._bind(pos)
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
                    if DEFAULTS[pos] == kind
                    else binding.side,
                )
            return
        binding = _Binding()
        self._bound[panel] = self._active[pos] = binding
        prefs = Presentation(self.preferences.store, pos, kind)
        if kind == Kind.IMPEDANCE:
            return
        if kind == Kind.SPL:
            assert isinstance(panel, ResultDiagram)
            spl = TraceMenu[UUID | None, ResultDiagram](panel)
            binding.spl = spl
            spl.hidden = prefs.drivers()
            spl.save_selection = prefs.save_hidden
            spl.button.menu().aboutToShow.connect(
                partial(self._spl_permissions, spl.button.menu())
            )
            panel.selector.install(spl.button)
            return
        assert isinstance(panel, TraceDiagram)
        if kind == Kind.PHASE:
            phase = TraceMenu[UUID | None, TraceDiagram](panel)
            binding.phase = phase
            phase.hidden = prefs.drivers()
            phase.save_selection = prefs.save_hidden
            panel.selector.install(phase.button)
        elif kind == Kind.SPINORAMA:
            spin = TraceMenu[str, TraceDiagram](panel)
            binding.spin = spin
            prefix = "" if prefs.original else prefs.prefix
            spin.hidden = self.preferences.spinorama_selection(prefix)
            spin.save_selection = partial(
                self.preferences.save_spinorama_selection, prefix=prefix
            )
            spin.details = partial(self._details, pos)
            gear = QToolButton()
            gear.setText("⚙")
            gear.setFixedSize(panel.controls.plus.size())
            gear.setAccessibleName("Spatial Calculation Settings")
            gear.setToolTip("Spatial Calculation Settings")
            gear.clicked.connect(partial(self.preferences.edit, panel))
            binding.gear = gear
            panel.selector.install(spin.button, gear)
        else:
            plane = PLANES[kind]
            angles = TraceMenu[float, TraceDiagram](panel)
            binding.angles = angles
            angles.hidden = prefs.angles()
            angles.save_selection = prefs.save_hidden
            angles.button.menu().aboutToShow.connect(
                partial(self._angular_permissions, plane, angles.button.menu())
            )
            button = _button("Choose " + plane.value + " directions")
            binding.mode = button
            group = QActionGroup(button)
            widths = []
            for side in Side:
                button.setText(side.value)
                widths.append(button.sizeHint().width())
                action = button.menu().addAction(side.value)
                action.setCheckable(True)
                group.addAction(action)
                action.triggered.connect(partial(self._choose_side, pos, button, side))
            button.setFixedWidth(max(widths))
            panel.selector.install(angles.button, button)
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
    def filters(self) -> dict[Position, QToolButton]:
        return {p: b.mode for p, b in self._active.items() if b.mode}

    @property
    def gears(self) -> dict[Position, QToolButton]:
        return {p: b.gear for p, b in self._active.items() if b.gear}

    @property
    def sides(self) -> dict[Position, Side]:
        return {p: b.side for p, b in self._active.items() if b.side}

    def _replace(self, pos: Position) -> None:
        self._active[pos].clear()
        self._bind(pos)
        if pos in self.spin_menus:
            self._spinorama(self._spatial_message, pos)
        elif pos in self.direction_menus:
            self._directional(pos)
        else:
            self._ordinary(pos)

    def _ordinary(self, pos: Position) -> None:
        result = self.model.current
        binding = self._active[pos]
        if spl := binding.spl:
            spl.update(self.curves.copy(), self.unit, _reason(result), [])
            spl.button.setVisible(bool(self.curves or result.reduction))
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
    def settings_button(self) -> QToolButton:
        return next(iter(self.gears.values()))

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

    @property
    def modes(self) -> dict[MeasurementPlane, QToolButton]:
        return {PLANES[self.workspace.kinds[pos]]: b for pos, b in self.filters.items()}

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
        self.model.set_decision(p, key.direction, choice)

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
                child = menu.addMenu(f"{_angle(direction[1])} options")
                self._permissions(child, direction, result)

    def _choose_side(self, pos: Position, button: QToolButton, side: Side) -> None:
        if self.filters.get(pos) is not button:
            return
        kind = self.workspace.kinds[pos]
        if DEFAULTS[pos] == kind:
            self.preferences.set_side(PLANES[kind], side)
        elif self.sides[pos] != side:
            Presentation(self.preferences.store, pos, kind).save_side(side)
            self._filter(pos, side)
            self._directional(pos)

    def _mode(self, plane: MeasurementPlane) -> None:
        for pos in self.filters:
            if (
                self.workspace.kinds[pos] == DEFAULTS[pos]
                and PLANES[DEFAULTS[pos]] == plane
            ):
                self._filter(pos, self.preferences.sides[plane])
                self._directional(pos)

    def _filter(self, pos: Position, side: Side) -> None:
        panel = self.direction_menus[pos].panel
        if panel.retained_generation is not None:
            panel.release_results()
        self._active[pos].side = side
        plane = PLANES[self.workspace.kinds[pos]]
        button = self.filters[pos]
        bar = self.direction_menus[pos].panel.selector
        bar.side = side.value
        bar.arrange()
        button.setToolTip(f"{plane.value.capitalize()} directions · {side.value}")
        for action in button.menu().actions():
            action.setChecked(action.text() == side.value)

    def _directional(self, pos: Position) -> None:
        plane = PLANES[self.workspace.kinds[pos]]
        choices = self.direction_menus[pos]
        side = self.sides[pos]

        def included(a: float) -> bool:
            return (
                a in (0, 180) or side == Side.BOTH or (a > 0) == (side == Side.POSITIVE)
            )

        records: dict[float, Curve] = {}
        problems: list[str] = []
        empty = "No angles measured"
        references: dict[float, bool] = {}
        angles = {
            Polar(p, a).key[1]: r for (p, a), r in self.angular.items() if p == plane
        }
        if self.busy:
            if (not self.angular and plane not in self._forward_only) or any(
                c.origin in ("System symmetry", "Shared measured axis") and c.angle != 0
                for c in choices.panel.curves
            ):
                choices.suspend(self._published)
                return
            if 0 not in angles and self._forward:
                forward = _sum(self.model.current)
                assert (
                    forward
                    and self.model.current.acoustic
                    and self.model.current.acoustic.total
                )
                references[0] = self.model.current.acoustic.total.absolute
                records[0] = replace(
                    forward, name=_angle(0), angle=0, origin="Shared measured axis"
                )
            elif not angles and self._axes_pending:
                choices.suspend()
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
            records[angle] = Curve(
                _angle(angle),
                t.frequency_hz,
                t.level_db,
                t.phase_deg,
                total=angle == 0,
                angle=angle,
                origin="Measured direction · system sum",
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
            a: replace(c, dashed=side == Side.BOTH and a < 0)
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
        choices.update(available, unit, empty, problems)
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
        if self.busy:
            for menu in targets:
                menu.suspend(self._published)
            return
        available: dict[str, Curve] = {}
        absolute = set()
        problems = []
        if self.snapshot:
            for name, rank in RANKS.items():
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
                    rank=rank,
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
        for menu in targets:
            menu.update(available.copy(), unit, message, problems.copy())

    def _schedule(self) -> None:
        if self.live.closed:
            return
        p = self.session.project
        active = effective_project(p)
        key = self.model.spatial_identity(active)
        changed = key != self._inputs
        if not changed and self._requested == self.preferences.spatial:
            return
        self._inputs = key
        self._requested = self.preferences.spatial
        self.live.invalidate()
        if self.snapshot:
            for menu in self.spin_menus.values():
                for dialog in menu.panel.findChildren(QDialog, "spatialDetails"):
                    dialog.close()
        self.snapshot = None
        self.generation += 1
        counts = direction_counts(active)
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
        if changed:
            self.angular = (
                self.model.angular_results(p) if directions_count <= 11 else {}
            )
        context = compatible_context(
            p, self.model, self._requested, counts, self.angular
        )
        if context is None or context != self._context:
            self._published = None
        self._context = context
        self.busy = bool(directions_count)
        if self.busy:
            self.live.submit(self.model, p, self._requested, self.angular or None)
            self.timer.start()
            self._spinorama("Updating…")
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
            self._published = None
            self.busy = False
            self.timer.stop()
            self._spinorama("Spatial calculation failed")
            for pos in self.direction_menus:
                self._directional(pos)
            return
        if self.live.future is None:
            self.timer.stop()
        if result is None:
            return
        self.busy = False
        self.snapshot, sweep = result
        refresh = sweep is not self.angular
        self.angular = sweep
        self._published = (
            self.generation
            if self._context and measured(self.snapshot, sweep)
            else None
        )
        self._spinorama("No supported results")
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
                    and query.spectrum.source is self.model.current.acoustic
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

    def shutdown(self) -> None:
        self.timer.stop()
        self.live.shutdown()
        self.busy = False
        self._published = self._context = self.snapshot = None
        self.angular = {}
        for panel, binding in self._bound.items():
            if binding.spin or binding.angles:
                binding.clear()
                panel.release_results()

    def _details(self, pos: Position | None = None) -> None:
        if self.snapshot and self.spin_menus:
            menu = self.spin_menus[pos] if pos else self.spin_menu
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

    @sample_batch()
    def refresh(self) -> None:
        p = self.session.project
        if self.model is not self.session.simulation:
            self.model = self.session.simulation
            self._shown = ()
            self.ranks.clear()
        active = effective_project(p)
        self.model.direction = reference_axis(active)
        self.model.refresh(p)
        self._schedule()
        result = self.model.current
        key = (
            result,
            self.model.direction,
            tuple(d.name for d in p.drivers),
            tuple(self.model.context_choices.items()),
        )
        populated = bool(p.active_version.circuit.components)
        message = feedback(result) if populated else "Empty schematic"
        if populated and p.active_version.layout is None:
            message = "Unrouted symbols · " + message
        if result.reduction and result.electrical:
            hz = result.electrical.frequency_hz
            if (hz[0], hz[-1]) == result.reduction:
                message += f" · {hz[0]:g} – {hz[-1]:g} Hz"
        self.canvas.hint.setText(message)
        if self._shown == key:
            return
        self._shown = key
        self._message = message
        self.curves = {}
        self.unit = "dB SPL"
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
                self.ranks.setdefault(c.component_id, len(self.ranks))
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
                    )
            if summed := _sum(result):
                self.curves[None] = summed
        for pos in Position:
            self._ordinary(pos)
