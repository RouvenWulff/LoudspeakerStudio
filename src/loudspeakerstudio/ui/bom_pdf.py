"""Vector purchasing sheets with wrapped cells and repeated headings."""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFontMetricsF, QPageLayout, QPainter, QPdfWriter, QPen

from loudspeakerstudio.application.bom import Bill

from .appearance import LIGHT
from .export_output import page, pdf, wordmark, wrap
from .schematic_symbols import engineering_label, print_quantity


def print_table(bill: Bill, hidden: frozenset[str], decimal: str) -> list[list[str]]:
    """Suppress absent specifications for this document only."""
    columns = [
        "Designation",
        "Component",
        "Value",
        "DCR",
        "ESR",
        "Tolerance",
        "Qty.",
        "Total",
    ]
    units = {"Capacitor": "F", "Inductor": "H", "Resistor": "Ω"}
    show_names = "Designations" not in hidden
    rows = []
    for line in bill.lines:
        spec = line.spec
        names, kind = line.description(show_names)
        if spec.coil_type:
            kind += " · " + spec.coil_type
        if spec.wire_um:
            kind += " · " + spec.wire(decimal) + " mm"
        rows.append(
            [
                names,
                kind,
                engineering_label(spec.nominal, units[spec.kind], decimal)
                if spec.nominal is not None
                else "",
                print_quantity(spec.dcr, "Ω", decimal)
                if spec.dcr is not None
                else "Missing"
                if spec.missing_dcr
                else "",
                print_quantity(spec.esr, "Ω", decimal) if spec.esr is not None else "",
                print_quantity(spec.tolerance, "%", decimal)
                if spec.tolerance is not None
                else "",
                str(len(line.names)),
                str(len(line.names) * bill.speakers),
            ]
        )
    options = {0: "Designations", 3: "DCR (Ω)", 4: "ESR (Ω)", 5: "Tolerance (%)"}
    keep = [
        i
        for i in range(len(columns))
        if i not in options
        or (options[i] not in hidden and any(row[i] for row in rows))
    ]
    return [[row[i] for i in keep] for row in [columns, *rows]]


def column_widths(table: list[list[str]], width: int, fm: QFontMetricsF) -> list[float]:
    """Reserve intact numeric cells first. Distribute spare space by text demand."""
    minimum = [fm.horizontalAdvance(h) + 12 for h in table[0]]
    demand = [
        max(fm.horizontalAdvance(cell) for cell in col) + 12
        for col in zip(*table, strict=True)
    ]
    text = [i for i, h in enumerate(table[0]) if h in ("Designation", "Component")]
    sizes = minimum.copy()
    for group in ([i for i in range(len(sizes)) if i not in text], text):
        need = sum(demand[i] - sizes[i] for i in group)
        if need > 0:
            fraction = min(1.0, (width - sum(sizes)) / need)
            for i in group:
                sizes[i] += fraction * (demand[i] - sizes[i])
    spare = (width - sum(sizes)) / len(sizes)
    return [w + spare for w in sizes]


def purchasing_pdf(
    title: str,
    bill: Bill,
    hidden: frozenset[str],
    paper: str,
    boxes: bool,
    decimal: str,
    *,
    landscape: bool = False,
    brand: bool = False,
    by_type: bool = True,
) -> bytes:
    content = print_table(bill, hidden, decimal)
    headings, *rows = content
    layout = page(paper, landscape)
    printable = layout.paintRectPixels(96)
    layout.setMode(QPageLayout.Mode.FullPageMode)

    def draw(p: QPainter, device: QPdfWriter) -> None:
        width = printable.width()
        end = printable.height() - 32
        font = p.font()
        font.setPixelSize(13)
        p.setFont(font)
        fm = QFontMetricsF(font, device)
        step = int(fm.height()) + 2
        offset = 24 if boxes else 0
        widths = column_widths(content, width - offset, fm)
        descriptive = {"Designation", "Component"}

        def cells(row: list[str]) -> list[list[str]]:
            data = []
            for title, value, w in zip(headings, row, widths, strict=True):
                if title in descriptive:
                    data.append(wrap(value, w - 10, fm))
                elif fm.horizontalAdvance(value) <= w - 10:
                    data.append([value])
                else:
                    # Only unusually precise values need continuation. Keep
                    # the suffix with the last digits, even at full precision.
                    rest = value
                    lines: list[str] = []
                    while fm.horizontalAdvance(rest) > w - 10:
                        split = 1
                        while fm.horizontalAdvance(rest[-split - 1 :]) <= w - 10:
                            split += 1
                        lines.insert(0, rest[-split:])
                        rest = rest[:-split]
                    data.append([rest, *lines])
            return data

        number = 0
        y = 0
        ink = QColor(LIGHT.text)

        def table(
            data: list[list[str]], start: int, count: int, header: bool = False
        ) -> None:
            nonlocal y
            height = count * step + 10
            if header:
                p.fillRect(0, y, width, height, QColor("#e6edf2"))
            elif boxes and not start:
                p.drawRect(3, y + 6, 13, 13)
            x = float(offset)
            for col_index, (col, w) in enumerate(zip(data, widths, strict=True)):
                for i, text in enumerate(col[start : start + count]):
                    p.drawText(
                        QRectF(x + 4, y + 5 + i * step, w - 6, step),
                        Qt.AlignmentFlag.AlignVCenter
                        | (
                            Qt.AlignmentFlag.AlignLeft
                            if headings[col_index] in descriptive
                            else Qt.AlignmentFlag.AlignRight
                        ),
                        text,
                    )
                x += w
            y += height
            p.setPen(QColor("#adbac4"))
            p.drawLine(0, y, width, y)
            p.setPen(ink)

        page_top = 0

        def begin() -> None:
            nonlocal number, y, page_top
            if number and not device.newPage():
                raise OSError("Cannot create next page")
            number += 1
            p.resetTransform()
            p.fillRect(0, 0, device.width(), device.height(), QColor("white"))
            p.translate(printable.topLeft())
            if brand:
                wordmark(p, LIGHT, QRectF(width - 260, 0, 260, 26))
            p.setPen(ink)
            p.drawText(0, end + 20, f"Page {number}")
            font.setBold(True)
            font.setPixelSize(19)
            p.setFont(font)
            p.drawText(0, 22, "Bill of Materials")
            font.setBold(False)
            font.setPixelSize(13)
            p.setFont(font)
            y = 30
            for line in [
                *wrap(title, width - 6, fm),
                bill.summary,
                *([bill.note] if bill.note else []),
            ]:
                y += step
                p.drawText(0, y, line)
            y += 12
            header = cells(headings)
            table(header, 0, max(map(len, header)), True)
            page_top = y
            if y + step + 10 > end:
                raise ValueError("Project identification is too long for this page")

        begin()
        previous = ""
        for row, line in zip(rows, bill.lines, strict=True):
            category = line.spec.kind.split(" · ")[0]
            data = cells(row)
            count = max(map(len, data))
            gap = 6 if by_type and category != previous and y > page_top else 0
            previous = category
            if y > page_top and y + gap + count * step + 10 > end:
                begin()
            elif gap:
                p.setPen(QPen(QColor(LIGHT.muted), 1.2))
                p.drawLine(0, y, width, y)
                p.setPen(ink)
                y += gap
            start = 0
            while start < count:
                n = min((end - y - 10) // step, count - start)
                table(data, start, n)
                start += n
                if start < count:
                    begin()

    return pdf(layout, draw)
