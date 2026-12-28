"""Physical purchasing lines from immutable project parts, independent of Qt."""

import csv
import re
from dataclasses import dataclass
from decimal import Decimal
from io import StringIO
from uuid import UUID

from loudspeakerstudio.models import (
    ACVoltageSource,
    Capacitor,
    ComponentState,
    DriverElement,
    Inductor,
    Project,
    Resistor,
)
from loudspeakerstudio.simulation.topology import driven_branches

from .coils import extrapolated

SORTS = ("Component Type", "Designation", "Nominal Value")
OPTIONAL = (
    "Designations",
    "DCR (Ω)",
    "ESR (Ω)",
    "Tolerance (%)",
)


@dataclass(frozen=True)
class Spec:
    kind: str
    nominal: float | None
    state: str = ""
    tolerance: float | None = None
    dcr: float | None = None
    esr: float | None = None
    assignment: UUID | None = None
    coil_type: str | None = None
    wire_um: int | None = None
    missing_dcr: bool = False

    def wire(self, decimal: str) -> str:
        if self.wire_um is None:
            return ""
        return f"{self.wire_um / 1000:.1f}".replace(".", decimal)

    def engineering(self) -> tuple[Decimal | None, str]:
        if self.nominal is None:
            return None, ""
        power, unit = {
            "Capacitor": (6, "µF"),
            "Resistor": (0, "Ω"),
            "Inductor": (3, "mH"),
        }[self.kind]
        return Decimal(str(self.nominal)).scaleb(power), unit


@dataclass(frozen=True)
class Line:
    spec: Spec
    names: tuple[str, ...]
    disconnected: tuple[str, ...]
    estimates: tuple[str, ...] = ()

    def description(self, designations: bool) -> tuple[str, str]:
        """Keep inactive parts identifiable even if designations are hidden."""
        names = ", ".join(self.names)
        component = self.spec.kind
        if self.spec.state and self.spec.state != ComponentState.ACTIVE.value:
            if designations:
                names += f" ({self.spec.state})"
            else:
                component += f" ({self.spec.state})"
        if self.estimates:
            affected = (
                ", ".join(self.estimates)
                if designations
                else (f"{len(self.estimates)} of {len(self.names)}")
            )
            component += f" · DCR extrapolated ({affected})"
        return names, component


@dataclass(frozen=True)
class Bill:
    lines: tuple[Line, ...]
    speakers: int
    excluded: int

    @property
    def count(self) -> int:
        return sum(len(line.names) for line in self.lines)

    @property
    def summary(self) -> str:
        total = self.count * self.speakers
        return (
            f"{self.speakers} Loudspeaker{'s' if self.speakers != 1 else ''} · "
            f"{total} Component{'s' if total != 1 else ''}"
        )

    @property
    def note(self) -> str:
        if not self.excluded:
            return ""
        return f"{self.excluded} inactive per loudspeaker excluded"

    def table(
        self,
        hidden: frozenset[str] = frozenset(),
        decimal: str = ".",
        *,
        spreadsheet: bool = False,
    ) -> list[list[str]]:
        def number(value: Decimal | float | None) -> str:
            if value is None:
                return ""
            return format(Decimal(str(value)).normalize(), "f").replace(".", decimal)

        def text(value: str) -> str:
            if spreadsheet and (
                value.lstrip().startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠"))
                or value.startswith(("\r", "\n", "\t"))
            ):
                return "'" + value
            return value

        columns = ["Per speaker", "Total", "Component", "Value", "Unit", *OPTIONAL]
        coils = any(line.spec.coil_type or line.spec.wire_um for line in self.lines)
        if coils:
            columns.extend(("Coil type", "Wire (mm)"))
        keep = [
            i
            for i, title in enumerate(columns)
            if title not in hidden or title not in OPTIONAL
        ]
        out = [[columns[i] for i in keep]]
        for line in self.lines:
            spec = line.spec
            names, component = line.description("Designations" not in hidden)
            value, unit = spec.engineering()
            row = [
                str(len(line.names)),
                str(len(line.names) * self.speakers),
                text(component),
                number(value),
                unit,
                text(names),
                "Missing" if spec.missing_dcr else number(spec.dcr),
                number(spec.esr),
                number(spec.tolerance),
            ]
            if coils:
                row.extend((spec.coil_type or "", spec.wire(decimal)))
            out.append([row[i] for i in keep])
        return out

    def csv_bytes(
        self,
        hidden: frozenset[str] = frozenset(),
        delimiter: str = ";",
        decimal: str = ",",
    ) -> bytes:
        stream = StringIO(newline="")
        csv.writer(stream, delimiter=delimiter).writerows(
            self.table(hidden, decimal, spreadsheet=True)
        )
        return stream.getvalue().encode("utf-8")


