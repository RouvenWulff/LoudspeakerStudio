"""Compact physical rows with the project driver palette and artwork."""

from html import escape
from uuid import UUID

from PySide6.QtCore import (
    QEvent,
    QModelIndex,
    QPersistentModelIndex,
    QRect,
    QRectF,
    QSize,
    Qt,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QIcon,
    QPainter,
    QPainterPath,
    QPixmap,
)
from PySide6.QtWidgets import (
    QFrame,
    QStyleOptionViewItem,
    QTreeWidget,
    QTreeWidgetItem,
    QWidget,
)

from loudspeakerstudio.models import ProjectDriver

from .appearance import DARK, Theme, symbol
from .driver_images import picture

EDGE = 20


class ComponentRow(QTreeWidgetItem):
    """Keep full text for keyboard search and accessibility, elide only in paint."""

    def __init__(
        self,
        parent: QTreeWidget | QTreeWidgetItem,
        uid: UUID,
        name: str,
        detail: str = "",
        *,
        driver: ProjectDriver | None = None,
        icon: str = "",
        conflict: bool = False,
        tip: str = "",
    ) -> None:
        self.name = " ".join(name.splitlines())
        self.detail = " · " + detail if detail else ""
        self.driver = driver
        self.symbol = icon
        self.conflict = conflict
        self.chamber = not driver and icon in ("", "cabinet")
        text = ("!  " if conflict else "") + self.name + self.detail
        super().__init__(parent, [text])
        self.setData(0, Qt.ItemDataRole.UserRole, uid)
        self.setToolTip(
            0,
            "<p>"
            + escape(text + ("\n" + tip if tip else "")).replace("\n", "<br>")
            + "</p>",
        )

    def update_chamber(self, detail: str) -> None:
        """Keep selection, expansion and artwork when only the litres change."""
        suffix = " · " + detail
        if suffix != self.detail:
            self.detail = suffix
            self.setText(0, self.name + suffix)
            self.setToolTip(0, "<p>" + escape(self.name + suffix) + "</p>")


