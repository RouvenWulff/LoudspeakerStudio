"""Directional system responses and normalized spatial means. See docs/spinorama.md."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import Enum
from math import log, pi, sin
from typing import Self, cast

import numpy as np
from numpy.typing import NDArray

from loudspeakerstudio.models import MeasurementPlane
from loudspeakerstudio.models._numeric import Samples, Scalar, as_float64, finite_scalar
from loudspeakerstudio.models.measurement_evidence import mismatch, physical

from .frequency import evaluation_frequencies
from .summation import ReferenceGroup, SummationResult

type Real = NDArray[np.float64]
type PhysicalKey = tuple[str, float]


class InputKind(Enum):
    """Caller evidence for a directly supplied whole-system spectrum."""

    UNSPECIFIED = "unspecified"
    MEASURED = "measured"
    ANALYTICAL = "analytical"


@dataclass(frozen=True, slots=True)
class Direction:
    """Original polar coordinate on one of two orthogonal great circles."""

    plane: MeasurementPlane
    angle_deg: float
    key: PhysicalKey = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        if not isinstance(self.plane, MeasurementPlane):
            raise TypeError("Expected a measurement plane")
        object.__setattr__(self, "angle_deg", finite_scalar("angle", self.angle_deg))
        # Identify full turns and shared axes once, without snapping.
        object.__setattr__(self, "key", physical(self.plane, self.angle_deg))


@dataclass(frozen=True, slots=True)
class SpatialReference:
    """Caller attests comparable system, drive, distance and amplitude scale."""

    group: ReferenceGroup
    absolute: bool

    def __post_init__(self) -> None:
        if not isinstance(self.group, ReferenceGroup):
            raise TypeError("Expected a reference group")
        if not isinstance(self.absolute, bool):
            raise TypeError("Expected an explicit absolute flag")


def _levels(data: Samples, hz: Real) -> Real:
    # Only an explicit negative infinity may denote silence. Validate finite
    # entries before conversion so an overflow cannot manufacture silence.
    values = np.asarray(data)
    if values.shape != hz.shape or values.dtype.kind not in "iuf":
        raise ValueError("Expected one real level per frequency")
    if np.ma.is_masked(data):
        raise ValueError("Missing level samples")
    silent = np.isneginf(values)
    if not silent.any():
        return as_float64("level_db", data)
    if isinstance(data, Sequence):
        finite = as_float64(
            "level_db", [x for x in cast(Sequence[Scalar], data) if not np.isneginf(x)]
        )
    else:
        finite = as_float64("level_db", values[~silent])
    result = np.full(hz.shape, -np.inf)
    result[~silent] = finite
    return result


@dataclass(frozen=True, slots=True, eq=False, init=False)
class DirectionalResponse:
    """One complete system magnitude spectrum or a coherent engine result."""

    direction: Direction
    reference: SpatialReference
    source: SummationResult | None
    input_kind: InputKind
    supports: tuple["DirectionalResponse", ...]
    _hz: bytes = field(repr=False)
    _db: bytes = field(repr=False)

    def __init__(
        self,
        direction: Direction,
        reference: SpatialReference,
        frequency_hz: Samples,
        level_db: Samples,
        *,
        source: SummationResult | None = None,
        input_kind: InputKind = InputKind.UNSPECIFIED,
        supports: tuple["DirectionalResponse", ...] = (),
    ) -> None:
        if not isinstance(direction, Direction) or not isinstance(
            reference, SpatialReference
        ):
            raise TypeError("Expected a direction and spatial reference")
        if not isinstance(input_kind, InputKind) or (
            (source is not None or supports) and input_kind is not InputKind.UNSPECIFIED
        ):
            raise ValueError("Only direct system inputs can declare their origin")
        object.__setattr__(self, "input_kind", input_kind)
        hz = evaluation_frequencies(frequency_hz)
        if np.any(hz[1:] <= hz[:-1]):
            raise ValueError("Frequencies must be strictly increasing")
        levels = _levels(level_db, hz)
        if supports:
            if (
                source is not None
                or len(supports) != 2
                or any(
                    (r.supports and r.reflected_from is None)
                    or r.reference != reference
                    or not np.array_equal(hz, r.frequency_hz)
                    for r in supports
                )
            ):
                raise ValueError("Expected two compatible non-interpolated supports")
            _check_sources([(r, 1.0) for r in supports])
        object.__setattr__(self, "supports", tuple(supports))
        if source is not None:
            total = source.total
            if (
                source.status != "complete"
                or total is None
                or direction != Direction(source.plane, source.angle_deg)
                or reference.absolute != total.absolute
                or not np.array_equal(hz, total.frequency_hz)
                or not np.array_equal(levels, total.level_db)
            ):
                raise ValueError("Spectrum or reference disagrees with coherent sum")
        object.__setattr__(self, "direction", direction)
        object.__setattr__(self, "reference", reference)
        object.__setattr__(self, "source", source)
        object.__setattr__(self, "_hz", hz.tobytes())
        object.__setattr__(self, "_db", levels.tobytes())

    @property
    def driver_mirrored(self) -> bool:
        """Whether any input to this coherent sum used a mirrored recording."""
        return self.source is not None and any(
            path.mirrored for path in self.source.individuals.values()
        )

    @property
    def reflected_from(self) -> "DirectionalResponse | None":
        """A single support records an exact reflection of an original."""
        return self.supports[0] if len(self.supports) == 1 else None

    def _reflect(self) -> Self:
        """Share immutable buffers without relabelling a coherent sum."""
        plane, angle = self.direction.key
        if self.supports or plane == "axis":
            raise ValueError("Only original off-axis responses can be reflected")
        result = object.__new__(type(self))
        object.__setattr__(result, "direction", Direction(self.direction.plane, -angle))
        object.__setattr__(result, "reference", self.reference)
        object.__setattr__(result, "source", None)
        object.__setattr__(result, "input_kind", InputKind.UNSPECIFIED)
        object.__setattr__(result, "supports", (self,))
        object.__setattr__(result, "_hz", self._hz)
        object.__setattr__(result, "_db", self._db)
        return result

    @classmethod
    def from_sum(cls, result: SummationResult, group: ReferenceGroup) -> Self:
        """Keep complex values, original references and diagnostics accessible."""
        if result.status != "complete" or result.total is None:
            raise ValueError(f"Directional sum is {result.status}")
        total = result.total
        return cls(
            Direction(result.plane, result.angle_deg),
            SpatialReference(group, total.absolute),
            total.frequency_hz,
            total.level_db,
            source=result,
        )

    @property
    def frequency_hz(self) -> Real:
        return np.frombuffer(self._hz, np.float64)

    @property
    def level_db(self) -> Real:
        return np.frombuffer(self._db, np.float64)


@dataclass(frozen=True, slots=True, eq=False)
class SpatialAverage:
    """Normalized levels and the positive-weight observations supporting them."""

    contributions: tuple[tuple[DirectionalResponse, float], ...]
    _db: bytes = field(repr=False)
    _correction: bytes | None = field(default=None, repr=False)
    _peak: bytes | None = field(default=None, repr=False)

    @property
    def reference(self) -> SpatialReference:
        return self.contributions[0][0].reference

    @property
    def frequency_hz(self) -> Real:
        return self.contributions[0][0].frequency_hz

    @property
    def level_db(self) -> Real:
        return np.frombuffer(self._db, np.float64)


def _mean(
    levels: Real,
    weights: Real,
    *,
    correction: Real | None = None,
    peak_out: Real | None = None,
) -> Real:
    # Center before logarithmic weight addition. A tiny weight can still
    # dominate if it belongs to a loud direction. Never form w / sum(w).
    peak = levels.max(axis=0)
    if peak_out is not None:
        peak_out[:] = peak
    active = np.isfinite(peak)
    if not active.any():
        return peak
    db_per_neper = 10 / log(10)
    log_w = np.log(weights)
    log_w -= log_w.max()
    # Opposite binary64 extremes can give -inf in the subtraction. Even
    # the largest representable weight ratio cannot recover such a term.
    with np.errstate(over="ignore", under="ignore"):
        # Boolean column selection transposes the temporary storage.
        # Keep frequencies contiguous when no silent column needs removal.
        selected = levels if active.all() else levels[:, active]
        offsets = selected - peak[active]
        offsets /= db_per_neper
        offsets += log_w[:, None]
        numerator = np.logaddexp.reduce(offsets, axis=0)
        denominator = np.logaddexp.reduce(log_w)
        offset = db_per_neper * (numerator - denominator)
        if correction is not None:
            # Keep the pre-addition term. Subtracting rounded absolute
            # levels later would lose small contrasts at extreme offsets.
            correction[active] = offset
        peak[active] += offset
    if not np.isfinite(peak[active]).all():
        raise ValueError("Spatial mean outside numerical range")
    return peak


def _check_sources(selected: Sequence[tuple[DirectionalResponse, float]]) -> None:
    """A spatial assertion cannot override conflicting engine evidence."""
    sources = [
        source
        for observation, _ in selected
        for support in observation.supports or (observation,)
        if (source := (support.reflected_from or support).source) is not None
    ]
    if len({(s.project_id, s.version_id) for s in sources}) > 1:
        raise ValueError("Different project or version")
    if conflict := mismatch(c for source in sources for c in source.conditions):
        raise ValueError(conflict)
    if selected[0][0].reference.absolute:
        return
    refs = [ref for s in sources for ref in s.references.values()]
    if len({r.amplitude.name for r in refs if r.amplitude is not None}) > 1:
        raise ValueError("Incompatible relative amplitude groups")
    acoustic = [r.acoustic for r in refs]
    if any(a.preserve_level for a in acoustic):
        known = [a for a in acoustic if a.voltage_rms_v is not None]
        if len({a.voltage_rms_v for a in known}) > 1 or any(
            not a.preserve_level for a in known
        ):
            raise ValueError("Incompatible excitation for unscaled levels")


def energetic_average(
    required: Sequence[tuple[Direction, Scalar]],
    observations: Sequence[DirectionalResponse],
) -> SpatialAverage:
    """Average exactly the requested support. Missing positive weights fail."""
    weights: dict[PhysicalKey, float] = {}
    for direction, raw in required:
        if not isinstance(direction, Direction):
            raise TypeError("Expected a direction")
        weight = finite_scalar("weight", raw)
        if weight < 0 or (weight == 0 and raw != 0):
            raise ValueError("Expected a non-negative representable weight")
        if direction.key in weights:
            raise ValueError(f"Duplicate weight for {direction.key}")
        weights[direction.key] = weight
    if not any(weights.values()):
        raise ValueError("At least one positive weight is required")

    available: dict[PhysicalKey, DirectionalResponse] = {}
    for response in observations:
        if not isinstance(response, DirectionalResponse):
            raise TypeError("Expected directional system responses")
        key = response.direction.key
        if key in available:
            raise ValueError(f"Multiple observations for {key}, select one explicitly")
        if key not in weights:
            raise ValueError(f"Unrequested observation for {key}")
        available[key] = response

    return _average(sorted(weights.items()), available)


def _average(
    required: Sequence[tuple[PhysicalKey, float]],
    available: dict[PhysicalKey, DirectionalResponse],
) -> SpatialAverage:
    """Reduce validated weights in canonical order, retaining the peak for DI."""
    selected: list[tuple[DirectionalResponse, float]] = []
    for key, weight in required:
        if not weight:
            continue
        if key not in available:
            raise ValueError(f"Missing positive-weight observation for {key}")
        response = available[key]
        if selected:
            first = selected[0][0]
            if response.reference != first.reference:
                raise ValueError("Incompatible spatial references")
            if response._hz != first._hz:
                raise ValueError("A common frequency grid is required")
        selected.append((response, weight))
    _check_sources(selected)
    levels = np.stack([r.level_db for r, _ in selected])
    correction = np.zeros(levels.shape[1])
    peak = np.empty_like(correction)
    result = _mean(
        levels, np.array([w for _, w in selected]), correction=correction, peak_out=peak
    )
    return SpatialAverage(
        tuple(selected), result.tobytes(), correction.tobytes(), peak.tobytes()
    )


def solid_angle_sr(
    polar_low_rad: Scalar, polar_high_rad: Scalar, azimuth_span_rad: Scalar
) -> float:
    """Area on the unit sphere for explicit colatitude bounds and azimuth width."""
    low = finite_scalar("polar_low_rad", polar_low_rad)
    high = finite_scalar("polar_high_rad", polar_high_rad)
    width = finite_scalar("azimuth_span_rad", azimuth_span_rad)
    if not (0 <= low < high <= pi and 0 < width <= 2 * pi):
        raise ValueError("Invalid spherical cell boundaries")
    # Integrate sin(theta) using a cosine difference in product form.
    # Measure the midpoint from the nearer pole to avoid cancellation.
    half = (high - low) / 2
    mid = min(low, pi - high) + half
    area = (2 * width * sin(mid)) * sin(half)
    if area == 0:
        raise ValueError("Solid angle underflows float64")
    return area
