"""Driver measurement inventory, local file selection and confirmed removals."""

from functools import partial
from html import escape
from pathlib import Path

from PySide6.QtCore import QMimeData, QSignalBlocker, QSize, Qt, Signal
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QKeyEvent, QResizeEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMenu,
    QMessageBox,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.application.measurement_target import Group, MeasurementTarget
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import (
    AcousticMeasurement,
    HorizontalSymmetry,
    ProjectDriver,
)
from loudspeakerstudio.models.measurement_evidence import canonical, indexed, physical
from loudspeakerstudio.simulation.directional import horizontal_mirrors

from .appearance import (
    DARK,
    HANDLE_WIDTH,
    ICON_SIZE,
    Theme,
    header_height,
    secondary_font,
    symbol,
)
from .diagram_view import SPL_SCALE
from .dropdown import Dropdown
from .measurement_plots import MeasurementDiagram, swatch
from .wheel import bind_wheel


def _local_paths(data: QMimeData) -> list[Path]:
    urls = data.urls()
    if not urls or any(
        not u.isLocalFile() or u.host() or not Path(u.toLocalFile()).is_absolute()
        for u in urls
    ):
        raise ValueError("Drop local measurement files or a single local folder.")
    return [Path(u.toLocalFile()) for u in urls]


def _angle_label(record: AcousticMeasurement, disputed: set[tuple[str, float]]) -> str:
    angle = record.angle_deg
    if angle is None:
        return "Unknown"
    if record.plane and physical(record.plane, angle) in disputed:
        return f"{angle}° · Conflict"
    return f"{angle}°"


class _InventoryTable(QTableWidget):
    def __init__(self, columns: int) -> None:
        super().__init__(0, columns)
        # Keep the native gutter in both views even when only the shorter
        # library list scrolls. Show the bar itself only for overflowing rows.
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        bar = self.verticalScrollBar()
        bar.hide()
        bar.rangeChanged.connect(self._show_scrollbar)

    def _show_scrollbar(self, low: int, high: int) -> None:
        self.verticalScrollBar().setVisible(high > low)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.clearSelection()
            event.accept()
            return
        super().keyPressEvent(event)