def natural(name: str) -> tuple[str | tuple[int, str], ...]:
    return tuple(
        (len(chunk.lstrip("0")), chunk.lstrip("0")) if i % 2 else chunk.casefold()
        for i, chunk in enumerate(re.split("([0-9]+)", name))
    )


def bill(
    project: Project,
    *,
    speakers: int = 2,
    drivers: bool = False,
    inactive: bool = False,
    group: bool = True,
    sort: str = SORTS[0],
) -> Bill:
    """Check physical source paths before any bypass or open projection."""
    if type(speakers) is not int or speakers < 1 or sort not in SORTS:
        raise ValueError("Invalid purchasing options")
    circuit = project.active_version.circuit
    connected = set[UUID]()
    for source in circuit.components:
        if isinstance(source, ACVoltageSource):
            connected.update(driven_branches(circuit, source.component_id))
    groups: dict[tuple[Spec, str], list[str]] = {}
    disconnected = set[str]()
    estimates = set[str]()
    excluded = 0
    for part in circuit.components:
        if isinstance(part, ACVoltageSource):
            continue
        if isinstance(part, DriverElement):
            if not drivers:
                continue
            description = "Unassigned"
            if part.driver_id:
                d = project.get_driver(part.driver_id)
                description = " · ".join(
                    t
                    for t in (d.name, d.definition.manufacturer, d.definition.model)
                    if t
                )
            spec = Spec(
                "Driver · " + description,
                None,
                assignment=part.driver_id or part.component_id,
            )
        else:
            if not inactive and part.state != ComponentState.ACTIVE:
                excluded += 1
                continue
            state = part.state.value
            tol = (
                None
                if part.tolerance_percent is None
                else float(part.tolerance_percent)
            )
            if isinstance(part, Resistor):
                spec = Spec("Resistor", float(part.resistance_ohm), state, tol)
            elif isinstance(part, Capacitor):
                spec = Spec(
                    "Capacitor",
                    float(part.capacitance_f),
                    state,
                    tol,
                    esr=None if part.esr_ohm is None else float(part.esr_ohm),
                )
            elif isinstance(part, Inductor):
                if extrapolated(part):
                    estimates.add(part.reference)
                spec = Spec(
                    "Inductor",
                    float(part.inductance_h),
                    state,
                    tol,
                    coil_type=part.coil.family if part.coil else None,
                    wire_um=part.coil.wire_um if part.coil else None,
                    missing_dcr=part.missing_dcr,
                    dcr=None if part.dcr_ohm is None else float(part.dcr_ohm),
                )
        if part.component_id not in connected:
            disconnected.add(part.reference)
        groups.setdefault((spec, "" if group else part.reference), []).append(
            part.reference
        )
    lines = []
    for (spec, _), names in groups.items():
        names.sort(key=natural)
        lines.append(
            Line(
                spec,
                tuple(names),
                tuple(name for name in names if name in disconnected),
                tuple(name for name in names if name in estimates),
            )
        )
    lines.sort(
        key=lambda line: (
            "" if sort == SORTS[1] else line.spec.kind.split(" · ")[0],
            line.spec.nominal or 0 if sort == SORTS[2] else 0,
            natural(line.names[0]),
        )
    )
    return Bill(tuple(lines), speakers, excluded)
