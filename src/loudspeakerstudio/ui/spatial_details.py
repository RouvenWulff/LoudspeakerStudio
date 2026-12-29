"""On-demand explanations from the same quality records as the plotted samples."""

from typing import TYPE_CHECKING

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QTextBrowser, QVBoxLayout, QWidget

from loudspeakerstudio.application.spatial import SpatialSnapshot
from loudspeakerstudio.simulation.energy import FRONT
from loudspeakerstudio.simulation.partial import (
    AVAILABLE_DI,
    HORIZONTAL,
    HORIZONTAL_DI,
    LW_PARTIAL,
    REAR,
    REAR_DI,
)
from loudspeakerstudio.simulation.quality import Origin, Reason, ResultQuality

from .dropdown import Dropdown

if TYPE_CHECKING:
    from loudspeakerstudio.simulation.spatial import PhysicalKey

AAEA = "Available-Angle Energy Average"
INDEX = {"SPDI", "ERDI", "Estimated SPDI", AVAILABLE_DI, HORIZONTAL_DI, REAR_DI}
GROUPS = {
    "Acoustic levels": (
        "On Axis",
        "Listening Window",
        "Early Reflections",
        "Sound Power",
        "Estimated Sound Power",
        "PIR",
        LW_PARTIAL,
        HORIZONTAL,
        REAR,
    ),
    "Directivity indices (dB)": (
        "SPDI",
        "Estimated SPDI",
        "ERDI",
        AVAILABLE_DI,
        HORIZONTAL_DI,
        REAR_DI,
    ),
    "Additional": (AAEA,),
}
METRICS = tuple(k for names in GROUPS.values() for k in names)
NAMES = {
    "Estimated Sound Power": "Sound Power (Estimated)",
    "Estimated SPDI": "SPDI (Estimated)",
}


def curve_hint(q: ResultQuality) -> str:
    """Identify display conventions separately from scientific origin."""
    if q.curve.name == AAEA:
        return "Solid line · Energy average over supported directions only."
    notes = []
    if q.domain:
        notes.append("Partial coverage · " + q.domain.template)
    if q.estimated:
        notes.append("Experimental E90-v1 estimate.")
    if q.curve.name in INDEX:
        notes.append("Dashed line · Read DI in dB with Measurement Cursor.")
    return " ".join(notes)


def _label(name: str) -> str:
    if name in {"floor", "ceiling", "front", "side", "rear"}:
        return name.capitalize() + " reflections"
    return NAMES.get(name, name)


def _angle(k: "PhysicalKey") -> str:
    return ("" if k[0] == "axis" else k[0][0]) + f"{k[1]:g}°"


_REASONS = {
    Reason.ESTIMATION_DISABLED: "Rear estimation is off.",
    Reason.COMPLETE_POWER: "Regular Sound Power is already available.",
    Reason.PARTIAL_REAR: "E90 cannot use partial rear coverage.",
    Reason.DUPLICATE: "Conflicting recordings for the same direction.",
    Reason.REFERENCE: "Incompatible measurement references.",
    Reason.MISSING_PHASE: "Required phase data are missing.",
    Reason.GRID: "Check the shared frequency range and range permissions.",
    Reason.NUMERICAL_RANGE: "Values exceed the supported numerical range.",
    Reason.UNDEFINED: "Required values are undefined.",
    Reason.MISSING_DIRECTION: "Required directions are missing or unusable.",
    Reason.DEPENDENCY: "A required result is unavailable.",
    Reason.INVALID_INPUT: "Check the circuit, measurements and assignments.",
}


def unavailable_reason(q: ResultQuality) -> str:
    """Explain the engine's decision using its actual front-grid support."""
    reasons = {d.code for d in q.diagnostics}
    for note in q.diagnostics:
        if note.code == Reason.SUPERSEDED:
            return f"Use {_label(note.detail)} instead."
        if note.code == Reason.UNSUPPORTED_DOMAIN:
            return note.detail
    if Reason.INSUFFICIENT_FRONT in reasons:
        power = next(
            (
                dep
                for dep in q.dependencies
                if dep.curve.name == "Estimated Sound Power"
            ),
            q,
        )
        if power.coverage:
            supported = power.coverage.supported
            absent = [
                plane.lower()
                for plane in ("HORIZONTAL", "VERTICAL")
                if not any(d.key in supported for d in FRONT if d.key[0] == plane)
            ]
            if absent:
                return "Missing " + " and ".join(absent) + " front coverage."
            missing = {
                d.key[0].lower()
                for d in FRONT
                if d.key not in supported and d.key[0] != "axis"
            }
            if len(missing) == 1:
                return f"Incomplete {next(iter(missing))} front coverage."
        return "Incomplete front coverage."
    if reasons <= {Reason.DEPENDENCY, Reason.MISSING_DIRECTION}:
        dependencies = [_label(d.curve.name) for d in q.dependencies if not d.available]
        if dependencies:
            return "Missing " + ", ".join(dependencies) + "."
        if q.curve.name == "Sound Power":
            return "Needs all 70 directions in both planes."
        if q.curve.name == "Listening Window":
            return "Needs both horizontal sides and vertical ±10°."
    return next(
        (text for code, text in _REASONS.items() if code in reasons),
        "See result details for required inputs.",
    )


