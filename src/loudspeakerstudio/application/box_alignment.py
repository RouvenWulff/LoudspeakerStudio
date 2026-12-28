"""Evaluate a requested classical Qtc on explicit edits, never on project load."""

from dataclasses import dataclass, replace
from decimal import Decimal
from functools import lru_cache
from math import isfinite, sqrt

from loudspeakerstudio.models import Project, ThieleSmallParameters
from loudspeakerstudio.models.enclosure import (
    Chamber,
    Principle,
    Role,
    VolumeDefinition,
    VolumeMode,
)
from loudspeakerstudio.models.ports import Shape, TuningMode
from loudspeakerstudio.models.volume import balance, fit_dimension
from loudspeakerstudio.simulation.alignments import fit
from loudspeakerstudio.simulation.driver_parameters import effective_qts, resolve
from loudspeakerstudio.simulation.port_design import (
    ZERO_STROKE,
    Mount,
    Recommendation,
    select_port,
)


@dataclass(frozen=True, slots=True)
class AlignmentResult:
    chamber: Chamber
    qts: float | None = None
    error: str = ""


def required_volume(vas: float, qts: float, qtc: float, count: int) -> Decimal:
    """Invert the shared, lossless air spring. Avoid subtraction of near squares."""
    if not qtc > qts > 0:
        raise ValueError(f"Target Qtc must exceed the driver's Qts of {qts:.6g}.")
    value = count * vas * qts * qts / ((qtc - qts) * (qtc + qts))
    if not isfinite(value) or not 1e-15 <= value <= 1e6:
        raise ValueError("Required volume outside the supported SI range.")
    return Decimal(str(value))


@dataclass(frozen=True, slots=True)
class Advice:
    choices: tuple[Principle, ...] = ()
    reason: str = "Complete the driver parameters for a recommendation."
    ready: bool = False

    @property
    def first(self) -> Principle:
        return (
            Principle.REFLEX
            if self.choices == (Principle.REFLEX,)
            else Principle.CLOSED
        )


@lru_cache(maxsize=256)
def recommend(
    t: ThieleSmallParameters, count: int = 1, referred_ohm: float = 0
) -> Advice:
    """Compare passive starting points only. Never change an existing choice."""
    try:
        d = resolve(t)
    except ValueError as exc:
        return Advice((), str(exc))
    v = d.parameters
    if not (v.qts and v.fs_hz and v.vas_m3 and v.qes and v.qms and v.re_ohm):
        return Advice()
    if "qts" in d.conflicts:
        return Advice((), "Check conflicting Q values.", True)
    q = effective_qts(v, referred_ohm)
    if q is None:
        return Advice()
    ebp = float(v.fs_hz) / float(v.qes)
    tip = f"EBP {ebp:.1f} Hz · Effective Qts {q:.3f}. "
    if d.conflicts:
        tip += "Check redundant catalogue data. "
    closed = False
    if q < 1 / sqrt(2):
        try:
            volume = required_volume(float(v.vas_m3), q, 1 / sqrt(2), count)
            closed = volume <= 3 * count * Decimal(str(v.vas_m3))
            tip += f"Sealed {volume * 1000:.1f} L. "
        except ValueError:
            pass
    vented = False
    try:
        a = fit(t, referred_ohm=referred_ohm)
        net = Decimal(str(a.volume * count))
        vented = bool(
            a.error_db <= 1
            and a.peak_db <= 1
            and a.corner < float(v.fs_hz) / (sqrt(2) * q)
        )
        tip += f"Reflex {net * 1000:.1f} L at {a.fb:.2f} Hz. "
    except ValueError:
        tip += "No balanced vented fit. "
    if closed and (ebp <= 50 or not vented and ebp < 100):
        return Advice(
            (Principle.CLOSED,), tip + "Low EBP or limited acoustic fit.", True
        )
    if vented and ebp >= 100:
        return Advice(
            (Principle.REFLEX,),
            tip + "Strong electrical damping and useful bass extension.",
            True,
        )
    if closed and vented and 50 < ebp < 100:
        return Advice(
            (Principle.CLOSED, Principle.REFLEX),
            tip + "Both acoustic fits qualify. Check port geometry.",
            True,
        )
    return Advice(
        (), tip + "No clear preference. Check losses and port geometry.", True
    )


def resistance_for(c: Chamber, project: Project) -> float:
    return next(
        (
            v.resistance_ohm
            for v in project.enclosures.variants
            if any(x.id == c.id for x in v.chambers)
        ),
        0.0,
    )


def _referred(c: Chamber, resistance: float) -> float:
    if not resistance:
        return 0
    wiring = c.wiring(None)
    if not wiring.parallel or not wiring.series:
        raise ValueError("Select driver connection")
    return resistance * wiring.parallel / wiring.series


def bore_hint(c: Chamber, project: Project) -> str:
    """Explain why there is no load-based suggestion for an explicit zero."""
    if c.drivers and not c.mixed:
        motor = project.get_driver(c.drivers[0].driver_id).definition.thiele_small
        if motor and motor.xmax_m == 0:
            return ZERO_STROKE
    return "Enter a custom bore or choose a preferred size."


