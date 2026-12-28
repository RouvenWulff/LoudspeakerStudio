"""Native source placement and rigid mode inspection for the active cabinet chamber."""

from dataclasses import replace
from uuid import UUID

from PySide6.QtCore import QSignalBlocker, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.application.cavity import Cavity, cavity
from loudspeakerstudio.application.enclosure_response import Response
from loudspeakerstudio.application.position_study import reposition
from loudspeakerstudio.application.rooms import geometry_error
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models.cabinet import PANELS
from loudspeakerstudio.models.enclosure import Mount, Principle
from loudspeakerstudio.models.mounting import Part
from loudspeakerstudio.models.ports import TuningMode
from loudspeakerstudio.models.project import Project
from loudspeakerstudio.models.volume import resolve_port
from loudspeakerstudio.simulation.resonances import (
    GROUPS,
    Band,
    cabinet_bands,
    duct_band,
)

from .analysis import DesignBrowser, detail
from .appearance import Theme, title_font
from .driver_assignment import Choice
from .enclosure_form import (
    ParameterForm,
    choice_row,
    hint_label,
)
from .enclosure_layout import SimulationPlots
from .enclosure_selection import DriverSelection
from .modal_field import Shape
from .wheel import bind_wheel, wheel_on_focus


def index_of(choice: Choice, uid: UUID | None) -> int:
    return next((i for i in range(choice.count()) if choice.itemData(i) == uid), -1)


