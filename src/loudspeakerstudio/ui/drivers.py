"""Project driver selection and commands within the main window."""

from html import escape
from uuid import UUID

from PySide6.QtCore import (
    QModelIndex,
    QPersistentModelIndex,
    QSignalBlocker,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QPainter
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import ProjectDriver

from .appearance import (
    DARK,
    HANDLE_WIDTH,
    Theme,
    symbol,
)
from .driver_images import picture
from .driver_measurements import DriverMeasurements
from .driver_properties import DriverProperties
from .driver_toolbar import DriverToolbar, column_heading


def _panel(title: str, content: QWidget) -> QWidget:
    panel = QWidget()
    layout = QVBoxLayout(panel)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(0)
    layout.addWidget(column_heading(title))
    layout.addWidget(content, 1)
    return panel


class _DriverDelegate(QStyledItemDelegate):
    """Use the list style for selection and paint three independently elided lines."""

    theme = DARK

    def sizeHint(
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> QSize:
        return QSize(1, 3 * option.fontMetrics.height() + 16)

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.text = ""
        widget = opt.widget
        assert widget is not None
        widget.style().drawControl(
            QStyle.ControlElement.CE_ItemViewItem, opt, painter, widget
        )
        painter.save()
        painter.setClipRect(opt.rect)
        rect = opt.rect.adjusted(48, 8, -6, 0)
        rect.setHeight(opt.fontMetrics.height())
        for i, line in enumerate(index.data().split("\n")):
            font = QFont(opt.font)
            font.setBold(i == 0)
            if i and font.pointSizeF() > 0:
                font.setPointSizeF(max(1, font.pointSizeF() - 1))
            painter.setFont(font)
            painter.setPen(QColor(self.theme.muted if i == 2 else self.theme.text))
            text = QFontMetrics(font).elidedText(
                line, Qt.TextElideMode.ElideRight, rect.width()
            )
            painter.drawText(
                rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, text
            )
            rect.translate(0, rect.height())
        painter.restore()


def _describe(item: QListWidgetItem, driver: ProjectDriver) -> None:
    definition = driver.definition
    owner = item.listWidget()
    item.setIcon(
        QIcon(
            picture(
                definition.classification,
                None,
                36,
                owner.devicePixelRatioF() if owner else 1.0,
            )
        )
    )
    details = " ".join(filter(None, (definition.manufacturer, definition.model)))
    lines = (driver.name, details, definition.classification or "")
    text = "\n".join(" ".join(line.splitlines()) for line in lines)
    item.setText(text)
    item.setToolTip("<p>" + escape(text).replace("\n", "<br>") + "</p>")


class DriversWorkspace(QSplitter):
    """Three resizable panels sharing a single session with Crossover."""

    changed = Signal()

    def __init__(self, session: ProjectSession) -> None:
        super().__init__(Qt.Orientation.Horizontal)
        self.session = session
        self.setChildrenCollapsible(False)
        self.setHandleWidth(HANDLE_WIDTH)
        self.editor = DriverProperties(session)
        self.editor.edited.connect(self._edited)
        self.measurements = DriverMeasurements(session)
        self.measurements.changed.connect(self.changed)
        self.measurements.rejected.connect(self.editor.rejected)
        self.addWidget(self._browser())
        self.properties = QStackedWidget()
        empty = QLabel("No driver selected")
        empty.setObjectName("driverHint")
        empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.properties.addWidget(empty)
        self.properties.addWidget(self.editor)
        self.addWidget(_panel("Driver Properties", self.properties))
        self.addWidget(_panel("Measurements", self.measurements))
        self.refresh()

    def _browser(self) -> QWidget:
        browser = QWidget()
        layout = QVBoxLayout(browser)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        bar = DriverToolbar("Project Drivers toolbar")
        self.buttons: dict[str, QToolButton] = {}
        for icon, label, slot in (
            ("new", "Add Driver", self._add),
            ("duplicate", "Duplicate Driver", self._duplicate),
            ("delete", "Remove Driver", self._remove),
        ):
            if icon == "duplicate":
                bar.reserve_action()  # Edit is available only in the library.
            button = bar.add_button(label)
            button.clicked.connect(slot)
            self.buttons[icon] = button
        bar.row.addStretch()
        self.from_library = bar.add_button("Add from Library")
        self.to_library = bar.add_button("Save to Library")
        layout.addWidget(bar)
        self.list = QListWidget()
        self.list.setIconSize(QSize(36, 36))
        self.delegate = _DriverDelegate(self.list)
        self.list.setItemDelegate(self.delegate)
        self.list.setUniformItemSizes(True)
        self.list.setAccessibleName("Project Drivers")
        self.list.setFrameShape(QFrame.Shape.NoFrame)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding
        )
        self.list.itemSelectionChanged.connect(self._select)
        self.list.itemDoubleClicked.connect(self._focus_name)
        self.hint = QLabel("Use + to add a driver.")
        self.hint.setObjectName("driverHint")
        self.hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hint.setWordWrap(True)
        self.hint.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding
        )
        layout.addWidget(self.hint)
        layout.addWidget(self.list)
        self.clear_polarity = QToolButton()
        self.clear_polarity.setText("Clear unused polarity…")
        self.clear_polarity.clicked.connect(self._clear_polarity)
        layout.addWidget(self.clear_polarity)
        return browser

    def refresh(self, selected: UUID | None = None) -> None:
        """Rebuild the list after project replacement or membership changes."""
        drivers = self.session.project.drivers
        with QSignalBlocker(self.list):
            self.list.clear()
            for driver in drivers:
                item = QListWidgetItem(self.list)
                item.setData(Qt.ItemDataRole.UserRole, driver.driver_id)
                _describe(item, driver)
                if driver.driver_id == selected:
                    self.list.setCurrentItem(item)
            if drivers and self.list.currentItem() is None:
                self.list.setCurrentRow(0)
        self.hint.setVisible(not drivers)
        self.list.setVisible(bool(drivers))
        self._display()

    def _select(self) -> None:
        self.editor.finish()
        self._display()

    def _display(self) -> None:
        selected = self.list.selectedItems()
        driver = None
        if selected:
            driver = self.session.project.get_driver(
                selected[0].data(Qt.ItemDataRole.UserRole)
            )
        for icon, button in self.buttons.items():
            button.setEnabled(icon == "new" or driver is not None)
        self.to_library.setEnabled(driver is not None)
        self.editor.show_driver(driver)
        self.properties.setCurrentIndex(int(driver is not None))
        self._details(driver)

    def _details(self, driver: ProjectDriver | None) -> None:
        self.measurements.show_driver(driver)
        self.clear_polarity.setVisible(
            bool(
                driver
                and any(
                    p.driver_id == driver.driver_id
                    for v in self.session.project.crossover_versions.versions
                    for p in v.driver_polarities
                )
            )
        )

    def _clear_polarity(self) -> None:
        uid = self.editor.driver_id
        if uid is None:
            return
        buttons = QMessageBox.StandardButton
        if (
            QMessageBox.question(
                self,
                "Clear unused polarity?",
                "Remove explicit polarity entries for this driver across all "
                "versions? Reassign all its symbols first.",
                buttons.Yes | buttons.Cancel,
                buttons.Cancel,
            )
            == buttons.Yes
        ):
            try:
                self.session.clear_unused_polarities(uid)
            except ValueError as exc:
                QMessageBox.warning(self, "Polarity unchanged", str(exc))
            self.refresh(uid)

    def _edited(self) -> None:
        # A selection signal may already point at the next row during focus loss.
        driver_id = self.editor.driver_id
        if driver_id is None:
            return
        driver = self.session.project.get_driver(driver_id)
        self._details(driver)
        for row in range(self.list.count()):
            item = self.list.item(row)
            if item.data(Qt.ItemDataRole.UserRole) == driver_id:
                _describe(item, driver)
                break
        self.changed.emit()

    def _add(self) -> None:
        self.editor.finish()
        self.refresh(self.session.add_driver())
        self.changed.emit()

    def _duplicate(self) -> None:
        self.editor.finish()
        if self.editor.driver_id is not None:
            self.refresh(self.session.duplicate_driver(self.editor.driver_id))
            self.changed.emit()

    def _focus_name(self) -> None:
        self.editor.finish()
        if self.editor.driver_id is None:
            return
        name = self.editor.fields["name"]
        self.editor.ensureWidgetVisible(name)
        name.setFocus()
        name.selectAll()

    def _remove(self) -> None:
        self.editor.finish()
        driver_id = self.editor.driver_id
        if driver_id is None:
            return
        project = self.session.project
        versions = project.versions_using_driver(driver_id)
        dialog = QMessageBox(self)
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setWindowTitle("Remove Driver")
        dialog.setIcon(QMessageBox.Icon.Warning)
        chambers = project.chambers_using_driver(driver_id)
        if chambers:
            dialog.setText(
                "Unassign this driver from these enclosures before removing it."
            )
            dialog.setInformativeText("\n".join(chambers))
            dialog.exec()
            dialog.deleteLater()
            return
        if versions:
            dialog.setText("This driver is used by the following crossover versions.")
            dialog.setInformativeText(
                "\n".join(f"#{v.number}  {v.name}" for v in versions)
            )
            dialog.exec()
            dialog.deleteLater()
            return
        dialog.setText(
            f"Remove “{project.get_driver(driver_id).name}” from this project?"
        )
        dialog.setInformativeText("You can undo this deletion during this session.")
        dialog.setStandardButtons(
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel
        )
        dialog.setDefaultButton(QMessageBox.StandardButton.Cancel)
        confirmed = dialog.exec() == QMessageBox.StandardButton.Yes
        dialog.deleteLater()
        if confirmed:
            row = self.list.row(self.list.selectedItems()[0])
            self.session.remove_driver(driver_id)
            drivers = self.session.project.drivers
            self.refresh(
                drivers[min(row, len(drivers) - 1)].driver_id if drivers else None
            )
            self.changed.emit()

    def apply_theme(self, theme: Theme) -> None:
        """Apply local control colors without rebuilding the list or editor."""
        self.from_library.setIcon(symbol("library", theme))
        self.to_library.setIcon(symbol("store", theme))
        self.delegate.theme = theme
        for icon, button in self.buttons.items():
            button.setIcon(symbol(icon, theme))
        self.setStyleSheet(driver_style(theme))
        self.editor.apply_theme(theme)
        self.measurements.apply_theme(theme)


def driver_style(theme: Theme) -> str:
    return (
        theme.button_style() + f"QSplitter::handle {{background: {theme.border};}}"
        f"QSplitter::handle:hover {{background: {theme.accent_hover};}}"
        "QLabel#driverHeader {padding-left: 10px;}"
        f"QFrame#driverHeader {{background: {theme.header};"
        f"border-bottom: 1px solid {theme.border};}}"
        "QLabel#driverSection {padding: 6px 0 4px;"
        f"border-bottom: 1px solid {theme.border};}}"
        f"QLabel#driverUnit, QLabel#driverHint {{color: {theme.muted};}}"
        f"QListWidget, QLineEdit, QPlainTextEdit {{background: {theme.canvas};"
        f"border: 1px solid {theme.border};}}"
        "QLineEdit, QPlainTextEdit {padding: 2px 5px;}"
        "QLineEdit:focus, QPlainTextEdit:focus, QListWidget:focus {"
        f"border-color: {theme.accent};}}"
        "QListWidget::item {padding: 8px 6px; border-left: 3px solid transparent;}"
        f"QListWidget::item:selected {{background: {theme.hover};"
        f"color: {theme.text};"
        f"border-left-color: {theme.accent};}}"
    )
