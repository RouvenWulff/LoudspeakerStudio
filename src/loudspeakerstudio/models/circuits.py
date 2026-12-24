"""Immutable electrical topology for passive crossovers, independent of layout.

All components require a nonblank reference designator and have a stable
component_id. The positive_node_id and negative_node_id fields identify their
two terminals by role. Each holds a circuit node UUID or None for an open
terminal. On passive parts the roles only define a reference orientation.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import Enum
from fractions import Fraction
from math import isfinite
from uuid import UUID, uuid4

from ._identity import validate_id
from ._numeric import Scalar, finite_scalar
from .drivers import Polarity


class ComponentState(Enum):
    """Electrical treatment independent of physical placement."""

    ACTIVE = "Active"
    BYPASSED = "Bypassed"
    OPEN_CIRCUIT = "Open Circuit"


class ValueAdjustmentMode(Enum):
    """Per-component editing preference, independent of value and tolerance."""

    FREE = "free"
    E6 = "E6"
    E12 = "E12"
    E24 = "E24"


@dataclass(frozen=True, slots=True, kw_only=True)
class CircuitNode:
    """An ideal electrical junction. All terminals on this UUID are connected."""

    node_id: UUID = field(default_factory=uuid4)

    def __post_init__(self) -> None:
        validate_id("node_id", self.node_id)


def _nonnegative(name: str, supplied: Scalar) -> float:
    value = finite_scalar(name, supplied)
    if supplied < 0:
        raise ValueError(f"{name} must be non-negative")
    if value == 0 and supplied != 0:
        raise ValueError(f"{name} is too small to retain in float64")
    return value


def _validate_endpoints(nominal: float, percent: float) -> None:
    """Require finite positive float64 endpoints at nominal * (1 ± p/100)."""
    if percent >= 100:
        raise ValueError("tolerance_percent must be below 100 for a positive minimum")

    # Compute from the exact stored values and round only the endpoints.
    # An intermediate rounded factor could conceal overflow near float64 max.
    ratio = Fraction(percent) / 100
    value = Fraction(nominal)
    if float(value * (1 - ratio)) <= 0:
        raise ValueError("tolerance_percent makes the minimum round to zero")
    try:
        upper = float(value * (1 + ratio))
    except OverflowError as error:
        raise ValueError(
            "tolerance_percent makes the maximum overflow float64"
        ) from error
    if not isfinite(upper):
        raise ValueError("tolerance_percent must yield a finite maximum")


@dataclass(frozen=True, slots=True, kw_only=True)
class _TwoTerminal:
    reference: str
    component_id: UUID = field(default_factory=uuid4)
    positive_node_id: UUID | None = None
    negative_node_id: UUID | None = None

    def _validate_common(self) -> None:
        validate_id("component_id", self.component_id)
        if not isinstance(self.reference, str):
            raise TypeError("reference must be a string")
        if not self.reference.strip():
            raise ValueError("reference must contain a non-whitespace character")
        if self.positive_node_id is not None:
            validate_id("positive_node_id", self.positive_node_id)
        if self.negative_node_id is not None:
            validate_id("negative_node_id", self.negative_node_id)


@dataclass(frozen=True, slots=True, kw_only=True)
class _Passive(_TwoTerminal):
    state: ComponentState = ComponentState.ACTIVE
    tolerance_percent: Scalar | None = None
    adjustment_mode: ValueAdjustmentMode = ValueAdjustmentMode.FREE

    def _validate_passive(self, name: str, supplied: Scalar) -> None:
        self._validate_common()
        if not isinstance(self.state, ComponentState):
            raise TypeError("Expected ComponentState")
        if not isinstance(self.adjustment_mode, ValueAdjustmentMode):
            raise TypeError("adjustment_mode must be a ValueAdjustmentMode")
        nominal = finite_scalar(name, supplied)
        if nominal <= 0:
            raise ValueError(f"{name} must be strictly positive")
        object.__setattr__(self, name, nominal)
        if self.tolerance_percent is not None:
            percent = _nonnegative("tolerance_percent", self.tolerance_percent)
            _validate_endpoints(nominal, percent)
            object.__setattr__(self, "tolerance_percent", percent)


@dataclass(frozen=True, slots=True, kw_only=True)
class Resistor(_Passive):
    """Positive resistance in ohms with optional symmetric percentage tolerance.

    Use a shared node for an ideal short. No zero-ohm resistor is required.
    """

    resistance_ohm: Scalar

    def __post_init__(self) -> None:
        self._validate_passive("resistance_ohm", self.resistance_ohm)


COIL_TYPES = ("Air Core", "I-Core", "H-Core")
WIRE_UM = (700, 1000, 1400)


@dataclass(frozen=True, slots=True, kw_only=True)
class Coil:
    """Optional construction and frozen provenance, independent of the catalog."""

    family: str | None = None
    wire_um: int | None = None
    auto_dcr: bool = False
    relink_dcr_on_edit: bool = False
    auto_tolerance: bool = False
    source: str | None = None
    article: str | None = None
    revision: str | None = None

    def __post_init__(self) -> None:
        if self.family is not None and self.family not in COIL_TYPES:
            raise ValueError("Unsupported coil type")
        if self.wire_um is not None and (
            type(self.wire_um) is not int or self.wire_um not in WIRE_UM
        ):
            raise ValueError("Unsupported wire diameter")
        if type(self.auto_dcr) is not bool or type(self.auto_tolerance) is not bool:
            raise ValueError("Invalid automatic coil settings")
        if type(self.relink_dcr_on_edit) is not bool or (
            self.relink_dcr_on_edit and self.auto_dcr
        ):
            raise ValueError("Invalid pending resistance link")
        if self.auto_dcr or self.auto_tolerance:
            if self.family is None or self.wire_um is None:
                raise ValueError("Select a coil type and wire diameter first.")
        if self.source not in (
            None,
            "Empirical",
            "Quint Audio",
            "Jantzen Audio",
            "Interpolation",
        ):
            raise ValueError("Unknown resistance source")
        if self.source and not self.auto_dcr:
            raise ValueError("A manual resistance cannot have an automatic source")
        if self.article is not None and (
            self.source != "Jantzen Audio"
            or not isinstance(self.article, str)
            or len(self.article) != 8
            or self.article[3] != "-"
            or not self.article.replace("-", "").isascii()
            or not (self.article[:3] + self.article[4:]).isdigit()
        ):
            raise ValueError("Invalid coil article")
        if self.revision is not None and (
            not isinstance(self.revision, str)
            or not self.revision.isascii()
            or not self.revision.isprintable()
            or not 1 <= len(self.revision) <= 32
        ):
            raise ValueError("Invalid coil reference revision")
        if (self.revision is not None) != self.auto_dcr:
            raise ValueError("Unexpected or missing coil reference revision")


@dataclass(frozen=True, slots=True, kw_only=True)
class Inductor(_Passive):
    """Positive inductance in henries with optional non-negative DCR in ohms.

    None means unspecified DCR. Percentage tolerance applies to inductance only.
    """

    inductance_h: Scalar
    dcr_ohm: Scalar | None = None
    coil: Coil | None = None

    @property
    def missing_dcr(self) -> bool:
        return bool(self.coil and self.coil.auto_dcr and self.dcr_ohm is None)

    def __post_init__(self) -> None:
        self._validate_passive("inductance_h", self.inductance_h)
        if self.coil is not None:
            if not isinstance(self.coil, Coil):
                raise TypeError("Expected Coil")
            if self.coil.relink_dcr_on_edit and self.dcr_ohm is not None:
                raise ValueError("Only a cleared resistance can await relinking")
            if self.coil.auto_dcr and (
                (self.dcr_ohm is None) != (self.coil.source is None)
                or self.dcr_ohm == 0
            ):
                raise ValueError("Invalid automatic resistance")
            if self.coil.auto_tolerance and self.tolerance_percent is None:
                raise ValueError("Missing linked inductance tolerance")
        if self.dcr_ohm is not None:
            object.__setattr__(self, "dcr_ohm", _nonnegative("dcr_ohm", self.dcr_ohm))


@dataclass(frozen=True, slots=True, kw_only=True)
class Capacitor(_Passive):
    """Positive capacitance in farads with optional non-negative ESR in ohms.

    None means unspecified ESR. Percentage tolerance applies to capacitance only.
    """

    capacitance_f: Scalar
    esr_ohm: Scalar | None = None

    def __post_init__(self) -> None:
        self._validate_passive("capacitance_f", self.capacitance_f)
        if self.esr_ohm is not None:
            object.__setattr__(self, "esr_ohm", _nonnegative("esr_ohm", self.esr_ohm))


@dataclass(frozen=True, slots=True, kw_only=True)
class BassExtension:
    """Optional on-axis acoustic link owned by one driver symbol."""

    enabled: bool = False
    design: UUID | None = None
    chamber: UUID | None = None
    start_hz: float = 200.0
    end_hz: float = 250.0

    def __post_init__(self) -> None:
        if type(self.enabled) is not bool or (
            self.design is None and self.chamber is not None
        ):
            raise ValueError("Invalid enclosure link.")
        if self.design is not None:
            validate_id("design", self.design)
        if self.chamber is not None:
            validate_id("chamber", self.chamber)
        if (
            not 20
            <= finite_scalar("Start", self.start_hz)
            < finite_scalar("End", self.end_hz)
            <= 1000
        ):
            raise ValueError("Use 20 ≤ start < end ≤ 1000 Hz.")


@dataclass(frozen=True, slots=True, kw_only=True)
class DriverElement(_TwoTerminal):
    """Oriented speaker terminals with an optional ProjectDriver.driver_id.

    None leaves the assignment open. Only a project can resolve an assigned
    UUID and check measured impedance. The element owns no driver data.
    """

    driver_id: UUID | None = None
    # None inherits the version's legacy per-driver setting.
    polarity: Polarity | None = None
    extension: BassExtension | None = None

    def __post_init__(self) -> None:
        self._validate_common()
        if self.extension is not None and (
            self.driver_id is None or not isinstance(self.extension, BassExtension)
        ):
            raise ValueError("An enclosure link requires an assigned driver.")
        if self.polarity is not None and not isinstance(self.polarity, Polarity):
            raise TypeError("Expected a component polarity")
        if self.driver_id is not None:
            validate_id("driver_id", self.driver_id)


@dataclass(frozen=True, slots=True, kw_only=True)
class ACVoltageSource(_TwoTerminal):
    """Independent ideal source, positive terminal relative to negative.

    voltage_rms_v is a required non-negative RMS magnitude in volts. phase_deg
    is a finite phase in degrees relative to the common excitation reference.
    Zero degrees is the default. No power or load impedance is implied.
    """

    voltage_rms_v: Scalar
    phase_deg: Scalar = 0.0

    def __post_init__(self) -> None:
        self._validate_common()
        magnitude = _nonnegative("voltage_rms_v", self.voltage_rms_v)
        object.__setattr__(self, "voltage_rms_v", magnitude)
        object.__setattr__(
            self, "phase_deg", finite_scalar("phase_deg", self.phase_deg)
        )


Component = Resistor | Inductor | Capacitor | DriverElement | ACVoltageSource


def _snapshot[T](name: str, items: Sequence[T]) -> tuple[T, ...]:
    if not isinstance(items, Sequence) or isinstance(items, (str, bytes, bytearray)):
        raise TypeError(f"{name} must be an ordered sequence")
    return tuple(items)


@dataclass(frozen=True, slots=True, kw_only=True)
class Circuit:
    """Structurally validated circuit with optional ground and open terminals.

    Node and component sequences become immutable tuples. All internal UUIDs
    must be unique. Component references must be unique after trimming and
    case folding. Every connected terminal and the optional ground_node_id
    must identify a declared node. Shared node IDs encode all ideal wiring.
    Empty, disconnected and incomplete networks are valid editing states.
    Construction does not check solvability or simulation readiness.
    """

    nodes: Sequence[CircuitNode] = ()
    components: Sequence[Component] = ()
    ground_node_id: UUID | None = None

    def __post_init__(self) -> None:
        nodes = _snapshot("nodes", self.nodes)
        components = _snapshot("components", self.components)
        node_ids: set[UUID] = set()
        for index, node in enumerate(nodes):
            if not isinstance(node, CircuitNode):
                raise TypeError(f"nodes[{index}] must be a CircuitNode")
            if node.node_id in node_ids:
                raise ValueError(f"Duplicate node_id {node.node_id}")
            node_ids.add(node.node_id)

        if self.ground_node_id is not None:
            validate_id("ground_node_id", self.ground_node_id)
            if self.ground_node_id not in node_ids:
                raise ValueError("ground_node_id must refer to a declared circuit node")

        component_ids: set[UUID] = set()
        references: set[str] = set()
        for index, part in enumerate(components):
            if not isinstance(part, Component):
                raise TypeError(f"components[{index}] must be a supported component")
            if part.component_id in component_ids or part.component_id in node_ids:
                raise ValueError(f"Duplicate component_id {part.component_id}")
            component_ids.add(part.component_id)
            label = part.reference.strip().casefold()
            if label in references:
                raise ValueError(f"Duplicate reference designator {part.reference!r}")
            references.add(label)
            for role, connection in (
                ("positive", part.positive_node_id),
                ("negative", part.negative_node_id),
            ):
                if connection is not None and connection not in node_ids:
                    raise ValueError(
                        f"{part.reference} {role} terminal references "
                        f"unknown node {connection}"
                    )

        object.__setattr__(self, "nodes", nodes)
        object.__setattr__(self, "components", components)
