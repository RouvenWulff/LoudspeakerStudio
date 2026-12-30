"""Screen straight stock bores with the coupled small-signal model."""

from dataclasses import dataclass, replace
from decimal import Decimal
from functools import lru_cache
from math import isfinite, sqrt, tau

import numpy as np

from loudspeakerstudio.models.cabinet import AXES, Cabinet, exact
from loudspeakerstudio.models.drivers import ThieleSmallParameters
from loudspeakerstudio.models.ports import (
    Port,
    PortResult,
    Shape,
    TuningMode,
    port_result,
)

from .bass_reflex import Vent, network_for
from .driver_parameters import BULK, resolve
from .enclosure_grid import GRID
from .voice_coil import select_coil

ZERO_STROKE = "Xmax is zero. Check driver travel or choose a bore manually."
BORES_MM = (30, 32, 35, 40, 50, 60, 66, 70, 80, 99, 100, 120, 150)


@dataclass(frozen=True, slots=True)
class Rating:
    rms: float
    speed_per_volt: float
    basis: str

    @property
    def speed(self) -> float:
        return self.rms * self.speed_per_volt


def operating_point(
    parameters: ThieleSmallParameters,
    rated: float | None,
    series: int,
    parallel: int,
    resistance: float,
    net: float,
    vent: Vent,
) -> Rating:
    """Sample from tuning upward. Never infer a missing thermal or stroke limit."""
    if parameters.xmax_m == 0:
        raise ValueError(ZERO_STROKE)
    t = resolve(parameters).parameters
    if (
        not (t.fs_hz and t.qms and t.qes and t.vas_m3 and t.re_ohm)
        or not 0 < vent.fb_hz < 1000
    ):
        raise ValueError("Incomplete motor or tuning outside the screening band.")
    ws = tau * float(t.fs_hz)
    de = ws / float(t.qes)
    coil = select_coil(t)
    base = coil.re * series / parallel
    n = series * parallel
    model = network_for(
        vent,
        ws,
        ws / float(t.qms),
        de,
        coil,
        n * float(t.vas_m3) / net,
        resistance / base,
    )
    # Check speed below Fb too, without letting sub-tuning unloading
    # dictate the available drive in the passband.
    # Insert the actual tuning once, even below the usual 10 Hz lower end.
    index = int(np.searchsorted(GRID, vent.fb_hz))
    hz = (
        GRID
        if GRID[index] == vent.fb_hz
        else np.concatenate((GRID[:index], [vent.fb_hz], GRID[index:]))
    )
    band = hz >= vent.fb_hz
    state = model.evaluate(hz)
    gain = ws * sqrt(float(t.vas_m3) / BULK) * sqrt(de / coil.re)
    motion = parallel * gain / state.determinant
    speed = (
        float(np.max(abs(motion * state.port * hz)))
        * tau
        * sqrt(2)
        / vent.total_area_m2
    )
    limits = []
    if t.sd_m2 and t.xmax_m is not None:
        peak = (
            sqrt(2)
            * float(np.max(abs((motion * state.cone)[band])))
            / (n * float(t.sd_m2))
        )
        limits.append((float(t.xmax_m) / peak, "Xmax"))
    if rated:
        z = base * state.z[band]
        watts = float(np.max((z.real - resistance) / abs(z) ** 2))
        limits.append((sqrt(n * rated / watts), "rated input"))
    volts, basis = min(limits, default=(2.83, "reference only"))
    if not isfinite(volts * speed) or volts * speed <= 0:
        raise ValueError("Unreliable vent screening result.")
    return Rating(volts, speed, basis)


@dataclass(frozen=True, slots=True)
class Recommendation:
    port: Port
    geometry: PortResult
    rating: Rating
    notes: tuple[str, ...]

    @property
    def summary(self) -> str:
        p = self.port
        r = self.rating
        return (
            f"{p.count} × {(p.diameter_m or 0) * 1000:g} mm · "
            f"{r.speed:.2f} m/s peak at {r.rms:.2f} V RMS ({r.basis} above Fb). "
            + " ".join(self.notes)
        )


@dataclass(frozen=True, slots=True)
class Mount:
    cabinet: Cabinet
    axis: str
    other_m3: Decimal

    def fitted(self, net: Decimal, duct: Decimal) -> Cabinet:
        area = Decimal(1)
        for key in AXES:
            if key != self.axis:
                value = self.cabinet.dimension(key, True)
                if not value or value <= 0:
                    raise ValueError("Incomplete cabinet.")
                area *= exact(value)
        panel = self.cabinet.allowance(self.axis)
        if panel is None:
            raise ValueError("Incomplete cabinet.")
        return self.cabinet.change(
            self.axis, float((net + self.other_m3 + duct) / area + panel)
        )


@lru_cache(maxsize=128)
def select_port(
    parameters: ThieleSmallParameters,
    rated: float | None,
    series: int,
    parallel: int,
    resistance: float,
    net: Decimal,
    template: Port,
    mount: Mount | None = None,
) -> Recommendation | None:
    """Prefer one suitable duct, then two. Rank compromised options explicitly."""
    choices = []
    if not template.target_hz or parameters.xmax_m == 0:
        return None
    cabinet = mount.cabinet if mount else Cabinet()
    for count in (1, 2):
        for mm in BORES_MM:
            p = replace(
                template,
                shape=Shape.ROUND,
                diameter_m=mm / 1000,
                count=count,
                mode=TuningMode.TARGET,
                whole_mm=True,
            )
            g = port_result(p, cabinet, net, direct=True)
            gap = None
            try:
                if mount:
                    if g.displacement_m3 is None:
                        continue
                    proposed = mount.fitted(net, g.displacement_m3)
                    clear = proposed.geometry().clear
                    if not clear:
                        continue
                    g = port_result(p, proposed, net + g.displacement_m3, direct=False)
                    if (
                        not g.fits
                        or g.inside_m is None
                        or g.net_m3 is None
                        or abs(g.net_m3 - net) > net * Decimal("1e-12")
                    ):
                        continue
                    gap = clear.depth - float(g.inside_m)
                    outer = mm / 1000 + 2 * (p.wall_m or 0)
                    if count == 2 and max(clear.height, clear.width) < 2 * outer:
                        continue
                if g.error or not (g.area_m2 and g.fb_hz and g.physical_m):
                    continue
                vent = Vent(g.fb_hz, float(g.area_m2), count, p.ql, p.qa, p.qp)
                with np.errstate(all="raise"):
                    rating = operating_point(
                        parameters,
                        rated,
                        series,
                        parallel,
                        resistance,
                        float(net),
                        vent,
                    )
            except (ArithmeticError, ValueError):
                continue
            notes = list(g.warnings)
            if gap is not None and gap < mm / 1000:
                notes.append("Rear clearance below one bore.")
            if rating.speed > p.velocity_limit:
                notes.append("Above the velocity guide at design drive.")
            # A dimensionless packaging caution, never an assumed depth.
            if gap is None and g.physical_m**3 > net:
                notes.append("Long relative to net volume. Verify installation.")
            risks = len(notes)
            if gap is None:
                notes.append("Check mounting depth and clearance.")
            if not (parameters.xmax_m and parameters.sd_m2 and rated):
                notes.append("Limited load data.")
            rank = (
                risks,
                max(1.0, rating.speed / p.velocity_limit),
                float(g.area_m2),
                abs(g.fb_hz - template.target_hz),
                count,
            )
            choices.append((rank, Recommendation(p, g, rating, tuple(notes))))
        if choices and min(rank for rank, _ in choices)[0] == 0:
            break
    return min(choices, key=lambda item: item[0])[1] if choices else None
