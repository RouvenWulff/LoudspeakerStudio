"""Project-independent personal driver collection and selected draft."""

from dataclasses import replace
from functools import partial
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from PySide6.QtCore import (
    QEvent,
    QObject,
    QSignalBlocker,
    QSize,
    QStandardPaths,
    Qt,
    Signal,
)
from PySide6.QtGui import QIcon, QResizeEvent, QShowEvent
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.application.library_fields import NOMINAL, value, warnings
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import DriverDefinition, Project, ProjectDriver
from loudspeakerstudio.models.drivers import is_radiator
from loudspeakerstudio.models.enclosure import Role
from loudspeakerstudio.persistence import PersistenceError
from loudspeakerstudio.persistence.library import (
    DRIVER,
    Attachment,
    Entry,
    EntryKey,
    Library,
    LibraryConflict,
)

from . import library_exchange as exchange
from .appearance import (
    HANDLE_WIDTH,
    Theme,
    header_height,
    symbol,
    title_font,
)
from .driver_images import picture
from .driver_measurements import DriverMeasurements, tab_style
from .driver_toolbar import DriverToolbar, column_heading
from .drivers import driver_style
from .dropdown import Dropdown
from .library_form import Form, combo, label
from .library_list import DriverList, Thumbnails, display_names
from .library_plots import Comparison, title
from .workspace_sizes import DriverColumns

if TYPE_CHECKING:
    from loudspeakerstudio.persistence.datasheets import Datasheet


def database_path() -> Path:
    location = QStandardPaths.writableLocation(
        QStandardPaths.StandardLocation.AppLocalDataLocation
    )
    if not location:
        raise PersistenceError(
            "library", "No local application data location available."
        )
    return Path(location) / "Driver Library" / "drivers.sqlite3"


class MeasurementDetailsScroll(QScrollArea):
    """Let details take their natural height or scroll below the shared inventory."""

    def __init__(self, details: QWidget) -> None:
        super().__init__()
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setWidgetResizable(True)
        self.setMinimumHeight(header_height())
        self.setWidget(details)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.LayoutRequest and watched is self.widget():
            self.updateGeometry()
        return super().eventFilter(watched, event)

    def sizeHint(self) -> QSize:
        details = self.widget()
        return details.sizeHint() if details else super().sizeHint()


class DetailArea(QScrollArea):
    """Keep both editors alive when the list leaves too little room for columns."""

    def __init__(self) -> None:
        super().__init__()
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.columns = QSplitter()
        self.columns.setChildrenCollapsible(False)
        self.columns.setHandleWidth(HANDLE_WIDTH)
        self.setWidget(self.columns)
        self.compact = False
        self.comparing = False
        self.columns.splitterMoved.connect(self._remember)
        self.reset_sizes()

    def reset_sizes(self) -> None:
        self.wide_sizes = [700, 900]
        self.stacked_sizes = [430, 560]
        if not self.comparing:
            self.columns.setSizes(
                self.stacked_sizes if self.compact else self.wide_sizes
            )

    def _remember(self) -> None:
        if self.compact:
            self.stacked_sizes = self.columns.sizes()
        else:
            self.wide_sizes = self.columns.sizes()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.arrange(self.comparing)

    def arrange(self, comparing: bool) -> None:
        compact = not comparing and self.width() < max(
            2 * DriverColumns.PANEL_MIN + HANDLE_WIDTH, 46 * self.fontMetrics().height()
        )
        if (compact, comparing) == (self.compact, self.comparing) and (
            not compact or self.stacked_sizes[1] == self.viewport().height()
        ):
            return
        split = self.columns
        self.compact, self.comparing = compact, comparing
        panel = split.widget(1)
        assert panel is not None
        panel.setVisible(not comparing)
        split.setOrientation(
            Qt.Orientation.Vertical if compact else Qt.Orientation.Horizontal
        )
        # At the bottom of the compact view the measurement panel occupies
        # the same viewport as Project Drivers, including its heading.
        if compact:
            height = self.viewport().height()
            panel.setMinimumHeight(height)
            properties = split.widget(0)
            assert properties
            top = max(self.stacked_sizes[0], properties.minimumSizeHint().height())
            self.stacked_sizes = [top, height]
            split.setMinimumHeight(top + split.handleWidth() + height)
        else:
            panel.setMinimumHeight(0)
            split.setMinimumHeight(0)
        if not comparing:
            split.setSizes(self.stacked_sizes if compact else self.wide_sizes)


