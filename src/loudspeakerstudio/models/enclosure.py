"""Portable enclosure alternatives and chamber membership and volume definitions."""

from dataclasses import dataclass, field, replace
from decimal import Decimal
from enum import StrEnum
from math import isfinite, sqrt
from uuid import UUID, uuid4, uuid5

from ._identity import validate_id
from ._numeric import finite_scalar
from .braces import Brace
from .cabinet import AXES, PANELS, Cabinet, check_quantity
from .drivers import is_radiator
from .partitions import Internal, Partition, subdivide
from .ports import Ends, Port, Shape, TuningMode, quantity


class ReflexMode(StrEnum):
    NEW = "new"
    FLAT = "flat"
    MANUAL = "manual"


@dataclass(frozen=True, slots=True)
class Capacitor:
    """One optional series element ahead of the complete driver array."""

    enabled: bool = False
    farads: float | None = None
    esr: float = 0.0

    def __post_init__(self) -> None:
        if type(self.enabled) is not bool or self.esr is None:
            raise ValueError("Invalid series capacitor.")
        quantity(self.farads)
        quantity(self.esr, zero=True)


class Principle(StrEnum):
    CLOSED = "closed_box"
    REFLEX = "bass_reflex"
    PASSIVE = "passive_radiator"


class Connection(StrEnum):
    SERIES = "series"
    PARALLEL = "parallel"


@dataclass(frozen=True, slots=True)
class Balanced:
    """A fixed hybrid. Pure connections retain their quantity-independent tags."""

    series: int
    parallel: int

    def __post_init__(self) -> None:
        if (
            any(
                type(n) is not int or not 2 <= n <= 512
                for n in (self.series, self.parallel)
            )
            or self.series * self.parallel > 512
        ):
            raise ValueError("Invalid series-parallel branch counts.")


type Topology = Connection | Balanced


