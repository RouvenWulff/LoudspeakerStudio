"""Straight front-mounted ducts and the low-frequency Helmholtz approximation."""

from dataclasses import dataclass, fields, replace
from decimal import Decimal, localcontext
from enum import StrEnum
from math import isfinite, pi

from .cabinet import Cabinet, check_quantity, exact

# At 20 °C. See docs/science/enclosure-tuning.md for sources and validity.
SOUND_SPEED = 343.2
AIR_DENSITY = 1.204
PI = exact(pi)


class TuningMode(StrEnum):
    FIXED = "fixed"
    TARGET = "target"


class Shape(StrEnum):
    ROUND = "circular"
    RECT = "rectangular"


class Ends(StrEnum):
    FREE = "unflanged"
    MIXED = "mixed"
    BAFFLED = "flanged"
    MANUAL = "manual"


def quantity(value: float | None, *, zero: bool = False) -> None:
    """Bound persisted SI inputs as for cabinet quantities."""
    check_quantity(value)
    if value is not None and not (zero and value == 0) and not 1e-15 <= value <= 1e6:
        raise ValueError("Enter a positive value within the supported range.")


@dataclass(frozen=True, slots=True)
class Port:
    shape: Shape = Shape.ROUND
    ends: Ends = Ends.MIXED
    mode: TuningMode = TuningMode.FIXED
    count: int = 1
    diameter_m: float | None = None
    width_m: float | None = None
    height_m: float | None = None
    wall_m: float | None = None
    length_m: float | None = None
    correction_m: float | None = None
    target_hz: float | None = None

    def __post_init__(self) -> None:
        if (
            not isinstance(self.shape, Shape)
            or not isinstance(self.ends, Ends)
            or not isinstance(self.mode, TuningMode)
        ):
            raise ValueError("Unknown port setting.")
        if type(self.count) is not int or not 1 <= self.count <= 1_000_000:
            raise ValueError("Enter a positive whole port count up to 1,000,000.")
        for field in fields(self):
            if field.name.endswith(("_m", "_hz")):
                quantity(
                    getattr(self, field.name),
                    zero=field.name in ("wall_m", "correction_m"),
                )


@dataclass(frozen=True, slots=True)
class PortResult:
    area_m2: Decimal | None = None
    correction_m: Decimal | None = None
    physical_m: Decimal | None = None
    inside_m: Decimal | None = None
    effective_m: Decimal | None = None
    displacement_m3: Decimal | None = None
    net_m3: Decimal | None = None
    fb_hz: float | None = None
    error: str = ""
    impossible: bool = False
    warnings: tuple[str, ...] = ()


def port_result(
    port: Port, cabinet: Cabinet, volume_m3: Decimal | None, *, direct: bool
) -> PortResult:
    """Use either final air volume or the balance before deducting the duct."""
    with localcontext(prec=50):
        return _solve(port, cabinet, volume_m3, direct)


