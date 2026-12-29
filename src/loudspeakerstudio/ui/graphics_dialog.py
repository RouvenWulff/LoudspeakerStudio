"""Graphics export from a detached scene or current scientific publications."""

from concurrent.futures import Future, ThreadPoolExecutor
from typing import TYPE_CHECKING

from PySide6.QtCore import QSignalBlocker, Slot
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QLabel, QWidget

from .appearance import DARK, LIGHT
from .brace_detail import BraceDetail
from .comparison import version_label
from .diagram_layout import Kind
from .diagram_workspace import PLOTS
from .export_chart import capture
from .export_dialog import ExportDialog, SizeError, Waiting
from .export_legend import POSITIONS
from .export_results import ExportResults, Selection, choices
from .export_width import (
    DEFAULT_WIDTH,
    RATIOS,
    Dimension,
    Width,
    custom_pixels,
    parse_proportion,
    parse_width,
)
from .graphics_export import Composition, Graphic
from .measurement_plots import MeasurementDiagram
from .result_plots import SolvedDiagram
from .schematic import SchematicCanvas
from .sonogram import SonogramDiagram

if TYPE_CHECKING:
    from .main_window import MainWindow


CONTENT_IDS = ("drawing", "single", "layout")


class GraphicsDialog(ExportDialog):
    def __init__(self, shell: "MainWindow", source: QWidget | None = None) -> None:
        super().__init__(shell, "Export Graphics", "graphics")
        self.pool = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="graphic-preview"
        )
        self.owners = (shell.session.comparisons, shell.session.reference)
        self.canvas: SchematicCanvas | None = None
        self.pending = -1
        self.pending_art: Composition | None = None
        self.preview_art: Composition | None = None
        self.future: Future[QImage] | None = None
        self.finished.connect(self.stop)
        pool = self.pool
        self.destroyed.connect(lambda: pool.shutdown(wait=False))
        self.content = self.combo(
            "Content",
            ("Crossover Schematic", "Single Diagram", "Current Diagram Layout"),
            key="contentKind",
            ids=CONTENT_IDS,
        )
        self.versions()
        d = shell.diagrams
        self.visible_plots = tuple(Selection(pos, d.kinds[pos]) for pos in d.plots)
        options = choices(d)
        self.selections = [option for _, option in options]
        self.diagram = self.combo(
            "Diagram",
            [text for text, _ in options],
            key="diagramKind",
            ids=[x.kind.value for x in self.selections],
        )
        self.stock = source.stock if isinstance(source, BraceDetail) else None
        self.external: MeasurementDiagram | SolvedDiagram | None = None
        if source is not None:
            with QSignalBlocker(self.content), QSignalBlocker(self.diagram):
                if self.stock:
                    self.content.setCurrentIndex(1)
                    self.content.setEnabled(False)
                    self.content.setItemText(1, "Brace Detail")
                    self.defaults[self.content] = 1
                elif isinstance(source, (SolvedDiagram, MeasurementDiagram)):
                    self.content.setCurrentIndex(1)
                    match = next(
                        (
                            i
                            for i, choice in enumerate(self.selections)
                            if choice.visible and d.plots[choice.pos] is source
                        ),
                        None,
                    )
                    if match is not None:
                        self.diagram.setCurrentIndex(match)
                    else:
                        self.external = source
                        self.content.setEnabled(False)
                        self.diagram.clear()
                        self.diagram.addItem(
                            source.title.text()
                            if isinstance(source, MeasurementDiagram)
                            else source.selector.title.full_title
                        )
                        self.diagram.setEnabled(False)
                        self.defaults[self.content] = 1
                else:
                    self.content.setCurrentIndex(0)
        self.results = ExportResults(self, shell, self.pool)
        self.note = QLabel(
            "Temporary reference belongs to the active version. "
            "Other versions use Current sonograms."
        )
        self.note.setWordWrap(True)
        self.form.addRow(self.note)
        self.format = self.combo(
            "Format", ("PNG", "PDF"), key="output", ids=("png", "pdf")
        )
        self.pixels = Width(self.preference("pixelWidth", "Width"))
        self.form.addRow("Width", self.pixels)
        self.pixels.confirmed.connect(self.confirm_width)
        self.pixels.currentIndexChanged.connect(self.preset_width)
        self.pixels.editor.textEdited.connect(self.draft_width)
        self.ratio = self.combo("Aspect Ratio", RATIOS)
        self.custom = False
        self.height_px = Dimension()
        self.proportion = Dimension()
        self.form.addRow("Height (px)", self.height_px)
        self.form.addRow("Width : Height", self.proportion)
        for field in (self.height_px, self.proportion):
            field.textChanged.connect(self.schedule)
            field.editingFinished.connect(self.confirm_shape)
        self.ratio.currentTextChanged.connect(self.change_ratio)
        self.content.currentIndexChanged.connect(self.restore_ratio)
        self.restore_ratio()
        self.paper = self.combo(
            "Paper",
            ("A4", "A3", "US Letter"),
            key="pageSize",
            ids=("a4", "a3", "letter"),
        )
        self.orientation = self.combo(
            "Orientation",
            ("Landscape", "Portrait"),
            key="pageDirection",
            ids=("landscape", "portrait"),
        )
        self.appearance = self.combo(
            "Appearance",
            ("Light", "Dark", "Current"),
            key="ink",
            ids=("light", "dark", "current"),
        )
        self.grid = self.check("Show Schematic Grid", key="grid")
        self.values = self.check("Show Component Values", True, key="values")
        self.legend = self.check("Include Legend", True, key="legend")
        self.position = self.combo(
            "Legend Position",
            POSITIONS,
            key="placement",
            ids=("auto", "tl", "tr", "bl", "br", "below"),
        )
        self.always = self.check("Label Single System Curves", key="singleLabel")
        self.legend.toggled.connect(self._enable_placement)
        self.minimum = self.check("Show Impedance Minimum", True, key="minimum")
        self.maximum = self.check("Show Impedance Maximum", True, key="maximum")
        self.comparisons = self.check(
            "Include Comparison Versions", True, key="comparisons"
        )
        self.reference = self.check("Include Reference", True, key="reference")
        self.identify = self.check("Project Name", True, key="project")
        self.version_id = self.check("Crossover Version", True, key="versionLabel")
        self.brand = self.check("LoudspeakerStudio Branding", True, key="brand")
        self.transparent = self.check("Transparent Background", key="alpha")
        for selector in (self.content, self.version, self.diagram):
            selector.currentIndexChanged.connect(self.clear_source)
        self.schedule()

    @Slot(bool)
    def _enable_placement(self, enabled: bool) -> None:
        self.position.setEnabled(enabled)

    @property
    def shape_key(self) -> str:
        return "shape/" + CONTENT_IDS[self.content.currentIndex()] + "/"

    def restore_ratio(self) -> None:
        default = "3:2" if self.content.currentIndex() == 1 else "Automatic"
        key = self.prefix + self.shape_key
        ratio = self.store.value(key + "ratio", default)
        if ratio not in RATIOS:
            ratio = default
        with QSignalBlocker(self.ratio):
            self.ratio.setCurrentText(str(ratio))
        self.restore_dimensions()

    def change_ratio(self, ratio: str) -> None:
        self.remember(self.shape_key + "ratio", ratio)
        if ratio == "Custom" or self.custom:
            self.restore_dimensions()

    def restore_dimensions(self) -> None:
        key = self.prefix + self.shape_key
        self.custom = self.ratio.currentText() == "Custom"
        width = self.pixels.initial
        height = (width * 2 + 1) // 3
        pair = self.store.value(key + "pixels")
        if self.custom and pair is not None:
            try:
                x, _, y = str(pair).partition(":")
                width, height = custom_pixels(parse_width(x), y)
            except SizeError:
                # A damaged pair must not partially replace the confirmed width.
                width = self.pixels.initial
        try:
            w, h = parse_proportion(self.store.value(key + "paper", "3:2"))
        except SizeError:
            w, h = 3, 2
        with (
            QSignalBlocker(self.pixels),
            QSignalBlocker(self.height_px),
            QSignalBlocker(self.proportion),
        ):
            self.pixels.select_width(width)
            self.height_px.setText(str(height))
            self.proportion.setText(f"{w}:{h}")

    def shape(self, pdf: bool, width: int) -> tuple[int, int] | None:
        choice = self.ratio.currentText()
        if choice == "Automatic":
            return None
        if choice != "Custom":
            return parse_proportion(choice)
        if pdf:
            return parse_proportion(self.proportion.text())
        return custom_pixels(width, self.height_px.text())

    def save_shape(self) -> None:
        if self.ratio.currentText() != "Custom":
            return
        pdf = self.format.currentText() == "PDF"
        try:
            shape = self.shape(
                pdf, DEFAULT_WIDTH if pdf else parse_width(self.pixels.currentText())
            )
        except SizeError:
            return
        assert shape
        self.remember(
            self.shape_key + ("paper" if pdf else "pixels"), f"{shape[0]}:{shape[1]}"
        )

    def confirm_shape(self) -> None:
        # A valid pair of numbers can still leave too little room for the
        # labels. Let the preview worker check its layout before saving it.
        self.schedule()
        self.refresh()

    def clear_source(self) -> None:
        # Restore the generic choice immediately, before the next selection
        # can receive a click during the preview debounce interval.
        if not self.reference.isEnabled():
            with QSignalBlocker(self.reference):
                self.reference.setChecked(
                    self.store.value(self.prefix + "reference", True)
                    not in (False, "false")
                )
                self.reference.setEnabled(True)
        self.preview_art = None
        self.preview.image = QImage()
        self.preview.update()

    def preset_width(self, index: int) -> None:
        if index >= 0 and not self.custom:
            self.save_width()
        self.schedule()

    def draft_width(self) -> None:
        if self.ratio.currentText() == "Custom":
            self.schedule()
            return
        self.revision += 1
        self.timer.stop()
        self.export.setEnabled(False)
        self.info.setText("Confirm PNG width (400–8192 px).")

    def confirm_width(self) -> None:
        self.schedule()
        self.refresh()
        # A confirmed width belongs to the user even if a calculation has
        # yet to finish when the dialog is dismissed.
        if self.timer.isActive() and not self.custom:
            self.save_width()

    def save_width(self) -> None:
        if self.ratio.currentText() == "Custom":
            self.save_shape()
            return
        try:
            value = parse_width(self.pixels.currentText())
        except SizeError:
            return
        if value != self.pixels.initial:
            self.remember("pixelWidth", value)
            self.pixels.initial = value

    def reset(self) -> None:
        self.pixels.initial = DEFAULT_WIDTH
        super().reset()
        self.restore_ratio()

    def stop(self) -> None:
        if self.timer.isActive():
            self.save_shape()
        self.results.close()
        self.timer.stop()
        self.pool.shutdown(wait=False, cancel_futures=True)
        self.future = None
        self.pending_art = None
        self.preview_art = None

    def composition(self) -> Composition:
        mode = self.content.currentIndex()
        pdf = self.format.currentText() == "PDF"
        session = self.shell.session
        d = self.shell.diagrams
        selection = self.selections[self.diagram.currentIndex()]
        local = self.external
        plots = (
            ()
            if local or self.stock
            else (selection,)
            if mode == 1
            else self.visible_plots
            if mode and not self.stock
            else ()
        )
        if (
            self.owners[0] != session.comparisons
            or self.owners[1] is not session.reference
        ):
            raise ValueError("Comparison changed. Reopen Export.")
        if tuple(Selection(pos, d.kinds[pos]) for pos in d.plots) != self.visible_plots:
            raise ValueError("The diagram layout changed. Reopen Export.")
        project = self.selected()
        other = self.version.currentIndex() != self.active
        maps = any(
            isinstance(panel := d.plots[choice.pos], SonogramDiagram)
            and panel.mode != "Current"
            for choice in plots
            if choice.visible
        )
        # A Reference/Difference map requires the reference regardless of
        # the user's general line-overlay choice. Never persist this override.
        if mode and session.reference and (maps or other):
            with QSignalBlocker(self.reference):
                self.reference.setChecked(maps and not other)
                self.reference.setEnabled(False)
        curves = local is not None or any(
            c.kind not in (Kind.HORIZONTAL_SONOGRAM, Kind.VERTICAL_SONOGRAM)
            for c in plots
        )
        impedance = (
            local.state.impedance
            if local
            else any(c.kind == Kind.IMPEDANCE for c in plots)
        )
        comparison = local is None and any(
            uid != project.active_version.version_id for uid in session.comparisons
        )
        self.position.setEnabled(curves and self.legend.isChecked())
        self.always.setEnabled(
            self.position.isEnabled() and self.position.currentIndex() == 0
        )
        for widget, visible in (
            (self.version, local is None and not self.stock),
            (self.version_id, local is None and not self.stock),
            (self.diagram, mode == 1 and not self.stock),
            (self.note, bool(mode and other and session.reference)),
            (self.minimum, impedance),
            (self.maximum, impedance),
            (self.grid, not mode),
            (self.values, not mode),
            (self.pixels, not pdf),
            (self.height_px, not pdf and self.ratio.currentText() == "Custom"),
            (self.proportion, pdf and self.ratio.currentText() == "Custom"),
            (self.transparent, not pdf),
            (self.orientation, pdf),
            (self.paper, pdf),
            (self.legend, curves),
            (self.position, curves),
            (self.always, curves),
            (self.comparisons, curves and comparison),
            (
                self.reference,
                bool(not local and mode and session.reference and (curves or maps)),
            ),
        ):
            self.form.setRowVisible(widget, visible)
        title = []
        if self.identify.isChecked():
            title.append(project.name)
        if not self.stock and not local and self.version_id.isChecked():
            title.append(version_label(project))
        self.suggest(
            project,
            (
                "Crossover Schematic",
                "Brace Detail"
                if self.stock
                else self.diagram.currentText()
                if local
                else PLOTS[selection.kind][0],
                "Diagram Layout",
            )[mode],
        )
        theme = (LIGHT, DARK, d.theme)[self.appearance.currentIndex()]
        width = DEFAULT_WIDTH if pdf else parse_width(self.pixels.currentText())
        shape = self.shape(pdf, width)
        charts = (
            (capture(local, self.diagram.currentText(), theme, set(range(4))),)
            if local
            else self.results.charts(
                project,
                plots,
                theme,
                comparison and self.comparisons.isChecked(),
                bool(
                    not other
                    and session.reference
                    and (maps or self.reference.isChecked())
                ),
            )
            if mode and not self.stock
            else ()
        )
        if not mode:
            self.results.release()
        if not self.stock and not charts and self.canvas is None:
            self.canvas = SchematicCanvas()
            self.canvas.setParent(self)
            self.canvas.hide()
        return Composition(
            Graphic(
                theme,
                charts,
                "  ·  ".join(title),
                self.grid.isChecked(),
                self.values.isChecked(),
                self.legend.isChecked(),
                not pdf and self.transparent.isChecked(),
                width,
                self.paper.currentText(),
                self.orientation.currentIndex() == 0,
                brand=self.brand.isChecked(),
                position=self.position.currentText(),
                always=self.always.isChecked(),
                minimum=self.minimum.isChecked(),
                maximum=self.maximum.isChecked(),
                proportion=shape,
                stock=self.stock,
            ),
            project,
            self.canvas if not charts else None,
        )

    def render_preview(self) -> None:
        art = self.composition()
        pdf = self.format.currentText() == "PDF"
        if self.future and not self.future.done():
            raise Waiting
        if art.options.charts:
            if not self.future or self.pending != self.revision:
                self.pending = self.revision
                self.pending_art = art
                self.future = self.pool.submit(art.image, True, pdf)
                raise Waiting
            future, self.future = self.future, None
            assert self.pending_art is not None
            art, self.pending_art = self.pending_art, None
            image = future.result()
        else:
            self.future = None
            self.pending_art = None
            image = art.image(True, pdf)
        self.preview_art = art if art.options.charts else None
        self.preview.image = image
        self.preview.checker = art.options.transparent
        size = art.dimensions(pdf)
        if pdf:
            self.save_shape()
        else:
            self.save_width()
        text = (
            f"PDF · {self.paper.currentText()} · {self.orientation.currentText()}"
            " · printable area"
            if pdf
            else f"PNG · {size.width()} × {size.height()} px"
        )
        if art.options.transparent:
            text += " · Use a matching background for contrast."
        if any(c.raster for c in art.options.charts):
            text += " · Sonogram grid up to 1919 × 1081."
        missing = [c.title for c in art.options.charts if not c.traces and not c.raster]
        if missing:
            text += " · No visible data: " + ", ".join(missing)
        self.info.setText(text)

    def encode(self) -> bytes:
        # Validate the current session and selections before reusing the
        # exact geometry of the approved diagram preview.
        self.current()
        art = self.composition()
        if (
            self.preview_art
            and self.pending == self.revision
            and self.export.isEnabled()
        ):
            art = self.preview_art
        return art.encode(self.format.currentText() == "PDF")
