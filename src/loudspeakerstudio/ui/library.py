"""Project-independent personal driver collection and selected draft."""

from collections import Counter
from dataclasses import replace
from functools import partial
from html import escape
from pathlib import Path
from uuid import UUID, uuid4

from PySide6.QtCore import (
    QModelIndex,
    QPersistentModelIndex,
    QSignalBlocker,
    QSize,
    QStandardPaths,
    Qt,
    Signal,
)
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QStyledItemDelegate,
    QStyleOptionViewItem,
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
from .driver_images import FILES, picture
from .driver_measurements import DriverMeasurements, tab_style
from .drivers import driver_style
from .dropdown import Dropdown
from .library_form import Form, combo, label, scrolling
from .library_plots import Comparison, Overview, title


def database_path() -> Path:
    location = QStandardPaths.writableLocation(
        QStandardPaths.StandardLocation.AppLocalDataLocation
    )
    if not location:
        raise PersistenceError(
            "library", "No local application data location available."
        )
    return Path(location) / "Driver Library" / "drivers.sqlite3"


class _Thumbnails(QStyledItemDelegate):
    """Decode only visible, pre-scaled thumbnails. Retain at most 128 icons."""

    def __init__(self, parent: QListWidget) -> None:
        super().__init__(parent)
        self.icons: dict[tuple[str, bytes | None, float], QIcon] = {}

    def initStyleOption(
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> None:
        super().initStyleOption(option, index)
        e = index.data(Qt.ItemDataRole.UserRole)
        if (
            not option.icon.isNull()
            or not isinstance(e, Entry)
            or option.widget is None
        ):
            return
        category = e.classification if e.classification in FILES else ""
        ratio = option.widget.devicePixelRatioF()
        key = category, e.thumbnail, ratio
        if key not in self.icons:
            if len(self.icons) >= 128:
                del self.icons[next(iter(self.icons))]
            self.icons[key] = QIcon(picture(category, e.thumbnail, 48, ratio))
        option.icon = self.icons[key]
        option.decorationSize = QSize(48, 48)
        option.features |= QStyleOptionViewItem.ViewItemFeature.HasDecoration


class DriverLibrary(QSplitter):
    """One explicit draft shared by the five views. No project subscription."""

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
        self.setSizes([300, 840])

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
        self.delegate = _Thumbnails(self.list)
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
        self.stack.setMinimumWidth(480)
        self.addWidget(self.stack)
        self.empty = label("", "driverHint")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setWordWrap(True)
        self.stack.addWidget(self.empty)
        detail = QWidget()
        self.stack.addWidget(detail)
        layout = QVBoxLayout(detail)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        hero = QHBoxLayout()
        hero.setContentsMargins(10, 6, 10, 6)
        layout.addLayout(hero)
        self.image = QToolButton()
        self.image.setToolTip("Enlarge image")
        self.image.setAccessibleName("Enlarge image")
        self.image.setIconSize(QSize(78, 78))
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
        self.save_button = QPushButton("Save")
        self.save_button.clicked.connect(self.save)
        hero.addWidget(self.save_button)
        self.revert = QPushButton("Discard")
        self.revert.clicked.connect(self.discard)
        hero.addWidget(self.revert)
        self.add = QPushButton("Add to Project")
        self.add.setVisible(available)
        self.add.clicked.connect(self.transfer)
        hero.addWidget(self.add)
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.tabBar().setDrawBase(False)
        self.tabs.setUsesScrollButtons(True)
        layout.addWidget(self.tabs, 1)
        self.overview = Overview()
        self.form = Form()
        self.form.setParent(detail)
        self.form.hide()
        self.form.edited.connect(self._changed)
        self.form.image_changed.connect(self._preview)
        measurements, box = scrolling()
        self.measurements = DriverMeasurements(ProjectSession(), inventory_only=True)
        self.measurements.setMinimumHeight(438)
        self.measurements.splitter.setSizes([280, 190])
        self.measurements.pages[0].mirror_label.hide()
        self.measurements.pages[0].symmetry.hide()
        box.addWidget(self.measurements, 1)
        box.addWidget(self.form.details)
        self.measurements.tabs.currentChanged.connect(self._dataset)
        self.measurements.changed.connect(self._measurements_changed)
        self.measurements.rejected.connect(self._error)
        compare, column = scrolling()
        self.compare = Comparison(self.store)
        column.addWidget(self.compare)
        column.addStretch()
        for widget, text in (
            (self.overview, "Overview"),
            (self.form.general, "General && TSP"),
            (self.form.mechanical, "Mechanical"),
            (measurements, "Measurements"),
            (compare, "Compare"),
        ):
            self.tabs.addTab(widget, text)
        self.tabs.currentChanged.connect(self._tab)

    def apply_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.setStyleSheet(driver_style(theme))
        self.tabs.setStyleSheet(tab_style(theme, 6))
        self.form.apply_theme(theme)
        self.overview.plot.apply_theme(theme)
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
        titles = Counter(e.title for e in self.entries)
        self.heading.setText(
            f"Driver Library   ·   {len(items)} of {len(self.entries)}"
        )
        with QSignalBlocker(self.list):
            self.list.clear()
            row = 0
            for i, e in enumerate(items):
                line = f"{e.classification or 'Unclassified'} · " + (
                    f"{e.nominal:g} Ω" if e.nominal is not None else "—"
                )
                name = (
                    e.title if titles[e.title] == 1 else f"{e.title} · {str(e.id)[:8]}"
                )
                item = QListWidgetItem(name.replace("\n", " ") + "\n" + line, self.list)
                item.setData(Qt.ItemDataRole.UserRole, e)
                item.setToolTip(escape(f"{e.title} · {str(e.id)[:8]}"))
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
        self.form.load(d)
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
            caption = title(d)
            detail = f"{d.classification or 'Unclassified'} · {value(d, NOMINAL)}"
            if d.specifications.diameter_m:
                detail += f" · Ø {d.specifications.diameter_m * 1000:g} mm"
            if d.specifications.depth_m:
                detail += f" · Depth {d.specifications.depth_m * 1000:g} mm"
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
        self._header()
        if not self.stack.currentIndex():
            return
        index = self.tabs.currentIndex()
        if index == 3 and not self.measured:
            driver = ProjectDriver(name=title(self.draft), definition=self.draft)
            self.measurements.session = ProjectSession(Project(drivers=(driver,)))
            self.measurements.show_driver(driver)
            self.measured = True
            self._dataset()
        if index in (0, 4):
            try:
                current = self.form.read(self.draft) if self.dirty else self.draft
            except ValueError:
                current = self.draft
                self.info.setText(self.info.text() + " · Showing last valid data.")
            if index == 0:
                self.overview.show_driver(current)
            else:
                self.compare.bind(current, self.entries)

    def _dataset(self) -> None:
        index = self.measurements.tabs.currentIndex()
        self.form.dataset(index)

    def _measurements_changed(self) -> None:
        self.draft = self.measurements.session.project.drivers[0].definition
        self._dataset()
        self._changed()

    def edit(self) -> None:
        self.tabs.setCurrentIndex(1)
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
            self.store.save(d, self.entry.revision if self.entry else None)
        except (ValueError, PersistenceError) as exc:
            self._error(str(exc))
            return False
        self.reload(d.definition_id)
        return True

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
            return True
        return choice == b.Save and self.save()

    def duplicate(self) -> None:
        d = replace(
            self.draft,
            definition_id=uuid4(),
        )
        self.append(d)

    def append(self, d: DriverDefinition) -> None:
        try:
            self.store.save(d)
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
