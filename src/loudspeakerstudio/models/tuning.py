"""Lossless tuning only. See docs/science/enclosure-tuning.md."""

from dataclasses import dataclass, replace
from math import isclose, isfinite, pi, sqrt
from uuid import UUID

import numpy as np

from .drivers import ThieleSmallParameters
from .enclosure import Chamber, Principle
from .ports import AIR_DENSITY, SOUND_SPEED, TuningMode, quantity
from .project import Project
from .volume import effective_volume, resolve_port


@dataclass(frozen=True, slots=True)
class Radiator:
    id: UUID
    original_kg: float | None
    added_kg: float | None
    area_m2: float | None
    compliance: float | None
    resistance: float | None = None
    derived: tuple[str, ...] = ()
    checks: tuple[str, ...] = ()

    @property
    def loaded_fs(self) -> float | None:
        if self.total_kg and self.compliance:
            return 1 / (2 * pi * sqrt(self.total_kg * self.compliance))
        return None

    @property
    def loaded_q(self) -> float | None:
        if self.total_kg and self.compliance and self.resistance:
            return sqrt(self.total_kg / self.compliance) / self.resistance
        return None

    @property
    def total_kg(self) -> float | None:
        if self.original_kg is None or self.added_kg is None:
            return None
        return self.original_kg + self.added_kg


@dataclass(frozen=True, slots=True)
class RadiatorResult:
    rows: tuple[Radiator, ...]
    can_target: bool
    fb_hz: float | None = None
    modes_hz: tuple[float, ...] = ()
    error: str = ""


def mechanical(
    uid: UUID, t: ThieleSmallParameters | None, added: float | None
) -> Radiator:
    """Keep the original mechanical basis ahead of rounded redundant values."""
    from loudspeakerstudio.simulation.driver_parameters import NAMES, resolve

    ts = t or ThieleSmallParameters()
    only = ThieleSmallParameters(
        fs_hz=ts.fs_hz,
        sd_m2=ts.sd_m2,
        mms_kg=ts.mms_kg,
        cms_m_per_n=ts.cms_m_per_n,
        vas_m3=ts.vas_m3,
        rms_kg_per_s=ts.rms_kg_per_s,
        qms=ts.qms,
    )
    base = replace(
        only,
        fs_hz=None if ts.mms_kg and ts.cms_m_per_n else ts.fs_hz,
        vas_m3=None
        if ts.sd_m2 and (ts.cms_m_per_n or (ts.mms_kg and ts.fs_hz))
        else ts.vas_m3,
        qms=None if ts.rms_kg_per_s and ts.mms_kg and ts.cms_m_per_n else ts.qms,
    )
    solved = resolve(base)
    x = solved.parameters
    m = ts.mms_kg or x.mms_kg
    cm = ts.cms_m_per_n or x.cms_m_per_n
    resistance = ts.rms_kg_per_s or x.rms_kg_per_s
    if not ts.rms_kg_per_s and ts.qms and m and cm:
        resistance = sqrt(m / cm) / ts.qms
    return Radiator(
        uid,
        float(m) if m else None,
        added,
        float(x.sd_m2) if x.sd_m2 else None,
        float(cm) if cm else None,
        float(resistance) if resistance else None,
        tuple(NAMES[k] for k in solved.derived if getattr(ts, k) is None),
        tuple(NAMES[k] for k in resolve(only).conflicts),
    )


