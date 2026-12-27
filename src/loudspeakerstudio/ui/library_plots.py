"""Native response views of original, uncorrected library measurements."""

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.application.driver_fields import ELECTRICAL
from loudspeakerstudio.application.library_fields import (
    MECHANICAL,
    TECHNICAL,
    value,
)
from loudspeakerstudio.application.measurement_conditions import conditions
from loudspeakerstudio.application.measurement_target import Group, Measurement
from loudspeakerstudio.models import DriverDefinition
from loudspeakerstudio.persistence.library import Entry, Library, LibraryConflict

from .appearance import HANDLE_WIDTH, Theme, symbol
from .curve_styles import driver
from .diagram_view import SPL_SCALE
from .library_form import combo, label
from .library_search import DriverSearch
from .measurement_info import Provenance, provenance
from .measurement_plots import MeasurementDiagram


def title(d: DriverDefinition) -> str:
    return " ".join(filter(None, (d.manufacturer, d.model))).strip() or "Unnamed driver"


class Comparison(QWidget):
    """Match only explicitly measured angles on the same plane."""

    def __init__(self, store: Library) -> None:
        super().__init__()
        self.store = store
        body = QVBoxLayout(self)
        body.setContentsMargins(6, 3, 6, 3)
        body.setSpacing(3)
        controls = QHBoxLayout()
        body.addLayout(controls)
        controls.addWidget(label("Compare with"))
        self.other = DriverSearch(self)
        self.angle = combo("Measured direction", [])
        controls.addWidget(self.other, 2)
        controls.addWidget(self.angle, 1)
        self.parameters = QPushButton("Parameters")
        self.parameters.setCheckable(True)
        self.parameters.toggled.connect(self._view)
        controls.addWidget(self.parameters)
        self.info = Provenance()
        body.addWidget(self.info)
        self.response = MeasurementDiagram("Frequency Response", "dB SPL", SPL_SCALE)
        self.impedance = MeasurementDiagram("Impedance", "Ω", (0, 40, 5))
        self.response.inspection.link(self.impedance.inspection)
        self.splitter = QSplitter(Qt.Orientation.Vertical)
        self.splitter.setHandleWidth(HANDLE_WIDTH)
        self.splitter.setChildrenCollapsible(False)
        body.addWidget(self.splitter, 1)
        self.legend = [Provenance(), Provenance()]
        self.load_labels = [Provenance(), Provenance()]
        self.notices = [Provenance(), Provenance()]
        for plot, labels, notice in (
            (self.response, self.legend, self.notices[0]),
            (self.impedance, self.load_labels, self.notices[1]),
        ):
            panel = QWidget()
            layout = QVBoxLayout(panel)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(1)
            plot.plot.setMinimumHeight(78)
            layout.addWidget(plot, 1)
            for item in labels:
                layout.addWidget(item)
            layout.addWidget(notice)
            self.splitter.addWidget(panel)
        self.splitter.setSizes([500, 500])
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Parameter", "A", "B"])
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        body.addWidget(self.table, 1)
        self.angle.currentIndexChanged.connect(self._draw)
        self.other.chosen.connect(self._load)
        self.pair: list[DriverDefinition] = []
        self.first: DriverDefinition
        self.message = ""
        self.loaded: Entry | None = None
        self.entries: list[Entry] = []

    def _view(self) -> None:
        table = self.parameters.isChecked()
        self.angle.setVisible(bool(self.pair) and not table)
        self.parameters.setEnabled(bool(self.pair))
        self.splitter.setVisible(bool(self.pair) and not table)
        self.table.setVisible(bool(self.pair) and table)

    def apply_theme(self, theme: Theme) -> None:
        self.other.show_choices.setIcon(symbol("down", theme))
        for i, text in enumerate(self.legend):
            text.setStyleSheet(f"color:{driver(i, theme).name()}")
            self.load_labels[i].setStyleSheet(text.styleSheet())
        for plot in (self.response, self.impedance):
            plot.apply_theme(theme)

    def bind(
        self, d: DriverDefinition, entries: list[Entry], message: str = ""
    ) -> None:
        if self.entries is not entries:
            self.entries = entries
            self.loaded = None
        elif self.pair and self.first == d and self.message == message:
            return
        self.message = message
        self.first = d
        self.other.bind(entries, d.definition_id)
        self._load()

    def _load(self) -> None:
        from loudspeakerstudio.persistence import PersistenceError

        choice = self.other.selected
        if choice is None:
            self.pair = []
            self.info.describe("Add a second library driver to compare.")
            self._view()
            return
        try:
            second = (
                self.pair[1]
                if self.loaded == choice and self.pair
                else self.store.load(choice)
            )
        except PersistenceError as exc:
            self.pair = []
            self.info.describe(str(exc))
            self._view()
            if isinstance(exc, LibraryConflict):
                # The second driver is read-only. Never resolve a conflict on
                # that row by replacing the primary editor or its draft.
                QMessageBox.warning(
                    self,
                    "Driver Library",
                    "Another instance changed, replaced or deleted the comparison "
                    "driver. Your current driver is unchanged. Choose Reload Library "
                    "to refresh the comparison.",
                )
            return
        self.loaded = choice
        self.pair = [self.first, second]
        self.info.describe(self.message)
        self._view()
        previous = self.angle.currentText()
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
            self.angle.setCurrentText(previous)
        self.names = self._names()
        self.table.setHorizontalHeaderLabels(["Parameter", *self.names.values()])
        rows = tuple(
            f
            for f in (*TECHNICAL, *MECHANICAL)
            if f.key not in ELECTRICAL or not all(d.passive for d in self.pair)
        )
        self.table.setRowCount(len(rows))
        for row, field in enumerate(rows):
            for col, text in enumerate(
                (field.label, *(value(d, field) for d in self.pair))
            ):
                self.table.setItem(row, col, QTableWidgetItem(text))
        self.table.resizeRowsToContents()
        self._draw()
        self._display(
            self.impedance,
            Group.IMPEDANCE,
            {
                i: d.impedance_measurement
                for i, d in enumerate(self.pair)
                if not d.passive and d.impedance_measurement is not None
            },
            self.load_labels,
            self.notices[1],
        )

    def _draw(self) -> None:
        if not self.pair:
            return
        key = self.axes[self.angle.currentIndex()] if self.axes else None
        self._display(
            self.response,
            Group(key[0].value.title()) if key else Group.HORIZONTAL,
            {i: records[key] for i, records in enumerate(self.maps)} if key else {},
            self.legend,
            self.notices[0],
        )

    def _names(self) -> dict[int, str]:
        names = {
            i: f"{'AB'[i]} · {self.other.names.get(d.definition_id, title(d))}"
            for i, d in enumerate(self.pair)
        }
        primary = next(
            (e for e in self.entries if e.id == self.first.definition_id), None
        )
        if primary and primary.title != title(self.first):
            names[0] = f"A · {title(self.first)}"
        return names

    def _display(
        self,
        plot: MeasurementDiagram,
        group: Group,
        records: dict[int, Measurement],
        labels: list[Provenance],
        notice: Provenance,
    ) -> None:
        names = self.names
        for i, d in enumerate(self.pair):
            parts = [names[i]]
            if record := records.get(i):
                parts.append(provenance(d, group, record) or "Origin unknown")
                if record.metadata and record.metadata.reference:
                    parts.append(record.metadata.reference)
                parts.append(
                    f"{record.frequency_hz[0]:g}–{record.frequency_hz[-1]:g} Hz"
                )
            else:
                parts.append(
                    "No impedance"
                    if group is Group.IMPEDANCE
                    else "No common measured angle"
                )
            labels[i].describe(" · ".join(parts))
        if len(records) == 2:
            a, b = (conditions(d, group, records[i]) for i, d in enumerate(self.pair))
            notice.describe(*a.compare(b))
        else:
            notice.describe("")
        plot.comparison = names
        plot.display(group, records, frozenset())
