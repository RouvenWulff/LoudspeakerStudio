"""Compact descriptive provenance shared by Library measurement views."""

from html import escape

from PySide6.QtCore import Qt
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import QLabel, QSizePolicy

from loudspeakerstudio.application.measurement_target import Group, Measurement
from loudspeakerstudio.models import DriverDefinition
from loudspeakerstudio.models.specifications import MeasurementDetails, Setup, Source


def provenance(driver: DriverDefinition, group: Group) -> str:
    spec = driver.specifications
    records: list[Measurement]
    if group == Group.IMPEDANCE:
        details = spec.impedance
        records = [driver.impedance_measurement] if driver.impedance_measurement else []
    else:
        details = {
            Group.HORIZONTAL: spec.horizontal,
            Group.VERTICAL: spec.vertical,
        }.get(group, MeasurementDetails())
        records = [m for m in driver.acoustic_measurements if m.plane == group.plane]
    values = []
    if details.setup != Setup.UNKNOWN:
        values.append(details.setup.value)
    if details.source != Source.UNKNOWN:
        values.append(details.source.value)
    distance = details.distance_m
    if records:
        distances = {r.metadata.distance_m if r.metadata else None for r in records}
        if len(distances) == 1 and None not in distances:
            measured = distances.pop()
            if measured is not None and distance is not None and measured != distance:
                values.append("Distances differ")
                distance = None
            else:
                distance = float(measured) if measured is not None else None
        elif len(distances) > 1:
            values.append("Mixed distances")
            distance = None
    if distance is not None:
        values.append(f"{distance:g} m")
    if details.axis:
        values.append(details.axis)
    return " · ".join(values)


class Provenance(QLabel):
    def __init__(self) -> None:
        super().__init__()
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setObjectName("driverHint")
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.full = ""
        self.hide()

    def show_source(self, d: DriverDefinition, group: Group) -> None:
        self.full = provenance(d, group)
        self.setToolTip(escape(self.full))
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