def describe(q: ResultQuality) -> str:
    name = q.curve.name
    status = (
        "Estimated · E90-v1"
        if q.estimated
        else "Available"
        if q.available
        else "Unavailable"
    )
    lines = [_label(name) + " — " + status]
    if q.available and q.domain:
        domain = q.domain
        lines.append("Partial coverage · " + domain.template)
        if domain.included_groups:
            lines.append("Equal group weights · " + ", ".join(domain.included_groups))
        if domain.excluded_groups:
            lines.append("Excluded · " + ", ".join(domain.excluded_groups))
        if domain.partial_groups:
            lines.append("Partial groups · " + ", ".join(domain.partial_groups))
        if (
            "rear" in domain.partial_groups
            and domain.complete
            and ("axis", 180) in domain.complete.missing
        ):
            lines.append("Rear group uses the 90° boundary only. No rear estimate.")
        if domain.complete and q.coverage:
            absent = domain.complete.missing | domain.complete.invalid
            if absent:
                lines.append(
                    "Missing from full definition · "
                    + ", ".join(map(_angle, sorted(absent)))
                )
        if name == AVAILABLE_DI:
            lines.append(
                "Window minus available-angle energy average. Compare like coverage."
            )
    if not q.available:
        lines.append(unavailable_reason(q))
        if any(d.code == Reason.INSUFFICIENT_FRONT for d in q.diagnostics):
            lines.append("E90 requires front coverage through ±90° in both planes.")
    hz, values = q.curve.frequency_hz, q.curve.level_db
    if hz is not None and values is not None:
        unit = (
            "dB"
            if name in INDEX
            else "dB SPL"
            if q.curve.reference and q.curve.reference.absolute
            else "dB relative"
        )
        lines.append(f"{hz[0]:g}–{hz[-1]:g} Hz · {unit}")
        gaps = np.count_nonzero(~np.isfinite(values))
        if gaps:
            lines.append(f"{gaps} non-finite samples omitted")
    if q.limitations:
        lines.append("Experimental rear energy only. No rear response or phase.")
        for item in q.limitations:
            if item.startswith("unvalidated"):
                lines.append(
                    item.replace("_", " ")
                    .capitalize()
                    .replace("khz", "kHz")
                    .replace("hz", "Hz")
                )
        exclusions = [
            x.replace("_", " ")
            for x in q.limitations
            if not x.startswith("unvalidated")
        ]
        if exclusions:
            lines.append("Check suitability for " + ", ".join(exclusions) + ".")
    if q.coverage:
        c = q.coverage
        if q.domain and q.domain.complete and q.available:
            lines.append(
                f"{len(c.supported)} directions used from "
                f"{len(q.domain.complete.required)} in the full definition."
            )
        else:
            lines.append(
                f"{len(c.supported)}/{len(c.required)} directions · "
                f"{c.supported_weight:.2%} supported weight (not accuracy)"
            )
        if q.partial and q.available:
            originals = {
                source.direction.key
                for item in c.supported.values()
                for source in item.originals
            }
            lines.append(
                (
                    "Support directions · "
                    if "driver_horizontal_symmetry" in q.assumptions
                    else "Original directions · "
                )
                + ", ".join(map(_angle, sorted(originals)))
            )
            if not {Origin.HORIZONTAL_SYMMETRY, Origin.VERTICAL_SYMMETRY} & q.origins:
                lines.append("No symmetry used.")
        lines.append("\nDirection support")
        for kind in sorted({e.kind for e in c.supported.values()}):
            angles = sorted(key for key, e in c.supported.items() if e.kind == kind)
            lines.append(
                kind.replace("_", " ").capitalize()
                + " · "
                + ", ".join(map(_angle, angles))
            )
        if missing := c.missing | c.invalid:
            lines.append(
                "Missing or unusable · " + ", ".join(map(_angle, sorted(missing)))
            )
    if q.estimated_rear_weight is not None:
        lines.append(f"{q.estimated_rear_weight:.2%} estimated rear weight")
    if q.dependencies:
        lines.append(
            "Depends on "
            + ", ".join(
                _label(dep.curve.name) + ("" if dep.available else " (unavailable)")
                for dep in q.dependencies
            )
        )
    for title, items in (("Sources", q.origins), ("Assumptions", q.assumptions)):
        if items:
            lines.append(
                title + " · " + ", ".join(sorted(x.replace("_", " ") for x in items))
            )
    for note in q.diagnostics:
        if note.code not in _REASONS or note.code == Reason.DEPENDENCY:
            continue
        reason = _REASONS[note.code]
        if reason not in lines:
            lines.append(reason)
    return "\n".join(lines)


def details(parent: QWidget, snapshot: SpatialSnapshot) -> None:
    entries = []
    for q in snapshot.quality.values():
        label = _label(q.curve.name)
        # Dependency bands can differ from their independently plotted curves.
        content = "\n\n".join(describe(item) for item in (q, *q.dependencies))
        entries.append((label if q.available else label + " · unavailable", content))
    result_dialog(parent, "Spatial result details", "spatialDetails", entries)


def result_dialog(
    parent: QWidget, title: str, name: str, entries: list[tuple[str, str]]
) -> None:
    dialog = QDialog(parent)
    dialog.setObjectName(name)
    dialog.setWindowTitle(title)
    dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    layout = QVBoxLayout(dialog)
    picker = Dropdown()
    picker.setAccessibleName("Scientific result")
    layout.addWidget(picker)
    text = QTextBrowser()
    for label, _ in entries:
        picker.addItem(label)

    def select(index: int) -> None:
        text.setPlainText(entries[index][1])

    picker.currentIndexChanged.connect(select)
    select(0)
    layout.addWidget(text)
    dialog.resize(560, 480)
    dialog.open()
