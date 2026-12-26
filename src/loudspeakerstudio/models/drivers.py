"""Immutable driver data, project identities and unapplied simulation settings."""

from collections.abc import Sequence
from dataclasses import dataclass, field, fields
from enum import Enum
from uuid import UUID, uuid4

from ._identity import validate_id
from ._numeric import Scalar, finite_scalar
from .measurements import AcousticMeasurement, ImpedanceMeasurement, MeasurementPlane
from .specifications import Specifications

PASSIVE_RADIATOR = "Passive Radiator"


ELECTRICAL = frozenset(
    {
        "nominal_ohm",
        "re_ohm",
        "le_h",
        "z1k_ohm",
        "z10k_ohm",
        "bl_n_per_a",
        "qes",
        "qts",
        "rated_w",
        "peak_w",
    }
)


def is_radiator(classification: str | None) -> bool:
    """Recognize the catalog role even in older free-text classifications."""
    return (
        " ".join((classification or "").split()).casefold()
        == PASSIVE_RADIATOR.casefold()
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class ThieleSmallParameters:
    """Optional, manually supplied driver data in SI units.

    fs_hz is the resonance frequency, re_ohm the DC resistance and le_h the
    voice coil inductance. qms, qes and qts are dimensionless mechanical,
    electrical and total quality factors. vas_m3 is equivalent compliance
    volume, sd_m2 effective diaphragm area and mms_kg moving mass including
    air load. cms_m_per_n is suspension compliance, rms_kg_per_s mechanical
    resistance and bl_n_per_a force factor magnitude. xmax_m is the maximum
    linear excursion in one direction from rest. z1k_ohm and z10k_ohm are
    free-air terminal impedance magnitudes, including motion.

    None means unknown. Values must be finite and positive, except that
    inductance and excursion may be explicitly zero. Each value is validated
    independently. No missing or rounded specification is recalculated.
    """

    fs_hz: Scalar | None = None
    re_ohm: Scalar | None = None
    le_h: Scalar | None = None
    qms: Scalar | None = None
    qes: Scalar | None = None
    qts: Scalar | None = None
    vas_m3: Scalar | None = None
    sd_m2: Scalar | None = None
    mms_kg: Scalar | None = None
    cms_m_per_n: Scalar | None = None
    rms_kg_per_s: Scalar | None = None
    bl_n_per_a: Scalar | None = None
    z1k_ohm: Scalar | None = None
    z10k_ohm: Scalar | None = None
    xmax_m: Scalar | None = None

    def __post_init__(self) -> None:
        for parameter in fields(self):
            name = parameter.name
            supplied = getattr(self, name)
            if supplied is None:
                continue
            value = finite_scalar(name, supplied)
            if name in ("le_h", "xmax_m"):
                # Only an explicit zero may be stored as zero, even if a tiny
                # negative longdouble would round to negative zero.
                if supplied < 0:
                    raise ValueError(f"{name} must be non-negative")
                if value == 0 and supplied != 0:
                    raise ValueError(f"{name} is too small to retain in float64")
            elif value <= 0:
                raise ValueError(f"{name} must be strictly positive")
            object.__setattr__(self, name, value)


def _acoustic_measurements(
    measurements: Sequence[AcousticMeasurement],
) -> tuple[AcousticMeasurement, ...]:
    """Keep the supplied order and reject only fully identified duplicates."""
    if not isinstance(measurements, Sequence) or isinstance(
        measurements, (str, bytes, bytearray)
    ):
        raise TypeError(
            "acoustic_measurements must be a sequence of AcousticMeasurement"
        )

    snapshot = tuple(measurements)
    seen: set[tuple[MeasurementPlane, float]] = set()
    for index, measurement in enumerate(snapshot):
        if not isinstance(measurement, AcousticMeasurement):
            raise TypeError(
                f"acoustic_measurements[{index}] must be an AcousticMeasurement"
            )
        plane, angle = measurement.plane, measurement.angle_deg
        if plane is None or angle is None:
            continue
        if (plane, angle) in seen:
            raise ValueError(
                f"Duplicate {plane.value} acoustic measurement at {angle} degrees"
            )
        seen.add((plane, angle))
    return snapshot


@dataclass(frozen=True, slots=True, kw_only=True)
class DriverDefinition:
    """Reusable original data with an automatically generated non-nil UUID.

    All descriptive fields are optional text. The Passive Radiator classification
    excludes electrical assignments. A definition can start empty and be updated
    with dataclasses.replace, retaining its definition_id.

    The acoustic sequence is stored as a tuple sharing immutable measurements.
    A known plane and angle in degrees together must be unique. Records missing
    either field remain separate. Impedance and Thiele-Small data are optional
    and independent. Missing phase and missing measurements remain unknown.
    """

    definition_id: UUID = field(default_factory=uuid4)
    manufacturer: str | None = None
    model: str | None = None
    classification: str | None = None
    notes: str | None = None
    thiele_small: ThieleSmallParameters | None = None
    specifications: Specifications = Specifications()
    acoustic_measurements: Sequence[AcousticMeasurement] = ()
    impedance_measurement: ImpedanceMeasurement | None = None

    @property
    def passive(self) -> bool:
        return is_radiator(self.classification)

    def __post_init__(self) -> None:
        validate_id("definition_id", self.definition_id)
        if not isinstance(self.specifications, Specifications):
            raise TypeError("Expected Specifications")
        for name in ("manufacturer", "model", "classification", "notes"):
            value = getattr(self, name)
            if value is not None and not isinstance(value, str):
                raise TypeError(f"{name} must be a string or None")
        if self.thiele_small is not None and not isinstance(
            self.thiele_small, ThieleSmallParameters
        ):
            raise TypeError("thiele_small must be ThieleSmallParameters or None")
        if self.impedance_measurement is not None and not isinstance(
            self.impedance_measurement, ImpedanceMeasurement
        ):
            raise TypeError(
                "impedance_measurement must be an ImpedanceMeasurement or None"
            )
        object.__setattr__(
            self,
            "acoustic_measurements",
            _acoustic_measurements(self.acoustic_measurements),
        )


class HorizontalSymmetry(Enum):
    """Reflection policy for one project driver, independent of vertical data."""

    AUTOMATIC = "Automatic"
    ENABLED = "Enabled"
    DISABLED = "Disabled"


class Polarity(Enum):
    """Electrical polarity of a project driver in one crossover version."""

    NORMAL = "normal"
    INVERTED = "inverted"


@dataclass(frozen=True, slots=True, kw_only=True)
class DriverSimulationSettings:
    """Project-wide settings for one driver, shared across crossover versions.

    Level adjustment in dB and manual time offset in seconds are finite and
    signed. A positive finite target_distance_m in meters requests a distance
    correction. None disables it. Only distance ownership is provisional.
    Polarity belongs to the crossover version. No original data is modified.
    """

    level_adjustment_db: Scalar = 0.0
    time_offset_s: Scalar = 0.0
    target_distance_m: Scalar | None = None
    # None preserves the pre-schema-5 system-only policy for legacy inputs.
    horizontal_symmetry: HorizontalSymmetry | None = HorizontalSymmetry.AUTOMATIC

    def __post_init__(self) -> None:
        if self.horizontal_symmetry is not None and not isinstance(
            self.horizontal_symmetry, HorizontalSymmetry
        ):
            raise TypeError("Expected a horizontal symmetry policy")
        for name in ("level_adjustment_db", "time_offset_s"):
            object.__setattr__(self, name, finite_scalar(name, getattr(self, name)))
        if self.target_distance_m is not None:
            distance = finite_scalar("target_distance_m", self.target_distance_m)
            if distance <= 0:
                raise ValueError("target_distance_m must be strictly positive")
            object.__setattr__(self, "target_distance_m", distance)


@dataclass(frozen=True, slots=True, kw_only=True)
class Frame:
    """Optional rectangular mounting dimensions shared by project instances (mm)."""

    frame_width: int | None = None
    frame_height: int | None = None
    opening_width: int | None = None
    opening_height: int | None = None

    def __post_init__(self) -> None:
        for f in fields(self):
            value = getattr(self, f.name)
            if value is not None and (
                type(value) is not int or not 1 <= value <= 10**9
            ):
                raise ValueError("Enter positive whole millimetres.")

    @property
    def rectangular(self) -> bool:
        return bool(self.frame_width or self.frame_height)

    @property
    def slot(self) -> bool:
        return bool(self.opening_width or self.opening_height)


@dataclass(frozen=True, slots=True, kw_only=True)
class ProjectDriver:
    """One project instance with a required nonblank name and driver definition.

    A new instance receives its own non-nil UUID. Names may repeat. Replacing
    the name or settings with dataclasses.replace preserves driver_id. The
    instance holds an immutable definition directly, without a library lookup.
    Its settings hold the sole level adjustment for this driver across versions.
    """

    name: str
    definition: DriverDefinition
    driver_id: UUID = field(default_factory=uuid4)
    settings: DriverSimulationSettings = field(default_factory=DriverSimulationSettings)
    frame: Frame = Frame()
    library_id: UUID | None = None
    library_generation: UUID | None = None
    library_revision: int | None = None

    def __post_init__(self) -> None:
        validate_id("driver_id", self.driver_id)
        if any(
            value is not None
            for value in (
                self.library_id,
                self.library_generation,
                self.library_revision,
            )
        ):
            if (
                not isinstance(self.library_id, UUID)
                or not self.library_id.int
                or not isinstance(self.library_generation, UUID)
                or type(self.library_revision) is not int
                or not 1 <= self.library_revision < 2**63
            ):
                raise ValueError("Invalid library link.")
        if not isinstance(self.name, str):
            raise TypeError("name must be a string")
        if not self.name.strip():
            raise ValueError("name must contain at least one non-whitespace character")
        if not isinstance(self.definition, DriverDefinition):
            raise TypeError("definition must be a DriverDefinition")
        if not isinstance(self.frame, Frame):
            raise TypeError("Invalid mounting dimensions.")
        spec = self.definition.specifications
        if self.frame.rectangular and spec.diameter_m:
            raise ValueError("Clear the outer diameter or rectangular frame first.")
        if self.frame.slot and spec.cutout_m:
            raise ValueError("Clear the round or rectangular cutout first.")
        if not isinstance(self.settings, DriverSimulationSettings):
            raise TypeError("settings must be DriverSimulationSettings")
