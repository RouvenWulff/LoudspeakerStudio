"""Isolated crossover trials. Reuse recordings and loads, never filtered responses."""

from collections.abc import Callable, Mapping
from concurrent.futures import CancelledError
from dataclasses import dataclass, replace
from functools import cached_property
from itertools import product
from uuid import UUID

import numpy as np

from loudspeakerstudio.models import Capacitor, Inductor, Project, Resistor
from loudspeakerstudio.simulation import (
    ResolvedImpedance,
    electrical_response,
    interpolate_impedance,
)
from loudspeakerstudio.simulation.acoustic import (
    PreparedRecording,
    _filter,
    prepare_recording,
)
from loudspeakerstudio.simulation.electrical import _driver
from loudspeakerstudio.simulation.extension import splice
from loudspeakerstudio.simulation.extrema import Extremes, estimate, include, observed
from loudspeakerstudio.simulation.network import _solve
from loudspeakerstudio.simulation.passive_sweep import Sweep, compile_sweep
from loudspeakerstudio.simulation.summation import AcousticTotal, _sum
from loudspeakerstudio.simulation.tolerance import (
    Complex,
    Passive,
    Real,
    axis_null,
    central,
    endpoints,
    standardized,
    stationary,
    varied_values,
)

from .extension import TerminalResponses
from .simulation import WorkspaceSimulation, effective_project, elements
from .spatial import SpatialCache

MAX_LIMITS = 4096
SAMPLES = (100, 500, 1000, 5000, 10000)
DEFAULT_SEED = 1729


@dataclass(frozen=True)
class SensitivityRow:
    component_id: UUID
    reference: str
    tolerance: float
    rank: int
    deviation: Real
    peak: float
    frequency: float

    @property
    def precision_warning(self) -> bool:
        """Flag pressure ratios consuming half the float64 significand or more."""
        return bool(self.peak >= -10 * np.log10(np.finfo(float).eps))


@dataclass(frozen=True)
class Envelope:
    lower: Real
    upper: Real
    individuals: tuple[Real, ...] = ()


@dataclass(frozen=True)
class SampleSet:
    levels: Real
    offsets: Real
    base: AcousticTotal
    parts: tuple[Passive, ...]

    def display(self, coverage: int) -> Envelope:
        if coverage == 0:
            # A fixed independent subset keeps preview and final lines identical.
            curves = tuple(row.copy() for row in self.levels[:24])
            return Envelope(curves[0], curves[-1], curves)
        return Envelope(*central(self.levels, coverage))


def _value(part: Passive, offset: float) -> float:
    if not -1 <= offset <= 1:
        raise ValueError("Invalid standardized offset.")
    low, high = endpoints(part)
    return float(varied_values(part, np.asarray([offset]), low, high)[0])


def _vary(part: Passive, offset: float) -> Passive:
    value = _value(part, offset)
    # Trial values are not new nominal specifications. Do not validate a
    # second tolerance interval around them or relink a catalog resistance.
    if isinstance(part, Inductor):
        return replace(part, inductance_h=value, tolerance_percent=None, coil=None)
    if isinstance(part, Capacitor):
        return replace(part, capacitance_f=value, tolerance_percent=None)
    return replace(part, resistance_ohm=value, tolerance_percent=None)


def _search_impedance(part: Passive, hz: Real, offset: Real) -> Complex:
    """Independent stationary proposals by bin. Never a Monte Carlo trajectory."""
    value = varied_values(part, offset, *endpoints(part))
    if not np.isfinite(value).all() or np.any(value <= 0):
        raise ValueError("Unrepresentable component value.")
    if isinstance(part, Resistor):
        return value.astype(np.complex128)
    fraction, exponent = np.frexp(hz)
    mantissa, power = np.frexp(value)
    product = np.pi * 2 * fraction * mantissa
    exponent += power
    if isinstance(part, Capacitor):
        product = -1 / product
        exponent = -exponent
        loss = part.esr_ohm
    else:
        loss = part.dcr_ohm
    with np.errstate(over="raise", under="ignore"):
        reactance = np.ldexp(product, exponent)
    if np.any(reactance == 0):
        raise ValueError("Unrepresentable reactance.")
    return float(loss or 0) + 1j * reactance


