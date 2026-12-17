"""Bind SPL, impedance, phase and measured directions to one session."""

import logging
from collections.abc import Callable
from dataclasses import replace
from functools import partial
from uuid import UUID

import numpy as np
from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtGui import QActionGroup, QIcon, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QMenu, QSizePolicy, QToolButton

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
from .diagrams import DiagramWorkspace
from .driver_measurements import DriverMeasurements
from .inspection import link_extrema
from .inspection_overlay import number
from .preferences import Preferences, Side
from .result_plots import Curve, TraceDiagram
from .spatial_details import (
    AAEA,
    GROUPS,
    INDEX,
    NAMES,
    RANKS,
    curve_hint,
    details,
    unavailable_reason,
)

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
    menu: QMenu, available: dict[K, Curve], hidden: set[K], redraw: Callable[[], None]
) -> None:
    """Restore available curves without resetting other visibility preferences."""

    def restore() -> None:
        hidden.difference_update(available)
        redraw()

    if available:
        menu.addAction("Show All", restore)
        menu.addSeparator()


class TraceMenu[K]:
    """A plot-local selection. Menu actions only change the rendering."""

    def __init__(self, panel: TraceDiagram) -> None:
        self.panel = panel
        self.button = _button(f"Choose visible {panel.accessibleName()} curves")
        bar = panel.header.layout()
        assert isinstance(bar, QHBoxLayout)
        bar.setContentsMargins(6, 0, 6, 0)
        bar.setSpacing(3)
        bar.insertWidget(1, self.button)
        panel.title.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
        )
        bar.setStretch(0, 1)
        bar.setStretch(1, 0)
        self.hidden: set[K] = set()
        self.save_selection: Callable[[set[K]], None] | None = None
        self.available: dict[K, Curve] = {}
        self.details: Callable[[], None] | None = None
        self.problems: list[str] = []
        self.button.menu().aboutToShow.connect(self._populate)

    def update(
        self, available: dict[K, Curve], unit: str, empty: str, problems: list[str]
    ) -> None:
        self.available = available
        self.panel.fit_levels(list(available.values()))
        self.unit = unit
        self.empty = empty
        self.problems = problems
        self.button.setVisible(bool(available or problems))
        self._display()

    def suspend(self) -> None:
        self.button.hide()
        self.available = {}
        self.problems = []
        self.panel.suspend()

    def _populate(self) -> None:
        menu = self.button.menu()
        menu.clear()
        _show_all(menu, self.available, self.hidden, self._selection_changed)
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
        self._display()

    def _display(self) -> None:
        shown = [c for k, c in self.available.items() if k not in self.hidden]
        self.panel.display(
            shown, "Curves hidden" if self.available else self.empty, self.unit
        )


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
        self.spl = diagrams.response
        self.impedance = diagrams.impedance
        self.canvas = crossover.canvas
        self.canvas.hint.setTextFormat(Qt.TextFormat.PlainText)
        self.phase = diagrams.phase
        self.angular_panels = {
            MeasurementPlane.HORIZONTAL: diagrams.horizontal,
            MeasurementPlane.VERTICAL: diagrams.vertical,
        }
        self.phase_menu = TraceMenu[UUID | None](self.phase)
        self.angle_menus = {
            plane: TraceMenu[float](panel)
            for plane, panel in self.angular_panels.items()
        }
        self.angular: dict[Direction, Results] = {}
        for plane, choices in self.angle_menus.items():
            choices.button.menu().aboutToShow.connect(
                partial(self._angular_permissions, plane)
            )
        self.live = LiveAnalysis()
        self.timer = QTimer(diagrams)
        self.timer.setInterval(8)
        self.timer.timeout.connect(self._publish)
        diagrams.destroyed.connect(self.live.shutdown)
        self.busy = False
        self.snapshot: SpatialSnapshot | None = None
        self._inputs: tuple[object, ...] = ()
        self._requested: SpatialSettings | None = None
        self.preferences = Preferences(settings, self._schedule, self._mode)
        self.spin_menu = TraceMenu[str](diagrams.power)
        self.spin_menu.hidden = self.preferences.spinorama_selection()
        self.spin_menu.save_selection = self.preferences.save_spinorama_selection
        self.spin_menu.details = self._details
        self.settings_button = QToolButton()
        self.settings_button.setText("⚙")
        self.settings_button.setFixedSize(diagrams.power.controls.plus.size())
        self.settings_button.setAccessibleName("Spatial Calculation Settings")
        self.settings_button.setToolTip("Spatial Calculation Settings")
        self.settings_button.clicked.connect(
            partial(self.preferences.edit, diagrams.power)
        )
        bar = diagrams.power.header.layout()
        assert isinstance(bar, QHBoxLayout)
        diagrams.power.curve_button = self.spin_menu.button
        diagrams.power.selector_width = self.settings_button.width()
        bar.insertWidget(1, self.settings_button)
        bar.setStretch(3, 0)
        self.modes: dict[MeasurementPlane, QToolButton] = {}
        for plane, panel in self.angular_panels.items():
            button = _button("Choose " + plane.value + " directions")
            # Reserve the widest localized label including the Qt style padding.
            widths = []
            for option in Side:
                button.setText(option.value)
                widths.append(button.sizeHint().width())
            button.setFixedWidth(max(widths))
            panel.curve_button = self.angle_menus[plane].button
            panel.selector_width = button.width()
            self.modes[plane] = button
            group = QActionGroup(button)
            for side in Side:
                action = button.menu().addAction(
                    side.value, partial(self.preferences.set_side, plane, side)
                )
                action.setCheckable(True)
                group.addAction(action)
            bar = panel.header.layout()
            assert isinstance(bar, QHBoxLayout)
            bar.setContentsMargins(3, 0, 3, 0)
            bar.setSpacing(2)
            bar.insertWidget(1, button)
            bar.setStretch(3, 0)
            self._mode(plane)
        link_extrema(measurements.impedance.inspection, self.impedance.inspection)
        self.hidden: set[UUID | None] = set()
        self.ranks: dict[UUID, int] = {}
        self.curves: dict[UUID | None, Curve] = {}
        self.legend = _button("Choose visible SPL curves")
        self.legend.menu().aboutToShow.connect(self._legend)
        header = self.spl.header.layout()
        assert isinstance(header, QHBoxLayout)
        header.insertWidget(1, self.legend)
        diagrams.reserve_headers(self.legend.sizeHint().width())
        self._shown: tuple[object, ...] = ()

    def _legend(self) -> None:
        menu = self.legend.menu()
        menu.clear()
        _show_all(menu, self.curves, self.hidden, self._display)
        for key, c in self.curves.items():
            _entry(
                menu,
                c,
                self.spl.theme,
                key not in self.hidden,
                partial(self._toggle, key),
            )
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

    def _toggle(self, key: UUID | None, shown: bool) -> None:
        if shown:
            self.hidden.discard(key)
        else:
            self.hidden.add(key)
        self._display()

    def _display(self) -> None:
        visible = [c for k, c in self.curves.items() if k not in self.hidden]
        self.spl.display(
            visible,
            self.unit,
            "Curves hidden" if self.curves else _reason(self.model.current),
        )
        for button, verb in (
            (self.spl.controls.minus, "Decrease"),
            (self.spl.controls.plus, "Increase"),
        ):
            hint = f"{verb} upper level limit by 5 dB"
            button.setAccessibleName(hint)
            button.setToolTip(hint)

    def _angular_permissions(self, plane: MeasurementPlane) -> None:
        """Keep exceptional permissions scoped to the labelled angle."""
        menu = self.angle_menus[plane].button.menu()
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

    def _mode(self, plane: MeasurementPlane) -> None:
        side = self.preferences.sides[plane]
        button = self.modes[plane]
        button.setText(side.value)
        button.setToolTip(f"{plane.value.capitalize()} directions · {side.value}")
        for action in button.menu().actions():
            action.setChecked(action.text() == side.value)
        self._directional(plane)

    def _directional(self, plane: MeasurementPlane) -> None:
        choices = self.angle_menus[plane]
        side = self.preferences.sides[plane]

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
        if self.busy and not self.angular:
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
        if angles and not available and not problems:
            empty = f"No {side.value.lower()} angles"
        choices.update(available, unit, empty, problems)
        choices.panel.setToolTip(
            "\n".join(problems)
            if angles
            else f"Import {plane.value} measurements for each active driver."
        )

    def _spinorama(self, message: str) -> None:
        menu = self.spin_menu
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
                    dotted=name == AAEA,
                    origin=curve_hint(q),
                )
        unit = (
            "dB SPL"
            if absolute == {True}
            else "dB rel."
            if absolute == {False}
            else "dB"
        )
        menu.update(available, unit, message, problems)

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
        self.snapshot = None
        directions_count = len(direction_counts(active))
        # Keep the existing immediate small sweep. Larger sweeps use the
        # worker's coherent sums instead of repeating them on the GUI thread.
        if changed:
            self.angular = (
                self.model.angular_results(p) if directions_count <= 11 else {}
            )
        self.busy = bool(directions_count)
        if self.busy:
            self.live.submit(self.model, p, self._requested, self.angular or None)
            self.timer.start()
            self.spin_menu.suspend()
        else:
            self._spinorama("No spatial data")
        for plane in self.angular_panels:
            self._directional(plane)

    def _publish(self) -> None:
        try:
            result = self.live.poll()
        except Exception:
            logging.exception("Spatial analysis failed")
            self.busy = False
            self.timer.stop()
            self._spinorama("Spatial calculation failed")
            for plane in self.angular_panels:
                self._directional(plane)
            return
        if self.live.future is None:
            self.timer.stop()
        if result is None:
            return
        self.busy = False
        self.snapshot, sweep = result
        refresh = sweep is not self.angular
        self.angular = sweep
        self._spinorama("No supported results")
        for plane in self.angular_panels:
            mirror = (
                self.snapshot.settings.horizontal
                if plane == MeasurementPlane.HORIZONTAL
                else self.snapshot.settings.vertical
            )
            shared = any(
                (plane, a) not in sweep
                and (query := self.snapshot.directions.get(("axis", a)))
                and query.spectrum
                for a in (0, 180)
            )
            if refresh or mirror or shared:
                self._directional(plane)

    def shutdown(self) -> None:
        self.timer.stop()
        self.live.shutdown()
        self.busy = False

    def _details(self) -> None:
        if self.snapshot:
            details(self.spin_menu.panel, self.snapshot)

    def _phase_curves(self, result: Results) -> None:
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
        self.phase_menu.update(available, "°", reason, problems)

    def refresh(self) -> None:
        p = self.session.project
        if self.model is not self.session.simulation:
            self.model = self.session.simulation
            self._shown = ()
            self.hidden.clear()
            self.ranks.clear()
            self.phase_menu.hidden.clear()
            for menu in self.angle_menus.values():
                menu.hidden.clear()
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
        self.phase.setToolTip(message)
        self.curves.clear()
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
        self._phase_curves(result)
        self.legend.setVisible(bool(self.curves or result.reduction))
        self._display()
        e = result.electrical
        self.impedance.display(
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
