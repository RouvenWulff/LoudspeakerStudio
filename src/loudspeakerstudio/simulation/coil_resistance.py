"""Offline small-signal DCR estimates. See docs/science/coil-resistance.md."""

import math
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from types import MappingProxyType

REVISION = "DCR-2"


@dataclass(frozen=True, slots=True)
class Curve:
    """Closed SI bounds and coefficients calibrated with L expressed in mH."""

    minimum_h: float
    maximum_h: float
    scale: float
    exponent: float
    offset: float = 0.0
    linear: float = 0.0

    def validated(self, henry: float) -> bool:
        return self.minimum_h <= henry <= self.maximum_h

    def _fit(self, mh: float) -> float:
        return self.scale * math.pow(mh, self.exponent) + self.offset + self.linear * mh

    def _continuous(self, henry: float) -> float:
        if self.offset and henry < self.minimum_h:
            # A fixed intercept would dominate tiny air windings. Continue
            # from the measured edge with the winding's power law alone.
            return self._fit(self.minimum_h * 1000) * math.pow(
                henry / self.minimum_h, self.exponent
            )
        if self.linear and henry > self.maximum_h:
            # H-Core 1.4: keep marginal wire length per extra turn constant
            # beyond the fit. Take the tangent in turns (proportional to √L).
            edge = self.maximum_h * 1000
            slope = self.scale + 2 * self.linear * math.sqrt(edge)
            turns = math.sqrt(henry) * math.sqrt(1000)
            return self._fit(edge) + slope * (turns - math.sqrt(edge))
        mh = henry * 1000
        if not math.isfinite(mh):
            # Avoid overflowing the unit conversion near float64 max.
            return (
                self.scale
                * math.pow(1000, self.exponent)
                * math.pow(henry, self.exponent)
                + self.offset
            )
        return self._fit(mh)

    def resistance(self, henry: float) -> float | None:
        """Round once, retaining at least one positive unit of resolution."""
        # NumPy scalar arithmetic can raise before our overflow fallback.
        try:
            henry = float(henry)
        except OverflowError:
            return None
        if not math.isfinite(henry) or henry <= 0:
            return None
        ohms = self._continuous(henry)
        if math.ulp(ohms) >= 0.01:
            return ohms
        rounded = Decimal(str(ohms)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return max(0.01, float(rounded))


# Fits to independent series. Keyed by construction and wire diameter in µm.
CURVES = MappingProxyType(
    {
        ("Air Core", 700): Curve(2.2e-05, 0.035, 0.914871495161168, 0.6),
        ("Air Core", 1000): Curve(
            1.6e-05,
            0.034,
            0.49418521435240703,
            0.5999714200292463,
            0.011218406476522703,
        ),
        ("Air Core", 1400): Curve(2.5e-05, 0.022, 0.29939415442087036, 0.6),
        ("I-Core", 700): Curve(0.00014, 0.027, 0.4024672388461651, 0.5755956264497034),
        ("I-Core", 1000): Curve(
            0.00014, 0.015, 0.24290391152309654, 0.5647752013435081
        ),
        ("I-Core", 1400): Curve(0.0003, 0.0041, 0.139925121708592, 0.5),
        ("H-Core", 700): Curve(0.0007, 0.039, 0.3162195334000091, 0.5713302747651501),
        ("H-Core", 1000): Curve(
            0.00033, 0.035, 0.16958215075015345, 0.5812176402815706
        ),
        ("H-Core", 1400): Curve(
            0.00022, 0.025, 0.09277582168768514, 0.5, linear=0.009044958811264547
        ),
    }
)


def estimate(family: str | None, wire_um: int | None, henry: float) -> float | None:
    """Resolve a known coil construction or leave the resistance unspecified."""
    if family is None or wire_um is None:
        return None
    curve = CURVES.get((family, wire_um))
    return curve.resistance(henry) if curve else None