def participants(project: Project) -> tuple[Passive, ...]:
    return tuple(
        c
        for c in effective_project(project).active_version.circuit.components
        if isinstance(c, (Resistor, Inductor, Capacitor))
        and (c.tolerance_percent or 0) > 0
    )


def excessive(count: int) -> str:
    n = 2**count
    if n <= MAX_LIMITS:
        return ""
    combinations = f"{n:,}" if count <= 50 else f"2^{count}"
    return (
        f"{count} components need {combinations} combinations "
        f"(limit {MAX_LIMITS:,}). Choose Monte Carlo."
    )


class Analysis:
    """One current workspace snapshot and private per-worker inputs."""

    def __init__(
        self,
        project: Project,
        owner: WorkspaceSimulation,
        cancelled: Callable[[], bool] = lambda: False,
        progress: Callable[[int, int], None] = lambda done, total: None,
    ) -> None:
        self.cancelled = cancelled
        self.progress = progress
        self.project = effective_project(project)
        self.version = self.project.active_version
        result = owner.current
        sound = result.acoustic
        if (
            sound is None
            or sound.total is None
            or result.electrical is None
            or sound.project_id != project.project_id
            or sound.version_id != self.version.version_id
            or result.electrical.circuit != self.version.circuit
            or owner.detached(SpatialCache()).refresh(project).acoustic is not sound
        ):
            raise ValueError("Resolve the nominal acoustic sum first.")
        self.electrical = result.electrical
        self.base = sound.total
        self.nominal = self.base.level_db
        self.hz = self.base.frequency_hz
        self.axis = (sound.plane, sound.angle_deg)
        self.parts = participants(self.project)
        self.eligible = {
            c.component_id: c
            for c in self.version.circuit.components
            if isinstance(c, (Resistor, Inductor, Capacitor))
            and c.tolerance_percent is not None
        }
        self.loads: dict[UUID, ResolvedImpedance] = {}
        self.prepared: dict[UUID, PreparedRecording] = {}
        self.records = {uid: r.measurement for uid, r in sound.individuals.items()}
        self.references = {self.records[k]: ref for k, ref in sound.references.items()}
        self.distinct = frozenset(r.driver_id for r in sound.individuals.values())
        terminal = TerminalResponses()
        for driver in elements(self.project):
            uid = driver.component_id
            if driver.driver_id is None or uid not in self.records:
                raise ValueError("Incomplete acoustic paths.")
            load = project.get_driver(driver.driver_id).definition.impedance_measurement
            if load is None:
                raise ValueError("Missing driver impedance.")
            self.loads[uid] = ResolvedImpedance(
                self.hz, interpolate_impedance(load, self.hz)
            )
            record = self.records[uid]
            ref = sound.references[uid].acoustic
            if uid in result.extended:
                link = driver.extension
                if link is None:
                    raise ValueError("Missing bass extension.")
                self.prepared[uid] = splice(
                    record, ref, terminal.get(self.project, link), self.hz, link
                ).merged
            else:
                self.prepared[uid] = prepare_recording(record, self.hz, ref)
        self._edges: dict[UUID, tuple[AcousticTotal, AcousticTotal]] = {}
        self.witnesses: Extremes | None = None

    def _check(self) -> None:
        if self.cancelled():
            raise CancelledError

    def _compute(
        self,
        offsets: Mapping[UUID, float],
        search: Mapping[UUID, Complex] | None = None,
    ) -> AcousticTotal:
        self._check()
        project = self.project
        version = self.version
        circuit = version.circuit
        if offsets:
            if any(uid not in self.eligible for uid in offsets):
                raise ValueError("Unknown or ineligible component.")
            varied = {uid: _vary(self.eligible[uid], x) for uid, x in offsets.items()}
            circuit = replace(
                circuit,
                components=tuple(
                    varied.get(c.component_id, c) for c in circuit.components
                ),
            )
            project = project.update_version(
                replace(version, circuit=circuit, layout=None)
            )
        response = electrical_response(
            _solve(circuit, self.hz, self.loads, trial=search)
        )
        self._check()
        sound = _sum(
            project,
            version.version_id,
            response,
            *self.axis,
            self.references,
            self.distinct,
            selected=self.records,
            prepared=self.prepared,
        )
        if sound.total is None:
            raise ValueError("Trial has no reliable acoustic sum.")
        return sound.total

    def trial(self, offsets: Mapping[UUID, float]) -> Real:
        return self._compute(offsets).level_db

    def endpoints(self, component_id: UUID) -> tuple[Real, Real]:
        if component_id not in self.eligible:
            raise ValueError("Select an active component with a defined tolerance.")
        if component_id not in self._edges:
            self._edges[component_id] = (
                self._compute({component_id: -1}),
                self._compute({component_id: 1}),
            )
        low, high = self._edges[component_id]
        return low.level_db, high.level_db

    def limits(self) -> tuple[Real, Real]:
        if message := excessive(len(self.parts)):
            raise ValueError(message)
        lower = self.nominal.copy()
        upper = lower.copy()
        ids = [p.component_id for p in self.parts]
        for i, signs in enumerate(product((-1.0, 1.0), repeat=len(ids))):
            sample = self.trial(dict(zip(ids, signs, strict=True)))
            np.minimum(lower, sample, out=lower)
            np.maximum(upper, sample, out=upper)
            self.progress(i + 1, 2 ** len(ids))
        return lower, upper

    @cached_property
    def _sweep(self) -> Sweep | None:
        # Use the same acoustic path at unity transfer, even at a nominal
        # transfer zero. Do not divide a filtered response by its transfer.
        drive = self.electrical.input_voltage_v
        try:
            unit = replace(
                self.electrical,
                drivers={
                    uid: _driver(uid, drive, drive, self.hz) for uid in self.loads
                },
            )
            gains = {
                uid: _filter(
                    self.project, self.version.version_id, unit, uid, prepared
                ).values
                for uid, prepared in self.prepared.items()
            }
            plan = compile_sweep(
                self.version.circuit,
                self.hz,
                self.parts,
                {uid: load.impedance_ohm for uid, load in self.loads.items()},
                gains,
            )
            if plan is not None:
                nominal = plan.pressure(np.zeros((len(self.parts), 1, 1)))[0]
                if np.allclose(nominal, self.base.values, rtol=2e-12, atol=0):
                    return plan
        except (ValueError, ArithmeticError):
            # A unit transfer or intermediate equivalent can exceed the
            # representable range even with a valid complete network.
            return None
        return None

    @property
    def batch_size(self) -> int:
        # Conservative bound on simultaneous complex scratch arrays.
        return max(
            1,
            min(
                48,
                16
                * 1024**2
                // (64 * len(self.version.circuit.components) * len(self.hz)),
            ),
        )

    def _pressure(self, x: Real) -> Complex:
        self._check()
        if self._sweep is not None:
            if x.shape[1] > self.batch_size:
                return np.concatenate(
                    [
                        self._pressure(x[:, i : i + self.batch_size])
                        for i in range(0, x.shape[1], self.batch_size)
                    ]
                )
            try:
                return self._sweep.pressure(x)
            except FloatingPointError:
                # Isolate a failing trajectory. Its neighbors must not
                # change solver when the user requests more samples.
                if x.shape[1] > 1:
                    split = x.shape[1] // 2
                    return np.concatenate(
                        (self._pressure(x[:, :split]), self._pressure(x[:, split:]))
                    )
        values = np.empty((x.shape[1], len(self.hz)), dtype=np.complex128)
        for i, row in enumerate(x.transpose(1, 0, 2)):
            if row.shape[1] == 1:
                values[i] = self._compute(
                    {
                        part.component_id: float(v[0])
                        for part, v in zip(self.parts, row, strict=True)
                    }
                ).values
            else:
                values[i] = self._compute(
                    {},
                    {
                        part.component_id: _search_impedance(part, self.hz, v)
                        for part, v in zip(self.parts, row, strict=True)
                    },
                ).values
        return values

    def _levels(self, p: Complex) -> Real:
        with np.errstate(divide="ignore", invalid="raise"):
            db = 20 * np.log10(abs(p))
        if self.base.absolute:
            db -= 20 * np.log10(20e-6)
        return db

    def monte_carlo(
        self,
        count: int = 1000,
        seed: int = DEFAULT_SEED,
        normal: bool = False,
        preview: Callable[[SampleSet], None] | None = None,
    ) -> SampleSet:
        if count not in SAMPLES or not 0 <= seed < 2**63:
            raise ValueError("Invalid sample count or seed.")
        if count * (self.hz.size + len(self.parts)) * 8 > 128 * 1024**2:
            raise ValueError("Sample matrix exceeds 128 MiB. Choose fewer samples.")
        self._check()
        draws = np.empty((len(self.parts), count))
        for index, part in enumerate(self.parts):
            self._check()
            draws[index] = standardized(seed, part.component_id, count, normal)
        draws.flags.writeable = False
        self._check()
        levels = np.empty((count, self.hz.size))
        start = 0
        while start < count:
            end = min(start + self.batch_size, 24 if start < 24 else count)
            levels[start:end] = self._levels(self._pressure(draws[:, start:end, None]))
            if end == 24 and preview:
                preview(
                    SampleSet(levels[:24].copy(), draws[:, :24], self.base, self.parts)
                )
            self.progress(end, count)
            start = end
        levels.flags.writeable = False
        if len(self.parts) * self.hz.size <= 512_000:
            self._check()
            evidence = observed(levels, draws)
            self.witnesses = (
                include(self.witnesses, evidence) if self.witnesses else evidence
            )
        return SampleSet(levels, draws, self.base, self.parts)

    def worst_case(self, samples: SampleSet | None = None) -> Extremes:
        self._check()
        if self.hz.size > 32768 or len(self.parts) * self.hz.size > 512_000:
            raise ValueError("Too many component-frequency pairs for a bounded search.")
        known = self.witnesses
        if samples is not None:
            if samples.base is not self.base or samples.parts != self.parts:
                raise ValueError(
                    "Samples require the same nominal result and tolerances."
                )
            current = observed(samples.levels, samples.offsets)
            known = include(known, current) if known else current
        fast = self._sweep is not None
        return estimate(
            len(self.parts),
            self.nominal,
            self._pressure,
            self._levels,
            self.batch_size if fast else 4,
            4096 if fast else 64,
            self.progress,
            known,
        )

    def sensitivity(self) -> tuple[SensitivityRow, ...]:
        rows = []
        for rank, part in enumerate(self.parts):
            uid = part.component_id
            lo, hi = self.endpoints(uid)
            left, right = self._edges.pop(uid)
            with np.errstate(invalid="ignore"):
                deviation = np.maximum(abs(lo - self.nominal), abs(hi - self.nominal))
            # Interior control points also cover degenerate or poorly conditioned fits.
            for x in (-0.5, 0.5):
                self._include(deviation, self.trial({uid: x}))
            for offset in stationary(left.values, self.base.values, right.values):
                impedance = _search_impedance(part, self.hz, offset)
                self._include(deviation, self._compute({}, {uid: impedance}).level_db)
            deviation[axis_null(left.values, self.base.values, right.values)] = np.nan
            deviation[~np.isfinite(deviation)] = np.nan
            peak = frequency = float("nan")
            if np.isfinite(deviation).any():
                i = int(np.nanargmax(deviation))
                peak, frequency = float(deviation[i]), float(self.hz[i])
            rows.append(
                SensitivityRow(
                    uid,
                    part.reference,
                    float(part.tolerance_percent or 0),
                    rank,
                    deviation,
                    peak,
                    frequency,
                )
            )
            self.progress(rank + 1, len(self.parts))
        return tuple(
            sorted(
                rows, key=lambda r: r.peak if np.isfinite(r.peak) else -1, reverse=True
            )
        )

    def _include(self, deviation: Real, level: Real) -> None:
        with np.errstate(invalid="ignore"):
            np.maximum(deviation, abs(level - self.nominal), out=deviation)
