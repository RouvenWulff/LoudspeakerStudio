"""Exact CSV text and paged PDF previews for purchasing lists."""

from typing import TYPE_CHECKING

from PySide6.QtCore import QBuffer, QIODevice, QLocale, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtPdf import QPdfDocument
from PySide6.QtWidgets import QSpinBox

from loudspeakerstudio.application.bom import OPTIONAL, SORTS, bill

from .bom_pdf import purchasing_pdf
from .comparison import version_label
from .export_dialog import ExportDialog
from .wheel import wheel_on_focus

if TYPE_CHECKING:
    from .main_window import MainWindow


def _paper_preview(page: QImage) -> QImage:
    """Composite transparent PDF pixels on white with both Qt 6.11 and 6.12."""
    if page.isNull():
        raise ValueError("Cannot render page")
    image = QImage(page.size(), QImage.Format.Format_RGB32)
    image.fill(QColor("white"))
    with QPainter(image) as painter:
        painter.drawImage(0, 0, page)
    return image


class BillDialog(ExportDialog):
    def __init__(self, shell: "MainWindow") -> None:
        super().__init__(shell, "Export Bill of Materials", "bill")
        self.versions()
        self.speakers = wheel_on_focus(QSpinBox())
        self.speakers.setRange(1, 999999)
        self.speakers.setKeyboardTracking(False)
        raw = self.store.value(self.prefix + "count")
        count = (
            int(raw)
            if (
                type(raw) is int
                or (isinstance(raw, str) and len(raw) <= 6 and raw.isdecimal())
            )
            else 2
        )
        self.speakers.setValue(count if 1 <= count <= 999999 else 2)
        self.speakers.valueChanged.connect(lambda n: self.remember("count", n))
        self.defaults[self.speakers] = 2
        self.form.addRow("Loudspeakers", self.speakers)
        self.speakers.valueChanged.connect(self.schedule)
        self.group = self.combo(
            "Grouping",
            ("Grouped", "Individual"),
            key="group",
            ids=("grouped", "individual"),
        )
        self.sort = self.combo(
            "Sort", SORTS, key="sortOrder", ids=("type", "designation", "value")
        )
        self.drivers = self.check("Include Drivers", key="drivers")
        self.inactive = self.check(
            "Include Bypassed and Open Components", key="inactive"
        )
        self.format = self.combo(
            "Format", ("PDF", "CSV"), key="output", ids=("pdf", "csv")
        )
        self.paper = self.combo(
            "Paper", ("A4", "US Letter"), key="pageSize", ids=("a4", "letter")
        )
        self.orientation = self.combo(
            "Orientation",
            ("Portrait", "Landscape"),
            key="pageDirection",
            ids=("portrait", "landscape"),
        )
        self.brand = self.check("LoudspeakerStudio Branding", True, key="brand")
        self.boxes = self.check("Purchasing Checkboxes", True, key="boxes")
        comma = QLocale.system().decimalPoint() == ","
        self.delimiter = self.combo(
            "Delimiter",
            ("Semicolon", "Comma", "Tab"),
            0 if comma else 1,
            key="separator",
            ids=("semicolon", "comma", "tab"),
        )
        self.decimal = self.combo(
            "Decimal",
            ("Comma", "Point"),
            0 if comma else 1,
            key="decimalMark",
            ids=("comma", "point"),
        )
        self.columns = {
            column: self.check(column, True, key="columns/" + key)
            for column, key in zip(
                OPTIONAL, ("designation", "dcr", "esr", "tolerance"), strict=True
            )
        }
        self.page = wheel_on_focus(QSpinBox())
        self.page.setPrefix("Page ")
        self.page.setMinimum(1)
        self.page.valueChanged.connect(self.schedule)
        self.side.addWidget(self.page)
        self.schedule()

    def encode(self) -> bytes:
        project = self.selected()
        b = bill(
            project,
            speakers=self.speakers.value(),
            drivers=self.drivers.isChecked(),
            inactive=self.inactive.isChecked(),
            group=self.group.currentIndex() == 0,
            sort=self.sort.currentText(),
        )
        self.info.setText(
            " · ".join(filter(None, [b.summary, f"{len(b.lines)} line items", b.note]))
        )
        self.suggest(project, f"BOM_{b.speakers}x")
        pdf = self.format.currentText() == "PDF"
        self.form.setRowVisible(self.delimiter, not pdf)
        self.form.setRowVisible(self.paper, pdf)
        self.form.setRowVisible(self.boxes, pdf)
        self.form.setRowVisible(self.orientation, pdf)
        self.form.setRowVisible(self.brand, pdf)
        hidden = frozenset(
            k for k, v in self.columns.items() if not v.isChecked() and v.isEnabled()
        )
        decimal = ",."[self.decimal.currentIndex()]
        if not b.count:
            raise ValueError("No matching components · " + b.summary)
        if not pdf:
            return b.csv_bytes(hidden, ";,\t"[self.delimiter.currentIndex()], decimal)
        title = project.name + " · " + version_label(project)
        return purchasing_pdf(
            title,
            b,
            hidden,
            self.paper.currentText(),
            self.boxes.isChecked(),
            decimal,
            landscape=self.orientation.currentIndex() == 1,
            brand=self.brand.isChecked(),
            by_type=self.sort.currentIndex() == 0,
        )

    def render_preview(self) -> None:
        data = self.encode()
        csv = self.format.currentText() == "CSV"
        self.preview.setVisible(not csv)
        self.csv.setVisible(csv)
        self.page.hide()
        if csv:
            self.csv.setPlainText(data.decode("utf-8"))
            return
        buffer = QBuffer()
        buffer.setData(data)
        buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        document = QPdfDocument()
        document.load(buffer)
        try:
            if not document.pageCount():
                raise ValueError("Cannot preview PDF")
            self.page.setMaximum(document.pageCount())
            self.page.setSuffix(f" / {document.pageCount()}")
            self.page.setVisible(document.pageCount() > 1)
            index = self.page.value() - 1
            size = (
                document.pagePointSize(index)
                .toSize()
                .scaled(QSize(1600, 1300), Qt.AspectRatioMode.KeepAspectRatio)
            )
            self.preview.image = _paper_preview(document.render(index, size))
        finally:
            document.close()
