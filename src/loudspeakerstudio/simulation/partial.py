"""Restricted Spinorama definitions on an existing, aligned energy analysis."""

from collections.abc import Mapping
from types import MappingProxyType

from .energy import FRONT, EnergyAnalysis
from .quality import (
    Diagnostic,
    Origin,
    PartialDomain,
    QualityReport,
    Reason,
    ResultQuality,
    _Inventory,
    _result,
    _weights,
)
from .spatial import Direction, PhysicalKey, energetic_average
from .spinorama import GROUP_WEIGHTS, WINDOW_WEIGHTS, Curve, _derive

LW_PARTIAL = "Listening Window (Partial)"
AVAILABLE_DI = "Available-Angle DI"
HORIZONTAL = "Horizontal Reflections (Partial)"
HORIZONTAL_DI = "Horizontal Reflections DI (Partial)"
REAR = "Early Reflections (Partial Rear)"
REAR_DI = "ERDI (Partial Rear)"
PARTIAL_NAMES = (LW_PARTIAL, AVAILABLE_DI, HORIZONTAL, HORIZONTAL_DI, REAR, REAR_DI)

type Weights = tuple[tuple[Direction, float], ...]
_HORIZONTAL_GROUPS = ("front", "side", "rear")
_BACK = ("axis", 180.0)
_FRONT = frozenset(d.key for d in FRONT)
_H_FRONT = frozenset(k for k in _FRONT if k[0] != "VERTICAL")
_WINDOW = frozenset(d.key for d, _ in WINDOW_WEIGHTS)
_H_WINDOW = frozenset(d.key for d, _ in GROUP_WEIGHTS["front"])
_EARLY = frozenset(d.key for group in GROUP_WEIGHTS.values() for d, _ in group)


def _template(keys: frozenset[PhysicalKey], domain: frozenset[PhysicalKey]) -> str:
    """Match whole templates only. Never shorten a side at an interior gap."""
    horizontal = frozenset(k for k in domain if k[0] != "VERTICAL")
    if keys == horizontal:
        return "Horizontal ±"
    for sign, label in ((1, "+"), (-1, "−")):
        if keys == {k for k in horizontal if sign * k[1] >= 0}:
            return "Horizontal " + label
        if keys == {k for k in domain if sign * k[1] >= 0}:
            return "Horizontal and vertical " + label
    return ""


def _index(
    name: str,
    window: ResultQuality,
    denominator: ResultQuality,
    domain: PartialDomain,
    blocked: Diagnostic | None = None,
) -> ResultQuality:
    inputs = (window.curve, denominator.curve)
    curve = (
        Curve(name, inputs=inputs, reason=blocked.detail)
        if blocked
        else _derive(name, *inputs)
    )
    return _result(
        curve,
        dependencies=(window, denominator),
        operation=Origin.DIRECTIVITY_INDEX,
        notes=(blocked,) if blocked else (),
        domain=domain,
    )