class Resonances(QWidget):
    changed = Signal()

    def __init__(self, session: ProjectSession, plots: SimulationPlots) -> None:
        super().__init__()
        self.session = session
        self.plots = plots
        self.drawing = Shape()
        self.browser = DesignBrowser(physical=True)
        self.browser.chosen.connect(self.choose)
        self.selection = DriverSelection()
        self.base = session.project
        self.live = Response("")
        self.valid = False
        scene = self.drawing.scene
        scene.selected.connect(self.select)
        scene.preview.connect(self.preview)
        scene.moved.connect(self.move_part)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.addWidget(self.browser, 2)
        self.parameters = QScrollArea()
        self.parameters.setWidgetResizable(True)
        self.parameters.setFrameShape(QFrame.Shape.NoFrame)
        column.addWidget(self.parameters, 5)
        body = ParameterForm()
        self.parameters.setWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(10, 4, 10, 8)
        layout.setSpacing(6)

        def heading(name: str) -> QLabel:
            label = QLabel(name)
            label.setFont(title_font())
            layout.addWidget(label)
            return label

        assert plots.mode_settings
        self.options = plots.mode_settings
        self.options.changed.connect(self.update_graphs)
        self.options.link.toggled.connect(self.link_axes)
        self.ideal = QCheckBox("Use idealized envelope")
        self.ideal.toggled.connect(self.update_graphs)
        layout.addWidget(self.ideal)
        self.warning = hint_label("")
        layout.addWidget(self.warning)
        outer = layout
        self.position_controls = QWidget()
        outer.addWidget(self.position_controls)
        layout = QVBoxLayout(self.position_controls)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        self.position = heading("Component Position")
        self.part = Choice("Component on mounting face")
        layout.addWidget(self.part)
        self.part.activated.connect(self.choose_part)
        self.face = Choice("Mounting surface")
        self.face.addItems([panel.title() for panel in PANELS])
        self.face.activated.connect(self.change_face)
        layout.addLayout(choice_row("Mounting surface", self.face))
        axes = QHBoxLayout()
        self.axes = []
        for key in ("X", "Y"):
            spin = wheel_on_focus(QSpinBox())
            spin.setAccessibleName("Position " + key)
            spin.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
            spin.setRange(-(10**9), 10**9)
            spin.setSuffix(" mm")
            spin.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
            spin.setKeyboardTracking(False)
            spin.valueChanged.connect(self.coordinate)
            axes.addWidget(QLabel(key))
            axes.addWidget(spin, 1)
            self.axes.append(spin)
        layout.addLayout(axes)
        self.error = detail()
        self.error.setObjectName("cabinetError")
        layout.addWidget(self.error)
        self.cabinet = QPushButton("Cabinet Designer")
        outer.addWidget(self.cabinet)
        outer.addStretch()

    def apply_theme(self, t: Theme) -> None:
        self.browser.apply_theme(t)
        self.drawing.apply_theme(t)

    def clear(self) -> None:
        self.valid = False
        self.room: Cavity | None = None
        self.base = self.session.project
        self.browser.clear()
        self.plots.compare(())
        self.drawing.construct(None, "Select a chamber.")
        self.part.clear()

    def choose(self, uid: UUID) -> None:
        if uid in self.browser.systems:
            v, c = self.browser.systems[uid]
            self.session.select_enclosure(v.id, room=c.id)

    def refresh(self, p: Project) -> None:
        if self.valid and p is self.base:
            return
        self.base = p
        self.valid = True
        self.selection.refresh(p)
        d = p.enclosures
        cabinets = {v.id for v in d.variants if v.simulation is None}
        rows = [r for r in self.selection.rows(p) if r.variant in cabinets]
        v = d.variant if d.selected in cabinets else None
        c = v.chamber if v else None
        b = self.browser
        same = bool(c and c.id == b.selected)
        previous = self.part.currentData() if same else None
        b.bind(p, rows, c.id if c else None)
        self.live = (
            b.cache.solve(p, v, c, d.drive if v.acoustic else v.voltage_rms_v)
            if v and c
            else Response("Create a cabinet in Cabinet Designer.")
        )
        if not same:
            with QSignalBlocker(self.ideal):
                self.ideal.setChecked(False)
        self.plots.set_principle(c.principle if c else Principle.CLOSED)
        self.room = None
        issue = "Create or select a cabinet in Cabinet Designer."
        if v and c:
            try:
                self.room = cavity(self.base, v, c)
            except ValueError as exc:
                issue = str(exc)
        self.drawing.construct(self.base if self.room else None, issue)
        self.ideal.setVisible(bool(self.room and self.room.approximate))
        self.part.clear()
        if c and self.room:
            for part in self.drawing.scene.parts:
                if part.chamber == c.id:
                    self.part.addItem(f"{self.part.count() + 1} · {part.name}", part.id)
            port = next(
                (
                    p.id
                    for p in self.drawing.scene.parts
                    if not p.driver and p.chamber == c.id
                ),
                None,
            )
            chosen = index_of(self.part, previous)
            self.part.setCurrentIndex(
                chosen if chosen >= 0 else max(0, index_of(self.part, port))
            )
        self.position_controls.setVisible(bool(self.part.count()))
        self.choose_part()
        self.update_graphs()
        self.changed.emit()

    def link_axes(self, on: bool) -> None:
        self.plots.linked = on
        if on:
            self.plots.span()
        else:
            for panel in self.plots.plots.values():
                if panel.mode_plot:
                    panel.mode_plot.render(panel.group, self.options.limit)
                else:
                    panel.auto_span((10.0, 1000.0))

    def update_graphs(self) -> None:
        b = self.browser
        if not self.valid:
            return
        limit = self.options.limit
        self.plots.ceiling = limit
        b.bands.clear()
        notes: list[str] = []
        warnings: list[str] = []
        has_port = False
        cavity_available = bool(
            self.room and (not self.room.approximate or self.ideal.isChecked())
        )
        for name in GROUPS[:-1]:
            self.options.groups[name].setEnabled(cavity_available)
        for uid, (_, c) in b.systems.items():
            if uid != b.selected:
                continue
            bands: list[Band] = []
            room = self.room
            if room:
                if not room.approximate or self.ideal.isChecked():
                    try:
                        bands.extend(cabinet_bands(room.lengths, limit))
                    except ValueError as exc:
                        # Keep valid port and response traces for this chamber.
                        warnings.append(f"Cabinet modes unavailable. {exc}")
                elif any(self.options.groups[k].isChecked() for k in GROUPS[:-1]):
                    warnings.append(
                        "Complex cavity · enable idealization for cabinet modes."
                    )
            for key in GROUPS[:-1]:
                self.options.groups[key].setToolTip(
                    "Rigid cavity · openings sealed. Idealization ignores obstacles."
                )
            if c.principle == Principle.REFLEX:
                has_port = True
                result = resolve_port(c, self.base)
                ports = (
                    [(c.port, result.physical_m)]
                    if not c.individual
                    else [
                        (p, p.length_m)
                        for p in c.individual
                        if p.mode == TuningMode.FIXED
                    ]
                )
                roots: set[float] = set()
                for port, length in ports:
                    if not length or result.impossible:
                        continue
                    try:
                        branch = duct_band(port, float(length), limit)
                        roots.update(branch.hz)
                        notes.append(branch.note)
                        if (
                            self.options.groups["Port"].isChecked()
                            and limit >= branch.cutoff_hz
                        ):
                            warnings.append("Port modes stop at transverse cut-on.")
                    except ValueError as exc:
                        warnings.append(str(exc))
                if roots:
                    bands.append(Band("Port", tuple(sorted(roots))))
                    if self.options.groups["Port"].isChecked() and geometry_error(
                        self.base, c
                    ):
                        warnings.append(
                            "Isolated duct only. Check fit in Cabinet Designer."
                        )
                if not notes and self.options.groups["Port"].isChecked():
                    warnings.append("Check physical port length.")
            b.bands[uid] = tuple(
                item for item in bands if self.options.groups[item.group].isChecked()
            )
        self.options.groups["Port"].setToolTip(
            "\n".join(dict.fromkeys(notes))
            + "\nIsolated duct · no nearby walls or mutual loading."
        )
        self.warning.setText("\n".join(dict.fromkeys(warnings)))
        self.warning.setVisible(bool(warnings))
        self.options.groups["Port"].setVisible(has_port)
        source = self.base.enclosures.variant
        lines = b.traces(
            self.base,
            self.live,
            self.base.enclosures.drive
            if source and source.acoustic
            else source.voltage_rms_v
            if source
            else None,
        )
        self.plots.compare(lines)
        if self.plots.linked:
            self.plots.span()

    def choose_part(self) -> None:
        self.select(self.part.currentData())

    def select(self, uid: UUID | None) -> None:
        scene = self.drawing.scene
        self.part.setCurrentIndex(index_of(self.part, uid))
        scene.uid = uid
        self.display(scene.part(uid))
        scene.changed.emit()

    def display(self, p: Part | None) -> None:
        for i, axis in enumerate(self.axes):
            bind_wheel(axis, p.id if p else None)
            with QSignalBlocker(axis):
                axis.setEnabled(p is not None)
                axis.setValue((p.mount.x, p.mount.y)[i] if p else 0)
        scene = self.drawing.scene
        self.position.setText("Component Position")
        self.face.setEnabled(bool(p))
        self.face.setCurrentIndex(PANELS.index(p.mount.face) if p else -1)
        self.error.setText(
            scene.checks[p.id].text if p and p.id in scene.checks else ""
        )
        self.error.setVisible(bool(self.error.text()))
        self.part.setToolTip(self.part.currentText())

    def coordinate(self) -> None:
        part = self.drawing.scene.part(self.drawing.scene.uid)
        if part:
            self.move_part(
                replace(part.mount, x=self.axes[0].value(), y=self.axes[1].value())
            )

    def preview(self, m: Mount) -> None:
        self.propose(m, False)

    def move_part(self, m: Mount) -> None:
        self.propose(m, True)

    def propose(self, m: Mount, accept: bool) -> None:
        scene = self.drawing.scene
        part = scene.part(scene.uid)
        if not part or part.id != m.id:
            return
        try:
            designs = reposition(self.base, m)
            if accept:
                if designs != self.base.enclosures:
                    self.session.edit_enclosure(designs, "Move cabinet component")
                else:
                    self.display(part)
            else:
                self.display(replace(part, mount=m))
        except ValueError as exc:
            self.display(part)
            self.error.setText(str(exc))
            self.error.show()

    def change_face(self, index: int) -> None:
        p = self.drawing.scene.part(self.drawing.scene.uid)
        if p:
            self.move_part(replace(p.mount, face=PANELS[index]))
            if self.face.currentIndex() == index:
                self.drawing.plane.setCurrentIndex(
                    [
                        "",
                        "front",
                        "section",
                        "rear",
                        "left",
                        "right",
                        "top",
                        "bottom",
                    ].index(PANELS[index])
                )
