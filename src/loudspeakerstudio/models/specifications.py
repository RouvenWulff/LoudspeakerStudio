"""Descriptive driver data in SI units. No simulation policy lives here."""

from dataclasses import dataclass, field
from enum import StrEnum

from ._numeric import finite_scalar

MAX_PHOTO = 8 * 1024**2


class Origin(StrEnum):
    UNKNOWN = "Not specified"
    MANUFACTURER = "Manufacturer specifications"
    OWN = "Own measurements"
    THIRD = "Third-party measurements"
    OTHER = "Other"


class Setup(StrEnum):
    UNKNOWN = "Not specified"
    STANDARD = "Standard Test Baffle"
    CUSTOM = "Custom Baffle"
    ENCLOSURE = "Enclosure"
    FREE = "Free Air"
    INFINITE = "Infinite Baffle"
    OTHER = "Other"


class Source(StrEnum):
    UNKNOWN = "Not specified"
    OWN = "Own Measurement"
    MAKER = "Manufacturer Data"
    THIRD = "Third-party Measurement"
    TRACED = "Traced"
    SIMULATED = "Simulated"


def _text(*values: str) -> None:
    if any(not isinstance(v, str) or len(v) > 65535 or "\x00" in v for v in values):
        raise ValueError("Invalid text or more than 65535 characters.")


def _validate(
    obj: object, names: str, *, signed: bool = False, zero: bool = False
) -> None:
    for key in names.split():
        raw = getattr(obj, key)
        if raw is None:
            continue
        value = finite_scalar(key, raw)
        if not signed and (value < 0 or (value == 0 and not zero)):
            raise ValueError(
                f"{key} must be " + ("non-negative." if zero else "positive.")
            )
        if value == 0 and raw != 0:
            raise ValueError(f"{key} is too small to store.")
        object.__setattr__(obj, key, value)


@dataclass(frozen=True, slots=True, kw_only=True)
class MeasurementDetails:
    """One dataset. Front view, origin at top left, right and down positive."""

    setup: Setup = Setup.UNKNOWN
    source: Source = Source.UNKNOWN
    width_m: float | None = None
    height_m: float | None = None
    x_m: float | None = None
    y_m: float | None = None
    distance_m: float | None = None
    axis: str = ""
    notes: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.setup, Setup) or not isinstance(self.source, Source):
            raise TypeError("Invalid dataset origin or setup.")
        _text(self.axis, self.notes)
        _validate(self, "width_m height_m distance_m")
        _validate(self, "x_m y_m", signed=True)


DATASETS = ("horizontal", "vertical", "impedance")


@dataclass(frozen=True, slots=True, kw_only=True)
class Specifications:
    """Optional catalog information. Xmax remains in ThieleSmallParameters."""

    nominal_ohm: float | None = None
    rated_w: float | None = None
    peak_w: float | None = None
    xmech_m: float | None = None
    diameter_m: float | None = None
    cutout_m: float | None = None
    depth_m: float | None = None
    flange_m: float | None = None
    bolt_circle_m: float | None = None
    holes: int | None = None
    hole_m: float | None = None
    displacement_m3: float | None = None
    origin: Origin = Origin.UNKNOWN
    datasheet: str = ""
    datasheet_url: str = ""
    remarks: str = ""
    horizontal: MeasurementDetails = MeasurementDetails()
    vertical: MeasurementDetails = MeasurementDetails()
    impedance: MeasurementDetails = MeasurementDetails()
    photo: bytes | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if not isinstance(self.origin, Origin) or not all(
            isinstance(getattr(self, k), MeasurementDetails) for k in DATASETS
        ):
            raise TypeError("Invalid specifications.")
        _text(self.datasheet, self.datasheet_url, self.remarks)
        _validate(
            self,
            "nominal_ohm rated_w peak_w diameter_m cutout_m depth_m "
            "flange_m bolt_circle_m hole_m",
        )
        _validate(self, "xmech_m displacement_m3", zero=True)
        if self.holes is not None and (
            type(self.holes) is not int or not 0 <= self.holes <= 65535
        ):
            raise ValueError("Enter a whole number of mounting holes from 0 to 65535.")
        if self.photo is not None and (
            not isinstance(self.photo, bytes) or not 0 < len(self.photo) <= MAX_PHOTO
        ):
            raise ValueError("Expected a photograph up to 8 MiB.")
