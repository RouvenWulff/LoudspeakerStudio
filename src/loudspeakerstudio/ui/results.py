"""Bind one session to the two interactive Crossover result panels."""

from functools import partial
from uuid import UUID

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QMenu, QPushButton, QToolButton, QVBoxLayout

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import (
    AcousticReference,
    Results,
    WorkspaceSimulation,
    directions,
    elements,
)

from .crossover import CrossoverWorkspace
from .diagrams import DiagramWorkspace
from .driver_measurements import DriverMeasurements
from .inspection import link_extrema
from .references import ReferencesDialog
from .result_plots import Curve

_MESSAGES = {
    "open_terminal": "Connect all open terminals.",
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
    "insufficient_coverage": "Check frequency coverage in References.",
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
        return "Complete simulation · " + (
            "absolute SPL" if a.total.absolute else "relative levels"
        )
    codes = {n.code for n in a.diagnostics}
    if "undefined_phase" in codes and any(
        "unknown_phase_mode" in r.issues for r in a.individuals.values()
    ):
        return prefix + "Review phase assumptions in References…"
    if "insufficient_coverage" in codes and not result.reduction:
        return prefix + "No shared acoustic range. Check measurement coverage."
    return prefix + next(
        (value for key, value in _MESSAGES.items() if key in codes),
        "Review unconfirmed measurement references.",
    )


class ResultsController:
    """No simulation inputs depend on plot visibility, theme or viewport."""

    def __init__(
        self,
        session: ProjectSession,
        diagrams: DiagramWorkspace,
        crossover: CrossoverWorkspace,
        measurements: DriverMeasurements,
    ) -> None:
        self.session = session
        self.model = WorkspaceSimulation()
        self.spl = diagrams.response
        self.impedance = diagrams.impedance
        self.canvas = crossover.canvas
        self.canvas.hint.setTextFormat(Qt.TextFormat.PlainText)
        self.references = QPushButton("References…")
        self.references.clicked.connect(self.confirm)
        layout = self.canvas.layout()
        assert isinstance(layout, QVBoxLayout)
        layout.insertWidget(3, self.references, 0, Qt.AlignmentFlag.AlignHCenter)
        link_extrema(measurements.impedance.inspection, self.impedance.inspection)
        self.hidden: set[UUID | None] = set()
        self.ranks: dict[UUID, int] = {}
        self.project_id = session.project.project_id
        self.curves: dict[UUID | None, Curve] = {}
        self.direction = self._button("Measurement direction")
        self.legend = self._button("Choose visible curves")
        self.legend.setText("Curves")
        self.legend.menu().aboutToShow.connect(self._legend)
        header = self.spl.header.layout()
        assert isinstance(header, QHBoxLayout)
        header.insertWidget(1, self.direction)
        header.insertWidget(2, self.legend)
        self._shown: tuple[object, ...] = ()

    def _button(self, label: str) -> QToolButton:
        button = QToolButton()
        button.setAccessibleName(label)
        button.setToolTip(label)
        button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        button.setStyleSheet("QToolButton::menu-indicator {image: none;}")
        button.setMenu(QMenu(button))
        return button

    def _legend(self) -> None:
        menu = self.legend.menu()
        menu.clear()
        for key, c in self.curves.items():
            color = QPixmap(16, 5 if c.total else 3)
            color.fill(c.color(self.spl.theme))
            action = menu.addAction(QIcon(color), c.name.replace("&", "&&"))
            action.setCheckable(True)
            action.setChecked(key not in self.hidden)
            action.toggled.connect(partial(self._toggle, key))

    def _toggle(self, key: UUID | None, shown: bool) -> None:
        if shown:
            self.hidden.discard(key)
        else:
            self.hidden.add(key)
        self._display()

    def _display(self) -> None:
        visible = [c for k, c in self.curves.items() if k not in self.hidden]
        self.spl.display(visible, self.unit)
        for button, verb in (
            (self.spl.controls.minus, "Decrease"),
            (self.spl.controls.plus, "Increase"),
        ):
            hint = f"{verb} upper level limit by 5 dB"
            button.setAccessibleName(hint)
            button.setToolTip(hint)
        if self.curves and not visible:
            self.spl.empty.setText("Curves hidden")

    def confirm(self) -> None:
        p = self.session.project
        refs = [
            self.model.metadata.get(m, AcousticReference())
            for m in {m for d in p.drivers for m in d.definition.acoustic_measurements}
        ]
        ids = [c.driver_id for c in elements(p)]
        names = ", ".join(
            f"{c.reference} ({p.get_driver(c.driver_id).name})"
            for c in elements(p)
            if c.driver_id
        )
        dialog = ReferencesDialog(
            self.canvas,
            f"{self.direction.text()} · {names}",
            self.model.confirmation(p),
            len(refs),
            any(r.phase_mode == "unknown" for r in refs),
            len(ids) != len(set(ids)),
            self.model.current.reduction,
        )
        if dialog.exec() and self.session.project is p:
            self.model.confirm(p, dialog.confirmation())
            self.refresh()
        dialog.deleteLater()

    def select(self, index: int) -> None:
        self.model.direction = directions(self.session.project)[index]
        self.refresh()

    def refresh(self) -> None:
        p = self.session.project
        if p.project_id != self.project_id:
            self.project_id = p.project_id
            self.hidden.clear()
            self.ranks.clear()
        for driver in p.drivers:
            self.ranks.setdefault(driver.driver_id, len(self.ranks))
        result = self.model.refresh(p)
        key = (
            result,
            self.model.direction,
            tuple(d.name for d in p.drivers),
            tuple(directions(p)),
        )
        populated = bool(p.active_version.circuit.components)
        self.references.setVisible(populated)
        self.references.setEnabled(bool(self.model.direction or result.reduction))
        self.canvas.message.setText("Simulation" if populated else "Empty schematic")
        message = (
            feedback(result) if populated else "Graphical editing is not available yet."
        )
        if result.reduction and result.electrical:
            hz = result.electrical.frequency_hz
            if (hz[0], hz[-1]) == result.reduction:
                message += f" · {hz[0]:g} – {hz[-1]:g} Hz"
        self.canvas.hint.setText(message)
        if self._shown == key:
            return
        self._shown = key
        menu = self.direction.menu()
        menu.clear()
        self.direction.setText("—")
        for i, pair in enumerate(directions(p)):
            plane, angle = pair
            title = f"{plane.value.title()} {angle:g}°"
            action = menu.addAction(title)
            action.triggered.connect(partial(self.select, i))
            if pair == self.model.direction:
                self.direction.setText(f"{plane.value[0].upper()} {angle:g}°")
                self.direction.setToolTip(title)
                self.direction.setAccessibleName(f"Measurement direction · {title}")
        self.direction.setVisible(bool(self.model.direction))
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
            for c in elements(p):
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
                        self.ranks[r.driver_id],
                    )
            if a.total:
                t = a.total
                self.curves[None] = Curve(
                    "Total", t.frequency_hz, t.level_db, t.phase_deg, total=True
                )
        self.legend.setVisible(bool(self.curves))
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
        )