class _Inventory(QWidget):
    """One explicit destination. Row data holds slots from the original tuple."""

    import_requested = Signal(bool)
    dropped = Signal(list)
    rejected = Signal(str)

    def __init__(self, group: Group) -> None:
        super().__init__()
        self.group = group
        self.target: MeasurementTarget | None = None
        self._drag_target: MeasurementTarget | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        tools = QHBoxLayout()
        tools.setContentsMargins(6, 3, 8, 3)
        tools.setSpacing(3)
        layout.addLayout(tools)
        self.buttons: dict[str, QToolButton] = {}
        for icon, title in (
            ("files", "Import File" if group is Group.IMPEDANCE else "Import Files"),
            ("folder", "Import Folder"),
            ("delete", "Remove Measurements"),
        ):
            if icon == "folder" and group.plane is None:
                continue
            if icon == "files" and group is Group.UNKNOWN:
                continue
            button = QToolButton()
            button.setAccessibleName(title)
            button.setToolTip(title)
            button.setIconSize(QSize(ICON_SIZE, ICON_SIZE))
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            button.setFixedSize(
                header_height() + (8 if icon == "delete" else 0), header_height()
            )
            if icon == "delete":
                self.menu = QMenu(button)
                button.setMenu(self.menu)
                button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
            else:
                button.clicked.connect(
                    partial(self.import_requested.emit, icon == "folder")
                )
            tools.addWidget(button)
            self.buttons[icon] = button
        self.summary = QLabel()
        self.summary.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self.summary.setObjectName("driverUnit")
        self.summary.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
        )
        tools.addWidget(self.summary, 1)
        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 1)
        if group is Group.HORIZONTAL:
            row = QHBoxLayout()
            row.setContentsMargins(6, 0, 6, 2)
            label = self.mirror_label = QLabel("Mirror Horizontal Measurements")
            label.setWordWrap(True)
            self.symmetry = Dropdown()
            self.symmetry.setAccessibleName(label.text())
            self.symmetry.addItems([mode.value for mode in HorizontalSymmetry])
            label.setBuddy(self.symmetry)
            row.addWidget(label, 1)
            row.addWidget(self.symmetry)
            layout.addLayout(row)
            explanation = (
                "Negative horizontal angles are mirrored from the corresponding "
                "positive measurements. Original measurement data remains unchanged."
            )
            self.assumption = QLabel("ⓘ Negative angles are mirrored.")
            self.assumption.setToolTip(explanation)
            self.assumption.setAccessibleDescription(explanation)
            self.assumption.setFont(secondary_font())
            self.assumption.setContentsMargins(6, 0, 6, 3)
            self.assumption.setSizePolicy(
                QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
            )
            self.assumption.setWordWrap(True)
            self.assumption.hide()
            layout.addWidget(self.assumption)
        self.empty = QLabel()
        self.empty.setObjectName("driverHint")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setWordWrap(True)
        self.stack.addWidget(self.empty)
        labels = ["Source file", "Phase", "Points"]
        if group is not Group.IMPEDANCE:
            labels.insert(0, "Angle")
        table = self.table = _InventoryTable(len(labels))
        self.stack.addWidget(table)
        table.setAccessibleName(f"{group.value} measurements")
        table.setHorizontalHeaderLabels(labels)
        table.setFrameShape(QFrame.Shape.NoFrame)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        table.setShowGrid(False)
        table.setIconSize(QSize(16, 8))
        table.setToolTip("Select rows to isolate curves. Press Escape to show all.")
        table.verticalHeader().hide()
        header = table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(len(labels) - 3, QHeaderView.ResizeMode.Stretch)
        header.setMinimumSectionSize(self.fontMetrics().horizontalAdvance("File  "))
        header.setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )

    def populate(
        self,
        target: MeasurementTarget | None,
        theme: Theme,
        disputed: set[tuple[str, float]],
    ) -> None:
        previous = self.target
        self.target = target
        records = target.records(self.group) if target else {}
        if self.group is Group.HORIZONTAL:
            mode = (
                target.driver.settings.horizontal_symmetry
                if target
                else HorizontalSymmetry.AUTOMATIC
            )
            bind_wheel(self.symmetry, target.driver.driver_id if target else None)
            self.symmetry.setEnabled(target is not None)
            self.symmetry.setCurrentText((mode or HorizontalSymmetry.DISABLED).value)
            explanation = {
                None: "Legacy input. System symmetry applies separately.",
                HorizontalSymmetry.AUTOMATIC: (
                    "Mirror positive angles when no negative angles are present."
                ),
                HorizontalSymmetry.ENABLED: (
                    "Fill missing opposite angles. Recorded measurements take priority."
                ),
                HorizontalSymmetry.DISABLED: "Use recorded directions only.",
            }[mode]
            self.symmetry.setToolTip(explanation)
            self.symmetry.setAccessibleDescription(explanation)
            self.assumption.setVisible(
                bool(
                    not self.symmetry.isHidden()
                    and target
                    and mode is HorizontalSymmetry.AUTOMATIC
                    and horizontal_mirrors(target.driver)
                )
            )
        if (
            previous
            and target
            and previous.project_id == target.project_id
            and previous.driver.driver_id == target.driver.driver_id
            and previous.records(self.group) == records
        ):
            # A change in the other plane can alter a shared-axis warning.
            # Keep the current selection and plot items for unchanged rows.
            if previous.driver.definition is not target.driver.definition:
                for row, record in enumerate(records.values()):
                    if isinstance(record, AcousticMeasurement):
                        item = self.table.item(row, 0)
                        assert item is not None
                        label = _angle_label(record, disputed)
                        item.setText(label)
                        item.setToolTip(f"<p>{escape(label)}</p>")
            self.buttons["delete"].setEnabled(bool(target.records()))
            return
        for icon, button in self.buttons.items():
            button.setEnabled(
                target is not None and (icon != "delete" or bool(target.records()))
            )
        self.setAcceptDrops(target is not None and self.group is not Group.UNKNOWN)
        hint = "No measurements"
        if target and self.group is not Group.UNKNOWN:
            hint = (
                "Drop an impedance file here"
                if self.group is Group.IMPEDANCE
                else "Drop files or a folder here"
            )
        self.empty.setText("No measurements" if target else "No driver selected")
        self.empty.setToolTip(hint if target else "")
        summary = f"{len(records)} file" + ("" if len(records) == 1 else "s")
        if self.group.plane is not None:
            zero = any(
                isinstance(m, AcousticMeasurement)
                and m.angle_deg is not None
                and canonical(m.angle_deg) == 0
                for m in records.values()
            )
            summary += "   ·   0° " + ("present" if zero else "absent")
        self.summary.setText(summary if target else "")
        self.summary.setToolTip(self.summary.text())
        self.stack.setCurrentWidget(self.table if records else self.empty)
        self.table.setRowCount(0)
        self.table.setRowCount(len(records))
        for row, (slot, record) in enumerate(records.items()):
            name = record.metadata.original_filename if record.metadata else None
            values = [
                name or "Unknown",
                "Yes" if record.phase_deg is not None else "No",
                str(record.frequency_hz.size),
            ]
            if isinstance(record, AcousticMeasurement):
                values.insert(0, _angle_label(record, disputed))
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setData(Qt.ItemDataRole.UserRole, slot)
                item.setToolTip(f"<p>{escape(value)}</p>")
                self.table.setItem(row, column, item)

        self.color_keys(theme)

    def color_keys(self, theme: Theme) -> None:
        if self.target:
            for rank, record in enumerate(self.target.records(self.group).values()):
                item = self.table.item(rank, 0)
                assert item is not None
                item.setIcon(swatch(record, rank, theme))

    def selected(self) -> frozenset[int]:
        return frozenset(
            index.data(Qt.ItemDataRole.UserRole)
            for index in self.table.selectionModel().selectedRows()
        )

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        self._drag_target = None
        if not event.possibleActions() & Qt.DropAction.CopyAction:
            self.rejected.emit("Use a local file copy. Moving files is unsupported.")
            event.ignore()
            return
        try:
            _local_paths(event.mimeData())
        except ValueError as exc:
            self.rejected.emit(str(exc))
            event.ignore()
            return
        if self.target and self.group is not Group.UNKNOWN:
            self._drag_target = self.target
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()

    def dropEvent(self, event: QDropEvent) -> None:
        event.ignore()
        if self.target is None or self.target is not self._drag_target:
            self.rejected.emit("The driver changed. Drop the files again.")
            return
        self._drag_target = None
        if not event.possibleActions() & Qt.DropAction.CopyAction:
            self.rejected.emit("Use a local file copy. Moving files is unsupported.")
            event.ignore()
            return
        try:
            paths = _local_paths(event.mimeData())
        except ValueError as exc:
            self.rejected.emit(str(exc))
            return
        event.setDropAction(Qt.DropAction.CopyAction)
        event.accept()
        self.dropped.emit(paths)


