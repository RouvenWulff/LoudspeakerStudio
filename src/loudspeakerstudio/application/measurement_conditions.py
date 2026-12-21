"""Describe the selected original records without changing any samples."""

from dataclasses import dataclass

from loudspeakerstudio.models import DriverDefinition
from loudspeakerstudio.models.specifications import MeasurementDetails, Setup, Source

from .measurement_target import Group, Measurement


def details(driver: DriverDefinition, group: Group) -> MeasurementDetails:
    spec = driver.specifications
    if group is Group.IMPEDANCE:
        return spec.impedance
    if group is Group.HORIZONTAL:
        return spec.horizontal
    if group is Group.VERTICAL:
        return spec.vertical
    return MeasurementDetails()


@dataclass(frozen=True)
class Conditions:
    """Missing values stay unknown. A match never certifies equivalence."""

    fields: dict[str, str]
    conflict: str = ""

    def compare(self, other: "Conditions") -> tuple[str, str]:
        differences = [
            f"{name} · {c.conflict}"
            for name, c in (("A", self), ("B", other))
            if c.conflict
        ]
        missing = []
        for field in dict.fromkeys((*self.fields, *other.fields)):
            a = self.fields.get(field)
            b = other.fields.get(field)
            if not a or not b:
                missing.append(f"{field} · A {a or 'unknown'} · B {b or 'unknown'}")
            elif a != b:
                differences.append(f"{field} · A {a} · B {b}")
        message = ""
        if differences:
            message = (
                "Different measurement conditions. "
                "Results may not be directly comparable."
            )
        elif missing:
            message = (
                "Measurement conditions are incomplete. "
                "Comparability cannot be fully assessed."
            )
        return message, "\n".join(differences + missing)


def conditions(
    driver: DriverDefinition, group: Group, record: Measurement
) -> Conditions:
    """Use only the active plane and sample metadata, never other angles."""
    data = details(driver, group)
    meta = record.metadata
    fields = {
        "Source": data.source.value if data.source != Source.UNKNOWN else "",
        "Setup": data.setup.value if data.setup != Setup.UNKNOWN else "",
    }
    reference = (meta.reference or "").strip() if meta else ""
    if reference:
        fields["Reference"] = reference
    if group is Group.IMPEDANCE:
        return Conditions(fields)

    def metres(value: float | None) -> str:
        return f"{value} m" if value is not None else ""

    distance = float(meta.distance_m) if meta and meta.distance_m is not None else None
    conflict = ""
    if (
        distance is not None
        and data.distance_m is not None
        and distance != data.distance_m
    ):
        conflict = (
            f"Record distance {metres(distance)} · "
            f"dataset distance {metres(data.distance_m)}"
        )
    fields["Distance"] = metres(distance if distance is not None else data.distance_m)
    fields["Mic / axis"] = data.axis.strip()
    for name, value in (
        ("Baffle width", data.width_m),
        ("Baffle height", data.height_m),
        ("Driver X", data.x_m),
        ("Driver Y", data.y_m),
    ):
        if value is not None or data.setup == Setup.CUSTOM:
            fields[name] = metres(value)
    return Conditions(fields, conflict)
