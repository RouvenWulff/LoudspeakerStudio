"""Project-independent personal driver collection and selected draft."""

from dataclasses import replace
from functools import partial
from html import escape
from pathlib import Path
from uuid import UUID, uuid4

from PySide6.QtCore import (
    QSignalBlocker,
    QSize,
    QStandardPaths,
    Qt,
    Signal,
)
from PySide6.QtGui import QIcon, QResizeEvent
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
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
from loudspeakerstudio.persistence import PersistenceError
from loudspeakerstudio.persistence.library import DRIVER, LIBRARY, Entry, Library

from .appearance import (
    HANDLE_WIDTH,
    ICON_SIZE,
    Theme,
    header_height,
    symbol,
    title_font,
)
from .driver_images import picture
from .driver_measurements import DriverMeasurements, tab_style
from .drivers import driver_style
from .dropdown import Dropdown
from .library_form import Form, combo, label, scrolling
from .library_list import Thumbnails, add_row, display_names
from .library_plots import Comparison, title


def database_path() -> Path:
    location = QStandardPaths.writableLocation(
        QStandardPaths.StandardLocation.AppLocalDataLocation
    )
    if not location:
        raise PersistenceError(
            "library", "No local application data location available."
        )
    return Path(location) / "Driver Library" / "drivers.sqlite3"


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
        self.wide_sizes: list[int] = []
        self.stacked_sizes: list[int] = []

    def reset_sizes(self) -> None:
        self.wide_sizes = [700, 860]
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
            890, 50 * self.fontMetrics().height()
        )
        if (compact, comparing) == (self.compact, self.comparing):
            return
        split = self.columns
        self.compact, self.comparing = compact, comparing
        panel = split.widget(1)
        assert panel is not None
        panel.setVisible(not comparing)
        split.setOrientation(
            Qt.Orientation.Vertical if compact else Qt.Orientation.Horizontal
        )
        split.setMinimumHeight(
            max(996, 54 * self.fontMetrics().height()) if compact else 0
        )
        if not comparing:
            split.setSizes(self.stacked_sizes if compact else self.wide_sizes)


