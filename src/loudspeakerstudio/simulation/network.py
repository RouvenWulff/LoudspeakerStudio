"""Electrical network simulation on explicit frequency grids."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType
from uuid import UUID

import numpy as np
from numpy.typing import ArrayLike

from loudspeakerstudio.models import ACVoltageSource, Circuit, Component, DriverElement
from loudspeakerstudio.models._numeric import Samples

from ._mna import Complex, NumericalFailure, Real, solve_batch
from .frequency import MAX_GRID_POINTS, evaluation_frequencies
from .impedance import (
    SimulationDiagnostic,
    _MissingDCR,
    _phasors,
    _ReactanceError,
    component_impedance,
)
from .topology import driven_circuit, electrical_circuit

_MAX_UNKNOWNS = 128
_MAX_BRANCHES = 512
_MAX_VALUES = 4_000_000


class NetworkError(ValueError):
    """Atomic failure with machine-readable location and reason."""

    def __init__(
        self,
        code: str,
        *,
        components: tuple[UUID, ...] = (),
        nodes: tuple[UUID, ...] = (),
        frequency_hz: float | None = None,
    ) -> None:
        self.code = code
        self.component_ids = components
        self.node_ids = nodes
        self.frequency_hz = frequency_hz
        location = "" if frequency_hz is None else f" at {frequency_hz} Hz"
        super().__init__(f"{code}{location} (components={components}, nodes={nodes})")


def _grid(values: Samples) -> Real:
    grid = evaluation_frequencies(values)
    if grid.size > MAX_GRID_POINTS:
        raise NetworkError("grid_limit")
    if np.any(grid[1:] <= grid[:-1]):
        raise NetworkError("grid_order")
    return grid


@dataclass(frozen=True, slots=True, init=False)
class ResolvedImpedance:
    """Snapshot of an explicitly resolved driver response on its actual grid."""

    _hz: bytes = field(repr=False)
    _ohm: bytes = field(repr=False)

    def __init__(self, frequency_hz: Samples, impedance_ohm: ArrayLike) -> None:
        grid = _grid(frequency_hz)
        if np.ma.is_masked(impedance_ohm):
            raise ValueError("Missing impedance samples")
        values = np.asarray(impedance_ohm)
        if values.shape != grid.shape or values.dtype.kind not in "iufc":
            raise ValueError("Expected one numeric impedance per frequency")
        values = values.astype(np.complex128, casting="same_value", copy=False)
        # np.asarray can already have promoted a mixed sequence to complex.
        if isinstance(impedance_ohm, Sequence):
            for raw, value in zip(impedance_ohm, values, strict=True):
                if isinstance(raw, (bool, np.bool_)):
                    raise ValueError("Boolean impedance sample")
                if isinstance(raw, (int, np.integer)) and int(raw) != int(value.real):
                    raise ValueError("Impedance loses integer precision")
        object.__setattr__(self, "_hz", grid.tobytes())
        object.__setattr__(self, "_ohm", values.tobytes())

    @property
    def frequency_hz(self) -> Real:
        return np.frombuffer(self._hz, dtype=np.float64)

    @property
    def impedance_ohm(self) -> Complex:
        return np.frombuffer(self._ohm, dtype=np.complex128)


type _Records = Mapping[UUID, bytes]


def _views(records: _Records) -> Mapping[UUID, Complex]:
    return MappingProxyType(
        {key: np.frombuffer(data, dtype=np.complex128) for key, data in records.items()}
    )


@dataclass(frozen=True, slots=True)
class NetworkResult:
    """Immutable RMS phasors indexed by original node or component UUID."""

    _hz: bytes = field(repr=False)
    _nodes: _Records = field(repr=False)
    _drops: _Records = field(repr=False)
    _currents: _Records = field(repr=False)
    _sources: _Records = field(repr=False)
    diagnostics: tuple[SimulationDiagnostic, ...]
    driver_component_ids: tuple[UUID, ...]
    circuit: Circuit | None = field(default=None, repr=False)

    @property
    def frequency_hz(self) -> Real:
        return np.frombuffer(self._hz, dtype=np.float64)

    @property
    def node_voltages_v(self) -> Mapping[UUID, Complex]:
        return _views(self._nodes)

    @property
    def branch_voltages_v(self) -> Mapping[UUID, Complex]:
        return _views(self._drops)

    @property
    def branch_currents_a(self) -> Mapping[UUID, Complex]:
        return _views(self._currents)

    @property
    def source_currents_a(self) -> Mapping[UUID, Complex]:
        return _views(self._sources)


def _reachable(graph: dict[UUID, set[UUID]], start: UUID) -> set[UUID]:
    seen = {start}
    pending = [start]
    while pending:
        for node in graph.get(pending.pop(), set()) - seen:
            seen.add(node)
            pending.append(node)
    return seen


def _topology(circuit: Circuit) -> tuple[UUID, ...]:
    """Ignore unused node declarations, never an open component terminal."""
    ground = circuit.ground_node_id
    if ground is None:
        raise NetworkError("missing_ground")
    if not circuit.components:
        raise NetworkError("empty_network")
    if len(circuit.components) > _MAX_BRANCHES:
        raise NetworkError("branch_limit")
    declared = {node.node_id for node in circuit.nodes}
    graph: dict[UUID, set[UUID]] = {}
    ideal: dict[UUID, set[UUID]] = {}
    for part in circuit.components:
        p, n = part.positive_node_id, part.negative_node_id
        ids = (part.component_id,)
        if p is None or n is None:
            raise NetworkError("open_terminal", components=ids)
        if p not in declared or n not in declared or ground not in declared:
            raise NetworkError("unknown_node", components=ids, nodes=(p, n, ground))
        if isinstance(part, DriverElement) and part.driver_id is None:
            raise NetworkError("unassigned_driver", components=ids, nodes=(p, n))
        if isinstance(part, ACVoltageSource):
            if p == n:
                raise NetworkError("shorted_source", components=ids, nodes=(p,))
            connected = _reachable(ideal, p)
            if n in connected:
                # Any source-only cycle is either inconsistent or has a free
                # circulating current. Neither has a unique MNA solution.
                involved = tuple(
                    s.component_id
                    for s in circuit.components
                    if isinstance(s, ACVoltageSource)
                    and s.positive_node_id in connected
                    and s.negative_node_id in connected
                )
                raise NetworkError(
                    "source_loop", components=involved, nodes=tuple(connected)
                )
            ideal.setdefault(p, set()).add(n)
            ideal.setdefault(n, set()).add(p)
        graph.setdefault(p, set()).add(n)
        graph.setdefault(n, set()).add(p)
    floating = graph.keys() - _reachable(graph, ground)
    if floating:
        affected = tuple(
            part.component_id
            for part in circuit.components
            if part.positive_node_id in floating
        )
        raise NetworkError(
            "floating_network", components=affected, nodes=tuple(floating)
        )
    return (*sorted(graph.keys() - {ground}), ground)


def _impedances(
    parts: list[Component],
    grid: Real,
    drivers: Mapping[UUID, ResolvedImpedance],
    diagnostics: list[SimulationDiagnostic],
) -> Complex:
    z = np.empty((len(grid), len(parts)), dtype=np.complex128)
    for k, part in enumerate(parts):
        ids = (part.component_id,)
        if isinstance(part, DriverElement):
            load = drivers.get(part.component_id)
            if load is None:
                raise NetworkError("missing_impedance", components=ids)
            if not isinstance(load, ResolvedImpedance):
                raise NetworkError("invalid_impedance", components=ids)
            if not np.array_equal(grid, load.frequency_hz):
                raise NetworkError("incompatible_grid", components=ids)
            values = load.impedance_ohm
            bad = ~np.isfinite(values) | (values == 0)
            if bad.any():
                i = int(np.argmax(bad))
                code = (
                    "zero_driver_impedance" if values[i] == 0 else "invalid_impedance"
                )
                raise NetworkError(code, components=ids, frequency_hz=float(grid[i]))
            z[:, k] = values
        else:
            assert not isinstance(part, ACVoltageSource)
            try:
                z[:, k] = component_impedance(part, grid, diagnostics=diagnostics)
            except _MissingDCR as exc:
                raise NetworkError("missing_dcr", components=ids) from exc
            except _ReactanceError as exc:
                raise NetworkError(
                    "reactance_range",
                    components=ids,
                    frequency_hz=float(grid[exc.index]),
                ) from exc
    return z


def _blocks(
    nodes: tuple[UUID, ...], parts: list[Component]
) -> list[tuple[tuple[UUID, ...], list[int]]]:
    """Partition at the reference node, which has no unknown potential."""
    ground = nodes[-1]
    graph = {node: set[UUID]() for node in nodes[:-1]}
    for part in parts:
        p, n = part.positive_node_id, part.negative_node_id
        assert p is not None and n is not None
        if ground not in (p, n):
            graph[p].add(n)
            graph[n].add(p)
    groups: list[tuple[tuple[UUID, ...], list[int]]] = []
    remaining = set(graph)
    while remaining:
        group = _reachable(graph, min(remaining))
        remaining -= group
        indices = [
            i
            for i, c in enumerate(parts)
            if c.positive_node_id in group or c.negative_node_id in group
        ]
        groups.append(((*sorted(group), ground), indices))
    bypass = [
        i
        for i, c in enumerate(parts)
        if c.positive_node_id == c.negative_node_id == ground
    ]
    if bypass:
        groups.append(((ground,), bypass))
    return groups


def solve_network(
    circuit: Circuit,
    frequency_hz: Samples,
    driver_impedances: Mapping[UUID, ResolvedImpedance] | None = None,
) -> NetworkResult:
    """Solve all frequencies or raise NetworkError without partial results.

    Supply resolved driver responses by component_id. Branch voltage is
    V(positive) - V(negative). All currents enter the positive terminal.
    """
    return _solve(circuit, frequency_hz, driver_impedances)


def _solve(
    circuit: Circuit,
    frequency_hz: Samples,
    driver_impedances: Mapping[UUID, ResolvedImpedance] | None,
    *,
    trial: Mapping[UUID, Complex] | None = None,
) -> NetworkResult:
    """Trial searches may test different passive values at each frequency."""
    if not isinstance(circuit, Circuit):
        raise TypeError("Expected Circuit")
    original = circuit
    projected = electrical_circuit(circuit)
    if projected is not circuit:
        circuit = driven_circuit(projected)
    nodes = _topology(circuit)
    grid = _grid(frequency_hz)
    sources = [c for c in circuit.components if isinstance(c, ACVoltageSource)]
    loads: list[Component] = [
        c for c in circuit.components if not isinstance(c, ACVoltageSource)
    ]
    parts = loads + sources
    size = len(nodes) - 1 + len(sources)
    if size > _MAX_UNKNOWNS or (len(nodes) + 2 * len(parts)) * len(grid) > _MAX_VALUES:
        raise NetworkError("network_limit")
    drivers = {} if driver_impedances is None else driver_impedances
    if not isinstance(drivers, Mapping):
        raise TypeError("Expected resolved impedances by component UUID")
    driver_ids = {p.component_id for p in loads if isinstance(p, DriverElement)}
    extra = drivers.keys() - driver_ids
    if extra and circuit is not original:
        # A supplied recording for a deliberately inactive path is unused.
        extra = extra - {
            p.component_id for p in original.components if isinstance(p, DriverElement)
        }
    if extra:
        raise NetworkError("unexpected_impedance", components=tuple(extra))
    index = {node: i for i, node in enumerate(nodes)}
    excitation = np.empty(len(sources), dtype=np.complex128)
    for k, source in enumerate(sources):
        try:
            excitation[k] = _phasors(
                np.array([source.voltage_rms_v], dtype=np.float64),
                np.array([source.phase_deg], dtype=np.float64),
            )[0]
        except ValueError as exc:
            raise NetworkError(
                "source_range", components=(source.component_id,)
            ) from exc

    diagnostics: list[SimulationDiagnostic] = []
    z = _impedances(loads, grid, drivers, diagnostics)
    if trial is not None:
        columns = {
            part.component_id: i
            for i, part in enumerate(loads)
            if not isinstance(part, DriverElement)
        }
        for uid, impedance in trial.items():
            if (
                impedance.shape != grid.shape
                or not np.isfinite(impedance).all()
                or np.any(impedance == 0)
            ):
                raise ValueError("Invalid trial branch impedance.")
            if uid not in columns:
                raise ValueError("Trial branch is not an active passive component.")
            z[:, columns[uid]] = impedance
    ids = tuple(p.component_id for p in parts)
    v = np.empty((len(grid), len(nodes)), dtype=np.complex128)
    drops = np.empty((len(grid), len(parts)), dtype=np.complex128)
    currents = np.empty_like(drops)
    for block, branches_in_block in _blocks(nodes, parts):
        local = {node: i for i, node in enumerate(block)}
        pos, neg = [], []
        for k in branches_in_block:
            p, n = parts[k].positive_node_id, parts[k].negative_node_id
            assert p is not None and n is not None
            pos.append(local[p])
            neg.append(local[n])
        positive = np.asarray(pos, dtype=np.intp)
        negative = np.asarray(neg, dtype=np.intp)
        load_indices = [k for k in branches_in_block if k < len(loads)]
        source_indices = [k - len(loads) for k in branches_in_block if k >= len(loads)]
        block_size = len(block) - 1 + len(source_indices)
        batch = min(1024, 262144 // max(1, block_size**2))
        block_ids = tuple(ids[k] for k in branches_in_block)
        for start in range(0, len(grid), batch):
            section = slice(start, start + batch)
            try:
                with np.errstate(all="ignore"):
                    potentials, voltage, current = solve_batch(
                        len(block) - 1,
                        positive,
                        negative,
                        z[section, load_indices],
                        excitation[source_indices],
                    )
            except NumericalFailure as exc:
                affected = block_ids if exc.branch is None else (block_ids[exc.branch],)
                raise NetworkError(
                    exc.code,
                    components=affected,
                    nodes=block,
                    frequency_hz=float(grid[start + exc.sample]),
                ) from exc
            v[section, [index[node] for node in block]] = potentials
            drops[section, branches_in_block] = voltage
            currents[section, branches_in_block] = current

    def snapshot(keys: tuple[UUID, ...], data: Complex) -> _Records:
        return MappingProxyType(
            {key: data[:, i].tobytes() for i, key in enumerate(keys)}
        )

    branches = snapshot(ids, currents)
    return NetworkResult(
        grid.tobytes(),
        snapshot(nodes, v),
        snapshot(ids, drops),
        branches,
        MappingProxyType({s.component_id: branches[s.component_id] for s in sources}),
        tuple(diagnostics),
        tuple(sorted(driver_ids)),
        circuit,
    )