class DriverLibrary(QSplitter):
    """One draft for properties and measurements, independent of the project."""

    requested = Signal(object)

    def __init__(
        self,
        store: Library,
        theme: Theme,
        *,
        project_available: bool = False,
        columns: DriverColumns | None = None,
    ) -> None:
        super().__init__(Qt.Orientation.Horizontal)
        self.store = store
        self.columns = columns
        self.setChildrenCollapsible(False)
        self.setHandleWidth(HANDLE_WIDTH)
        self.busy = False
        self._order = -1
        self.entry: Entry | None = None
        self.original_pdf: Datasheet | None = None
        self.previous: UUID | None = None
        self.draft = DriverDefinition()
        self.dirty = False
        self.entries: list[Entry] = []
        self._role: Role | None = None
        self._candidates: list[Entry] = []
        self._saved_filters: tuple[str, str, str, UUID | None] = ("", "", "", None)
        self.buttons: dict[str, QToolButton] = {}
        self._collection()
        self._detail(project_available)
        self.apply_theme(theme)
        self.reload()
        self.setSizes([400, 1600])
        self.splitterMoved.connect(self._remember_widths)
        self.detail.columns.splitterMoved.connect(self._remember_widths)

    def reset_layout(self) -> None:
        self.detail.reset_sizes()
        if self.columns:
            self.columns.reset()
            self._restore_widths()
        else:
            self.setSizes([400, 1600])

    def _remember_widths(self) -> None:
        if not self.columns or self.detail.compact or self.detail.comparing:
            return
        left, remaining = self.sizes()
        if remaining < 2 * DriverColumns.PANEL_MIN + self.handleWidth():
            return
        if self.stack.currentIndex():
            middle, right = self.detail.columns.sizes()
        else:
            # The genuine empty library still has a resizable list.
            _, a, b = self.columns.widths(self.width())
            span = remaining - self.handleWidth()
            middle = round(span * a / (a + b))
            right = span - middle
        self.detail.wide_sizes = [middle, right]
        self.columns.remember((left, middle, right))

    def _restore_widths(self) -> None:
        if not self.columns or self.width() < self.minimumSizeHint().width():
            return
        left, middle, right = self.columns.widths(self.width())
        outer = [left, middle + right + self.handleWidth()]
        if outer != self.sizes():
            self.setSizes(outer)
        detail = self.detail
        detail.wide_sizes = [middle, right]
        if (
            not detail.compact
            and not detail.comparing
            and detail.columns.sizes() != detail.wide_sizes
        ):
            detail.columns.setSizes(detail.wide_sizes)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if event.size().width() != event.oldSize().width():
            self._restore_widths()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        self._restore_widths()

    def _collection(self) -> None:
        pane = QWidget()
        pane.setMinimumWidth(DriverToolbar.library_width())
        self.addWidget(pane)
        outer = QVBoxLayout(pane)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        toolbar = DriverToolbar("Driver Library toolbar")
        outer.addWidget(toolbar)
        for key, text, slot in (
            ("new", "New Driver", self.create_driver),
            ("rename", "Edit Driver", self.edit),
            ("duplicate", "Duplicate Driver", self.duplicate),
            ("delete", "Delete Driver", self.delete),
            ("files", "Import", None),
            ("export", "Export", None),
            ("restore", "Reload Library", self.reload_requested),
        ):
            button = toolbar.add_button(text, menu=slot is None)
            self.buttons[key] = button
            if slot is None:
                menu = QMenu(button)
                for whole, caption in ((False, "Driver"), (True, "Library")):
                    action = menu.addAction(f"{text} {caption}…")
                    action.triggered.connect(
                        partial(self.exchange, key == "files", whole)
                    )
                    if key == "export" and not whole:
                        self.export_one = action
                button.setMenu(menu)
                button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
            else:
                button.clicked.connect(slot)
        toolbar.row.addStretch()
        filters = QVBoxLayout()
        filters.setContentsMargins(8, 5, 8, 7)
        outer.addLayout(filters)
        self.section = label("", "driverSection")
        self.section.setWordWrap(True)
        self.section.hide()
        filters.addWidget(self.section)
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText("Search manufacturer or model…")
        self.search.setAccessibleName("Search drivers")
        self.search.setMinimumHeight(header_height())
        filters.addWidget(self.search)
        pair = QHBoxLayout()
        filters.addLayout(pair)
        self.brand = combo("Manufacturer", [])
        self.category = combo("Classification filter", [])
        pair.addWidget(self.brand)
        pair.addWidget(self.category)
        self.order = combo(
            "Sort drivers",
            [
                "Manufacturer first",
                "Model first",
                "Classification first",
                "Nominal impedance",
            ],
        )
        filters.addWidget(self.order)
        self.list = DriverList()
        self.delegate = Thumbnails(self.list)
        self.list.setItemDelegate(self.delegate)
        self.list.setIconSize(QSize(48, 48))
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setUniformItemSizes(True)
        self.list.setAccessibleName("Library drivers")
        self.no_matches = label("No drivers found.", "driverHint")
        self.no_matches.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.no_matches.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        message = QVBoxLayout(self.list.viewport())
        message.addWidget(self.no_matches, 0, Qt.AlignmentFlag.AlignTop)
        message.addStretch()
        outer.addWidget(self.list, 1)
        self.list.selected.connect(self._selection)
        self.list.doubleClicked.connect(self.edit)
        self.search.textChanged.connect(self.filter)
        for box in (self.brand, self.category, self.order):
            box.currentIndexChanged.connect(self.filter)

    def _detail(self, available: bool) -> None:
        self.stack = QStackedWidget()
        self.stack.setMinimumWidth(440)
        self.addWidget(self.stack)
        self.empty = label("", "driverHint")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setWordWrap(True)
        self.stack.addWidget(self.empty)
        self.detail = DetailArea()
        self.stack.addWidget(self.detail)

        def panel(caption: str) -> QVBoxLayout:
            pane = QWidget()
            pane.setMinimumWidth(DriverColumns.PANEL_MIN)
            self.detail.columns.addWidget(pane)
            column = QVBoxLayout(pane)
            column.setContentsMargins(0, 0, 0, 0)
            column.setSpacing(0)
            column.addWidget(column_heading(caption))
            return column

        layout = panel("Driver Properties")
        measurements = panel("Measurements")
        self.hero = QWidget()
        layout.addWidget(self.hero)
        identity = QVBoxLayout(self.hero)
        identity.setContentsMargins(8, 4, 8, 4)
        identity.setSpacing(2)
        hero = QHBoxLayout()
        identity.addLayout(hero)
        self.image = QToolButton()
        self.image.setToolTip("Enlarge image")
        self.image.setAccessibleName("Enlarge image")
        self.image.setIconSize(QSize(58, 58))
        self.image.clicked.connect(self.enlarge)
        hero.addWidget(self.image)
        names = QVBoxLayout()
        hero.addLayout(names, 1)
        self.name = label()
        self.name.setFont(title_font())
        self.info = label("", "driverUnit")
        for item in (self.name, self.info):
            item.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            item.setWordWrap(True)
            names.addWidget(item)
        self.info.setFixedHeight(self.info.fontMetrics().lineSpacing() * 2 + 4)
        actions = QHBoxLayout()
        identity.addLayout(actions)
        self.save_button = QPushButton("Save")
        self.save_button.clicked.connect(self.save)
        actions.addWidget(self.save_button)
        self.revert = QPushButton("Discard")
        self.revert.clicked.connect(self.confirm_discard)
        actions.addWidget(self.revert)
        actions.addStretch()
        self.add = QPushButton("Add to Project")
        self.add.setVisible(available)
        self.add.clicked.connect(self.transfer)
        actions.addWidget(self.add)
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.tabBar().setDrawBase(False)
        self.tabs.setUsesScrollButtons(True)
        layout.addWidget(self.tabs, 1)
        self.form = Form(self.store)
        self.form.sources_panel.conflict.connect(self._conflict)
        self.form.setParent(self.hero)
        self.form.hide()
        self.form.edited.connect(self._changed)
        self.form.image_changed.connect(self._preview)
        self.measurements = DriverMeasurements(ProjectSession(), library=True)
        measurements.addWidget(self.measurements, 1)
        self.measurements.pages[0].mirror_label.hide()
        self.measurements.pages[0].symmetry.hide()
        # Match the project inventory edge to edge. Only the library-specific
        # details may consume space for their own margins and scroll bar.
        lower = QWidget()
        lower.setMinimumHeight(5 * header_height() + 16)
        box = QVBoxLayout(lower)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        self.measurements.splitter.addWidget(lower)
        box.addWidget(self.measurements.tabs, 1)
        self.form.details.setContentsMargins(5, 6, 5, 4)
        self.measurement_scroll = MeasurementDetailsScroll(self.form.details)
        box.addWidget(self.measurement_scroll)
        self.measurements.splitter.setSizes([700, 300])
        self.measurements.tabs.currentChanged.connect(self._dataset)
        self.measurements.changed.connect(self._measurements_changed)
        self.measurements.rejected.connect(self._error)
        self.compare = Comparison(self.store)
        for widget, text in (
            (self.form.general, "General && TSP"),
            (self.form.mechanical, "Mechanical"),
            (self.compare, "Compare"),
        ):
            self.tabs.addTab(widget, text)
        self.tabs.currentChanged.connect(self._tab)

    def apply_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.setStyleSheet(driver_style(theme).replace("QListWidget", "QListView"))
        self.tabs.setStyleSheet(tab_style(theme, 6))
        self.form.apply_theme(theme)
        self.measurements.apply_theme(theme)
        self.compare.apply_theme(theme)
        for box in self.findChildren(Dropdown):
            box.apply_theme(theme)
        for key, button in self.buttons.items():
            button.setIcon(symbol(key, theme))

    def _error(self, message: str) -> None:
        QMessageBox.warning(self, "Driver Library", message)

    def reload_requested(self) -> None:
        if self.approve():
            self.reload()

    def reload(
        self,
        selected: UUID | None = None,
        *,
        expected: EntryKey | None = None,
        keep_draft: bool = False,
    ) -> None:
        selected = selected or (self.entry.id if self.entry else None)
        try:
            invalid: list[int] = []
            entries = self.store.entries(
                self.entries if expected else None, invalid_rows=invalid
            )
            current = next((e for e in entries if e.id == selected), None)
            # Never fall back to another row during recovery or after a save.
            if expected and (not current or current.key != expected):
                raise LibraryConflict()
            snapshot = (
                self.store.record(current) if current and not keep_draft else None
            )
        except PersistenceError as exc:
            self._error(str(exc))
            return
        if invalid:
            rows = ", ".join(map(str, invalid[:5])) + ("…" if len(invalid) > 5 else "")
            self._error(
                f"Skipped {len(invalid)} damaged entries (rows {rows}). "
                "The original library is unchanged. Check your backup."
            )
        self.entries = entries
        self._filters()
        available = self._rows() or self._candidates
        if keep_draft:
            self._select_displayed()
            return
        if (
            current
            and snapshot
            and (expected is not None or self._eligible(current.classification))
        ):
            self._show_record(current, *snapshot)
        else:
            self._load(available[0] if available else None)
        self._select_displayed()

    def _eligible(self, classification: str | None) -> bool:
        return (
            self._role is None or Role.for_classification(classification) == self._role
        )

    def set_assignment_role(self, role: Role | None, chamber: str = "") -> None:
        """Scope only selection. Keep the complete inventory for saves and exchange."""
        if self._role == role:
            return
        selected = self.entry.id if self.entry else None
        if role is not None:
            self._saved_filters = (
                self.search.text(),
                self.brand.currentText(),
                self.category.currentText(),
                selected,
            )
            search, brand, category = "", "", ""
            section = "Drivers" if role == Role.DRIVER else "Passive Radiators"
            self.section.setText(f"{chamber} · {section}")
            self.tabs.setCurrentIndex(0)
        else:
            search, brand, category, selected = self._saved_filters
        self._role = role
        self.section.setVisible(role is not None)
        self.add.setText("Add to Enclosure" if role else "Add to Project")
        with QSignalBlocker(self.search):
            self.search.setText(search)
        self._filters(brand, category)
        available = self._rows()
        target = next((e for e in self._candidates if e.id == selected), None)
        if target is None and available:
            target = available[0]
        if target != self.entry:
            self._load(target)
        self._select_displayed()

    def _filters(self, brand: str | None = None, category: str | None = None) -> None:
        entries = self._candidates = [
            e for e in self.entries if self._eligible(e.classification)
        ]
        if self._role is not None and entries:
            self.empty.setText("No matching chassis. Adjust the search or filters.")
        elif self._role is not None:
            kind = (
                "passive radiators"
                if self._role == Role.RADIATOR
                else "electrical drivers"
            )
            self.empty.setText(
                f"No {kind} in the library. Create or import a matching chassis."
            )
        else:
            self.empty.setText(
                "Your library is empty. Use + to create a driver or "
                "import a driver file."
            )
        self._order = -1
        self.names = display_names(entries)
        self.delegate.icons.clear()
        for box, first, options in (
            (
                self.brand,
                "All brands",
                {e.manufacturer for e in entries if e.manufacturer},
            ),
            (
                self.category,
                "All categories",
                {e.classification or "Unclassified" for e in entries},
            ),
        ):
            with QSignalBlocker(box):
                initial = brand if box is self.brand else category
                previous = box.currentText() if initial is None else initial
                box.clear()
                box.addItems([first, *sorted(options, key=str.casefold)])
                box.setCurrentText(previous)

    def filter(self) -> None:
        available = self._rows()
        if (
            self._role
            and not self.dirty
            and (not self.entry or self.entry.id not in self.rows)
        ):
            self._load(available[0] if available else None)
        self._select_displayed()

    def _select_displayed(self) -> None:
        with QSignalBlocker(self.list):
            row = self.rows.get(self.entry.id, -1) if self.entry else -1
            self.list.setCurrentRow(row)
            if row >= 0 and self.dirty:
                self.list.rows.show_preview(row, self.image.icon())
        # List commands must never look as though they affect another match.
        for key in ("duplicate", "delete", "rename"):
            self.buttons[key].setEnabled(row >= 0 and not self.dirty)
        self.export_one.setEnabled(row >= 0)
        if self._role:
            self.add.setEnabled(
                (row >= 0 or self.dirty)
                and self._eligible(self.form.category.currentText())
            )

    def _rows(self) -> list[Entry]:
        text = self.search.text().strip().casefold()
        brand = self.brand.currentText() if self.brand.currentIndex() else ""
        category = self.category.currentText() if self.category.currentIndex() else ""
        idx = self.order.currentIndex()
        if idx != self._order:
            ordered = sorted(
                self._candidates,
                key=lambda e: (
                    (
                        e.manufacturer.casefold(),
                        e.model.casefold(),
                        e.classification.casefold(),
                        e.nominal or float("inf"),
                    )[idx],
                    e.title.casefold(),
                ),
            )
            self._ordered = [
                (e, f"{e.title} {e.classification} {e.nominal or ''}".casefold())
                for e in ordered
            ]
            self._order = idx
        items = [
            e
            for e, term in self._ordered
            if (not brand or brand == e.manufacturer)
            and (not category or category == (e.classification or "Unclassified"))
            and text in term
        ]
        with QSignalBlocker(self.list):
            self.rows = {e.id: i for i, e in enumerate(items)}
            self.list.rows.reset_rows(items, self.names)
        empty = bool(self._candidates) and not items
        self.no_matches.setVisible(empty)
        return items

    def _selection(self) -> None:
        selection = self.list.selectedIndexes()
        if not selection:
            return
        entry = selection[0].data(Qt.ItemDataRole.UserRole)
        if entry == self.entry:
            return
        if self.dirty:
            if not self.approve():
                self._select_displayed()
                return
            # Save or discard may have replaced the index and its list items.
            entry = next((e for e in self.entries if e.id == entry.id), None)
            if not entry:
                return
        self._load(entry)
        self._select_displayed()

    def _load(self, entry: Entry | None) -> None:
        try:
            d, pdf = self.store.record(entry) if entry else (DriverDefinition(), None)
        except LibraryConflict:
            self._conflict(entry)
            return
        except PersistenceError as exc:
            self._error(str(exc))
            return
        self._show_record(entry, d, pdf)

    def _show_record(
        self, entry: Entry | None, d: DriverDefinition, pdf: "Datasheet | None"
    ) -> None:
        self.entry = entry
        self.original_pdf = pdf
        self.previous = None
        self._bind(d, entry is not None)

    def _bind(self, d: DriverDefinition, show: bool) -> None:
        self.draft = d
        self.stack.setCurrentIndex(int(show))
        self._dirty(False)
        self.export_one.setEnabled(self.entry is not None)
        self.form.load(d, self.entry)
        self._picture()
        self.measured = False
        self._tab()

    def _dirty(self, state: bool) -> None:
        self.dirty = state
        self.save_button.setEnabled(state)
        self.revert.setEnabled(state)
        if state:
            for key in ("duplicate", "delete", "rename"):
                self.buttons[key].setEnabled(False)
        classification = (
            self.form.category.currentText() if state else self.draft.classification
        )
        self.add.setEnabled(
            (self.entry is not None or state) and self._eligible(classification)
        )

    def _changed(self) -> None:
        self._dirty(True)
        self._header()

    def _header(self) -> None:
        category = self.form.category.currentText()
        if (
            self.measured
            and is_radiator(category) != self.measurements.splitter.isHidden()
        ):
            # A draft can cross the role boundary before it is saved. Bind
            # the inventory to the current draft, retaining the recordings.
            self._bind_measurements(replace(self.draft, classification=category))
        try:
            d = self.form.read(self.draft) if self.dirty else self.draft
            caption = title(d)
            detail = d.classification or "Unclassified"
            if not d.passive:
                detail += f" · {value(d, NOMINAL)}"
            if d.specifications.diameter_m:
                detail += f" · Ø {d.specifications.diameter_m * 1000:g} mm"
            if d.specifications.depth_m:
                detail += f" · Mounting depth {d.specifications.depth_m * 1000:g} mm"
            if notice := warnings(d):
                detail += "\n" + notice
        except ValueError as exc:
            caption = title(self.draft)
            detail = str(exc)
        self.name.setToolTip(escape(caption))
        self.name.setText(
            self.name.fontMetrics().elidedText(
                caption, Qt.TextElideMode.ElideRight, 350
            )
            + (" *" if self.dirty else "")
        )
        self.info.setText(detail)
        self.info.setToolTip(escape(detail))

    def _picture(self) -> None:
        self.image.setIcon(
            QIcon(
                picture(
                    self.form.category.currentText(),
                    self.form.photo,
                    78,
                    self.devicePixelRatioF(),
                )
            )
        )

    def _preview(self) -> None:
        self._picture()
        item = self.list.currentIndex()
        if item.isValid() and item.data(Qt.ItemDataRole.UserRole) == self.entry:
            self.list.rows.show_preview(item.row(), self.image.icon())

    def enlarge(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle("Driver image")
        view = QLabel()
        view.setPixmap(
            picture(
                self.form.category.currentText(),
                self.form.photo,
                480,
                self.devicePixelRatioF(),
            )
        )
        QVBoxLayout(dialog).addWidget(view)
        dialog.exec()
        dialog.deleteLater()

    def _tab(self) -> None:
        comparing = self.tabs.currentWidget() is self.compare
        self.detail.arrange(comparing)
        self.hero.setVisible(not comparing)
        self.handle(1).setEnabled(not comparing)
        if not self.stack.currentIndex():
            return
        if comparing:
            try:
                current = self.form.read(self.draft) if self.dirty else self.draft
            except ValueError as exc:
                self.compare.bind(
                    self.draft, self._candidates, f"{exc} · Showing saved fields."
                )
            else:
                self.compare.bind(current, self._candidates)
            return
        if not self.measured:
            self._bind_measurements(self.draft)
        self._header()

    def _bind_measurements(self, definition: DriverDefinition) -> None:
        driver = ProjectDriver(name=title(definition), definition=definition)
        self.measurements.session = ProjectSession(Project(drivers=(driver,)))
        self.measurements.show_driver(driver)
        self.measured = True
        self.form.dataset(self.measurements.tabs.currentIndex())

    def _dataset(self) -> None:
        index = self.measurements.tabs.currentIndex()
        self.form.dataset(index)

    def _measurements_changed(self) -> None:
        self.draft = self.measurements.session.project.drivers[0].definition
        self.form.dataset(self.measurements.tabs.currentIndex())
        self._changed()

    def edit(self) -> None:
        self.tabs.setCurrentIndex(0)
        self.form.general.verticalScrollBar().setValue(0)
        self.form.lines["manufacturer"].setFocus()

    def create_driver(self) -> None:
        if self.approve():
            with QSignalBlocker(self.list):
                self.list.setCurrentRow(-1)
            self.previous = self.entry.id if self.entry else None
            self.entry = None
            self.original_pdf = None
            self._bind(DriverDefinition(), True)
            self._changed()
            self.edit()

    def save(self) -> bool:
        return self._save(new=False)

    def _save(self, *, new: bool) -> bool:
        try:
            d = self.form.read(self.draft)
            pdf = self.form.sources_panel.change
            if new:
                d = replace(d, definition_id=uuid4())
                if pdf is Attachment.KEEP:
                    pdf = self.original_pdf
            key = self.store.save(d, None if new else self.entry, pdf=pdf)
        except LibraryConflict:
            return self._conflict()
        except (ValueError, PersistenceError) as exc:
            self._error(str(exc))
            return False
        self.reload(d.definition_id, expected=key)
        return not self.dirty and self.entry is not None and self.entry.key == key

    def _conflict(self, target: Entry | None = None) -> bool:
        stale = target or self.entry
        if stale is None:
            return False
        try:
            current = next((e for e in self.store.entries() if e.id == stale.id), None)
        except PersistenceError as exc:
            self._error(str(exc))
            return False
        reason = "changed or replaced" if current else "deleted"
        box = QMessageBox(
            QMessageBox.Icon.Warning,
            "Driver Library",
            f"This driver has been {reason} by another instance of LoudspeakerStudio.",
            QMessageBox.StandardButton.Cancel,
            self,
        )
        role = QMessageBox.ButtonRole
        reload = box.addButton("Reload Driver", role.ActionRole) if current else None
        copy = None
        if self.dirty:
            box.setInformativeText("Your changes have not been saved.")
            copy = box.addButton("Save as New Driver", role.AcceptRole)
        box.setDefaultButton(QMessageBox.StandardButton.Cancel)
        box.setEscapeButton(QMessageBox.StandardButton.Cancel)
        box.exec()
        choice = box.clickedButton()
        box.deleteLater()
        if copy and choice is copy:
            return self._save(new=True)
        if current and choice is reload and self._allow_discard():
            self.reload(current.id, expected=current.key)
        # Stop any pending navigation or transfer after Cancel or Reload.
        return False

    def confirm_discard(self) -> None:
        if self.dirty and self._allow_discard():
            self.discard()

    def _allow_discard(self) -> bool:
        if not self.dirty:
            return True
        box = QMessageBox(
            QMessageBox.Icon.Warning,
            "Discard changes?",
            "All unsaved changes to this driver will be lost.\n"
            "This action cannot be undone.",
            QMessageBox.StandardButton.Cancel,
            self,
        )
        # macOS omits the window title on native message boxes.
        if not box.windowTitle():
            box.setInformativeText(box.text())
            box.setText("Discard changes?")
        discard = box.addButton(
            "Discard Changes", QMessageBox.ButtonRole.DestructiveRole
        )
        box.setDefaultButton(QMessageBox.StandardButton.Cancel)
        box.setEscapeButton(QMessageBox.StandardButton.Cancel)
        box.exec()
        confirmed = box.clickedButton() is discard
        box.deleteLater()
        return confirmed

    def discard(self) -> None:
        self.reload(self.previous)

    def approve(self) -> bool:
        if self.busy:
            return False
        if not self.dirty:
            return True
        b = QMessageBox.StandardButton
        choice = QMessageBox.question(
            self,
            "Driver Library",
            "Save changes to this library driver?",
            b.Save | b.Discard | b.Cancel,
            b.Save,
        )
        if choice == b.Discard:
            self.discard()
            return not self.dirty
        return choice == b.Save and self.save()

    def duplicate(self) -> None:
        if self.dirty or not self.entry or self.entry.id not in self.rows:
            return
        try:
            self.reload(self.store.duplicate(self.entry))
        except LibraryConflict:
            self._conflict()
        except PersistenceError as exc:
            self._error(str(exc))

    def append(self, d: DriverDefinition) -> None:
        try:
            self.store.save(d, pdf=None)
            self.reload(d.definition_id)
        except PersistenceError as exc:
            self._error(str(exc))

    def delete(self) -> None:
        if (
            self.entry
            and not self.dirty
            and self.entry.id in self.rows
            and QMessageBox.question(
                self,
                "Delete Driver",
                f"Delete {escape(self.names[self.entry.id])} from your library? "
                "Project copies will remain.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel,
            )
            == QMessageBox.StandardButton.Yes
        ):
            try:
                self.store.delete(self.entry)
                self.reload()
            except LibraryConflict:
                self._conflict()
            except PersistenceError as exc:
                self._error(str(exc))

    def transfer(self) -> None:
        if self._role and not self.add.isEnabled():
            return
        if self.dirty and not self.save():
            return
        if self.entry and self._eligible(self.draft.classification):
            self.requested.emit(self.draft)

    def _import_library(self, path: Path) -> None:
        # A concurrent edit can keep the count unchanged while the file is checked.
        displayed = frozenset(e.key for e in self.entries)
        with TemporaryDirectory(dir=self.store.path.parent) as folder:
            staged = exchange.run(
                self, lambda report: self.store.stage(path, Path(folder), report)
            )
            existing = self.store.inventory()
            incoming = len(staged.inventory())
            mode = exchange.ImportMode(self, len(existing), incoming)
            accepted = mode.exec()
            replacing = mode.replace.isChecked()
            mode.deleteLater()
            if not accepted:
                return
            if replacing and existing != displayed:
                raise PersistenceError(
                    "conflict",
                    "The library changed. Reload and review it before replacing.",
                )
            if replacing and not exchange.confirm_replace(
                self, len(existing), incoming, self.dirty
            ):
                return
            keys = exchange.run(
                self,
                lambda report: self.store.apply_library(
                    staged,
                    replace_existing=existing if replacing else None,
                    progress=report,
                ),
            )
        self.reload(keys[0] if keys else None, keep_draft=self.dirty and not replacing)
        message = (
            f"Restored {len(keys):,} drivers.\nBackup: {self.store.last_backup}"
            if replacing
            else f"Added {len(keys):,} drivers. Existing entries were preserved."
        )
        QMessageBox.information(self, "Driver Library", message)

    def exchange(
        self, importing: bool, whole: bool, *, selected: Path | None = None
    ) -> None:
        if self.busy:
            return
        what = "Library (*.lssl)" if whole else "Driver (*.lssd)"
        choose = (
            QFileDialog.getOpenFileName if importing else QFileDialog.getSaveFileName
        )
        if importing and selected is not None:
            path = str(selected)
        else:
            path, _ = choose(
                self, ("Import " if importing else "Export ") + what, "", what
            )
        if not path:
            return
        prior_backup = self.store.last_backup
        try:
            if not whole and not self.approve():
                return
            self.busy = True
            if importing:
                if whole:
                    self._import_library(Path(path))
                else:
                    keys = self.store.import_file(Path(path), DRIVER)
                    self.reload(keys[0])
                    QMessageBox.information(
                        self,
                        "Driver Library",
                        "Added one driver. Existing entries were preserved.",
                    )
                return
            suffix = ".lssl" if whole else ".lssd"
            if not path.lower().endswith(suffix):
                path += suffix
                if Path(path).exists():
                    raise ValueError(
                        "File already exists. Choose the exact filename to replace it."
                    )
            if whole:
                b = QMessageBox.StandardButton
                if (
                    self.dirty
                    and QMessageBox.question(
                        self,
                        "Export Library",
                        "Export saved entries only? Your unsaved edits will stay open.",
                        b.Yes | b.Cancel,
                        b.Cancel,
                    )
                    != b.Yes
                ):
                    return
                exchange.run(
                    self, lambda report: self.store.export(Path(path), progress=report)
                )
            elif self.entry:
                self.store.export(Path(path), self.entry)
            else:
                raise ValueError("Select a saved driver.")
        except exchange.Cancelled:
            return
        except LibraryConflict:
            self._conflict()
        except (ValueError, PersistenceError, OSError) as exc:
            message = str(exc)
            if self.store.last_backup != prior_backup:
                message += f"\nRecovery backup: {self.store.last_backup}"
            self._error(message)
        finally:
            self.busy = False
