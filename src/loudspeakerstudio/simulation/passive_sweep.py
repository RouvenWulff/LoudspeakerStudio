"""Compile a two-terminal series/parallel circuit for pressure-only sweeps."""

from dataclasses import dataclass
from uuid import UUID

import numpy as np

from loudspeakerstudio.models import (
    ACVoltageSource,
    Circuit,
    DriverElement,
    Inductor,
    Resistor,
)

from .impedance import component_impedance
from .tolerance import Complex, Passive, Real, endpoints, varied_values


@dataclass(frozen=True)
class _Edge:
    start: UUID
    end: UUID
    index: int


@dataclass(frozen=True)
class _Join:
    first: int
    second: int
    series: bool
    sign1: int
    sign2: int


def _reduce(
    edges: list[_Edge], ports: tuple[UUID, UUID]
) -> tuple[list[_Join], int] | None:
    """Preserve the polarity of every terminal transfer during elimination."""
    operations: list[_Join] = []
    count = len(edges)
    while len(edges) > 1:
        incident: dict[UUID, list[_Edge]] = {}
        pairs: dict[frozenset[UUID], _Edge] = {}
        for b in edges:
            key = frozenset((b.start, b.end))
            if key in pairs:
                a = pairs[key]
                join = _Join(
                    a.index, b.index, False, 1, 1 if a.start == b.start else -1
                )
                start, end = a.start, a.end
                break
            pairs[key] = b
            for node in key:
                incident.setdefault(node, []).append(b)
        else:
            middle = next(
                (k for k, v in incident.items() if k not in ports and len(v) == 2), None
            )
            if middle is None:
                return None
            a, b = incident[middle]
            start = a.start if a.end == middle else a.end
            end = b.end if b.start == middle else b.start
            join = _Join(
                a.index,
                b.index,
                True,
                1 if a.start == start else -1,
                1 if b.end == end else -1,
            )
        edges.remove(a)
        edges.remove(b)
        edges.append(_Edge(start, end, count + len(operations)))
        operations.append(join)
    edge = edges[0]
    if {edge.start, edge.end} != set(ports):
        return None
    return operations, 1 if edge.start == ports[0] else -1


@dataclass(frozen=True)
class _Variable:
    slot: int
    part: Passive
    lower: float
    upper: float

    def impedance(self, x: Real, omega: Real) -> Complex:
        p = self.part
        value = varied_values(p, x, self.lower, self.upper)
        if isinstance(p, Resistor):
            return value.astype(np.complex128)
        if isinstance(p, Inductor):
            result = float(p.dcr_ohm or 0) + 1j * (omega * value)
        else:
            result = float(p.esr_ohm or 0) - 1j / (omega * value)
        return np.asarray(result, dtype=np.complex128)


def _combine(a: Complex, b: Complex) -> Complex:
    total = a + b
    # Loss of significant digits requires the checked general solver.
    # Compare one-norms without computing three complex moduli per bin.
    if np.any((abs(total.real) + abs(total.imag)) < 2e-5 * (abs(a.real) + abs(a.imag))):
        raise FloatingPointError("Cancellation in reduced circuit.")
    return total


@dataclass(frozen=True)
class Sweep:
    omega: Real
    impedances: list[Complex]
    gains: list[Complex | None]
    variables: list[_Variable]
    joins: list[_Join]
    sign: int

    def pressure(self, x: Real) -> Complex:
        """x[component, trial, 1 or frequency]. P is per unit drive transfer."""
        z = self.impedances.copy()
        p = self.gains.copy()
        with np.errstate(divide="raise", over="raise", invalid="raise", under="ignore"):
            for item, row in zip(self.variables, x, strict=True):
                z[item.slot] = item.impedance(row, self.omega)
            for op in self.joins:
                i, j = op.first, op.second
                den = _combine(z[i], z[j])
                # A singular parallel pair cannot be represented by this reduction.
                z.append(den if op.series else z[i] * z[j] / den)
                left, right = p[i], p[j]
                if left is not None:
                    if op.sign1 < 0:
                        left = -left
                    if op.series:
                        left = left * z[i]
                if right is not None:
                    if op.sign2 < 0:
                        right = -right
                    if op.series:
                        right = right * z[j]
                gain = (
                    right
                    if left is None
                    else left
                    if right is None
                    else _combine(left, right)
                )
                if gain is not None and op.series:
                    gain = gain / den
                p.append(gain)
            result = p[-1]
            if result is None or not np.isfinite(result).all():
                raise FloatingPointError("Invalid reduced pressure.")
            return np.broadcast_to(self.sign * result, (x.shape[1], self.omega.size))


def compile_sweep(
    circuit: Circuit,
    hz: Real,
    parts: tuple[Passive, ...],
    loads: dict[UUID, Complex],
    gains: dict[UUID, Complex],
) -> Sweep | None:
    """Return None for bridges, extreme scales and other general MNA cases."""
    if len(circuit.components) > 64 or not parts:
        return None
    slots: dict[UUID, int] = {}
    z = []
    p = []
    edges: list[_Edge] = []
    ports = None
    for part in circuit.components:
        start, end = part.positive_node_id, part.negative_node_id
        if start is None or end is None or start == end:
            return None
        if isinstance(part, ACVoltageSource):
            ports = start, end
            continue
        uid = part.component_id
        slots[uid] = len(edges)
        edges.append(_Edge(start, end, len(edges)))
        impedance = (
            loads[uid]
            if isinstance(part, DriverElement)
            else component_impedance(part, hz)
        )
        if np.any(abs(impedance) < 1e-12) or np.any(abs(impedance) > 1e12):
            return None
        z.append(impedance)
        p.append(gains.get(uid))
    if ports is None or not edges or (plan := _reduce(edges, ports)) is None:
        return None
    variables = []
    for part in parts:
        low, high = endpoints(part)
        if low < 1e-24 or high > 1e24 or float(part.tolerance_percent or 0) > 99:
            return None
        variables.append(_Variable(slots[part.component_id], part, low, high))
    return Sweep(2 * np.pi * hz, z, p, variables, *plan)