def radiator_result(c: Chamber, project: Project) -> RadiatorResult:
    """Restrict the inverse to identical radiators with an equal loading policy."""
    if c.principle != Principle.PASSIVE:
        raise ValueError("Select Passive Radiator first.")
    # Keep historical mode inspection separate from the shared-load solver.
    rows: list[Radiator] = []
    installed = c.radiators
    equal = bool(installed) and not c.legacy_radiators
    for i in installed[:1] if equal else installed:
        d = project.get_driver(i.driver_id).definition
        if not d.passive:
            return RadiatorResult((), False, error="Resolve incompatible assignments.")
        try:
            rows.append(mechanical(i.id, d.thiele_small, i.added_kg))
        except (ValueError, ArithmeticError) as exc:
            return RadiatorResult((), False, error=str(exc))
    if equal:
        rows.extend(replace(rows[0], id=i.id) for i in installed[1:])
    inverse = equal and c.radiator_mode == TuningMode.TARGET
    data = tuple(replace(r, added_kg=None) if inverse else r for r in rows)
    result = RadiatorResult(data, equal)
    if not data:
        return replace(result, error="Assign a passive radiator.")
    if any(None in (r.original_kg, r.area_m2, r.compliance) for r in data):
        return replace(result, error="Enter Mms, Sd and Cms in Project Drivers.")
    if not inverse and any(r.added_kg is None for r in rows):
        return replace(result, error="Enter the common added mass, including zero.")
    volume = effective_volume(c, project).net_m3
    if volume is None:
        return replace(result, error="Complete the net air volume.")
    try:
        air = AIR_DENSITY * SOUND_SPEED**2 / float(volume)
        if not isfinite(air) or air <= 0:
            raise ArithmeticError
        if equal:
            r = data[0]
            assert r.compliance and r.area_m2 and r.original_kg
            box_stiffness = len(data) * air * r.area_m2**2
            if box_stiffness <= 0 or not isfinite(box_stiffness):
                raise ArithmeticError
            stiffness = 1 / r.compliance + box_stiffness
            total = r.total_kg
            if inverse:
                if c.radiator_target_hz is None:
                    return replace(result, error="Enter the target tuning frequency.")
                total = stiffness / (2 * pi * c.radiator_target_hz) ** 2
                if c.radiator_target_hz == sqrt(stiffness / r.original_kg) / (2 * pi):
                    total = r.original_kg
                extra = total - r.original_kg
                if extra < 0:
                    return replace(result, error="Target requires negative added mass.")
                quantity(extra, zero=True)
                data = tuple(replace(row, added_kg=extra) for row in data)
            assert total
            fb = sqrt(stiffness / total) / (2 * pi)
            if not isfinite(fb) or fb <= 0:
                raise ArithmeticError
            return RadiatorResult(data, True, fb)
        # Condense identical free resonances. Orthogonal combinations move no air.
        groups: dict[float, float] = {}
        for r in data:
            mass = r.total_kg
            assert mass and r.compliance and r.area_m2
            diagonal = 1 / (mass * r.compliance)
            if diagonal <= 0 or not isfinite(diagonal):
                raise ArithmeticError
            groups[diagonal] = groups.get(diagonal, 0.0) + air * r.area_m2**2 / mass
        with np.errstate(all="raise"):
            vector = np.sqrt(list(groups.values()))
            matrix = np.diag(list(groups)) + np.outer(vector, vector)
            if not np.isfinite(matrix).all() or not (vector > 0).all():
                raise ArithmeticError
            roots = np.linalg.eigvalsh(matrix)
            if (
                roots[0] <= np.finfo(float).eps * len(roots) * roots[-1]
                or not np.isfinite(roots).all()
            ):
                raise ArithmeticError
            modes = tuple(float(x) for x in np.sqrt(roots) / (2 * pi))
        return replace(
            result, fb_hz=modes[0] if len(modes) == 1 else None, modes_hz=modes
        )
    except (ValueError, ArithmeticError, np.linalg.LinAlgError):
        return replace(result, error="Mechanical data outside the supported range.")


def _adopt(previous: float | None, calculated: float | None) -> float | None:
    """Keep the original input on a round trip through floating-point results."""
    if calculated is None or (
        previous is not None and isclose(previous, calculated, rel_tol=1e-13)
    ):
        return previous
    return calculated


def switch_tuning(c: Chamber, project: Project, mode: TuningMode) -> Chamber:
    """Copy a valid result into the new independent control, as one history edit."""
    target = mode == TuningMode.TARGET
    if c.principle == Principle.REFLEX:
        p = c.port
        if p.mode == mode:
            return c
        res = resolve_port(c, project)
        if target:
            updated = replace(p, mode=mode, target_hz=_adopt(p.target_hz, res.fb_hz))
            if res.fb_hz is not None:
                check = resolve_port(replace(c, port=updated), project)
                if check.fb_hz is None or not isclose(
                    float(check.physical_m or 0), p.length_m or 0, rel_tol=1e-9
                ):
                    raise ValueError(
                        "Length outside the stable target branch. Keep fixed length."
                    )
        else:
            length = float(res.physical_m) if res.physical_m and res.fb_hz else None
            updated = replace(p, mode=mode, length_m=_adopt(p.length_m, length))
        return replace(c, port=updated)
    if c.principle != Principle.PASSIVE:
        raise ValueError("Select a tunable enclosure.")
    result = radiator_result(c, project)
    if target:
        if not result.can_target:
            raise ValueError(
                "Target mode requires identical, equally loaded radiators."
            )
        return replace(
            c,
            radiator_mode=mode,
            radiator_target_hz=_adopt(c.radiator_target_hz, result.fb_hz),
        )
    masses = {row.id: row.added_kg for row in result.rows} if result.fb_hz else {}
    return replace(
        c,
        radiator_mode=mode,
        instances=tuple(
            replace(i, added_kg=_adopt(i.added_kg, masses[i.id]))
            if i.id in masses
            else i
            for i in c.instances
        ),
    )
