"""Blocked electrical impedance, independent of the selected cabinet."""

from dataclasses import dataclass
from functools import lru_cache
from math import cos, isfinite, log, pi, sin, sqrt, tau, ulp

from loudspeakerstudio.models.drivers import ThieleSmallParameters


@dataclass(frozen=True, slots=True)
class Coil:
    """Ze = Re + amplitude * (s / (2π 1000)) ** exponent."""

    re: float
    amplitude: float
    exponent: float
    model: str
    note: str = ""


def _fit(base: tuple[complex, complex], z: tuple[float, float]) -> tuple[float, float]:
    from scipy.optimize import brentq  # type: ignore[import-untyped]

    # The positive intersection of a ray from each base with |Z|=z.
    # Require sufficient leverage to prove a unique exponent (see science notes).
    # Require positive leverage beyond the forward rounding allowance.
    # This also makes both factors of z² - Re(base)² strictly positive.
    if any(v - abs(b) <= 4 * ulp(v) for b, v in zip(base, z, strict=True)):
        raise ValueError("Magnitude too close to or below the motor impedance.")
    # For 0 <= theta <= pi/2 these component inequalities order
    # -Im(base * exp(-j theta))/|Z| and hence the log-radius slopes.
    first, second = base[0] / z[0], base[1] / z[1]
    if first.real < second.real or first.imag > second.imag or first.imag > 0:
        raise ValueError("Two points do not establish a unique stable fit.")

    def magnitude(i: int, n: float) -> float:
        b = base[i]
        p = b.real * cos(n * pi / 2) + b.imag * sin(n * pi / 2)
        d = (z[i] - abs(b)) * (z[i] + abs(b))
        root = sqrt(p * p + d)
        return d / (root + p) if p >= 0 else root - p

    def residual(n: float) -> float:
        return log(magnitude(1, n)) - log(magnitude(0, n)) - n * log(10)

    # At n = 1 the ray is exactly imaginary. Use the higher anchor
    # (ten times the reactance), then check both original magnitudes.
    # Allow binary arithmetic noise only, never catalogue rounding.
    b = base[1]
    # The sign checks above imply Im(b) <= 0. The subtraction therefore
    # adds non-negative terms. Factor the difference of squares.
    ideal = (sqrt((z[1] - b.real) * (z[1] + b.real)) - b.imag) / 10
    if 0 < ideal < float("inf") and all(
        abs(abs(b + 1j * scale * ideal) - value) <= 4 * ulp(value)
        for b, value, scale in zip(base, z, (1, 10), strict=True)
    ):
        return ideal, 1.0

    if residual(0) <= 0 or residual(1) > 0:
        raise ValueError("No passive power law fits both points.")
    n = float(brentq(residual, 0.0, 1.0, xtol=1e-14))
    if n == 1 and residual(1) < 0:
        n = float(brentq(residual, 0.0, 1.0, xtol=ulp(1.0)))
    if n == 1:
        raise ValueError("Uncertain inductive limit. Check Le and both points.")
    a = magnitude(0, n)
    if not (0 < n <= 1 and 0 < a < float("inf")):
        raise ValueError("Invalid loss parameters.")
    return a, n


@lru_cache(maxsize=128)
def select_coil(t: ThieleSmallParameters) -> Coil:
    """Input is a resolved driver. A missing Le differs from explicit zero."""
    if not t.re_ohm:
        raise ValueError("Missing Re.")
    re = float(t.re_ohm)
    note = ""
    if t.z1k_ohm and t.z10k_ohm:
        if not (t.fs_hz and t.qms and t.qes):
            note = "Z1k/Z10k unused without free-air motor parameters."
        else:
            ws = tau * float(t.fs_hz)
            dm = ws / float(t.qms)
            de = ws / float(t.qes)

            def base(f: float) -> complex:
                s = 1j * tau * f
                return re * (1 + de / (s + dm + ws**2 / s))

            try:
                a, n = _fit(
                    (base(1000), base(10000)), (float(t.z1k_ohm), float(t.z10k_ohm))
                )
                return Coil(
                    re,
                    a,
                    n,
                    "Leach",
                    "Z1k/Z10k consistent with the ideal inductive limit "
                    "within rounding. Le is not added."
                    if n == 1
                    else "Free-air Z1k/Z10k fit including motion. Le is not added.",
                )
            except (ArithmeticError, RuntimeError, ValueError) as exc:
                note = f"Z1k/Z10k unused. {exc}"
    elif t.z1k_ohm or t.z10k_ohm:
        note = "Single impedance point unused. Enter both Z1k and Z10k."
    if t.le_h is None:
        return Coil(
            re,
            0.0,
            1.0,
            "Re only",
            (note + " Le missing. Inductive effects omitted.").strip(),
        )
    a = tau * 1000 * float(t.le_h)
    if not isfinite(a):
        raise ValueError("Le outside numerical range.")
    return Coil(re, a, 1.0, "Re + Le" if a else "Re (Le = 0)", note)