def connections(count: int) -> tuple[Topology, ...]:
    """Enumerate equal branches in order of increasing series length."""
    if type(count) is not int or not 1 <= count <= 512:
        raise ValueError("Choose a quantity between 1 and 512.")
    if count == 1:
        return ()
    return (
        Connection.PARALLEL,
        *(Balanced(n, count // n) for n in range(2, count) if count % n == 0),
        Connection.SERIES,
    )


class WiringState(StrEnum):
    EMPTY = "empty"
    INCOMPATIBLE = "incompatible"
    UNSELECTED = "unselected"
    VALID = "valid"


@dataclass(frozen=True, slots=True)
class Wiring:
    quantity: int
    state: WiringState
    series: int | None = None
    parallel: int | None = None
    nominal_ohm: float | None = None


class VolumeMode(StrEnum):
    DIMENSIONS = "dimensions"
    NET = "net_volume"


@dataclass(frozen=True, slots=True)
class VolumeDefinition:
    """Created on first use of Net Volume, even if the value stays blank."""

    mode: VolumeMode
    manual_m3: Decimal | None

    def __post_init__(self) -> None:
        if not isinstance(self.mode, VolumeMode):
            raise ValueError("Unknown volume mode")
        value = self.manual_m3
        if value is not None and (
            not isinstance(value, Decimal)
            or not value.is_finite()
            or value <= 0
            or len(value.as_tuple().digits) > 64
            or not isfinite(float(value))
            or float(value) == 0
        ):
            raise ValueError("Enter a positive, finite net volume within range.")


class Role(StrEnum):
    DRIVER = "driver"
    RADIATOR = "passive_radiator"

    @classmethod
    def for_classification(cls, classification: str | None) -> "Role":
        return cls.RADIATOR if is_radiator(classification) else cls.DRIVER


def _name(value: str) -> None:
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > 160
        or not value.isprintable()
    ):
        raise ValueError("Enter a name of 1–160 printable characters.")


def _unique(base: str, names: set[str], *, copy: bool = False) -> str:
    number = 1
    while True:
        suffix = (
            (" copy" if number == 1 else f" copy {number}") if copy else f" {number}"
        )
        candidate = base[: 160 - len(suffix)] + suffix
        if candidate not in names:
            return candidate
        number += 1


def _validate(items: tuple[object, ...], kind: type, limit: int) -> None:
    if not isinstance(items, tuple) or not all(
        isinstance(item, kind) for item in items
    ):
        raise TypeError(f"Expected immutable {kind.__name__} entries")
    if len(items) > limit:
        raise ValueError(f"At most {limit} {kind.__name__} entries are supported.")


@dataclass(frozen=True, slots=True)
class Instance:
    """One placement of a project driver. Its ID owns local configuration,
    including displacement, added tuning mass and future mounting position."""

    driver_id: UUID
    role: Role
    id: UUID = field(default_factory=uuid4)

    displacement_m3: float | None = None
    added_kg: float | None = 0.0

    def __post_init__(self) -> None:
        check_quantity(self.displacement_m3)
        quantity(self.added_kg, zero=True)
        if self.role != Role.RADIATOR and self.added_kg != 0:
            raise ValueError("Added mass requires a passive radiator.")
        validate_id("instance", self.id)
        validate_id("driver", self.driver_id)
        if not isinstance(self.role, Role):
            raise ValueError("Unknown enclosure role")


class Alignment(StrEnum):
    CRITICAL = "critical"
    BESSEL = "bessel"
    BUTTERWORTH = "butterworth"
    USER = "user"

    @property
    def qtc(self) -> float | None:
        return {
            Alignment.CRITICAL: 0.5,
            Alignment.BESSEL: 1 / sqrt(3),
            Alignment.BUTTERWORTH: 1 / sqrt(2),
            Alignment.USER: None,
        }[self]


@dataclass(frozen=True, slots=True)
class SealedTuning:
    target: bool = False
    alignment: Alignment = Alignment.BUTTERWORTH
    custom: float | None = None
    axis: str = "height"

    def __post_init__(self) -> None:
        if (
            type(self.target) is not bool
            or not isinstance(self.alignment, Alignment)
            or self.axis not in AXES
        ):
            raise ValueError("Invalid closed-box tuning.")
        quantity(self.custom)

    @property
    def qtc(self) -> float | None:
        return self.alignment.qtc if self.alignment != Alignment.USER else self.custom


@dataclass(frozen=True, slots=True)
class Chamber:
    name: str
    principle: Principle = Principle.CLOSED
    instances: tuple[Instance, ...] = ()
    id: UUID = field(default_factory=uuid4)

    cabinet: Cabinet = Cabinet()
    volume: VolumeDefinition | None = None
    port: Port = Port()
    radiator_mode: TuningMode = TuningMode.FIXED
    radiator_target_hz: float | None = None

    connection: Topology | None = None
    sealed: SealedTuning = SealedTuning()
    reflex_mode: ReflexMode = ReflexMode.MANUAL
    initial: bool = False
    radiator_ql: float | None = None
    radiator_qa: float | None = None
    # Ordinary equal arrays use implicit IDs until one opening moves or differs.
    port_ids: tuple[UUID, ...] = ()
    individual: tuple[Port, ...] = ()
    hybrid: bool = False
    plan: VolumeDefinition | None = None
    empty_passive_plan: bool = False

    @property
    def openings(self) -> tuple[UUID, ...]:
        return self.port_ids or tuple(
            opening(self.id, n) for n in range(min(self.port.count, MAX_OPENINGS))
        )

    @property
    def ducts(self) -> tuple[tuple[UUID, Port], ...]:
        if self.principle != Principle.REFLEX:
            return ()
        return tuple(
            (uid, self.individual[n] if self.individual else self.port)
            for n, uid in enumerate(self.openings)
        )

    @property
    def issue(self) -> str:
        if self.mixed:
            return (
                "Different driver models share the same air volume. "
                "Add a partition or an internal chamber."
            )
        if self.hybrid:
            return (
                "Ports and passive radiators share one chamber. "
                "Separate them to simulate."
            )
        if self.principle == Principle.REFLEX and self.individual:
            return "Ports in the same chamber must have identical dimensions."
        if self.principle == Principle.PASSIVE and self.legacy_radiators:
            return "Passive radiators need one model and the same added mass."
        return ""

    def physical_loading(self) -> "Chamber":
        """An unpopulated passive plan is not a physical diaphragm."""
        if (
            self.volume_mode == VolumeMode.DIMENSIONS
            and self.principle == Principle.PASSIVE
            and not self.radiators
            and self.cabinet.geometry().clear
        ):
            return replace(self, principle=Principle.CLOSED, empty_passive_plan=True)
        return self

    def installed(
        self, ducts: tuple[tuple[UUID, Port], ...], passive: bool
    ) -> "Chamber":
        """Derive loading from mounted hardware. Preserve dormant tuning."""
        if not ducts:
            return replace(
                self,
                principle=Principle.PASSIVE if passive else Principle.CLOSED,
                empty_passive_plan=self.empty_passive_plan and not passive,
                port_ids=() if self.principle == Principle.REFLEX else self.port_ids,
                individual=()
                if self.principle == Principle.REFLEX
                else self.individual,
                hybrid=False,
                port=replace(self.port, count=1)
                if self.principle == Principle.REFLEX
                else self.port,
            )
        if len(ducts) > MAX_OPENINGS:
            raise ValueError("Too many physical ports to resolve.")
        ids = tuple(uid for uid, _ in ducts)
        ports = tuple(replace(p, count=len(ids)) for _, p in ducts)
        common = ports[0]
        distinct = any(port_signature(p) != port_signature(common) for p in ports[1:])
        if ids == tuple(opening(self.id, i) for i in range(len(ids))):
            ids = ()
        return replace(
            self,
            principle=Principle.REFLEX,
            port=common,
            empty_passive_plan=False,
            port_ids=ids,
            individual=ports if distinct else (),
            hybrid=passive,
        )

    def resize_ports(self, count: int) -> "Chamber":
        """Keep existing placements when resizing an acoustic plan."""
        if self.individual:
            raise ValueError("Resolve different ports in Cabinet Designer first.")
        port = replace(self.port, count=count, auto_size=False)
        if not self.port_ids:
            return replace(self, port=port)
        if count > MAX_OPENINGS:
            raise ValueError("Too many individual port assignments.")
        retained = self.port_ids[:count]
        return replace(
            self,
            port=port,
            port_ids=retained + tuple(uuid4() for _ in range(count - len(retained))),
        )

    def edit_duct(self, uid: UUID, port: Port, *, all_ports: bool = False) -> "Chamber":
        if uid not in self.openings or not self.ducts:
            raise ValueError("Select an installed port.")
        return self.installed(
            tuple(
                (key, port if key == uid or all_ports else p) for key, p in self.ducts
            ),
            self.hybrid,
        )

    @property
    def automatic(self) -> bool:
        return (
            self.principle == Principle.REFLEX and self.reflex_mode == ReflexMode.FLAT
        )

    @property
    def linked(self) -> bool:
        return self.targeting or self.automatic

    def manual(self) -> "Chamber":
        if self.automatic:
            return replace(self, reflex_mode=ReflexMode.MANUAL)
        if self.targeting:
            return replace(
                self, sealed=replace(self.sealed, target=False), initial=False
            )
        return replace(self, initial=False)

    def choose(self, principle: Principle) -> "Chamber":
        if principle == Principle.REFLEX and self.reflex_mode == ReflexMode.NEW:
            return replace(
                self,
                principle=principle,
                initial=False,
                reflex_mode=ReflexMode.FLAT,
                port=Port(
                    wall_m=0.002, mode=TuningMode.TARGET, whole_mm=True, auto_size=True
                ),
            )
        return replace(
            self,
            principle=principle,
            initial=False,
            hybrid=self.hybrid and principle == Principle.REFLEX,
        )

    @property
    def targeting(self) -> bool:
        return self.principle == Principle.CLOSED and self.sealed.target

    @property
    def drivers(self) -> tuple[Instance, ...]:
        return tuple(i for i in self.instances if i.role == Role.DRIVER)

    @property
    def radiators(self) -> tuple[Instance, ...]:
        return tuple(i for i in self.instances if i.role == Role.RADIATOR)

    @property
    def legacy_radiators(self) -> bool:
        """Only legacy files may carry independent models or mass values."""
        return len({(i.driver_id, i.added_kg) for i in self.radiators}) > 1

    def with_added_mass(self, kg: float | None) -> "Chamber":
        if (
            self.principle != Principle.PASSIVE
            or not self.radiators
            or self.legacy_radiators
        ):
            raise ValueError("Select one passive radiator model first.")
        return replace(
            self,
            radiator_mode=TuningMode.FIXED,
            instances=tuple(
                replace(i, added_kg=kg) if i.role == Role.RADIATOR else i
                for i in self.instances
            ),
        )

    @property
    def mixed(self) -> bool:
        return len({i.driver_id for i in self.drivers}) > 1

    def wiring(self, single: float | None, *, compatible: bool = True) -> Wiring:
        """Nominal load only, never an impedance curve or a circuit element."""
        n = len(self.drivers)
        if not n:
            return Wiring(0, WiringState.EMPTY)
        if self.mixed or not compatible:
            return Wiring(n, WiringState.INCOMPATIBLE)
        if n > 1 and self.connection is None:
            return Wiring(n, WiringState.UNSELECTED)
        series = (
            self.connection.series
            if isinstance(self.connection, Balanced)
            else n
            if self.connection == Connection.SERIES
            else 1
        )
        parallel = n // series
        rating = None
        if single is not None and isfinite(single) and single > 0:
            value = float(Decimal(str(single)) * series / parallel)
            if isfinite(value) and value > 0:
                rating = value
        return Wiring(n, WiringState.VALID, series, parallel, rating)

    def nominal(self, single: float | None) -> float | None:
        return self.wiring(single).nominal_ohm

    def with_instances(self, items: tuple[Instance, ...]) -> "Chamber":
        """Changing the population cannot silently reinterpret a fixed topology."""
        choice = self.connection
        if isinstance(choice, Balanced) and (
            sum(i.role == Role.DRIVER for i in items) != choice.series * choice.parallel
            or len({i.driver_id for i in items if i.role == Role.DRIVER}) > 1
        ):
            choice = None
        return replace(
            self,
            instances=items,
            connection=choice,
            hybrid=self.hybrid and any(i.role == Role.RADIATOR for i in items),
        )

    @property
    def volume_mode(self) -> VolumeMode:
        return self.volume.mode if self.volume else VolumeMode.DIMENSIONS

    def __post_init__(self) -> None:
        if type(self.empty_passive_plan) is not bool:
            raise ValueError("Invalid pending passive plan.")
        if self.plan and self.plan.mode != VolumeMode.DIMENSIONS:
            raise ValueError("Invalid retained air target.")
        if type(self.hybrid) is not bool or (
            self.hybrid and (self.principle != Principle.REFLEX or not self.radiators)
        ):
            raise ValueError("Invalid hybrid loading.")
        if self.port_ids and (
            len(self.port_ids) != self.port.count
            or len(set(self.port_ids)) != len(self.port_ids)
            or len(self.port_ids) > MAX_OPENINGS
        ):
            raise ValueError("Invalid port identities.")
        for uid in self.port_ids:
            validate_id("port", uid)
        if self.individual and (
            len(self.individual) != self.port.count
            or self.individual[0] != self.port
            or any(p.count != self.port.count for p in self.individual)
        ):
            raise ValueError("Invalid individual port data.")
        if self.connection is not None and not isinstance(
            self.connection, (Connection, Balanced)
        ):
            raise ValueError("Unknown driver connection.")
        if type(self.initial) is not bool or not isinstance(
            self.reflex_mode, ReflexMode
        ):
            raise ValueError("Invalid enclosure initialization.")
        if self.initial and not self.targeting:
            raise ValueError("Invalid initial alignment.")
        if not isinstance(self.sealed, SealedTuning):
            raise ValueError("Invalid closed-box settings.")
        if not isinstance(self.port, Port) or not isinstance(
            self.radiator_mode, TuningMode
        ):
            raise ValueError("Unknown tuning settings.")
        quantity(self.radiator_target_hz)
        quantity(self.radiator_ql)
        quantity(self.radiator_qa)
        if self.volume is not None and not isinstance(self.volume, VolumeDefinition):
            raise TypeError("Invalid volume definition")
        if not isinstance(self.cabinet, Cabinet):
            raise TypeError("Invalid cabinet")
        validate_id("chamber", self.id)
        _name(self.name)
        if not isinstance(self.principle, Principle):
            raise ValueError("Unknown enclosure principle")
        _validate(self.instances, Instance, 512)
        if isinstance(self.connection, Balanced) and (
            self.mixed
            or self.connection.series * self.connection.parallel != len(self.drivers)
        ):
            raise ValueError("Driver connection does not match the assigned drivers.")

    @property
    def active_instances(self) -> tuple[Instance, ...]:
        """Keep dormant radiators and their overrides for later restoration."""
        if self.principle == Principle.PASSIVE or self.hybrid:
            return self.instances
        return self.drivers

    def copy(self, name: str) -> "Chamber":
        return replace(
            self,
            name=name,
            port_ids=(),
            initial=False,
            id=uuid4(),
            instances=tuple(replace(x, id=uuid4()) for x in self.instances),
        )


def _selection(ids: tuple[UUID, ...], active: UUID | None) -> None:
    if (ids and active not in ids) or (not ids and active is not None):
        raise ValueError("Invalid enclosure selection")


def port_signature(p: Port) -> tuple[object, ...]:
    """Compare active dimensions, independent of mounting orientation."""
    bore = (
        (p.diameter_m,)
        if p.shape == Shape.ROUND
        else tuple(sorted((p.width_m or 0, p.height_m or 0)))
    )
    return (
        p.shape,
        bore,
        p.wall_m,
        p.ends,
        p.correction_m if p.ends == Ends.MANUAL else None,
        p.mode,
        p.length_m if p.mode == TuningMode.FIXED else (p.target_hz, p.whole_mm),
    )


def opening(chamber: UUID, index: int) -> UUID:
    """An opening follows its equal-duct slot across tuning changes."""
    return uuid5(chamber, f"port/{index}")


MAX_OPENINGS = 128
MAX_ENCLOSURE_ENTRIES = 8192


@dataclass(frozen=True, slots=True)
class Mount:
    """Mechanical centre in integral mm, seen from outside the named panel."""

    id: UUID
    face: str
    x: int
    y: int
    rotated: bool = False

    def __post_init__(self) -> None:
        validate_id("mount", self.id)
        if type(self.rotated) is not bool:
            raise ValueError("Invalid mounting rotation.")
        if self.face not in PANELS or any(
            type(n) is not int or abs(n) > 10**9 for n in (self.x, self.y)
        ):
            raise ValueError("Invalid mounting surface or centre.")


def physical_ids(
    chambers: tuple[Chamber, ...], independent: tuple[Instance, ...]
) -> tuple[UUID, ...]:
    active = {
        uid for c in chambers if c.principle == Principle.REFLEX for uid in c.openings
    }
    return (
        *(i.id for i in independent),
        *(i.id for c in chambers for i in c.instances),
        *(
            uid
            for c in chambers
            for uid in c.openings
            if c.principle == Principle.REFLEX or uid not in active
        ),
    )


@dataclass(frozen=True, slots=True)
class SimulationState:
    """Only independent acoustic variants remember one net volume per principle.

    Sealed alignment, duct and radiator tuning already have separate owners
    in Chamber. Never snapshot shared driver assignments or wiring here.
    """

    rank: int
    visible: bool = True
    color: str = ""
    volumes: tuple[tuple[Principle, VolumeDefinition], ...] = ()

    def __post_init__(self) -> None:
        if (
            type(self.rank) is not int
            or not 0 <= self.rank <= 8192
            or type(self.visible) is not bool
        ):
            raise ValueError("Invalid simulation appearance.")
        if (
            not isinstance(self.color, str)
            or self.color
            and (
                len(self.color) != 7
                or not self.color.startswith("#")
                or any(char not in "0123456789abcdefABCDEF" for char in self.color[1:])
            )
        ):
            raise ValueError("Invalid simulation colour.")
        if (
            not isinstance(self.volumes, tuple)
            or len(dict(self.volumes)) != len(self.volumes)
            or any(
                not isinstance(key, Principle)
                or not isinstance(volume, VolumeDefinition)
                or volume.mode != VolumeMode.NET
                for key, volume in self.volumes
            )
        ):
            raise ValueError("Invalid tuning history.")


@dataclass(frozen=True, slots=True)
class Variant:
    name: str
    chambers: tuple[Chamber, ...]
    selected: UUID | None
    id: UUID = field(default_factory=uuid4)

    voltage_rms_v: float = 2.83
    capacitor: Capacitor = Capacitor(farads=390e-6)
    resistance_ohm: float = 0.5
    shell: Cabinet | None = None
    independent: tuple[Instance, ...] = ()
    mounts: tuple[Mount, ...] = ()
    partitions: tuple[Partition, ...] = ()
    owners: tuple[UUID, ...] = ()
    internals: tuple[Internal, ...] = ()
    braces: tuple[Brace, ...] = ()
    include_manual: bool = False
    simulation: SimulationState | None = None
    cabinet_copy: bool = False

    @property
    def acoustic(self) -> bool:
        c = self.chamber
        return bool(
            not self.cabinet_copy
            and not self.physical
            and not self.constructed
            and not self.braces
            and len(self.chambers) == 1
            and c
            and c.volume_mode == VolumeMode.NET
            and not c.hybrid
            and not c.individual
            and c.drivers
            and not c.mixed
        )

    @property
    def constructed(self) -> bool:
        return bool(self.partitions or self.internals)

    @property
    def active_count(self) -> int:
        return len(self.independent) + sum(len(c.drivers) for c in self.chambers)

    @property
    def physical(self) -> bool:
        return bool(self.shell or self.independent or self.mounts)

    def revise(
        self,
        chambers: tuple[Chamber, ...],
        selected: UUID | None,
        independent: tuple[Instance, ...],
    ) -> "Variant":
        valid = set(physical_ids(chambers, independent)) if self.mounts else set()
        return replace(
            self,
            chambers=chambers,
            selected=selected,
            independent=independent,
            mounts=tuple(m for m in self.mounts if m.id in valid),
        )

    def __post_init__(self) -> None:
        if (
            type(self.cabinet_copy) is not bool
            or self.simulation is not None
            and (
                not isinstance(self.simulation, SimulationState)
                or self.cabinet_copy
                or self.physical
                or len(self.chambers) != 1
                or self.chambers[0].volume_mode != VolumeMode.NET
                or self.chambers[0].principle in dict(self.simulation.volumes)
            )
        ):
            raise ValueError("Invalid simulation state.")
        if self.resistance_ohm is None:
            raise ValueError("Missing series resistance.")
        quantity(self.resistance_ohm, zero=True)
        if not isinstance(self.capacitor, Capacitor):
            raise ValueError("Invalid series capacitor.")
        if finite_scalar("Input voltage", self.voltage_rms_v) <= 0:
            raise ValueError("Enter a positive RMS voltage.")
        validate_id("variant", self.id)
        _name(self.name)
        _validate(self.chambers, Chamber, 256)
        _selection(tuple(c.id for c in self.chambers), self.selected)
        _validate(self.mounts, Mount, 8192)
        _validate(self.independent, Instance, 512)
        if self.shell is not None and (
            not isinstance(self.shell, Cabinet)
            or not self.chambers
            or any(c.volume_mode != VolumeMode.NET for c in self.chambers)
        ):
            raise ValueError("A shared shell requires net chamber allocations.")
        if any(
            i.role != Role.DRIVER or i.displacement_m3 is not None
            for i in self.independent
        ):
            raise ValueError("A sealed-back driver requires an active project model.")
        if self.independent and not self.shell and len(self.chambers) != 1:
            raise ValueError("Select one cabinet for sealed-back drivers.")
        _validate(self.braces, Brace, 128)
        if (
            type(self.include_manual) is not bool
            or (self.include_manual and not self.braces)
            or not {b.room for b in self.braces} <= {c.id for c in self.chambers}
        ):
            raise ValueError("Check brace assignment and additional displacement.")
        _validate(self.partitions, Partition, 255)
        _validate(self.internals, Internal, 255)
        if self.constructed:
            if not self.shell:
                raise ValueError("Partitions require shared construction.")
            layout = subdivide(self.shell, self.partitions, self.internals)
            if (
                not layout.cells.keys() <= {c.id for c in self.chambers}
                or len(self.owners) != 3
                or not set(self.owners) <= layout.cells.keys()
            ):
                raise ValueError("Unknown chamber in partition layout.")
        elif self.owners:
            raise ValueError("Unexpected partition allocations.")
        if self.mounts or any(c.port_ids for c in self.chambers):
            ids = physical_ids(self.chambers, self.independent)
            if len(set(ids)) != len(ids) or len(
                {m.id for m in self.mounts} & set(ids)
            ) != len(self.mounts):
                raise ValueError("Unknown or duplicate physical component.")

    @property
    def driver_ids(self) -> frozenset[UUID]:
        return frozenset(i.driver_id for c in self.chambers for i in c.drivers)

    @property
    def chamber(self) -> Chamber | None:
        return next((c for c in self.chambers if c.id == self.selected), None)


@dataclass(frozen=True, slots=True)
class Enclosures:
    """A variant owns its chambers. Project driver definitions stay in the project."""

    variants: tuple[Variant, ...] = ()
    selected: UUID | None = None
    simulation_voltage: float | None = None

    @property
    def drive(self) -> float:
        """Retain old voltages. Initially use the first acoustic design."""
        return self.simulation_voltage or next(
            (v.voltage_rms_v for v in self.variants if v.acoustic), 2.83
        )

    def state(self, v: Variant) -> SimulationState:
        if v.simulation:
            return v.simulation
        used = {item.simulation.rank for item in self.variants if item.simulation}
        for item in self.variants:
            if not item.simulation and item.acoustic:
                rank = next(i for i in range(len(used) + 1) if i not in used)
                if item.id == v.id:
                    return SimulationState(rank)
                used.add(rank)
        raise ValueError("Select a volume simulation.")

    def present(self, uid: UUID, state: SimulationState) -> "Enclosures":
        v = next(item for item in self.variants if item.id == uid)
        if not v.acoustic:
            raise ValueError("Select an acoustic simulation.")
        return replace(
            self._update(replace(v, simulation=state)), simulation_voltage=self.drive
        )

    def __post_init__(self) -> None:
        if (
            self.simulation_voltage is not None
            and finite_scalar("Input voltage", self.simulation_voltage) <= 0
        ):
            raise ValueError("Enter a positive RMS voltage.")
        _validate(self.variants, Variant, MAX_ENCLOSURE_ENTRIES)
        ranks = [v.simulation.rank for v in self.variants if v.simulation]
        if len(set(ranks)) != len(ranks):
            raise ValueError("Duplicate simulation number.")
        _selection(tuple(v.id for v in self.variants), self.selected)
        ids = [v.id for v in self.variants]
        for v in self.variants:
            ids.extend(w.id for w in v.partitions)
            ids.extend(b.id for b in v.braces)
            ids.extend(i.id for i in v.independent)
            for c in v.chambers:
                ids.append(c.id)
                ids.extend(c.port_ids)
                ids.extend(i.id for i in c.instances)
        if len(ids) > MAX_ENCLOSURE_ENTRIES:
            raise ValueError("Too many enclosure entries in this project.")
        if len(set(ids)) != len(ids):
            raise ValueError("Duplicate enclosure identity")

    @property
    def variant(self) -> Variant | None:
        return next((v for v in self.variants if v.id == self.selected), None)

    @property
    def chamber(self) -> Chamber | None:
        v = self.variant
        return v.chamber if v else None

    def _variant(self) -> Variant:
        if not self.variant:
            raise ValueError("Select an enclosure variant first.")
        return self.variant

    def _chamber(self) -> Chamber:
        if not self.chamber:
            raise ValueError("Select an enclosure first.")
        return self.chamber

    def _update(self, updated: Variant) -> "Enclosures":
        return replace(
            self,
            variants=tuple(updated if v.id == updated.id else v for v in self.variants),
        )

    def _edit(self, updated: Chamber) -> "Enclosures":
        v = self._variant()
        return self._update(
            v.revise(
                tuple(updated if c.id == updated.id else c for c in v.chambers),
                v.selected,
                v.independent,
            )
        )

    def select_chamber(self, uid: UUID) -> "Enclosures":
        return self._update(replace(self._variant(), selected=uid))

    def add_variant(self, *, duplicate: bool = False) -> "Enclosures":
        names = {v.name for v in self.variants}
        if duplicate:
            source = self._variant()
            chambers = tuple(c.copy(c.name) for c in source.chambers)
            selected = next(
                (
                    b.id
                    for a, b in zip(source.chambers, chambers, strict=True)
                    if a.id == source.selected
                ),
                None,
            )
            independent = tuple(replace(i, id=uuid4()) for i in source.independent)
            mapping = {
                a.id: b.id for a, b in zip(source.independent, independent, strict=True)
            }
            # Dormant opening numbers may also be live in a different room.
            pairs = list(zip(source.chambers, chambers, strict=True))
            for old, duplicate_room in sorted(
                pairs, key=lambda pair: pair[0].principle == Principle.REFLEX
            ):
                mapping.update(zip(old.openings, duplicate_room.openings, strict=True))
                mapping.update(
                    (a.id, b.id)
                    for a, b in zip(
                        old.instances, duplicate_room.instances, strict=True
                    )
                )
            rooms = {a.id: b.id for a, b in zip(source.chambers, chambers, strict=True)}
            new = Variant(
                _unique(source.name, names, copy=True),
                chambers,
                selected,
                voltage_rms_v=source.voltage_rms_v,
                capacitor=source.capacitor,
                resistance_ohm=source.resistance_ohm,
                shell=source.shell,
                braces=tuple(
                    replace(b, room=rooms[b.room], id=uuid4()) for b in source.braces
                ),
                include_manual=source.include_manual,
                cabinet_copy=source.cabinet_copy,
                partitions=tuple(
                    replace(w, id=uuid4(), source=rooms[w.source], other=rooms[w.other])
                    for w in source.partitions
                ),
                owners=tuple(rooms[i] for i in source.owners),
                internals=tuple(
                    replace(w, source=rooms[w.source], other=rooms[w.other])
                    for w in source.internals
                ),
                independent=independent,
                mounts=tuple(replace(m, id=mapping[m.id]) for m in source.mounts),
            )
        else:
            first = Chamber("Chamber 1")
            new = Variant(_unique("Variant", names), (first,), first.id)
        result = replace(self, variants=(*self.variants, new), selected=new.id)
        if duplicate and source.acoustic:
            result = result.present(
                new.id,
                replace(
                    self.state(source),
                    rank=result.state(new).rank,
                    visible=True,
                    color="",
                ),
            )
        return result

    def set_capacitor(self, capacitor: Capacitor) -> "Enclosures":
        return self._update(replace(self._variant(), capacitor=capacitor))

    def set_resistance(self, ohms: float) -> "Enclosures":
        return self._update(replace(self._variant(), resistance_ohm=ohms))

    def set_voltage(self, voltage: float) -> "Enclosures":
        """Historical per-design excitation, used by construction views only."""
        return self._update(replace(self._variant(), voltage_rms_v=voltage))

    def rename_variant(self, name: str) -> "Enclosures":
        return self._update(replace(self._variant(), name=name))

    def delete_variant(self) -> "Enclosures":
        v = self._variant()
        remaining = tuple(x for x in self.variants if x.id != v.id)
        return replace(
            self,
            variants=remaining,
            selected=remaining[0].id if remaining else None,
            simulation_voltage=self.drive
            if v.acoustic and remaining
            else self.simulation_voltage,
        )

    def add_chamber(self, *, duplicate: bool = False) -> "Enclosures":
        v = self._variant()
        names = {c.name for c in v.chambers}
        if duplicate:
            source = self._chamber()
            new = source.copy(_unique(source.name, names, copy=True))
        else:
            new = Chamber(
                _unique("Chamber", names),
                volume=VolumeDefinition(VolumeMode.NET, None) if v.shell else None,
            )
        return self._update(replace(v, chambers=(*v.chambers, new), selected=new.id))

    def rename_chamber(self, name: str) -> "Enclosures":
        return self._edit(replace(self._chamber(), name=name))

    def delete_chamber(self) -> "Enclosures":
        v = self._variant()
        chamber = self._chamber()
        remaining = tuple(c for c in v.chambers if c.id != chamber.id)
        return self._update(
            v.revise(remaining, remaining[0].id if remaining else None, v.independent)
        )

    def configure(self, principle: Principle) -> "Enclosures":
        c = self._chamber()
        v = self._variant()
        if not v.simulation or c.principle == principle:
            return self._edit(c.choose(principle))
        memory = dict(v.simulation.volumes)
        assert c.volume
        memory[c.principle] = c.volume
        updated = replace(c.choose(principle), volume=memory.pop(principle, c.volume))
        state = replace(v.simulation, volumes=tuple(memory.items()))
        return self._update(replace(v, chambers=(updated,), simulation=state))

    def set_sealed(self, settings: SealedTuning) -> "Enclosures":
        return self._edit(replace(self._chamber(), sealed=settings, initial=False))

    def start_design(self) -> "Enclosures":
        return self._edit(
            replace(self._chamber(), initial=True, reflex_mode=ReflexMode.NEW)
        )

    def set_reflex(self, auto: bool) -> "Enclosures":
        c = self._chamber()
        if c.principle != Principle.REFLEX:
            raise ValueError("Select Bass Reflex.")
        return self._edit(
            replace(
                c,
                reflex_mode=ReflexMode.FLAT if auto else ReflexMode.MANUAL,
                port=replace(c.port, mode=TuningMode.TARGET, whole_mm=True)
                if auto
                else c.port,
            )
        )

    def keep_dimensions(self) -> "Enclosures":
        """A physical component edit must not resize a constructed cabinet."""
        c = self._chamber()
        return (
            self.unlink()
            if c.linked and c.volume_mode == VolumeMode.DIMENSIONS
            else self
        )

    def unlink(self) -> "Enclosures":
        return self._edit(self._chamber().manual())

    def set_volume(
        self, definition: VolumeDefinition, *, keep_target: bool = False
    ) -> "Enclosures":
        chamber = self._chamber()
        if not keep_target and definition != chamber.volume:
            chamber = chamber.manual()
        elif keep_target:
            chamber = replace(chamber, initial=False)
        return self._edit(replace(chamber, volume=definition))

    def set_tuning(self, chamber: Chamber) -> "Enclosures":
        current = self._chamber()
        if current.port_ids != chamber.port_ids:
            shared = min(len(current.port_ids), len(chamber.port_ids))
            if (
                not shared
                or current.port.count == chamber.port.count
                or current.port_ids[:shared] != chamber.port_ids[:shared]
            ):
                raise ValueError("Select the original port array.")
        # Reject stale editors rather than replacing assignments or geometry.
        if (
            len(current.instances) != len(chamber.instances)
            or replace(
                chamber,
                port=current.port,
                port_ids=current.port_ids,
                radiator_mode=current.radiator_mode,
                radiator_target_hz=current.radiator_target_hz,
                radiator_ql=current.radiator_ql,
                radiator_qa=current.radiator_qa,
                instances=tuple(
                    replace(new, added_kg=old.added_kg)
                    for old, new in zip(
                        current.instances, chamber.instances, strict=True
                    )
                ),
            )
            != current
        ):
            raise ValueError("Select the original enclosure first.")
        if (chamber.legacy_radiators or current.legacy_radiators) and (
            current.radiators != chamber.radiators
            or current.radiator_mode != chamber.radiator_mode
            or current.radiator_target_hz != chamber.radiator_target_hz
        ):
            raise ValueError("Confirm one radiator model and a common mass first.")
        if chamber.automatic and (
            chamber.port.mode != TuningMode.TARGET
            or chamber.port.target_hz != current.port.target_hz
            or chamber.port.length_m != current.port.length_m
        ):
            chamber = chamber.manual()
        return self._edit(chamber)

    def place(self, mount: Mount, visible: tuple[Mount, ...] = ()) -> "Enclosures":
        """Freeze provisional neighbours too, keeping dormant assignments intact."""
        v = self._variant()
        positions = {m.id: m for m in (*v.mounts, *visible, mount)}
        return self._update(replace(v, mounts=tuple(positions.values())))

    def sealed_back(self, driver: UUID) -> "Enclosures":
        v = self._variant()
        if len(v.chambers) != 1 and not v.shell:
            raise ValueError("Select a single cabinet first.")
        return self._update(
            replace(v, independent=(*v.independent, Instance(driver, Role.DRIVER)))
        )

    def remove_back(self, uid: UUID) -> "Enclosures":
        v = self._variant()
        return self._update(
            v.revise(
                v.chambers, v.selected, tuple(i for i in v.independent if i.id != uid)
            )
        )

    def set_cabinet(self, cabinet: Cabinet) -> "Enclosures":
        v = self._variant()
        if v.shell:
            return self._update(replace(v, shell=cabinet))
        return self._edit(replace(self._chamber(), cabinet=cabinet, initial=False))

    def override(self, uid: UUID, value: float | None) -> "Enclosures":
        chamber = self._chamber()
        if not any(i.id == uid for i in chamber.instances):
            raise ValueError("Unknown driver instance")
        return self._edit(
            replace(
                chamber,
                instances=tuple(
                    replace(i, displacement_m3=value) if i.id == uid else i
                    for i in chamber.instances
                ),
            )
        )

    def clear_drivers(self) -> "Enclosures":
        c = self._chamber()
        return self._edit(
            c.with_instances(tuple(i for i in c.instances if i.role != Role.DRIVER))
        )

    def quantity(self, count: int) -> "Enclosures":
        """Keep retained IDs and displacement overrides in insertion order."""
        c = self._chamber()
        drivers = c.drivers
        if not drivers or c.mixed:
            raise ValueError("Select one driver model first.")
        if type(count) is not int or not 1 <= count <= 512:
            raise ValueError("Choose a quantity between 1 and 512.")
        removed = {i.id for i in drivers[count:]}
        items = tuple(i for i in c.instances if i.id not in removed)
        extra = tuple(
            Instance(drivers[0].driver_id, Role.DRIVER)
            for _ in range(count - len(drivers))
        )
        return self._edit(c.with_instances(items + extra))

    def radiator_quantity(self, driver_id: UUID, count: int) -> "Enclosures":
        """Preserve retained overrides. Only the added mass is shared."""
        c = self._chamber()
        group = c.radiators
        if (
            c.principle != Principle.PASSIVE
            or not group
            or c.legacy_radiators
            or group[0].driver_id != driver_id
        ):
            raise ValueError("Select one passive radiator model first.")
        if type(count) is not int or not 1 <= count <= 512:
            raise ValueError("Choose a quantity between 1 and 512.")
        removed = {i.id for i in group[count:]}
        items = tuple(i for i in c.instances if i.id not in removed)
        extra = tuple(
            Instance(driver_id, Role.RADIATOR, added_kg=group[0].added_kg)
            for _ in range(count - len(group))
        )
        return self._edit(c.with_instances(items + extra))

    def connect(self, connection: Topology) -> "Enclosures":
        c = self._chamber()
        if c.mixed or len(c.drivers) < 2:
            raise ValueError("Use multiple identical drivers.")
        return self._edit(replace(c, connection=connection))

    def assign(
        self, driver_id: UUID, role: Role, *, replace_model: bool = False
    ) -> "Enclosures":
        c = self._chamber()
        if role == Role.DRIVER and any(i.driver_id != driver_id for i in c.drivers):
            if not replace_model:
                raise ValueError(
                    "Confirm replacement of the existing driver model first."
                )
            items = tuple(
                replace(i, driver_id=driver_id, displacement_m3=None)
                if i.role == Role.DRIVER and i.driver_id != driver_id
                else i
                for i in c.instances
            )
            return self._edit(c.with_instances(items))
        if role == Role.RADIATOR:
            if c.principle != Principle.PASSIVE:
                raise ValueError("Select the Passive Radiator principle first.")
            if c.radiators:
                if not c.legacy_radiators and c.radiators[0].driver_id == driver_id:
                    return self.radiator_quantity(driver_id, len(c.radiators) + 1)
                if not replace_model:
                    raise ValueError(
                        "Confirm replacement of the passive radiator model first."
                    )
                items = tuple(
                    replace(
                        i,
                        driver_id=driver_id,
                        added_kg=0.0,
                        displacement_m3=i.displacement_m3
                        if i.driver_id == driver_id
                        else None,
                    )
                    if i.role == Role.RADIATOR
                    else i
                    for i in c.instances
                )
                return self._edit(
                    replace(
                        c.with_instances(items),
                        radiator_mode=TuningMode.FIXED,
                        radiator_target_hz=None,
                    )
                )
        return self._edit(c.with_instances((*c.instances, Instance(driver_id, role))))

    def clear_radiators(self) -> "Enclosures":
        c = self._chamber()
        if c.principle != Principle.PASSIVE:
            raise ValueError("Select the Passive Radiator principle first.")
        updated = c.with_instances(c.drivers)
        if c.volume_mode == VolumeMode.DIMENSIONS and c.cabinet.geometry().clear:
            updated = updated.installed((), False)
        return self._edit(updated)

    def unassign(self, uid: UUID) -> "Enclosures":
        c = self._chamber()
        remaining = tuple(x for x in c.instances if x.id != uid)
        if len(remaining) == len(c.instances):
            raise ValueError("Unknown driver instance")
        updated = c.with_instances(remaining)
        if (
            c.volume_mode == VolumeMode.DIMENSIONS
            and c.cabinet.geometry().clear
            and (c.hybrid or c.principle == Principle.PASSIVE)
        ):
            updated = updated.installed(c.ducts, bool(updated.radiators))
        return self._edit(updated)
