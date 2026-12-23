"""Identify the independent small-signal coordinates without editing the driver."""

from dataclasses import dataclass, replace
from functools import lru_cache
from math import exp, isfinite, log, tau, ulp

import numpy as np

from loudspeakerstudio.models.derivations import interval
from loudspeakerstudio.models.drivers import ThieleSmallParameters
from loudspeakerstudio.models.ports import AIR_DENSITY, SOUND_SPEED

BULK = AIR_DENSITY * SOUND_SPEED**2
# Monomials in omega_s, Qms, Qes, Vas, Re and Sd, followed by SI
# multiplier and exponent converting from the editor's unit to SI.
_ROWS = {
    "fs_hz": ((1, 0, 0, 0, 0, 0), 1 / tau, 0),
    "qms": ((0, 1, 0, 0, 0, 0), 1.0, 0),
    "qes": ((0, 0, 1, 0, 0, 0), 1.0, 0),
    "vas_m3": ((0, 0, 0, 1, 0, 0), 1.0, -3),
    "re_ohm": ((0, 0, 0, 0, 1, 0), 1.0, 0),
    "sd_m2": ((0, 0, 0, 0, 0, 1), 1.0, -4),
    "mms_kg": ((-2, 0, 0, -1, 0, 2), BULK, -3),
    "cms_m_per_n": ((0, 0, 0, 1, 0, -2), 1 / BULK, -3),
    "rms_kg_per_s": ((-1, -1, 0, -1, 0, 2), BULK, 0),
    "bl_n_per_a": ((-0.5, 0, -0.5, -0.5, 0.5, 1), BULK**0.5, 0),
}
_LABELS = ("Fs", "Qms", "Qes", "Vas", "Re", "Sd", "Mms", "Cms", "Rms", "Bl")
NAMES = dict(zip(_ROWS, _LABELS, strict=True), qts="Qts")
type Values = dict[str, float]


@dataclass(frozen=True, slots=True)
class Resolution:
    parameters: ThieleSmallParameters
    basis: tuple[str, ...]
    derived: tuple[str, ...]
    conflicts: tuple[str, ...]
    missing: tuple[str, ...]


def _q(a: float, b: float) -> float:
    return 1 / (1 / a + 1 / b)


def effective_qts(t: ThieleSmallParameters, referred_ohm: float) -> float | None:
    """Classical damping with common source resistance referred to one coil."""
    if not isfinite(referred_ohm) or referred_ohm < 0:
        raise ValueError("Invalid source resistance.")
    if not referred_ohm:
        return float(t.qts) if t.qts else None
    if not (t.qes and t.qms and t.re_ohm):
        return None
    return _q(float(t.qms), float(t.qes) * (1 + referred_ohm / float(t.re_ohm)))


def _resolve(t: ThieleSmallParameters) -> Resolution:
    known = {k: float(getattr(t, k)) for k in _ROWS if getattr(t, k) is not None}
    bounds = {k: interval(v, _ROWS[k][2]) for k, v in known.items()}
    qt = float(t.qts) if t.qts is not None else None
    basis: list[str] = []
    conflicts: list[str] = []
    values: Values = {}
    # A row is identifiable iff it belongs to the supplied row space.
    # Matrix entries are small exact half-integers. Tolerance concerns
    # elimination roundoff only, never agreement of catalogue parameters.
    matrix = np.array([row[0] for row in _ROWS.values()], dtype=float)
    selected: list[int] = []
    for i, k in enumerate(_ROWS):
        if k in known and np.linalg.matrix_rank(matrix[[*selected, i]]) > len(selected):
            selected.append(i)
            basis.append(k)
    inferred: tuple[str, float] | None = None
    if selected:
        a = matrix[selected]
        weights = matrix @ np.linalg.pinv(a)
        residual = matrix - weights @ a
        logs = np.array(
            [[log(v / _ROWS[k][1]) for v in (known[k], *bounds[k])] for k in basis]
        )
        # Include the ratio row to resolve equal scaling of both Qs.
        for i, k in enumerate(_ROWS):
            if k in basis:
                values[k] = known[k]
                continue
            if np.max(abs(residual[i])) > 1e-10:
                continue
            coef = weights[i]
            const = _ROWS[k][1]
            v = const * exp(float(coef @ logs[:, 0]))
            products = coef[:, None] * logs[:, 1:]
            lo = const * exp(float(products.min(axis=1).sum()))
            hi = const * exp(float(products.max(axis=1).sum()))
            if k in known:
                lower, upper = bounds[k]
                if max(lower, lo) > min(upper, hi) + 256 * ulp(max(upper, hi)):
                    conflicts.append(k)
            values[k] = v
            bounds[k] = lo, hi
        if (
            qt
            and "qms" not in values
            and "qes" not in values
            and np.max(abs(residual[1] - residual[2])) < 1e-10
        ):
            ratio = exp(float((weights[1] - weights[2]) @ logs[:, 0]))
            # Add one independently resolved Q to fix the remaining scale.
            inferred = ("qms", qt * (1 + ratio))
    if qt and ("qms" in values) != ("qes" in values):
        key = "qms" if "qms" in values else "qes"
        other = "qes" if key == "qms" else "qms"
        q = values[key]
        if q <= qt:
            conflicts.append("qts")
        else:
            inferred = (other, qt * q / (q - qt))
    if inferred:
        name, estimate = inferred
        extra = _resolve(replace(t, **{name: estimate, "qts": None}))
        return replace(
            extra,
            basis=tuple("qts" if k == name else k for k in extra.basis),
            derived=tuple(
                k
                for k in _ROWS
                if getattr(t, k) is None and getattr(extra.parameters, k) is not None
            ),
        )
    if "qms" in values and "qes" in values:
        values["qts"] = _q(values["qms"], values["qes"])
        if qt:
            lo, hi = interval(qt)
            a1, a2 = bounds["qms"]
            b1, b2 = bounds["qes"]
            if max(lo, _q(a1, b1)) > min(hi, _q(a2, b2)) + 256 * ulp(qt):
                conflicts.append("qts")
    elif qt:
        values["qts"] = qt
        basis.append("qts")
    if any(not isfinite(v) or v <= 0 for v in values.values()):
        raise ValueError("Driver parameters outside numerical range.")
    return Resolution(
        ThieleSmallParameters(
            **values,
            le_h=t.le_h,
            z1k_ohm=t.z1k_ohm,
            z10k_ohm=t.z10k_ohm,
            xmax_m=t.xmax_m,
        ),
        tuple(basis),
        tuple(k for k in values if getattr(t, k) is None),
        tuple(conflicts),
        tuple(k for k in tuple(_ROWS)[:6] if k not in values),
    )


@lru_cache(maxsize=128)
def resolve(t: ThieleSmallParameters) -> Resolution:
    """Resolve explicit SI inputs only. No driver graph or measurements."""
    try:
        with np.errstate(all="raise"):
            return _resolve(t)
    except (ArithmeticError, ValueError) as exc:
        raise ValueError("Driver parameters outside numerical range.") from exc