class DriverMeasurements(QWidget):
    """Keep both plot areas visible and bind every operation to its review."""

    changed = Signal()
    rejected = Signal(str)

    def __init__(self, session: ProjectSession, *, library: bool = False) -> None:
        super().__init__()
        self.session = session
        self.theme = DARK
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.splitter = QSplitter(Qt.Orientation.Vertical)
        self.splitter.setHandleWidth(HANDLE_WIDTH)
        self.splitter.setChildrenCollapsible(False)
        outer.addWidget(self.splitter)
        self.passive_hint = QLabel(
            "Passive Radiator\n\nDriven by air pressure in the enclosure.\n"
            "Stored measurements are preserved and excluded from electrical use."
        )
        self.passive_hint.setObjectName("driverHint")
        self.passive_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.passive_hint.setWordWrap(True)
        self.passive_hint.setMargin(18)
        self.passive_hint.hide()
        outer.addWidget(self.passive_hint, 1)
        plots = QWidget()
        layout = QVBoxLayout(plots)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(1)
        self.response = MeasurementDiagram("Frequency Response", "dB SPL", SPL_SCALE)
        self.impedance = MeasurementDiagram("Impedance", "Ω", (0, 40, 5))
        self.response.inspection.link(self.impedance.inspection)
        self.show_all = QToolButton(self.response.header)
        self.show_all.setText("Show All")
        self.show_all.setAccessibleName("Show all acoustic curves")
        self.show_all.setToolTip("Clear the acoustic selection (Escape in the table)")
        self.show_all.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        header = self.response.header.layout()
        assert isinstance(header, QHBoxLayout)
        self.response.header.install_action(self.show_all)
        header.insertWidget(2, self.show_all)
        self.response.caption.setMinimumWidth(
            self.fontMetrics().horizontalAdvance("12/99")
        )
        self.setMinimumWidth(max(264, self.response.header.minimumSizeHint().width()))
        for diagram in (self.response, self.impedance):
            diagram.plot.setMinimumHeight(max(90, 5 * self.fontMetrics().height()))
            layout.addWidget(diagram, 1)
        self.splitter.addWidget(plots)
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        # The macOS document base otherwise paints over the themed background.
        self.tabs.tabBar().setDrawBase(False)
        self.tabs.setUsesScrollButtons(True)
        # The library uses the mirroring row for independently scrolling details.
        self.inventory_minimum = (4 if library else 5) * header_height() + 16
        self.tabs.setMinimumHeight(self.inventory_minimum)
        self.pages: list[_Inventory] = []
        for group in Group:
            page = _Inventory(group)
            self.tabs.addTab(page, group.value)
            self.pages.append(page)
            page.menu.aboutToShow.connect(partial(self._menu, page))
            page.import_requested.connect(partial(self._choose, page))
            page.dropped.connect(partial(self._drop, page))
            page.rejected.connect(self.rejected)
        self.splitter.addWidget(self.tabs)
        self.pages[0].symmetry.activated.connect(self._set_symmetry)
        self._acoustic = self.pages[0]
        self.show_all.clicked.connect(lambda: self._acoustic.table.clearSelection())
        self.tabs.currentChanged.connect(self._display)
        for page in self.pages:
            if page.group is not Group.IMPEDANCE:
                page.table.itemSelectionChanged.connect(self._display)

    def _set_symmetry(self, index: int) -> None:
        page = self.pages[0]
        if page.target:
            target = page.target
            try:
                self.session.set_horizontal_symmetry(
                    target.driver.driver_id,
                    HorizontalSymmetry(page.symmetry.itemText(index)),
                )
            except ValueError as exc:
                self.show_driver(
                    self.session.project.get_driver(target.driver.driver_id)
                )
                self.rejected.emit(str(exc))
                return
            self._refresh(target)

    def show_driver(self, driver: ProjectDriver | None) -> None:
        """Unbind passive measurements without altering the underlying definition."""
        passive = bool(driver and driver.definition.passive)
        self.passive_hint.setVisible(passive)
        self.splitter.setVisible(not passive)
        target = (
            self.session.measurement_target(driver.driver_id)
            if driver and not passive
            else None
        )
        disputed: set[tuple[str, float]] = set()
        if target:
            definition = target.driver.definition
            _, disputed = indexed(
                definition.acoustic_measurements, definition.specifications
            )
        with QSignalBlocker(self.tabs):
            self.tabs.setTabVisible(3, bool(target and target.records(Group.UNKNOWN)))
            for page in self.pages:
                with QSignalBlocker(page.table):
                    page.populate(target, self.theme, disputed)
        self._size_inventory()
        self._display()
        self.impedance.display(
            Group.IMPEDANCE,
            target.records(Group.IMPEDANCE) if target else {},
            frozenset(),
        )

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._size_inventory()

    def _size_inventory(self) -> None:
        # Keep room for exactly the lines needed at the current splitter width.
        hint = self.pages[0].assumption
        extra = 0 if hint.isHidden() else hint.heightForWidth(self.width())
        self.tabs.setMinimumHeight(self.inventory_minimum + extra)

    def _display(self) -> None:
        """Impedance is independent of the last visible acoustic inventory."""
        current = self.tabs.currentWidget()
        if isinstance(current, _Inventory) and current.group is not Group.IMPEDANCE:
            self._acoustic = current
        if self._acoustic.group is Group.UNKNOWN and not self.tabs.isTabVisible(3):
            self._acoustic = self.pages[0]
        page = self._acoustic
        records = page.target.records(page.group) if page.target else {}
        selected = page.selected()
        self.show_all.setEnabled(bool(selected))
        self.response.display(page.group, records, selected)

    def _active(self, page: _Inventory, target: MeasurementTarget) -> bool:
        return (
            not self.splitter.isHidden()
            and self.tabs.currentWidget() is page
            and page.target is target
            and self.isVisible()
        )

    def _choose(self, page: _Inventory, folder: bool) -> None:
        target = page.target
        if not target or not self._active(page, target):
            return
        title = target.import_title(page.group)
        if folder:
            names = [QFileDialog.getExistingDirectory(self, title)]
        elif page.group is Group.IMPEDANCE:
            name, _ = QFileDialog.getOpenFileName(
                self, title, "", "Impedance (*.zma *.txt *.csv);;All files (*)"
            )
            names = [name]
        else:
            names, _ = QFileDialog.getOpenFileNames(
                self, title, "", "Acoustic (*.frd *.txt *.csv);;All files (*)"
            )
        if names and names[0]:
            self._preview(page, target, [Path(name) for name in names], folder)

    def _drop(self, page: _Inventory, paths: list[Path]) -> None:
        target = page.target
        if not target:
            return
        folder = any(p.is_dir() for p in paths)
        if folder and len(paths) != 1:
            self.rejected.emit("Drop one folder or select individual files separately.")
            return
        self._preview(page, target, paths, folder)

    def _preview(
        self,
        page: _Inventory,
        target: MeasurementTarget,
        paths: list[Path],
        folder: bool,
    ) -> None:
        from loudspeakerstudio.application.measurement_import import ImportPlan

        from .measurement_dialog import (
            MeasurementDialog,
            ReviewRequired,
            import_checked,
        )

        if not self._active(page, target):
            self.rejected.emit("The target changed. Select the files again.")
            return
        try:
            target.check(self.session.project)
            plan = ImportPlan(target, page.group, paths, folder=folder)
        except (ValueError, OSError) as exc:
            self.rejected.emit(str(exc))
            return

        def active() -> bool:
            return self._active(page, target)

        if plan.ready and not plan.skipped:
            try:
                if import_checked(self, plan, self.session, active):
                    self._refresh(target)
                return
            except ReviewRequired:
                # Open the same review used for unresolved files.
                pass
            except ValueError as exc:
                # A late data error stays on its original row for correction.
                if plan.ready or not active():
                    self.rejected.emit(str(exc))
                    return
        dialog = MeasurementDialog(self, self.theme, plan, self.session, active)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.accepted.connect(partial(self._refresh, target))
        dialog.open()

    def _refresh(self, target: MeasurementTarget) -> None:
        self.show_driver(self.session.project.get_driver(target.driver.driver_id))
        self.changed.emit()

    def _menu(self, page: _Inventory) -> None:
        menu = page.menu
        menu.clear()
        target = page.target
        if not target:
            return

        def add(label: str, slots: frozenset[int], *, selected: bool = False) -> None:
            action = menu.addAction(label)
            action.setEnabled(bool(slots))
            action.triggered.connect(
                partial(self._remove, page, target, label, slots, selected)
            )

        group = page.group
        current = frozenset(target.records(group))
        if group is Group.IMPEDANCE:
            add("Remove Impedance", current)
        else:
            add(f"Remove Selected ({group.value})", page.selected(), selected=True)
            add(f"Remove All in {group.value}", current)
        menu.addSeparator()
        add("Remove All Measurements", frozenset(target.records()))

    def _remove(
        self,
        page: _Inventory,
        target: MeasurementTarget,
        label: str,
        slots: frozenset[int],
        selected: bool,
    ) -> None:
        def current() -> bool:
            return self._active(page, target) and (
                not selected or page.selected() == slots
            )

        if not slots or not current():
            return
        records = target.records()
        box = QMessageBox(self)
        box.setWindowTitle("Remove Measurements")
        box.setIcon(QMessageBox.Icon.Warning)
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText(f"{label}?\n{target.label}\nMeasurements to remove: {len(slots)}")
        box.setInformativeText(
            "Original files will be kept. You can undo removal in this session."
        )
        details = []
        for i in sorted(slots):
            m = records[i]
            name = m.metadata.original_filename if m.metadata else None
            kind = "Impedance"
            if isinstance(m, AcousticMeasurement):
                angle = "Unknown angle" if m.angle_deg is None else f"{m.angle_deg}°"
                kind = f"{m.plane.value if m.plane else 'Unknown plane'} · {angle}"
            details.append(f"{kind} · {name or 'Unknown file'}")
        box.setDetailedText("\n".join(details))
        box.setStandardButtons(
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel
        )
        box.setDefaultButton(QMessageBox.StandardButton.Cancel)
        confirmed = box.exec() == QMessageBox.StandardButton.Yes
        box.deleteLater()
        if confirmed and current():
            try:
                self.session.remove_measurements(target, slots)
            except ValueError as exc:
                self.rejected.emit(str(exc))
                return
            self._refresh(target)

    def apply_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.pages[0].assumption.setStyleSheet(f"color: {theme.muted}")
        for page in self.pages:
            page.color_keys(theme)
            for icon, button in page.buttons.items():
                button.setIcon(symbol(icon, theme))
        self.response.apply_theme(theme)
        self.impedance.apply_theme(theme)
        self.tabs.setStyleSheet(tab_style(theme))


def tab_style(theme: Theme, padding: int = 10) -> str:
    return (
        f"QTabWidget::pane {{border: 0; border-top: 1px solid {theme.border};}}"
        f"QTabBar {{background: {theme.header}; color: {theme.text};}}"
        f"QTabBar::tab {{background: {theme.header}; padding: 6px {padding}px;"
        "border-bottom: 2px solid transparent;}"
        f"QTabBar::tab:selected {{border-bottom-color: {theme.accent};}}"
        f"QTabBar::tab:hover {{background: {theme.hover};}}"
        f"QTabBar::tab:selected:focus {{background: {theme.hover};}}"
        f"QHeaderView::section {{background: {theme.background}; padding: 5px;"
        f"color: {theme.muted}; border: 0;}}"
    )
