"""Project driver selection and commands within the main window."""

from collections.abc import Sequence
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


class DriverDelegate(QStyledItemDelegate):
    """Paint the same project fields with an optional wrapping enclosure summary."""

    @staticmethod
    def _lines(text: str, width: int) -> list[str]:
        lines = text.split("\n")
        if len(lines) == 4 and width < 290 and " · " in lines[3]:
            lines[3:] = lines[3].split(" · ", 1)
        return lines

    theme = DARK

    def sizeHint(
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> QSize:
        width = option.widget.width() if option.widget else option.rect.width()
        lines = self._lines(index.data() or "", width)
        return QSize(1, len(lines) * option.fontMetrics.height() + 16)

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.text = ""
        if index.data(257) is True:
            opt.state |= QStyle.StateFlag.State_Selected
            opt.state &= ~QStyle.StateFlag.State_HasFocus
        widget = opt.widget
        assert widget is not None
        widget.style().drawControl(
            QStyle.ControlElement.CE_ItemViewItem, opt, painter, widget
        )
        painter.save()
        painter.setClipRect(opt.rect)
        offset = (
            56
            if opt.features & QStyleOptionViewItem.ViewItemFeature.HasCheckIndicator
            else 48
        )
        rect = opt.rect.adjusted(offset, 8, -6, 0)
        rect.setHeight(opt.fontMetrics.height())
        for i, line in enumerate(self._lines(index.data(), widget.width())):
            font = QFont(opt.font)
            font.setBold(i == 0)
            if i and font.pointSizeF() > 0:
                font.setPointSizeF(max(1, font.pointSizeF() - 1))
            painter.setFont(font)
            painter.setPen(
                QColor(
                    self.theme.symbol_accent
                    if i >= 3
                    else self.theme.muted
                    if i == 2
                    else self.theme.text
                )
            )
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
    ratio = owner.devicePixelRatioF() if owner else 1.0
    # Retain this row's SVG icon. Replacing an identical pixmap on every
    # workspace switch also stores new scaled copies in Qt's global cache.
    icon_role = Qt.ItemDataRole.UserRole + 2
    key = (definition.classification, ratio)
    if item.data(icon_role) != key or item.icon().isNull():
        item.setIcon(QIcon(picture(definition.classification, None, 36, ratio)))
        item.setData(icon_role, key)
    details = " ".join(filter(None, (definition.manufacturer, definition.model)))
    lines = (driver.name, details, definition.classification or "")
    text = "\n".join(" ".join(line.splitlines()) for line in lines)
    item.setText(text)
    item.setToolTip("<p>" + escape(text).replace("\n", "<br>") + "</p>")


class ProjectColumn(QWidget):
    """Native list, with context-specific commands in Enclosure."""

    def __init__(self, *, designs: bool = False, physical: bool = False) -> None:
        super().__init__()
        self.layout_column = layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        title = (
            "Cabinets" if physical else "Simulations" if designs else "Project Drivers"
        )
        if designs:
            layout.addWidget(column_heading(title))
        bar = DriverToolbar(title + " toolbar")
        self.buttons: dict[str, QToolButton] = {}
        actions = [
            ("new", "Add Driver"),
            ("duplicate", "Duplicate Driver"),
            ("delete", "Remove Driver"),
        ]
        if designs:
            actions = [
                ("new", "New Simulation"),
                ("rename", "Rename"),
                ("duplicate", "Duplicate"),
                ("delete", "Delete"),
                ("cabinet", "Create Cabinet"),
            ]
        for icon, label in actions:
            if icon == "duplicate" and not designs:
                bar.reserve_action()
            button = bar.add_button(label)
            self.buttons[icon] = button
        bar.row.addStretch()
        self.from_library = bar.add_button("Add from Library")
        self.to_library = bar.add_button("Save to Library")
        if designs:
            self.from_library.hide()
            self.to_library.hide()
            self.to_library.setToolTip("Save driver data to Library")
            self.to_library.setAccessibleName(self.to_library.toolTip())
        self.toolbar = bar
        layout.addWidget(bar)

    def enable_actions(self, enabled: bool) -> None:
        for icon, button in self.buttons.items():
            button.setEnabled(icon == "new" or enabled)
        self.to_library.setEnabled(enabled)

    def apply_theme(self, theme: Theme) -> None:
        self.from_library.setIcon(symbol("library", theme))
        self.to_library.setIcon(symbol("store", theme))
        for icon, button in self.buttons.items():
            button.setIcon(symbol(icon, theme))


class ProjectDrivers(ProjectColumn):
    def __init__(self) -> None:
        super().__init__()
        layout = self.layout_column
        title = "Project Drivers"
        self.list = QListWidget()
        self.list.setIconSize(QSize(36, 36))
        self.delegate = DriverDelegate(self.list)
        self.list.setItemDelegate(self.delegate)
        self.list.setUniformItemSizes(True)
        self.list.setAccessibleName(title)
        self.list.setFrameShape(QFrame.Shape.NoFrame)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding
        )
        self.hint = QLabel("Use + to add a driver.")
        self.hint.setObjectName("driverHint")
        self.hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hint.setWordWrap(True)
        self.hint.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding
        )
        layout.addWidget(self.hint)
        layout.addWidget(self.list)

    def populate(
        self,
        drivers: Sequence[ProjectDriver],
        selected: UUID | None,
    ) -> None:
        with QSignalBlocker(self.list):
            role = Qt.ItemDataRole.UserRole
            if self.list.count() != len(drivers) or any(
                self.list.item(i).data(role) != d.driver_id
                for i, d in enumerate(drivers)
            ):
                self.list.clear()
                for driver in drivers:
                    QListWidgetItem(self.list).setData(role, driver.driver_id)
            for i, driver in enumerate(drivers):
                item = self.list.item(i)
                _describe(item, driver)
                if driver.driver_id == selected:
                    self.list.setCurrentItem(item)
            if drivers and all(d.driver_id != selected for d in drivers):
                self.list.setCurrentRow(0)
        self.hint.setVisible(not drivers)
        self.list.setVisible(bool(drivers))

        self.enable_actions(bool(self.list.selectedItems()))

    def confirm_removal(self, session: ProjectSession, driver_id: UUID) -> bool:
        project = session.project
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
            return False
        if versions:
            dialog.setText("This driver is used by the following crossover versions.")
            dialog.setInformativeText(
                "\n".join(f"#{v.number}  {v.name}" for v in versions)
            )
            dialog.exec()
            dialog.deleteLater()
            return False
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
        return confirmed and project is session.project

    def apply_theme(self, theme: Theme) -> None:
        super().apply_theme(theme)
        self.delegate.theme = theme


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
        self.browser = ProjectDrivers()
        self.buttons = self.browser.buttons
        self.list = self.browser.list
        self.hint = self.browser.hint
        self.from_library = self.browser.from_library
        self.to_library = self.browser.to_library
        self.buttons["new"].clicked.connect(self._add)
        self.buttons["duplicate"].clicked.connect(self._duplicate)
        self.buttons["delete"].clicked.connect(self._remove)
        self.list.itemSelectionChanged.connect(self._select)
        self.list.itemDoubleClicked.connect(self._focus_name)
        self.clear_polarity = QToolButton()
        self.clear_polarity.setText("Clear unused polarity…")
        self.clear_polarity.clicked.connect(self._clear_polarity)
        self.browser.layout_column.addWidget(self.clear_polarity)
        self.addWidget(self.browser)
        self.properties = QStackedWidget()
        empty = QLabel("No driver selected")
        empty.setObjectName("driverHint")
        empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.properties.addWidget(empty)
        self.properties.addWidget(self.editor)
        self.addWidget(_panel("Driver Properties", self.properties))
        self.addWidget(_panel("Measurements", self.measurements))
        self.refresh()

    def refresh(self, selected: UUID | None = None) -> None:
        self.browser.populate(self.session.project.drivers, selected)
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
        self.browser.enable_actions(driver is not None)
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
        try:
            self.refresh(self.session.add_driver())
        except ValueError as exc:
            QMessageBox.warning(self, "Add Driver", str(exc))
            return
        self.changed.emit()

    def _duplicate(self) -> None:
        self.editor.finish()
        if self.editor.driver_id is not None:
            try:
                self.refresh(self.session.duplicate_driver(self.editor.driver_id))
            except ValueError as exc:
                QMessageBox.warning(self, "Duplicate Driver", str(exc))
                return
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
        if self.browser.confirm_removal(self.session, driver_id):
            row = self.list.row(self.list.selectedItems()[0])
            self.session.remove_driver(driver_id)
            drivers = self.session.project.drivers
            self.refresh(
                drivers[min(row, len(drivers) - 1)].driver_id if drivers else None
            )
            self.changed.emit()

    def apply_theme(self, theme: Theme) -> None:
        self.browser.apply_theme(theme)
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
