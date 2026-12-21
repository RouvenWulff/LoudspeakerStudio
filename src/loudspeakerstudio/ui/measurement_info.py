"""Compact measurement origins and condition notices in Compare."""

from html import escape

from PySide6.QtCore import Qt
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import QLabel, QSizePolicy

from loudspeakerstudio.application.measurement_conditions import details
from loudspeakerstudio.application.measurement_target import Group, Measurement
from loudspeakerstudio.models import DriverDefinition
from loudspeakerstudio.models.specifications import Setup, Source


def provenance(driver: DriverDefinition, group: Group, selected: Measurement) -> str:
    data = details(driver, group)
    values = []
    if data.setup != Setup.UNKNOWN:
        values.append(data.setup.value)
    if data.source != Source.UNKNOWN:
        values.append(data.source.value)
    if group == Group.IMPEDANCE:
        return " · ".join(values)
    distance = data.distance_m
    if selected.metadata and selected.metadata.distance_m is not None:
        measured = float(selected.metadata.distance_m)
        if distance is not None and measured != distance:
            values.append("Distances differ")
            distance = None
        else:
            distance = measured
    if distance is not None:
        values.append(f"{distance:g} m")
    if data.axis:
        values.append(data.axis)
    return " · ".join(values)


class Provenance(QLabel):
    def __init__(self) -> None:
        super().__init__()
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setObjectName("driverHint")
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.full = ""
        self.hide()

    def describe(self, text: str, explanation: str = "") -> None:
        self.full = text
        self.setToolTip(escape(text + ("\n" + explanation if explanation else "")))
        self.setVisible(bool(self.full))
        self._elide()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._elide()

    def _elide(self) -> None:
        self.setText(
            self.fontMetrics().elidedText(
                self.full, Qt.TextElideMode.ElideRight, self.width()
            )
        )
