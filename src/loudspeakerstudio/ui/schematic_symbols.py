"""Original vector artwork in logical scene units, with horizontal leads."""

from decimal import Decimal
from html import escape

from PySide6.QtCore import QLocale, QPointF, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPainterPath, QPen, QTransform
from PySide6.QtWidgets import (
    QApplication,
    QGraphicsItem,
    QGraphicsPathItem,
    QGraphicsSimpleTextItem,
    QStyle,
    QStyleOptionGraphicsItem,
    QWidget,
)

from loudspeakerstudio import models as m
from loudspeakerstudio.application.coils import origin

from .appearance import Theme
from .inspection_overlay import number

GRID = 15
# Artwork is specified on a 20-unit design grid. Bake the conversion into
# the path itself, independent of the scene, view transform and font.
_ART_GRID = 20


def symbol_path(kind: type[m.Component] | None) -> QPainterPath:
    """Draw positive on the left. A ground's single anchor is at the origin."""
    path = QPainterPath()
    units = QTransform.fromScale(GRID / _ART_GRID, GRID / _ART_GRID)

    def line(x: float, y: float, x2: float, y2: float) -> None:
        path.moveTo(x, y)
        path.lineTo(x2, y2)

    if kind is None:
        line(0, 0, 0, 12)
        for width, y in ((13, 12), (8, 17), (3, 22)):
            line(-width, y, width, y)
        return units.map(path)
    if kind is m.Resistor:
        lead = 20
        path.addRect(-20, -7, 40, 14)
    elif kind is m.Inductor:
        lead = 20
        path.moveTo(-20, 0)
        for x in range(-20, 20, 10):
            path.cubicTo(x, -13, x + 10, -13, x + 10, 0)
    elif kind is m.Capacitor:
        lead = 4
        for x in (-4, 4):
            line(x, -14, x, 14)
    elif kind is m.ACVoltageSource:
        lead = 17
        path.addEllipse(-17, -17, 34, 34)
        path.moveTo(0, 11)
        path.cubicTo(-8, 8, -8, 3, 0, 0)
        path.cubicTo(8, -3, 8, -8, 0, -11)
    else:
        lead = 15
        path.addRect(-15, -5, 30, 10)
        path.moveTo(-6, -5)
        path.lineTo(-16, -21)
        path.lineTo(16, -21)
        path.lineTo(6, -5)
    line(-2 * _ART_GRID, 0, -lead, 0)
    line(lead, 0, 2 * _ART_GRID, 0)
    if kind is m.ACVoltageSource:
        line(-28, -8, -20, -8)
        line(-24, -12, -24, -4)
    return units.map(path)


def value_label(part: m.Component, project: m.Project) -> str:
    """Display engineering units without rounding or modifying the stored value."""
    if isinstance(part, m.DriverElement):
        name = (
            project.get_driver(part.driver_id).name if part.driver_id else "Unassigned"
        )
        return name
    if isinstance(part, m.ACVoltageSource):
        return number(float(part.voltage_rms_v), significant=6) + "V"
    if isinstance(part, m.Resistor):
        value, unit = float(part.resistance_ohm), "Ω"
    elif isinstance(part, m.Capacitor):
        value, unit = float(part.capacitance_f), "F"
    else:
        value, unit = float(part.inductance_h), "H"
    return engineering_label(value, unit)


def engineering_label(value: float, unit: str, decimal: str | None = None) -> str:
    """Share SI prefix thresholds. Print retains the full stored precision."""
    for power, prefix in (
        (6, "M"),
        (3, "k"),
        (0, ""),
        (-3, "m"),
        (-6, "µ"),
        (-9, "n"),
        (-12, "p"),
    ):
        if value >= 10.0**power:
            break
    else:
        power, prefix = 0, ""
    if decimal is None:
        digits = number(value / 10.0**power, significant=6)
    else:
        return print_quantity(value, prefix + unit, decimal, power)
    return f"{digits} {prefix}{unit}"


def print_quantity(value: float, unit: str, decimal: str, power: int = 0) -> str:
    quantity = Decimal(str(value)).scaleb(-power).normalize()
    digits = format(quantity, "f" if -9 <= quantity.adjusted() < 18 else "g")
    return digits.replace(".", decimal) + " " + unit


