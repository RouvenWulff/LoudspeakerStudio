"""Original acoustic and electrical measurements, independent of file formats.

Samples retain their supplied units, order and phase wraps. Each series is a
non-empty, one-dimensional array of finite real numbers on the same strictly
increasing, positive frequency grid within a measurement. Samples, angles and
distances use float64 precision. Floating inputs may round normally, including
on platforms where longdouble has extra precision or range. Integers must
convert exactly. Non-finite inputs, overflow and non-finite results are invalid.
Shape, length, positivity and frequency order are checked after conversion.
No corrections or interpolation are applied.

Frozen objects hold private snapshots in immutable bytes. Each property creates
a read-only NumPy view without copying the samples. Changing a view's shape or
dtype cannot affect subsequent access. Use .copy() for writable working data.
This protects against accidental edits, not deliberate bypasses of Python's
attribute or memory protections.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import Enum

import numpy as np
from numpy.typing import ArrayLike, NDArray

type _Scalar = float | np.float32 | np.float64 | np.longdouble
type _Samples = ArrayLike | Sequence[_Scalar]


class MeasurementPlane(Enum):
    """Plane in which an acoustic measurement was taken."""

    HORIZONTAL = "horizontal"
    VERTICAL = "vertical"


def _real_values(name: str, data: _Samples) -> NDArray[np.float64]:
    """Convert finite real inputs to float64, preserving integer values exactly."""
    if np.ma.is_masked(data):
        raise ValueError(f"{name} must contain unmasked samples")
    try:
        values = np.asarray(data)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{name} must contain real numbers") from error
    if values.dtype.kind not in "iuf":
        raise ValueError(f"{name} must contain real numbers")
    if not np.isfinite(values).all():
        raise ValueError(f"{name} must contain only finite numbers")
    if values.dtype.kind in "iu":
        try:
            result = values.astype(np.float64, casting="same_value", copy=False)
        except ValueError as error:
            raise ValueError(f"{name} loses integer precision in float64") from error
    else:
        # Rounding to zero is checked by the field-specific positivity rules.
        try:
            with np.errstate(over="raise", invalid="raise", under="ignore"):
                result = values.astype(np.float64, copy=False)
        except FloatingPointError as error:
            raise ValueError(f"{name} overflows float64") from error
    if not np.isfinite(result).all():
        raise ValueError(f"{name} must remain finite after conversion to float64")

    # NumPy may promote integers and booleans in a mixed sequence.
    # Compare original integers to the final float64 samples, even for longdouble.
    if isinstance(data, Sequence) and result.ndim == 1:
        for sample, converted in zip(data, result, strict=True):
            if isinstance(sample, (bool, np.bool_)):
                raise ValueError(f"{name} must contain real numbers, not booleans")
            if isinstance(sample, (int, np.integer)) and int(sample) != int(converted):
                raise ValueError(f"{name} loses integer precision during conversion")
    return result


def _scalar(name: str, value: _Scalar) -> float:
    number = _real_values(name, value)
    if number.ndim != 0:
        raise ValueError(f"{name} must be a single number")
    return float(number)


@dataclass(frozen=True, slots=True)
class MeasurementMetadata:
    """Optional source details. None means unknown, including for distance.

    original_filename, reference (e.g. timing or level reference) and notes
    are descriptive text. distance_m is a finite, positive distance in meters.
    """

    original_filename: str | None = None
    distance_m: _Scalar | None = None
    reference: str | None = None
    notes: str | None = None

    def __post_init__(self) -> None:
        for name in ("original_filename", "reference", "notes"):
            value = getattr(self, name)
            if value is not None and not isinstance(value, str):
                raise TypeError(f"{name} must be a string or None")
        if self.distance_m is not None:
            distance = _scalar("distance_m", self.distance_m)
            if distance <= 0:
                raise ValueError("distance_m must be strictly positive")
            object.__setattr__(self, "distance_m", distance)


def _series(
    name: str, data: _Samples, length: int | None = None
) -> NDArray[np.float64]:
    values = _real_values(name, data)
    if values.ndim != 1:
        raise ValueError(f"{name} must be one-dimensional")
    if values.size == 0:
        raise ValueError(f"{name} must not be empty")
    if length is not None and values.size != length:
        raise ValueError(
            f"{name} must match frequency_hz length ({length}), got {values.size}"
        )
    return values


def _frequencies(data: _Samples) -> NDArray[np.float64]:
    frequencies = _series("frequency_hz", data)
    if np.any(frequencies <= 0):
        raise ValueError("frequency_hz must be strictly positive")
    if np.any(frequencies[1:] <= frequencies[:-1]):
        raise ValueError("frequency_hz must be strictly increasing without duplicates")
    return frequencies


def _phase_bytes(phase_deg: _Samples | None, length: int) -> bytes | None:
    if phase_deg is None:
        return None
    return _series("phase_deg", phase_deg, length).tobytes()


def _check_metadata(metadata: MeasurementMetadata | None) -> None:
    if metadata is not None and not isinstance(metadata, MeasurementMetadata):
        raise TypeError("metadata must be MeasurementMetadata or None")


@dataclass(frozen=True, slots=True, eq=False)
class AcousticMeasurement:
    """One acoustic response with required frequency_hz and spl_db samples.

    The optional finite angle_deg (degrees), plane and metadata are independent.
    No direction or reference is inferred. Without phase_deg the response can
    be displayed but cannot be summed coherently. Measured phase alone does
    not establish compatible timing and level references.
    """

    _frequency_hz: bytes = field(repr=False)
    _spl_db: bytes = field(repr=False)
    _phase_deg: bytes | None = field(repr=False)
    angle_deg: float | None
    plane: MeasurementPlane | None
    metadata: MeasurementMetadata | None

    def __init__(
        self,
        frequency_hz: _Samples,
        spl_db: _Samples,
        phase_deg: _Samples | None = None,
        *,
        angle_deg: _Scalar | None = None,
        plane: MeasurementPlane | None = None,
        metadata: MeasurementMetadata | None = None,
    ) -> None:
        frequencies = _frequencies(frequency_hz)
        levels = _series("spl_db", spl_db, frequencies.size)
        if angle_deg is not None:
            angle_deg = _scalar("angle_deg", angle_deg)
        if plane is not None and not isinstance(plane, MeasurementPlane):
            raise TypeError("plane must be a MeasurementPlane or None")
        _check_metadata(metadata)

        object.__setattr__(self, "_frequency_hz", frequencies.tobytes())
        object.__setattr__(self, "_spl_db", levels.tobytes())
        object.__setattr__(
            self, "_phase_deg", _phase_bytes(phase_deg, frequencies.size)
        )
        object.__setattr__(self, "angle_deg", angle_deg)
        object.__setattr__(self, "plane", plane)
        object.__setattr__(self, "metadata", metadata)

    @property
    def frequency_hz(self) -> NDArray[np.float64]:
        """Sample frequencies in Hz."""
        return np.frombuffer(self._frequency_hz, dtype=np.float64)

    @property
    def spl_db(self) -> NDArray[np.float64]:
        """Sound pressure levels in dB SPL, with no imposed range."""
        return np.frombuffer(self._spl_db, dtype=np.float64)

    @property
    def phase_deg(self) -> NDArray[np.float64] | None:
        """Measured acoustic phase in degrees, or None if absent."""
        if self._phase_deg is None:
            return None
        return np.frombuffer(self._phase_deg, dtype=np.float64)


@dataclass(frozen=True, slots=True, eq=False)
class ImpedanceMeasurement:
    """One electrical response with required frequency_hz and magnitude_ohm.

    Both phase_deg and metadata are optional. Magnitude alone does not define
    complex impedance. No zero phase or nominal resistance is substituted.
    """

    _frequency_hz: bytes = field(repr=False)
    _magnitude_ohm: bytes = field(repr=False)
    _phase_deg: bytes | None = field(repr=False)
    metadata: MeasurementMetadata | None

    def __init__(
        self,
        frequency_hz: _Samples,
        magnitude_ohm: _Samples,
        phase_deg: _Samples | None = None,
        *,
        metadata: MeasurementMetadata | None = None,
    ) -> None:
        frequencies = _frequencies(frequency_hz)
        magnitude = _series("magnitude_ohm", magnitude_ohm, frequencies.size)
        if np.any(magnitude <= 0):
            raise ValueError("magnitude_ohm must be strictly positive")
        _check_metadata(metadata)

        object.__setattr__(self, "_frequency_hz", frequencies.tobytes())
        object.__setattr__(self, "_magnitude_ohm", magnitude.tobytes())
        object.__setattr__(
            self, "_phase_deg", _phase_bytes(phase_deg, frequencies.size)
        )
        object.__setattr__(self, "metadata", metadata)

    @property
    def frequency_hz(self) -> NDArray[np.float64]:
        """Sample frequencies in Hz."""
        return np.frombuffer(self._frequency_hz, dtype=np.float64)

    @property
    def magnitude_ohm(self) -> NDArray[np.float64]:
        """Strictly positive impedance magnitudes in ohms."""
        return np.frombuffer(self._magnitude_ohm, dtype=np.float64)

    @property
    def phase_deg(self) -> NDArray[np.float64] | None:
        """Measured electrical phase in degrees, or None if absent."""
        if self._phase_deg is None:
            return None
        return np.frombuffer(self._phase_deg, dtype=np.float64)