def port_advice(
    c: Chamber, project: Project, resistance: float | None = None
) -> Recommendation | None:
    """Size the unfiltered flat reference separately from the user's port."""
    wiring = c.wiring(None)
    if not wiring.parallel or not wiring.series:
        return None
    d = project.get_driver(c.drivers[0].driver_id).definition
    if not d.thiele_small or d.thiele_small.xmax_m == 0:
        return None
    rs = resistance_for(c, project) if resistance is None else resistance
    p = c.port
    try:
        a = fit(d.thiele_small, p.ql, p.qa, p.qp, referred_ohm=_referred(c, rs))
    except ValueError:
        return None
    mount = None
    if c.volume_mode == VolumeMode.DIMENSIONS:
        b = balance(c, project)
        mount = Mount(
            c.cabinet.change(c.sealed.axis, None),
            c.sealed.axis,
            (b.drivers or Decimal(0)) + (b.additional or Decimal(0)),
        )
    template = replace(
        p,
        mode=TuningMode.TARGET,
        shape=Shape.ROUND,
        diameter_m=None,
        length_m=None,
        count=1,
        target_hz=a.fb,
        whole_mm=True,
        auto_size=True,
    )
    return select_port(
        d.thiele_small,
        d.specifications.rated_w,
        wiring.series,
        wiring.parallel,
        rs,
        Decimal(str(a.volume * len(c.drivers))),
        template,
        mount,
    )


def advice(c: Chamber | None, project: Project) -> Advice:
    if c and c.drivers and not c.mixed:
        uid = c.drivers[0].driver_id
        if project.chamber_role(uid) == Role.DRIVER:
            t = project.get_driver(uid).definition.thiele_small
            if t:
                try:
                    return recommend(
                        t, len(c.drivers), _referred(c, resistance_for(c, project))
                    )
                except ValueError as exc:
                    return Advice(reason=str(exc))
    return Advice()


def aligned(
    c: Chamber, project: Project, resistance: float | None = None
) -> AlignmentResult:
    """Keep the request and previous valid dimensions during incomplete edits."""
    qts = None
    try:
        if not c.drivers:
            raise ValueError("Select a driver")
        uid = c.drivers[0].driver_id
        if c.mixed or project.chamber_role(uid) != Role.DRIVER:
            raise ValueError("Resolve driver assignments")
        t = project.get_driver(uid).definition.thiele_small or ThieleSmallParameters()
        d = resolve(t)
        if "qts" in d.conflicts:
            raise ValueError("Inconsistent driver parameters · check Qms, Qes and Qts")
        rs = resistance_for(c, project) if resistance is None else resistance
        referred = _referred(c, rs)
        qts = effective_qts(d.parameters, referred)
        if c.automatic:
            port = c.port
            a = fit(t, port.ql, port.qa, port.qp, referred_ohm=referred)
            if port.auto_size:
                if t.xmax_m == 0:
                    return AlignmentResult(c, error=ZERO_STROKE)
                pick = port_advice(c, project, rs)
                if pick:
                    port = pick.port
                elif c.volume_mode == VolumeMode.NET:
                    return AlignmentResult(
                        replace(
                            c,
                            volume=VolumeDefinition(
                                VolumeMode.NET, Decimal(str(a.volume * len(c.drivers)))
                            ),
                            port=replace(port, target_hz=a.fb, diameter_m=None),
                        ),
                        error="No suitable standard bore. Enter a diameter.",
                    )
                else:
                    return AlignmentResult(
                        replace(c, port=replace(port, target_hz=a.fb)),
                        error="Check cabinet dimensions and port clearance.",
                    )
            required = Decimal(str(a.volume * len(c.drivers)))
            c = replace(c, port=replace(port, mode=TuningMode.TARGET, target_hz=a.fb))
            if c.volume_mode == VolumeMode.NET:
                return AlignmentResult(
                    replace(c, volume=VolumeDefinition(VolumeMode.NET, required))
                )
            try:
                return AlignmentResult(
                    fit_dimension(c, project, required, c.sealed.axis)
                )
            except ValueError as exc:
                return AlignmentResult(
                    c, error=f"Target {required * 1000:.1f} L at {a.fb:.2f} Hz. {exc}"
                )
        if not c.targeting:
            return AlignmentResult(c, qts)
        vas = d.parameters.vas_m3
        target = c.sealed.qtc
        if not target:
            raise ValueError("Enter a positive target Qtc.")
        if rs and not qts and d.parameters.qts:
            raise ValueError("Series resistance needs Re and separate Qms and Qes.")
        if not qts or not vas:
            missing = [name for name, x in (("Qts", qts), ("Vas", vas)) if not x]
            raise ValueError("Target Qtc needs " + " and ".join(missing))
        required = required_volume(float(vas), qts, target, len(c.drivers))
        if c.volume_mode == VolumeMode.NET:
            result = replace(c, volume=VolumeDefinition(VolumeMode.NET, required))
        else:
            result = fit_dimension(c, project, required, c.sealed.axis)
        return AlignmentResult(result, qts)
    except ValueError as exc:
        return AlignmentResult(c, qts, str(exc) if c.linked else "")


def _tune(c: Chamber, project: Project) -> Chamber:
    if c.initial:
        decision = advice(c, project)
        if decision.ready:
            c = c.choose(decision.first)
    return aligned(c, project).chamber if c.linked else c


def tune_project(project: Project, previous: Project | None = None) -> Project:
    """Include dependent dimensions of shared drivers in the same history entry."""
    from .chambers import sync

    designs = project.enclosures
    variants = []
    unchanged = set()
    if previous and project.drivers is previous.drivers:
        unchanged = {
            (
                id(v.chambers),
                v.resistance_ohm,
                v.independent,
                v.braces,
                v.include_manual,
            )
            for v in previous.enclosures.variants
        }
    for v in designs.variants:
        if v.constructed:
            variants.append(sync(project, v))
            continue
        if (
            id(v.chambers),
            v.resistance_ohm,
            v.independent,
            v.braces,
            v.include_manual,
        ) in unchanged:
            variants.append(v)
            continue
        chambers = tuple(_tune(c, project) for c in v.chambers)
        variants.append(
            v
            if chambers == v.chambers
            else v.revise(chambers, v.selected, v.independent)
        )
    if tuple(variants) == designs.variants:
        return project
    return replace(project, enclosures=replace(designs, variants=tuple(variants)))
