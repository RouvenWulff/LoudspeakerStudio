"""Read-only measurement inventory and empty engineering plots."""

from html import escape

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHeaderView,
    QLabel,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.models import (
    AcousticMeasurement,
    ImpedanceMeasurement,
    MeasurementPlane,
    ProjectDriver,
)

from .appearance import HANDLE_WIDTH, Theme, header_height
from .diagrams import Diagram


class _Inventory(QStackedWidget):
    """Show only recorded metadata, in the supplied order."""

    def __init__(self, *, acoustic: bool) -> None:
        super().__init__()
        self.empty = QLabel()
        self.empty.setObjectName("driverHint")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.addWidget(self.empty)
        labels = ["Source file", "Phase"]
        if acoustic:
            labels.insert(0, "Angle")
        table = self.table = QTableWidget(0, len(labels))
        self.addWidget(table)
        table.setHorizontalHeaderLabels(labels)
        table.setFrameShape(QFrame.Shape.NoFrame)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setShowGrid(False)
        table.verticalHeader().hide()
        header = table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(len(labels) - 2, QHeaderView.ResizeMode.Stretch)
        header.setMinimumSectionSize(
            self.fontMetrics().horizontalAdvance("Source file  ")
        )
        header.setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )

    def populate(
        self, records: list[AcousticMeasurement | ImpedanceMeasurement], selected: bool
    ) -> None:
        self.empty.setText("No measurements" if selected else "No driver selected")
        self.setCurrentWidget(self.table if records else self.empty)
        self.table.setRowCount(len(records))
        for row, record in enumerate(records):
            name = record.metadata.original_filename if record.metadata else None
            values = [
                name or "Unknown",
                "Yes" if record.phase_deg is not None else "No",
            ]
            if isinstance(record, AcousticMeasurement):
                angle = record.angle_deg
                values.insert(0, "Unknown" if angle is None else f"{angle}°")
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(f"<p>{escape(value)}</p>")
                self.table.setItem(row, column, item)


class DriverMeasurements(QWidget):
    """Keep both plot areas visible even before the first measurement."""

    def __init__(self) -> None:
        super().__init__()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.splitter = QSplitter(Qt.Orientation.Vertical)
        self.splitter.setHandleWidth(HANDLE_WIDTH)
        self.splitter.setChildrenCollapsible(False)
        outer.addWidget(self.splitter)
        plots = QWidget()
        layout = QVBoxLayout(plots)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(1)
        self.response = Diagram("Frequency Response", "dB SPL", (60, 110, 5))
        self.impedance = Diagram("Impedance", "Ω", (0, 40, 5))
        # Leave room for the title, unit and empty-state text at larger fonts.
        self.setMinimumWidth(max(264, self.response.header.minimumSizeHint().width()))
        for diagram in (self.response, self.impedance):
            diagram.setToolTip("Measurement curves are not available yet.")
            diagram.plot.setMinimumHeight(max(90, 5 * self.fontMetrics().height()))
            layout.addWidget(diagram, 1)
        self.splitter.addWidget(plots)
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.setUsesScrollButtons(True)
        self.tabs.setMinimumHeight(3 * header_height() + 24)
        self.pages: list[_Inventory] = []
        for label in ("Horizontal", "Vertical", "Impedance", "Unknown plane"):
            page = _Inventory(acoustic=label != "Impedance")
            page.table.setAccessibleName(f"{label} measurements")
            self.tabs.addTab(page, label)
            self.pages.append(page)
        self.splitter.addWidget(self.tabs)

    def reset_split(self) -> None:
        """Divide the usable height equally between plots above a 30% inventory."""
        height = self.splitter.height() - self.splitter.handleWidth()
        plots = round(height * 0.7)
        self.splitter.setSizes([plots, height - plots])

    def show_driver(self, driver: ProjectDriver | None) -> None:
        """Keep unassigned records separate from both known planes."""
        definition = driver.definition if driver else None
        acoustic = definition.acoustic_measurements if definition else ()
        impedance = definition.impedance_measurement if definition else None
        horizontal = MeasurementPlane.HORIZONTAL
        vertical = MeasurementPlane.VERTICAL
        self.tabs.setTabVisible(3, any(m.plane is None for m in acoustic))
        for index, plane in ((0, horizontal), (1, vertical), (3, None)):
            self.pages[index].populate(
                [m for m in acoustic if m.plane is plane], driver is not None
            )
        self.pages[2].populate([impedance] if impedance else [], driver is not None)
        for diagram, present in (
            (self.response, bool(acoustic)),
            (self.impedance, impedance is not None),
        ):
            message = "Curves unavailable" if present else "No data"
            diagram.empty.setText(message)
            diagram.plot.setAccessibleName(f"{diagram.title.text()} — {message}")

    def apply_theme(self, theme: Theme) -> None:
        self.response.apply_theme(theme)
        self.impedance.apply_theme(theme)
        self.tabs.setStyleSheet(
            f"QTabWidget::pane {{border: 0; border-top: 1px solid {theme.border};}}"
            f"QTabBar {{background: {theme.header}; color: {theme.text};}}"
            f"QTabBar::tab {{background: {theme.header}; padding: 6px 10px;"
            "border-bottom: 2px solid transparent;}"
            f"QTabBar::tab:selected {{border-bottom-color: {theme.accent};}}"
            f"QTabBar::tab:hover {{background: {theme.hover};}}"
            f"QTabBar::tab:selected:focus {{background: {theme.hover};}}"
            f"QHeaderView::section {{background: {theme.background}; padding: 5px;"
            f"color: {theme.muted}; border: 0;}}"
        )
