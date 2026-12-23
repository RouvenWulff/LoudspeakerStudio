"""Bounded low-frequency shape fit, independent of drive level and series filter."""

from dataclasses import dataclass, replace
from functools import lru_cache
from math import sqrt

import numpy as np

from loudspeakerstudio.models import ThieleSmallParameters

from .bass_reflex import acoustic_terms
from .driver_parameters import effective_qts, resolve
from .enclosure_grid import Real
from .voice_coil import Coil, select_coil


@dataclass(frozen=True, slots=True)
class AlignmentFit:
    volume: float
    fb: float
    corner: float
    error_db: float
    peak_db: float
    exact: bool = False


# Search coordinates are log2(Vb / N Vas), log2(Fb / Fs), log2(Fcut / Fs).
_LOW = np.log2([0.08, 0.45, 0.5])
_HIGH = np.log2([3.0, 2.0, 2.5])


def _grid(n: int) -> Real:
    axis = np.linspace(-1.0, 1.0, n)
    return np.stack(np.meshgrid(axis, axis, axis), axis=-1).reshape(-1, 3)


_GLOBAL = _grid(7)
_DIFF = np.concatenate((np.zeros((1, 3)), np.eye(3), -np.eye(3))) * 1e-5
_FREQ = np.geomspace(0.55, 4.0, 49)


@dataclass(frozen=True, slots=True)
class FitModel:
    fs: float
    qms: float
    qes: float
    coil: Coil
    ql: float | None
    qa: float | None
    qp: float | None

    def scores(self, points: Real) -> tuple[Real, Real, Real]:
        """Sample the coupled bass-reflex transfer in normalized coordinates."""
        volume, wb, corner = np.exp2(points.T)[:, :, None]
        s = np.asarray(1j * _FREQ, dtype=np.complex128)
        a = (
            self.coil.amplitude
            / self.coil.re
            * (s * self.fs / 1000) ** self.coil.exponent
        )
        b, r, _, total, _, cone = acoustic_terms(
            s,
            wb,
            wb / self.ql if self.ql else 0.0,
            1 / (wb * self.qa) if self.qa else 0.0,
            wb / self.qp if self.qp else 0.0,
        )
        h = (s * s + s / self.qms + 1) * cone + s * r * b / volume
        g = (1 + a) * h + s * cone / self.qes
        db = 20 * np.log10(abs(s * s * total / g))
        ideal = -10 * np.log10(1 + (corner / _FREQ) ** 8)
        error = np.mean((db - ideal) ** 2, axis=1)
        peak = np.max(db, axis=1)
        # One octave of extra volume or corner costs 0.04 dB².
        # Penalize every overshoot. A pointwise maximum has a kink when
        # two peaks exchange order and can stall a gradient-based search.
        overshoot = np.sum(np.maximum(db, 0.0) ** 2, axis=1)
        score = error + overshoot + 0.04 * (points[:, 0] + points[:, 2])
        return score, np.sqrt(error), peak

    def objective(self, point: Real) -> tuple[float, Real]:
        costs = self.scores(point + _DIFF)[0]
        return float(costs[0]), (costs[1:4] - costs[4:]) / 2e-5

    def search(self, vas: float) -> AlignmentFit:
        from scipy.optimize import minimize  # type: ignore[import-untyped]

        step = (_HIGH - _LOW) / 2
        grid = (_HIGH + _LOW) / 2 + step * _GLOBAL
        best = grid[np.argmin(self.scores(grid)[0])]
        result = minimize(
            self.objective,
            best,
            method="L-BFGS-B",
            jac=True,
            bounds=list(zip(_LOW, _HIGH, strict=True)),
            options={"maxiter": 40, "maxfun": 60, "ftol": 1e-12},
        )
        if not result.success:
            raise ValueError("No stable fit. Use Manual.")
        center = result.x
        scores, errors, peaks = self.scores(center[None, :])
        v, h, k = np.exp2(center)
        if (
            not np.isfinite(scores[0])
            or errors[0] > 2
            or peaks[0] > 2
            or np.any(center <= _LOW)
            or np.any(center >= _HIGH)
        ):
            raise ValueError("No balanced fit within the search limits. Use Manual.")
        return AlignmentFit(
            float(vas * v),
            float(self.fs * h),
            float(self.fs * k),
            float(errors[0]),
            float(peaks[0]),
        )


@lru_cache(maxsize=128)
def _attempt(model: FitModel, vas: float) -> AlignmentFit | str:
    try:
        return model.search(vas)
    except ValueError as exc:
        return str(exc)
    except ArithmeticError:
        return "Outside numerical tuning range. Select Manual."


def fit(
    parameters: ThieleSmallParameters,
    ql: float | None = 7,
    qa: float | None = None,
    qp: float | None = None,
    *,
    referred_ohm: float = 0,
) -> AlignmentFit:
    """Return one-driver volume. Scaling the box by N preserves the normalized load."""
    d = resolve(parameters)
    t = d.parameters
    if "qts" in d.conflicts:
        raise ValueError("Check Qts, Qes and Qms.")
    if not (t.fs_hz and t.vas_m3 and t.qms and t.qes and t.qts and t.re_ohm):
        raise ValueError("Complete Fs, Vas, Qms, Qes and Re for automatic tuning.")
    fs, vas = float(t.fs_hz), float(t.vas_m3)
    coil = select_coil(t)
    q = effective_qts(t, referred_ohm)
    if not (q and 10 <= fs <= 250 and 0.15 <= q <= 0.7):
        raise ValueError("Outside automatic LF range. Select Manual.")
    if (
        not (ql or qa or qp or coil.amplitude)
        and abs(q - 1 / sqrt(4 + 2 * sqrt(2))) < 1e-14
    ):
        return AlignmentFit(vas / sqrt(2), fs, fs, 0.0, 0.0, True)
    with np.errstate(all="raise"):
        # Normalize the alignment shape to its loaded resistive plateau.
        # The actual prediction retains the original motor and full voltage loss.
        ratio = 1 + referred_ohm / coil.re
        model = FitModel(
            fs,
            float(t.qms),
            float(t.qes) * ratio,
            replace(coil, re=coil.re + referred_ohm),
            ql,
            qa,
            qp,
        )
        result = _attempt(model, vas)
        if isinstance(result, str):
            raise ValueError(result)
        return result