def oriented_path(
    kind: type[m.Component] | None, rotation: int, inverted: bool = False
) -> QPainterPath:
    """Rotate the leads first, then draw upright polarity marks in scene axes."""
    turn = QTransform().rotate(rotation)
    path = turn.map(symbol_path(kind))
    if kind is m.DriverElement:
        for positive, x in ((True, -19), (False, 19)):
            mark = turn.map(QPointF(x, -7))
            path.moveTo(mark.x() - 3.5, mark.y())
            path.lineTo(mark.x() + 3.5, mark.y())
            if positive != inverted:
                path.moveTo(mark.x(), mark.y() - 3.5)
                path.lineTo(mark.x(), mark.y() + 3.5)
    return path


class SymbolItem(QGraphicsPathItem):
    """Selectable symbol. Transform the artwork alone so text stays upright."""

    def __init__(
        self, part: m.Component | None, project: m.Project, rotation: int, theme: Theme
    ) -> None:
        super().__init__(
            oriented_path(
                type(part) if part else None,
                rotation,
                isinstance(part, m.DriverElement)
                and project.active_version.element_polarity(part)
                is m.Polarity.INVERTED,
            )
        )
        self.theme = theme
        self.state = getattr(part, "state", m.ComponentState.ACTIVE)
        self.orientation = rotation
        self._hovered = False
        self.captions: list[tuple[QGraphicsSimpleTextItem, str]] = []
        self.protected = isinstance(part, m.ACVoltageSource)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
        self.setPen(QPen(QColor(theme.text), 1.5))
        source = isinstance(part, m.ACVoltageSource)
        self.label = "" if source else part.reference if part else "Ground"
        self.value = value_label(part, project) if part else ""
        self.coil_hint = ""
        self._tooltip()
        if part is not None:
            for i, text in enumerate((self.label, self.value)):
                if not text:
                    continue
                font = QApplication.font()
                if font.pointSizeF() > 11:
                    font.setPointSizeF(max(11.0, 0.9 * font.pointSizeF()))
                font.setBold(i == 0)
                caption = QGraphicsSimpleTextItem(
                    text
                    if source
                    else QFontMetrics(font).elidedText(
                        text, Qt.TextElideMode.ElideRight, 140
                    ),
                    self,
                )
                caption.setFont(font)
                ink = theme.text if i == 0 else theme.muted
                caption.setBrush(QColor(ink))
                self.captions.append((caption, ink))
                caption.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
                if source:
                    self.voltage = caption
                    self.position_voltage()
            if isinstance(part, m.Inductor):
                self.resistance = QGraphicsSimpleTextItem()
                self.resistance.setFont(self.captions[1][0].font())
                self.resistance.setBrush(QColor(theme.muted))
                self.resistance.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
                self.update_coil(part)
            elif not source:
                self._position_captions(isinstance(part, m.DriverElement))

    def update_coil(self, part: m.Inductor) -> None:
        """Reuse the resistance item and omit its layout entirely for explicit zero."""
        coil = part.coil
        locale = QLocale.system()
        detail = []
        if coil and coil.family:
            detail.append(coil.family)
        if coil and coil.wire_um:
            detail.append(locale.toString(coil.wire_um / 1000, "f", 1) + " mm")
        text = ""
        if part.dcr_ohm is not None:
            value = print_quantity(float(part.dcr_ohm), "Ω", locale.decimalPoint())
            detail.append(value)
            if part.dcr_ohm:
                text = value
        else:
            text = "? Ω" if part.missing_dcr else "— Ω"
        detail.append(origin(part))
        self.coil_hint = " · " + " · ".join(detail)
        self._tooltip()
        if text and self.resistance.parentItem() is None:
            self.resistance.setParentItem(self)
            self.captions.append((self.resistance, self.theme.muted))
            self._style_labels()
        elif not text and self.resistance.parentItem() is self:
            self.captions.pop()
            # Qt accepts a null parent to detach an item. PySide omits it.
            self.resistance.setParentItem(None)  # type: ignore[arg-type]
            if scene := self.resistance.scene():
                scene.removeItem(self.resistance)
        if text != self.resistance.text():
            self.resistance.setText(
                QFontMetrics(self.resistance.font()).elidedText(
                    text, Qt.TextElideMode.ElideRight, 140
                )
            )
        self._position_captions(False)

    def _tooltip(self) -> None:
        self.setToolTip(escape(f"{self.label} {self.value}".strip() + self.coil_hint))
        if self.state is not m.ComponentState.ACTIVE:
            self.setToolTip(self.toolTip() + " · " + self.state.value)

    def _position_captions(self, driver: bool) -> None:
        vertical = self.orientation in (90, 270)
        height = sum(item.boundingRect().height() for item, _ in self.captions)
        bounds = self.boundingRect()
        top = (
            -height / 2
            if vertical
            else min(bounds.top() - 5, -21 if driver else -18) - height
        )
        for item, _ in self.captions:
            left = (
                max(bounds.right() + 5, 22 if driver else 18)
                if vertical
                else -item.boundingRect().width() / 2
            )
            item.setPos(left, top)
            top += item.boundingRect().height()

    def update_value(self, part: m.Component, project: m.Project) -> None:
        """Relayout an existing passive or source label, preserving its styling."""
        value = value_label(part, project)
        if value == self.value:
            return
        self.value = value
        self._tooltip()
        if self.protected:
            self.voltage.setText(value)
            # The vertical clearance already includes any adjacent ground.
            self._fit_voltage()
        else:
            caption, _ = self.captions[1]
            caption.setText(
                QFontMetrics(caption.font()).elidedText(
                    value, Qt.TextElideMode.ElideRight, 140
                )
            )
            self._position_captions(False)

    def itemChange(
        self, change: QGraphicsItem.GraphicsItemChange, value: object
    ) -> object:
        if change == QGraphicsItem.GraphicsItemChange.ItemSelectedHasChanged:
            self._style_labels()
        return super().itemChange(change, value)

    def _style_labels(self) -> None:
        active = self.isSelected() or self._hovered
        for caption, ink in self.captions:
            caption.setBrush(QColor(self.theme.symbol_accent if active else ink))

    def set_hovered(self, active: bool) -> None:
        """The editor resolves overlapping pins and symbols before painting."""
        self._hovered = active
        self._style_labels()
        self.update()

    def paint_annotations(
        self, painter: QPainter, origin: QPointF, viewport: QWidget
    ) -> None:
        """Reuse the upright captions in a transient placement or move."""
        for child in self.childItems():
            if isinstance(child, QGraphicsSimpleTextItem):
                painter.save()
                painter.translate(origin + child.pos())
                painter.scale(child.scale(), child.scale())
                child.paint(painter, QStyleOptionGraphicsItem(), viewport)
                painter.restore()

    def position_voltage(self, ground_bottom: float | None = None) -> None:
        """Centre the label below the local source and any direct Ground."""
        bottom = self.boundingRect().bottom()
        if ground_bottom is not None:
            bottom = max(bottom, ground_bottom - self.y())
        self.voltage.setY(bottom + 6)
        self._fit_voltage()

    def _fit_voltage(self) -> None:
        """Preserve the voltage and unit together between nearby branches."""
        limit = (6 if self.orientation in (90, 270) else 8) * GRID
        width = self.voltage.boundingRect().width()
        self.voltage.setScale(limit / width if width > limit else 1.0)
        self.voltage.setX(-width * self.voltage.scale() / 2)

    def shape(self) -> QPainterPath:
        # Include the interior of hollow symbols for body selection.
        area = QPainterPath()
        area.addRect(self.path().boundingRect().adjusted(-3, -4, 3, 4))
        return area

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionGraphicsItem,
        widget: QWidget | None = None,
    ) -> None:
        highlighted = self._hovered or bool(
            option.state & QStyle.StateFlag.State_MouseOver
        )
        selected = self.isSelected()
        color = self.theme.symbol_accent if selected or highlighted else self.theme.text
        pen = QPen(QColor(color), 2.5 if selected else 1.8 if highlighted else 1.5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        if self.state is m.ComponentState.ACTIVE:
            painter.drawPath(self.path())
            return
        painter.save()
        painter.setOpacity(0.32)
        painter.drawPath(self.path())
        painter.restore()
        painter.save()
        painter.rotate(self.orientation)
        end = 2 * GRID
        if self.state is m.ComponentState.BYPASSED:
            painter.drawLine(-end, 0, end, 0)
        else:
            for sign in (-1, 1):
                painter.drawLine(sign * end, 0, sign * 10, 0)
                painter.drawEllipse(QPointF(sign * 8, 0), 2, 2)
            painter.drawLine(-6, -1, 5, -6)
        painter.restore()