def _solve(p: Port, cabinet: Cabinet, v: Decimal | None, direct: bool) -> PortResult:
    notes = []
    wall = exact(p.wall_m) if p.wall_m is not None else None
    if p.shape == Shape.ROUND:
        if p.diameter_m is None:
            return PortResult(error="Enter the internal diameter.")
        w = h = exact(p.diameter_m)
        r = w / 2
        area = PI * r * r
        outer = None if wall is None else PI * (r + wall) ** 2
    else:
        if p.width_m is None or p.height_m is None:
            return PortResult(error="Enter the internal width and height.")
        w, h = exact(p.width_m), exact(p.height_m)
        area = w * h
        r = (area / PI).sqrt()
        outer = None if wall is None else (w + 2 * wall) * (h + 2 * wall)
        if p.ends != Ends.MANUAL:
            notes.append(
                f"Equal-area estimate ({max(w, h) / min(w, h):.3g}:1). "
                "Unreliable for slots."
            )
    correction = None
    if p.ends == Ends.MANUAL:
        if p.correction_m is not None:
            correction = exact(p.correction_m)
    else:
        flanges = (Ends.FREE, Ends.MIXED, Ends.BAFFLED).index(p.ends)
        correction = r * (
            Decimal("0.6133") * (2 - flanges) + Decimal("0.8216") * flanges
        )
    area *= p.count
    result = PortResult(area, correction, warnings=tuple(notes))
    front = cabinet.panel("front")
    panel = exact(front) if front else None
    outer_total = None if outer is None else outer * p.count
    if p.mode == TuningMode.TARGET:
        if not p.target_hz:
            return replace(result, error="Enter the target tuning frequency.")
        if correction is None:
            return replace(result, error="Enter the total length correction.")
        if v is None or v <= 0:
            return replace(result, error="A complete positive volume is required.")
        k = area * (exact(SOUND_SPEED) / (2 * PI * exact(p.target_hz))) ** 2
        if direct:
            effective = k / v
        else:
            if outer_total is None or panel is None:
                return replace(
                    result, error="Enter the port wall and front panel thickness."
                )
            # Smaller root, rationalized to avoid cancellation. V = b - A L_eff.
            b = v + outer_total * (panel + correction)
            disc = b * b - 4 * outer_total * k
            if disc < 0:
                return replace(
                    result,
                    impossible=True,
                    error="Target too low for the available volume.",
                )
            effective = 2 * k / (b + disc.sqrt())
        length = effective - correction
        if length <= 0:
            return replace(
                result,
                impossible=True,
                error="Target requires a non-positive port length.",
            )
        if not Decimal("1e-15") <= length <= Decimal("1e6"):
            return replace(
                result,
                impossible=True,
                error="Required length outside the supported range.",
            )
    else:
        if p.length_m is None:
            return replace(result, error="Enter the physical port length.")
        length = exact(p.length_m)
    inside = length - panel if panel is not None and length >= panel else None
    displaced = (
        inside * outer_total if inside is not None and outer_total is not None else None
    )
    if panel is not None and length < panel:
        notes.append("Shorter than the front panel. Check mounting.")
    clear = cabinet.geometry().clear
    if clear and inside is not None and inside >= exact(clear.depth):
        notes.append("Straight port reaches the rear wall.")
    if (
        clear
        and wall is not None
        and outer_total is not None
        and (
            w + 2 * wall > exact(clear.width)
            or h + 2 * wall > exact(clear.height)
            or outer_total > exact(clear.width) * exact(clear.height)
        )
    ):
        notes.append("Check port footprint against the clear front area.")
    if length < min(w, h) and p.ends != Ends.MANUAL:
        notes.append("Short duct. Separate end corrections may be inaccurate.")
    result = replace(
        result,
        physical_m=length,
        inside_m=inside,
        effective_m=None if correction is None else length + correction,
        displacement_m3=displaced,
        warnings=tuple(notes),
    )
    if not direct and displaced is None:
        return replace(
            result,
            impossible=panel is not None and length < panel,
            error="Check wall thickness and front panel penetration.",
        )
    if v is None:
        return replace(result, error="Complete the net volume.")
    net = v if direct else v - (displaced or Decimal(0))
    if net <= 0:
        return replace(
            result, impossible=True, error="Port leaves no positive air volume."
        )
    result = replace(result, net_m3=net)
    if result.effective_m is None:
        return replace(result, error="Enter the total length correction.")
    fb = exact(SOUND_SPEED) / (2 * PI) * (area / (net * result.effective_m)).sqrt()
    if not isfinite(float(fb)) or float(fb) <= 0:
        return replace(
            result, impossible=True, error="Tuning outside the supported range."
        )
    if 2 * PI * fb * max(w, h, result.effective_m) / exact(SOUND_SPEED) >= 1:
        notes.append("Check wavelength. The lumped approximation may fail.")
    if p.mode == TuningMode.TARGET and abs(fb / exact(p.target_hz or 0) - 1) > Decimal(
        "1e-12"
    ):
        return replace(
            result, impossible=True, error="Unable to verify the target solution."
        )
    return replace(result, fb_hz=float(fb), warnings=tuple(notes))
