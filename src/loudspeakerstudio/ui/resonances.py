"""Native source placement and rigid mode inspection with explicit commit boundaries."""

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
from loudspeakerstudio.application.construction import components
from loudspeakerstudio.application.enclosure_response import Response
from loudspeakerstudio.application.position_study import reposition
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
        self.browser.requested.connect(self.capture)
        self.browser.visibility.connect(self.update_graphs)
        self.selection = DriverSelection()
        self.snapshots: dict[int, tuple[Mount, ...]] = {}
        self.base = self.draft = self.original = session.project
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

        heading("Resonances")
        self.limit = QSpinBox()
        self.limit.setRange(1, 20000)
        self.limit.setSuffix(" Hz")
        self.limit.setKeyboardTracking(False)
        self.limit.setValue(1500)
        self.limit.valueChanged.connect(self.update_graphs)
        layout.addLayout(choice_row("Upper frequency", self.limit))
        self.groups = {}
        for names in (GROUPS[:3], GROUPS[3:5], GROUPS[5:]):
            row = QHBoxLayout()
            for name in names:
                check = QCheckBox(name if name != "Port" else "Port resonances")
                check.setChecked(name not in ("Tangential", "Oblique"))
                check.toggled.connect(self.update_graphs)
                row.addWidget(check)
                self.groups[name] = check
            layout.addLayout(row)
        self.link = QCheckBox("Link frequency axes")
        self.link.toggled.connect(self.link_axes)
        layout.addWidget(self.link)
        self.ideal = QCheckBox("Use idealized envelope")
        self.ideal.toggled.connect(self.update_graphs)
        layout.addWidget(self.ideal)
        self.scope = hint_label("")
        layout.addWidget(self.scope)
        self.port_note = hint_label("")
        layout.addWidget(self.port_note)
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
            spin = QSpinBox()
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
        buttons = QHBoxLayout()
        self.reset = QPushButton("Discard")
        self.reset.clicked.connect(self.discard)
        self.apply = QPushButton("Apply positions")
        self.apply.clicked.connect(self.commit)
        buttons.addWidget(self.reset)
        buttons.addWidget(self.apply)
        layout.addLayout(buttons)
        self.cabinet = QPushButton("Cabinet Designer")
        outer.addWidget(self.cabinet)
        outer.addStretch()

    def apply_theme(self, t: Theme) -> None:
        self.browser.apply_theme(t)
        self.drawing.apply_theme(t)

    def clear(self) -> None:
        self.valid = False
        self.room: Cavity | None = None
        self.original = self.base = self.draft = self.session.project
        self.snapshots.clear()
        self.browser.clear()
        self.plots.compare(())
        self.drawing.construct(None, "Select a chamber.")
        self.part.clear()

    def refresh(self, p: Project) -> None:
        if self.valid and p is self.original:
            return
        self.original = p
        self.valid = True
        self.selection.refresh(p)
        c = p.enclosures.chamber
        self.browser.bind(p, self.selection.rows(p), c.id if c else None)
        self.choose(c.id if c else None)

    def choose(self, uid: UUID | None) -> None:
        b = self.browser
        self.base = self.original
        if uid and uid in b.systems:
            v, c = b.systems[uid]
            d = replace(self.original.enclosures, selected=v.id).select_chamber(uid)
            self.base = replace(self.original, enclosures=d)
            b.selected = uid
            b.paint_rows()
            self.live = b.cache.solve(
                self.base, v, c, d.drive if v.acoustic else v.voltage_rms_v
            )
        else:
            self.live = Response("Create a design in Simulation.")
        with QSignalBlocker(self.ideal):
            self.ideal.setChecked(False)
        self.discard()
        current = self.base.enclosures.chamber
        self.plots.set_principle(current.principle if current else Principle.CLOSED)
        self.update_graphs()
        self.changed.emit()

    def discard(self) -> None:
        self.draft = self.base
        v, c = self.base.enclosures.variant, self.base.enclosures.chamber
        self.room = None
        issue = "Select a design in Simulation."
        if v and c:
            try:
                self.room = cavity(self.base, v, c)
            except ValueError as exc:
                issue = str(exc)
        self.drawing.construct(self.base if self.room else None, issue)
        self.ideal.setVisible(bool(self.room and self.room.approximate))
        self.part.clear()
        if c and self.room:
            for p in self.drawing.scene.parts:
                if p.chamber == c.id:
                    self.part.addItem(f"{self.part.count() + 1} · {p.name}", p.id)
            port = next(
                (
                    p.id
                    for p in self.drawing.scene.parts
                    if not p.driver and p.chamber == c.id
                ),
                None,
            )
            self.part.setCurrentIndex(max(0, index_of(self.part, port)))
        self.position_controls.setVisible(bool(self.part.count()))
        self.choose_part()
        self.cabinet.setVisible(bool(c))

    def capture(self) -> None:
        b = self.browser
        self.snapshots[b.serial + 1] = tuple(
            p.mount for p in self.drawing.scene.parts if p.chamber == b.selected
        )
        b.capture()

    def link_axes(self, on: bool) -> None:
        self.plots.linked = on
        if on:
            self.plots.span()
        else:
            for panel in self.plots.plots.values():
                if panel.mode_plot:
                    panel.mode_plot.render(panel.group, self.limit.value())
                else:
                    panel.auto_span((10.0, 1000.0))

    def update_graphs(self) -> None:
        b = self.browser
        if not self.valid:
            return
        limit = self.limit.value()
        self.plots.ceiling = limit
        self.scope.clear()
        self.port_note.clear()
        has_port = False
        for uid, (v, c) in b.systems.items():
            selected = uid == b.selected
            if not selected and uid not in b.visible:
                continue
            bands: list[Band] = []
            try:
                room = self.room if selected else cavity(self.original, v, c)
                if room:
                    if not room.approximate or selected and self.ideal.isChecked():
                        bands.extend(cabinet_bands(room.lengths, limit))
                    if selected:
                        self.scope.setText(
                            "Rigid cavity · openings sealed"
                            if not room.approximate
                            else "Envelope · obstacles ignored"
                            if self.ideal.isChecked()
                            else "Complex cavity · idealization required"
                        )
            except ValueError as exc:
                if selected:
                    self.scope.setText(str(exc))
            if c.principle == Principle.REFLEX:
                has_port = True
                result = resolve_port(c, self.original)
                ports = (
                    [(c.port, result.physical_m)]
                    if not c.individual
                    else [
                        (p, p.length_m)
                        for p in c.individual
                        if p.mode == TuningMode.FIXED
                    ]
                )
                notes = []
                roots: set[float] = set()
                for port, length in ports:
                    if not length or result.impossible:
                        continue
                    try:
                        branch = duct_band(port, float(length), limit)
                        roots.update(branch.hz)
                        notes.append(branch.note)
                    except ValueError as exc:
                        notes.append(str(exc))
                if roots:
                    bands.append(Band("Port", tuple(sorted(roots))))
                if selected:
                    self.port_note.setText(
                        "Port · "
                        + (
                            notes[0]
                            .replace("Isolated circular ends · ", "")
                            .replace(" · no radiation correction", "")
                            if notes
                            else "Check physical length"
                        )
                    )
                    self.port_note.setToolTip(
                        "\n".join(dict.fromkeys(notes))
                        + "\nIsolated duct · no nearby walls or mutual loading."
                    )
            b.bands[uid] = tuple(
                item for item in bands if self.groups[item.group].isChecked()
            )
        self.scope.setVisible(bool(self.scope.text()))
        self.port_note.setVisible(
            bool(self.port_note.text()) and self.groups["Port"].isChecked()
        )
        self.groups["Port"].setVisible(has_port)
        source = self.base.enclosures.variant
        lines = b.traces(
            self.original,
            self.live,
            self.original.enclosures.drive
            if source and source.acoustic
            else source.voltage_rms_v
            if source
            else None,
        )
        self.snapshots = {
            i: value for i, value in self.snapshots.items() if i in b.references
        }
        self.drawing.references = tuple(
            m for i, items in self.snapshots.items() if i not in b.hidden for m in items
        )
        self.drawing.scene.changed.emit()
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
        changed = self.draft.enclosures != self.base.enclosures
        self.apply.setEnabled(changed)
        self.reset.setEnabled(changed)
        if changed:
            self.position.setText(self.position.text() + " · Temporary")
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
        v, c = self.draft.enclosures.variant, self.draft.enclosures.chamber
        if not v or not c or self.drawing.scene.uid != m.id:
            return
        box = v.shell or c.cabinet
        error = ""
        try:
            d = reposition(self.draft, m)
        except ValueError as exc:
            error = str(exc)
            d = self.draft.enclosures
        candidate = replace(self.draft, enclosures=d)
        new = d.variant
        assert new
        parts = components(candidate, new, box)
        if accept:
            self.draft = candidate
            scene.bind(box, parts, m.id, v.partitions, v.internals)
        self.display(next(p for p in parts if p.id == m.id))
        if error:
            self.error.setText(error)
            self.error.show()
        if accept and not error:
            self.changed.emit()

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

    def commit(self) -> None:
        if self.session.project is not self.original:
            self.refresh(self.session.project)
            return
        try:
            self.session.edit_enclosure(
                self.draft.enclosures, "Apply resonance positions"
            )
        except ValueError as exc:
            self.error.setText(str(exc))
            self.error.show()
