"""Reuse a plot's device-resolution pixels under its sibling cursor overlay."""

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import QGraphicsEffect


class PlotCache(QGraphicsEffect):
    """Keep at most one unscaled image per enabled plot, excluding annotations."""

    def __init__(self) -> None:
        super().__init__()
        self.setEnabled(False)
        self.image = QPixmap()
        self._offset = QPoint()

    def invalidate(self) -> None:
        if not self.image.isNull():
            self.release()
            self.update()

    def release(self) -> None:
        """Discard idle pixels without scheduling a new capture."""
        self.image = QPixmap()

    def draw(self, painter: QPainter) -> None:
        bounds = self.sourceBoundingRect()
        ratio = painter.device().devicePixelRatioF()
        if (
            self.image.isNull()
            or self.image.devicePixelRatio() != ratio
            or self.image.size() != bounds.size().toSize() * ratio
        ):
            self.image = self.sourcePixmap(
                Qt.CoordinateSystem.LogicalCoordinates,
                self._offset,
                QGraphicsEffect.PixmapPadMode.NoPad,
            )
        if self.image.isNull():
            self.drawSource(painter)
        else:
            painter.drawPixmap(self._offset, self.image)