def partial_metrics(report: QualityReport) -> Mapping[str, ResultQuality]:
    """Compute six independent results without solving, interpolating or estimating.

    Use a single report throughout. In particular, keep the index numerator
    on the denominator's grid even if its standalone curve has a wider band.
    """
    source = report.source
    if not isinstance(source, EnergyAnalysis):
        raise TypeError("Partial metrics require the complete energy inventory")
    lw, er = report["Listening Window"], report["Early Reflections"]
    aa = report[source.available_angle.name]
    power = report["Sound Power"]
    assert lw.coverage and er.coverage and power.coverage
    inventory = _Inventory(source, report.failed_sums)
    # Failed or conflicting cells count as attempted. They cannot turn
    # bilateral acquisition into a smaller, apparently valid one-sided set.
    known = frozenset(inventory.evidence.keys() | inventory.invalid)
    window = known & _WINDOW
    horizontal = known & _H_FRONT
    narrow = _template(window, _WINDOW)
    side = _template(horizontal, _H_FRONT)
    front = known & _FRONT
    sector = _template(front, _FRONT)
    if front == _FRONT:
        sector = "Both planes ±"
    elif known - _FRONT:
        sector = ""
    if power.available:
        sector = ""

    def superseded(name: str) -> Diagnostic:
        return Diagnostic(Reason.SUPERSEDED, name)

    def unsupported(detail: str) -> Diagnostic:
        return Diagnostic(Reason.UNSUPPORTED_DOMAIN, detail)

    def average(
        name: str,
        weights: Weights,
        domain: PartialDomain,
        blocked: Diagnostic | None,
    ) -> ResultQuality:
        if blocked:
            curve = Curve(name, reason=blocked.detail)
        else:
            samples = [
                inventory.evidence[d.key].response
                for d, _ in weights
                if d.key in inventory.evidence
            ]
            try:
                curve = Curve(name, average=energetic_average(weights, samples))
            except ValueError as exc:
                curve = Curve(name, reason=str(exc))
        coverage, notes = inventory.coverage(_weights(weights), curve)
        return _result(
            curve,
            coverage=coverage,
            domain=domain,
            operation=Origin.SPATIAL_MEAN,
            notes=((blocked,) if blocked else ()) + notes,
        )

    window_block = None
    if lw.available:
        window_block = superseded(lw.curve.name)
    elif not narrow:
        window_block = unsupported("Need a supported window through 30°.")
    partial_window = average(
        LW_PARTIAL,
        tuple(item for item in WINDOW_WEIGHTS if not narrow or item[0].key in window),
        PartialDomain(narrow, lw.coverage),
        window_block,
    )
    available_block = None
    if power.available:
        available_block = superseded("SPDI")
    elif not sector:
        available_block = unsupported("Need a matching front sector through 90°.")
    available = _index(
        AVAILABLE_DI,
        lw if window == _WINDOW else partial_window,
        aa,
        PartialDomain(sector),
        available_block,
    )

    def reflections(
        name: str,
        groups: tuple[str, ...],
        keys: frozenset[PhysicalKey],
        template: str,
        blocked: Diagnostic | None,
    ) -> ResultQuality:
        # A directional weight of 1/n_g gives each group a total of one.
        # Flattening preserves true silence and the original source evidence.
        items: list[tuple[Direction, float]] = []
        partial = []
        for group in groups:
            directions = [d for d, _ in GROUP_WEIGHTS[group] if d.key in keys]
            if len(directions) != len(GROUP_WEIGHTS[group]):
                partial.append(group)
            items.extend((d, 1 / len(directions)) for d in directions)
        domain = PartialDomain(
            template,
            er.coverage,
            groups,
            tuple(g for g in GROUP_WEIGHTS if g not in groups),
            tuple(partial),
        )
        return average(name, tuple(items), domain, blocked)

    rear_block = None
    if er.available:
        rear_block = superseded(er.curve.name)
    elif known & _EARLY != _EARLY - {_BACK}:
        rear_block = unsupported("Only 180° may be missing from the five groups.")
    rear = reflections(
        REAR,
        tuple(GROUP_WEIGHTS),
        _EARLY - {_BACK},
        "Five groups with horizontal ±90° at the rear boundary",
        rear_block,
    )
    assert rear.domain
    rear_di = _index(REAR_DI, lw, rear, rear.domain, rear_block)

    horizontal_block = None
    if er.available or rear.available:
        horizontal_block = superseded(er.curve.name if er.available else REAR)
    elif not side:
        horizontal_block = unsupported("Need a complete horizontal side through 90°.")
    keys = horizontal if side else _H_FRONT
    if _BACK in known:
        keys = keys | {_BACK}
    reflection = reflections(
        HORIZONTAL, _HORIZONTAL_GROUPS, keys, side, horizontal_block
    )
    assert reflection.domain
    # A two-plane window is never the reference for a horizontal index.
    reference = partial_window
    if side and not horizontal_block and window != horizontal & _H_WINDOW:
        reference = average(
            "Horizontal window",
            tuple(item for item in GROUP_WEIGHTS["front"] if item[0].key in horizontal),
            PartialDomain(side, lw.coverage),
            None,
        )
    horizontal_di = _index(
        HORIZONTAL_DI, reference, reflection, reflection.domain, horizontal_block
    )
    return MappingProxyType(
        {
            q.curve.name: q
            for q in (
                partial_window,
                available,
                reflection,
                horizontal_di,
                rear,
                rear_di,
            )
        }
    )