class DriverLibrary(QSplitter):
    """One draft for properties and measurements, independent of the project."""

    requested = Signal(object)

    def __init__(
        self, store: Library, theme: Theme, *, project_available: bool = False
    ) -> None:
        super().__init__(Qt.Orientation.Horizontal)
        self.store = store
        self.setChildrenCollapsible(False)
        self.setHandleWidth(HANDLE_WIDTH)
        self.entry: Entry | None = None
        self.draft = DriverDefinition()
        self.dirty = False
        self.entries: list[Entry] = []
        self.buttons: dict[str, QToolButton] = {}
        self._collection()
        self._detail(project_available)
        self.apply_theme(theme)
        self.reload()
        self.reset_layout()

    def reset_layout(self) -> None:
        self.setSizes([440, 1560])
        self.detail.reset_sizes()

    def _collection(self) -> None:
        pane = QWidget()
        pane.setMinimumWidth(254)
        self.addWidget(pane)
        outer = QVBoxLayout(pane)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.heading = label("Driver Library", "driverHeader")
        self.heading.setFixedHeight(header_height())
        outer.addWidget(self.heading)
        row = QHBoxLayout()
        row.setContentsMargins(6, 5, 6, 5)
        row.setSpacing(2)
        outer.addLayout(row)
        for key, text, slot in (
            ("new", "New Driver", self.create_driver),
            ("rename", "Edit Driver", self.edit),
            ("duplicate", "Duplicate Driver", self.duplicate),
            ("delete", "Delete Driver", self.delete),
            ("files", "Import", None),
            ("export", "Export", None),
            ("restore", "Reload Library", self.reload_requested),
        ):
            button = QToolButton()
            button.setAccessibleName(text)
            button.setToolTip(text)
            button.setIconSize(QSize(ICON_SIZE, ICON_SIZE))
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            button.setFixedSize(
                header_height() + (8 if slot is None else 0), header_height()
            )
            self.buttons[key] = button
            row.addWidget(button)
            if slot is None:
                menu = QMenu(button)
                for whole, caption in ((False, "Driver"), (True, "Complete Library")):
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
        row.addStretch()
        filters = QVBoxLayout()
        filters.setContentsMargins(8, 0, 8, 7)
        outer.addLayout(filters)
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
        self.list = QListWidget()
        self.delegate = Thumbnails(self.list)
        self.list.setItemDelegate(self.delegate)
        self.list.setIconSize(QSize(48, 48))
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setUniformItemSizes(True)
        self.list.setAccessibleName("Library drivers")
        outer.addWidget(self.list, 1)
        self.list.currentItemChanged.connect(self._selection)
        self.list.itemDoubleClicked.connect(self.edit)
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
            pane.setMinimumWidth(410)
            self.detail.columns.addWidget(pane)
            column = QVBoxLayout(pane)
            column.setContentsMargins(0, 0, 0, 0)
            column.setSpacing(0)
            heading = label(caption, "driverHeader")
            heading.setFixedHeight(header_height())
            column.addWidget(heading)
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
        self.form.setParent(self.hero)
        self.form.hide()
        self.form.edited.connect(self._changed)
        self.form.image_changed.connect(self._preview)
        self.measurements = DriverMeasurements(ProjectSession(), library=True)
        measurements.addWidget(self.measurements, 1)
        self.measurements.pages[0].mirror_label.hide()
        self.measurements.pages[0].symmetry.hide()
        # Scroll only the inventory and details, keeping both plots in view.
        self.measurement_scroll, box = scrolling()
        box.setContentsMargins(5, 0, 5, 4)
        self.measurement_scroll.setMinimumHeight(5 * header_height() + 50)
        self.measurements.splitter.addWidget(self.measurement_scroll)
        box.addWidget(self.measurements.tabs, 1)
        box.addWidget(self.form.details)
        self.measurements.splitter.setSizes([320, 190])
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
        self.setStyleSheet(driver_style(theme))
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

    def reload(self, selected: UUID | None = None) -> None:
        try:
            entries = self.store.entries()
        except PersistenceError as exc:
            self._error(str(exc))
            return
        self.entries = entries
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
                previous = box.currentText()
                box.clear()
                box.addItems([first, *sorted(options, key=str.casefold)])
                box.setCurrentText(previous)
        # Keep the current view when the saved entry still matches it.
        if selected and not any(e.id == selected for e in self._filtered()):
            with (
                QSignalBlocker(self.search),
                QSignalBlocker(self.brand),
                QSignalBlocker(self.category),
            ):
                self.search.clear()
                self.brand.setCurrentIndex(0)
                self.category.setCurrentIndex(0)
        self._filter(selected or (self.entry.id if self.entry else None), force=True)

    def filter(self) -> None:
        self._filter(self.entry.id if self.entry else None)

    def _filtered(self) -> list[Entry]:
        text = self.search.text().strip().casefold()
        brand = self.brand.currentText() if self.brand.currentIndex() else ""
        category = self.category.currentText() if self.category.currentIndex() else ""
        return [
            e
            for e in self.entries
            if (not brand or brand == e.manufacturer)
            and (not category or category == (e.classification or "Unclassified"))
            and text in f"{e.title} {e.classification} {e.nominal or ''}".casefold()
        ]

    def _filter(self, selected: UUID | None, *, force: bool = False) -> None:
        items = self._filtered()
        idx = self.order.currentIndex()
        items.sort(
            key=lambda e: (
                (
                    e.manufacturer.casefold(),
                    e.model.casefold(),
                    e.classification.casefold(),
                    e.nominal or float("inf"),
                )[idx],
                e.title.casefold(),
            )
        )
        with QSignalBlocker(self.list):
            self.list.clear()
            row = 0
            for i, e in enumerate(items):
                add_row(self.list, e, self.names[e.id])
                if e.id == selected:
                    row = i
            self.list.setCurrentRow(row if items else -1)
        current = items[row] if items else None
        if force or (current != self.entry and not self.dirty):
            self._load(current)
        if not current:
            self.empty.setText(
                "Your library is empty. Use + to create a driver or "
                "import a driver file."
                if not self.entries
                else "No matches. Clear the search or change the filters."
            )

    def _selection(self) -> None:
        item = self.list.currentItem()
        if not item:
            return
        entry = item.data(Qt.ItemDataRole.UserRole)
        if self.dirty:
            if not self.approve():
                with QSignalBlocker(self.list):
                    self.list.setCurrentRow(
                        next(
                            (
                                i
                                for i in range(self.list.count())
                                if self.list.item(i).data(Qt.ItemDataRole.UserRole)
                                == self.entry
                            ),
                            -1,
                        )
                    )
                return
            self._filter(entry.id, force=True)
        else:
            self._load(entry)

    def _load(self, entry: Entry | None) -> None:
        try:
            d = self.store.load(entry) if entry else DriverDefinition()
        except PersistenceError as exc:
            self._error(str(exc))
            self.empty.setText(
                "Entry unavailable. Reload the library or restore a backup."
            )
            entry = None
            d = DriverDefinition()
        self.entry = entry
        self._bind(d, entry is not None)

    def _bind(self, d: DriverDefinition, show: bool) -> None:
        self.draft = d
        self.stack.setCurrentIndex(int(show))
        self._dirty(False)
        self.form.load(d, self.entry)
        self._picture()
        self.measured = False
        self._tab()

    def _dirty(self, state: bool) -> None:
        self.dirty = state
        self.save_button.setEnabled(state)
        self.revert.setEnabled(state)
        for widget in (self.brand, self.category, self.search, self.order):
            widget.setEnabled(not state)
        for key in ("duplicate", "delete", "rename"):
            self.buttons[key].setEnabled(self.entry is not None and not state)
        self.export_one.setEnabled(self.entry is not None)
        self.add.setEnabled(self.entry is not None or state)

    def _changed(self) -> None:
        self._dirty(True)
        self._header()

    def _header(self) -> None:
        try:
            d = self.form.read(self.draft) if self.dirty else self.draft
            if self.tabs.currentWidget() is not self.compare:
                self.measurements.show_sources(d)
            caption = title(d)
            detail = f"{d.classification or 'Unclassified'} · {value(d, NOMINAL)}"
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
        item = self.list.currentItem()
        if item and item.data(Qt.ItemDataRole.UserRole) == self.entry:
            # Only the unsaved draft overrides the delegate's cached thumbnail.
            item.setIcon(self.image.icon())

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
        if not self.stack.currentIndex():
            return
        if comparing:
            try:
                current = self.form.read(self.draft) if self.dirty else self.draft
            except ValueError as exc:
                self.compare.bind(
                    self.draft, self.entries, f"{exc} · Showing saved fields."
                )
            else:
                self.compare.bind(current, self.entries)
            return
        if not self.measured:
            driver = ProjectDriver(name=title(self.draft), definition=self.draft)
            self.measurements.session = ProjectSession(Project(drivers=(driver,)))
            self.measurements.show_driver(driver)
            self.measured = True
            self.form.dataset(self.measurements.tabs.currentIndex())
        self._header()

    def _dataset(self) -> None:
        index = self.measurements.tabs.currentIndex()
        self.form.dataset(index)
        self._header()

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
            self.entry = None
            self._bind(DriverDefinition(), True)
            self._changed()
            self.edit()

    def save(self) -> bool:
        try:
            d = self.form.read(self.draft)
            self.store.save(
                d,
                self.entry.revision if self.entry else None,
                pdf=self.form.sources_panel.change,
            )
        except (ValueError, PersistenceError) as exc:
            self._error(str(exc))
            return False
        self.reload(d.definition_id)
        return (
            not self.dirty
            and self.entry is not None
            and self.entry.id == d.definition_id
        )

    def confirm_discard(self) -> None:
        if not self.dirty:
            return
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
        if box.clickedButton() is discard:
            self.discard()
        box.deleteLater()

    def discard(self) -> None:
        self.reload()

    def approve(self) -> bool:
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
        d = replace(
            self.draft,
            definition_id=uuid4(),
        )
        self.append(d, source=self.entry)

    def append(self, d: DriverDefinition, *, source: Entry | None = None) -> None:
        try:
            self.store.save(d, pdf=self.store.attachment(source) if source else None)
            self.reload(d.definition_id)
        except PersistenceError as exc:
            self._error(str(exc))

    def delete(self) -> None:
        if (
            self.entry
            and QMessageBox.question(
                self,
                "Delete Driver",
                f"Delete {escape(self.entry.title)} from your library? "
                "Project copies will remain.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel,
            )
            == QMessageBox.StandardButton.Yes
        ):
            try:
                self.store.delete(self.entry)
                self.reload()
            except PersistenceError as exc:
                self._error(str(exc))

    def transfer(self) -> None:
        if self.dirty and not self.save():
            return
        if self.entry:
            self.requested.emit(self.draft)

    def exchange(self, importing: bool, whole: bool) -> None:
        if not self.approve():
            return
        what = "Library (*.lssl)" if whole else "Driver (*.lssd)"
        choose = (
            QFileDialog.getOpenFileName if importing else QFileDialog.getSaveFileName
        )
        path, _ = choose(self, ("Import " if importing else "Export ") + what, "", what)
        if not path:
            return
        try:
            if importing:
                keys = self.store.import_file(Path(path), LIBRARY if whole else DRIVER)
                self.reload(keys[0] if keys else None)
                QMessageBox.information(
                    self,
                    "Driver Library",
                    f"Added {len(keys)} drivers. Existing entries were preserved.",
                )
            else:
                suffix = ".lssl" if whole else ".lssd"
                if not path.lower().endswith(suffix):
                    path += suffix
                    if Path(path).exists():
                        raise ValueError(
                            "File already exists. Choose the exact "
                            "filename to replace it."
                        )
                if not whole and not self.entry:
                    raise ValueError("Select a saved driver.")
                self.store.export(Path(path), None if whole else self.entry)
        except (ValueError, PersistenceError) as exc:
            self._error(str(exc))
