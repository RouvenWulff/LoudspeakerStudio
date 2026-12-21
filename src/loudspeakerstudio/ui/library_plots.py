"""Native response views of original, uncorrected library measurements."""

from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import (
    QAbstractItemView,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.application.library_fields import (
    MECHANICAL,
    OVERVIEW,
    TECHNICAL,
    value,
)
from loudspeakerstudio.application.measurement_target import Group, Measurement
from loudspeakerstudio.models import DriverDefinition
from loudspeakerstudio.persistence.library import Entry, Library

from .appearance import Theme, title_font
from .curve_styles import driver
from .library_form import combo, label
from .measurement_plots import MeasurementDiagram


def title(d: DriverDefinition) -> str:
    return " ".join(filter(None, (d.manufacturer, d.model))).strip() or "Unnamed driver"


class Overview(QWidget):
    def __init__(self) -> None:
        super().__init__()
        body = QVBoxLayout(self)
        grid = QGridLayout()
        body.addWidget(label("Thiele-Small Parameters", "driverSection"))
        body.addLayout(grid)
        self.values = []
        for i, field in enumerate(OVERVIEW):
            row, col = divmod(i, 4)
            grid.addWidget(label(field.label, "driverUnit"), row * 2, col)
            item = label()
            item.setFont(title_font())
            self.values.append(item)
            grid.addWidget(item, row * 2 + 1, col)
        self.plane = combo("Response plane", [])
        self.plane.currentIndexChanged.connect(self._display)
        body.addWidget(self.plane)
        self.plot = MeasurementDiagram("Frequency Response", "dB SPL", (60, 110, 5))
        body.addWidget(self.plot, 1)
        self.info = label("", "driverHint")
        self.info.setWordWrap(True)
        body.addWidget(self.info)
        self.groups: dict[Group, dict[int, Measurement]] = {}

    def show_driver(self, d: DriverDefinition) -> None:
        for field, item in zip(OVERVIEW, self.values, strict=True):
            item.setText(value(d, field))
        self.groups = {}
        for i, r in enumerate(d.acoustic_measurements):
            key = next(
                g
                for g in (Group.HORIZONTAL, Group.VERTICAL, Group.UNKNOWN)
                if g.plane == r.plane
            )
            self.groups.setdefault(key, {})[i] = r
        with QSignalBlocker(self.plane):
            previous = self.plane.currentText()
            self.plane.clear()
            self.plane.addItems(
                [
                    g.value
                    for g in (Group.HORIZONTAL, Group.VERTICAL, Group.UNKNOWN)
                    if g in self.groups
                ]
            )
            self.plane.setCurrentText(previous)
            self.plane.setVisible(len(self.groups) > 1)
        self._display()

    def _display(self) -> None:
        group = (
            Group(self.plane.currentText())
            if self.plane.currentText()
            else Group.HORIZONTAL
        )
        records = self.groups.get(group, {})
        self.plot.display(group, records, frozenset())
        self.info.setText(
            f"{group.value} · {len(records)} original measurements"
            if records
            else "No frequency response attached. Import files in Measurements."
        )


class Comparison(QWidget):
    """Match only explicitly measured angles on the same plane."""

    def __init__(self, store: Library) -> None:
        super().__init__()
        self.store = store
        body = QVBoxLayout(self)
        controls = QHBoxLayout()
        body.addLayout(controls)
        controls.addWidget(label("Compare with"))
        self.other = combo("Compare with", [])
        self.angle = combo("Measured direction", [])
        controls.addWidget(self.other, 2)
        controls.addWidget(self.angle, 1)
        self.legend = [label(), label()]
        for item in self.legend:
            item.setWordWrap(True)
            item.setFont(title_font())
            body.addWidget(item)
        self.info = label("", "driverHint")
        self.info.setWordWrap(True)
        body.addWidget(self.info)
        self.response = MeasurementDiagram("Frequency Response", "dB SPL", (60, 110, 5))
        self.impedance = MeasurementDiagram("Impedance", "Ω", (0, 40, 5))
        for plot in (self.response, self.impedance):
            plot.setMinimumHeight(232)
        body.addWidget(self.response)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Parameter", "A", "B"])
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        body.addWidget(self.table)
        self.load_labels = [label(), label()]
        for item in self.load_labels:
            item.setWordWrap(True)
            item.setFont(title_font())
            body.addWidget(item)
        body.addWidget(self.impedance)
        self.angle.currentIndexChanged.connect(self._draw)
        self.other.currentIndexChanged.connect(self._load)
        self.pair: list[DriverDefinition] = []
        self.choices: list[Entry] = []

    def apply_theme(self, theme: Theme) -> None:
        for i, text in enumerate(self.legend):
            text.setStyleSheet(f"color:{driver(i, theme).name()}")
            self.load_labels[i].setStyleSheet(text.styleSheet())
        for plot in (self.response, self.impedance):
            plot.apply_theme(theme)

    def bind(self, d: DriverDefinition, entries: list[Entry]) -> None:
        old = self.other.currentData()
        self.first = d
        self.choices = [e for e in entries if e.id != d.definition_id]
        with QSignalBlocker(self.other):
            self.other.clear()
            for e in self.choices:
                self.other.addItem(f"{e.title} · {str(e.id)[:8]}", str(e.id))
            self.other.setCurrentIndex(max(0, self.other.findData(old)))
        self._load()

    def _load(self) -> None:
        from loudspeakerstudio.persistence import PersistenceError

        index = self.other.currentIndex()
        self.pair = []
        for w in (
            *self.legend,
            *self.load_labels,
            self.table,
            self.response,
            self.impedance,
            self.angle,
        ):
            w.hide()
        if index < 0:
            self.info.setText("Add a second library driver to compare.")
            return
        try:
            self.pair = [self.first, self.store.load(self.choices[index])]
        except PersistenceError as exc:
            self.info.setText(str(exc))
            return
        for w in (
            *self.legend,
            *self.load_labels,
            self.table,
            self.response,
            self.impedance,
            self.angle,
        ):
            w.show()
        self.maps = [
            {
                (m.plane, m.angle_deg): m
                for m in d.acoustic_measurements
                if m.plane is not None and m.angle_deg is not None
            }
            for d in self.pair
        ]
        self.axes = sorted(
            self.maps[0].keys() & self.maps[1].keys(),
            key=lambda k: (k[1] != 0, k[0].value, abs(k[1]), k[1]),
        )
        with QSignalBlocker(self.angle):
            self.angle.clear()
            self.angle.addItems(
                [f"{plane.value} · {angle:g}°" for plane, angle in self.axes]
                or ["No common axis"]
            )
        rows = (*TECHNICAL, *MECHANICAL)
        self.table.setRowCount(len(rows))
        for row, field in enumerate(rows):
            for col, text in enumerate(
                (field.label, *(value(d, field) for d in self.pair))
            ):
                self.table.setItem(row, col, QTableWidgetItem(text))
        self.table.resizeRowsToContents()
        self.table.setFixedHeight(
            self.table.verticalHeader().length()
            + self.table.horizontalHeader().height()
            + 6
        )
        self._draw()

    def _draw(self) -> None:
        if len(self.pair) != 2:
            return
        names = {i: f"{'AB'[i]} · {title(d)}" for i, d in enumerate(self.pair)}
        acoustic: dict[int, Measurement] = {}
        impedance: dict[int, Measurement] = {}
        key = self.axes[self.angle.currentIndex()] if self.axes else None
        for i, d in enumerate(self.pair):
            notes = []
            if key:
                a = self.maps[i][key]
                acoustic[i] = a
                setup = getattr(d.specifications, key[0].value.lower())
                distance = (
                    a.metadata.distance_m
                    if a.metadata and a.metadata.distance_m is not None
                    else setup.distance_m
                )
                if a.metadata and a.metadata.reference:
                    notes.append(a.metadata.reference)
                if setup.axis:
                    notes.append(setup.axis)
                notes.append(
                    f"{a.frequency_hz[0]:g}–{a.frequency_hz[-1]:g} "
                    f"Hz · {setup.setup} · "
                    + (f"{distance:g} m" if distance else "Distance unknown")
                )
            if d.impedance_measurement is not None:
                z = d.impedance_measurement
                impedance[i] = z
                load = f"{z.frequency_hz[0]:g}–{z.frequency_hz[-1]:g} Hz"
                self.load_labels[i].setText(
                    f"{names[i]} · {load} · {d.specifications.impedance.setup}"
                )
            else:
                self.load_labels[i].setText(names[i] + " · No impedance")
                notes.append("No impedance")
                # A nominal impedance alone never supplies a response.
            self.legend[i].setText(" · ".join([names[i], *notes]))
        for plot, group, records in (
            (
                self.response,
                Group(key[0].value.title()) if key else Group.HORIZONTAL,
                acoustic,
            ),
            (self.impedance, Group.IMPEDANCE, impedance),
        ):
            plot.comparison = names
            plot.display(group, records, frozenset())
        self.info.setText(
            ("" if key else "No common measured angle. ")
            + "Original samples only. Compare shared ranges and check "
            "reference levels, distance, axis and setup. "
            "Conditions may differ or be unknown."
        )