class ComponentTree(QTreeWidget):
    """Paint the gutter and label together, retaining Qt tree navigation."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setHeaderHidden(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setIndentation(18)
        self.setUniformRowHeights(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setMouseTracking(True)
        self.setAutoScroll(False)
        self.setObjectName("physicalTree")
        self.setAccessibleName("Physical components")
        self.hovered = QPersistentModelIndex()
        self.entered.connect(self._hover)
        self.viewportEntered.connect(self._clear_hover)
        self.icons: dict[str, QIcon] = {}
        self.photos: dict[tuple[UUID, float], QPixmap] = {}
        self.apply_theme(DARK)

    def apply_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.icons.clear()
        self.setStyleSheet(
            f"QTreeWidget#physicalTree {{background:{theme.canvas};"
            f"color:{theme.text};border:none;outline:none;}}"
        )
        self.viewport().update()

    def _hover(self, index: QModelIndex) -> None:
        self.hovered = QPersistentModelIndex(index)
        self.viewport().update()

    def _clear_hover(self) -> None:
        self._hover(QModelIndex())

    def viewportEvent(self, event: QEvent) -> bool:
        if event.type() == QEvent.Type.Leave:
            self._clear_hover()
        return super().viewportEvent(event)

    def fit_rows(self) -> None:
        height = max(EDGE + 4, self.fontMetrics().height() + 6)

        def visible(row: QTreeWidgetItem | None) -> int:
            if row is None:
                return 0
            row.setSizeHint(0, QSize(1, height))
            return 1 + (
                sum(visible(row.child(i)) for i in range(row.childCount()))
                if row.isExpanded()
                else 0
            )

        count = sum(
            visible(self.topLevelItem(i)) for i in range(self.topLevelItemCount())
        )
        capacity = max(3, min(12, self.window().height() // (4 * height)))
        # Allow one extra row if it avoids a scrollbar for the Cabinet root.
        if count == capacity + 1 and count * height <= self.window().height() * 0.29:
            capacity = count
        self.setFixedHeight(height * min(capacity, max(1, count)))

    def _icon(self, key: str) -> QIcon:
        if key not in self.icons:
            self.icons[key] = symbol(key, self.theme)
        return self.icons[key]

    def _picture(self, driver: ProjectDriver) -> QPixmap:
        ratio = self.devicePixelRatioF()
        key = driver.driver_id, ratio
        if key not in self.photos:
            if len(self.photos) >= 128:
                del self.photos[next(iter(self.photos))]
            d = driver.definition
            self.photos[key] = picture(
                d.classification, d.specifications.photo, EDGE, ratio
            )
        return self.photos[key]

    def drawRow(
        self,
        painter: QPainter,
        options: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        row = self.itemFromIndex(index)
        if not isinstance(row, ComponentRow):
            super().drawRow(painter, options, index)
            return
        t = self.theme
        rect = QRect(
            0, options.rect.y(), self.viewport().width(), options.rect.height()
        )
        painter.save()
        painter.setClipRect(rect)
        if row.chamber:
            painter.fillRect(rect, QColor(t.header))
        if row.isSelected():
            painter.fillRect(rect, QColor(t.hover))
            stripe = QRect(rect)
            stripe.setWidth(4 if self.hasFocus() else 2)
            painter.fillRect(stripe, QColor(t.accent))
        elif self.hovered == index:
            tint = QColor(t.hover)
            tint.setAlpha(135)
            painter.fillRect(rect, tint)
        painter.setPen(QColor(t.border))
        painter.drawLine(rect.bottomLeft(), rect.bottomRight())
        parent = row.parent()
        x = 6
        while parent:
            x += self.indentation()
            parent = parent.parent()
        if row.chamber:
            if row.childCount():
                self._icon("down" if row.isExpanded() else "right").paint(
                    painter, QRect(x - 3, rect.y() + (rect.height() - 16) // 2, 16, 16)
                )
            x += self.indentation()
        if row.driver or row.symbol:
            box = QRect(x, rect.y() + (rect.height() - EDGE) // 2, EDGE, EDGE)
            if row.driver:
                pix = self._picture(row.driver)
                # Crop photographs around their centre without stretching them.
                side = min(pix.width(), pix.height())
                source = QRectF(
                    (pix.width() - side) / 2, (pix.height() - side) / 2, side, side
                )
                painter.save()
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
                clip = QPainterPath()
                clip.addEllipse(QRectF(box))
                painter.setClipPath(clip, Qt.ClipOperation.IntersectClip)
                painter.drawPixmap(QRectF(box), pix, source)
                painter.restore()
            else:
                self._icon(row.symbol).paint(painter, box.adjusted(1, 1, -1, -1))
            x += EDGE + 6
        area = rect.adjusted(x, 0, -6, 0)
        if row.conflict:
            painter.setPen(QColor(t.accent))
            painter.drawText(
                area, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, "!"
            )
            area.adjust(0, 0, -12, 0)
        primary = QFont(options.font)
        primary.setBold(row.chamber)
        secondary = QFont(options.font)
        if secondary.pointSizeF() > 0:
            secondary.setPointSizeF(max(1, secondary.pointSizeF() - 1))
        fm = QFontMetrics(primary)
        small = QFontMetrics(secondary)
        extra = min(small.horizontalAdvance(row.detail), max(0, area.width() - 48))
        title = fm.elidedText(
            row.name, Qt.TextElideMode.ElideRight, max(0, area.width() - extra)
        )
        align = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        painter.setFont(primary)
        painter.setPen(QColor(t.text))
        painter.drawText(area, align, title)
        if row.detail:
            area.setLeft(area.left() + fm.horizontalAdvance(title))
            painter.setPen(QColor(t.muted))
            painter.setFont(secondary)
            painter.drawText(
                area,
                align,
                small.elidedText(
                    row.detail, Qt.TextElideMode.ElideMiddle, area.width()
                ),
            )
        painter.restore()
