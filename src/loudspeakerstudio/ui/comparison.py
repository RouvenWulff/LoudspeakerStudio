"""Bounded, independent scientific publications for the visible comparison roles."""

import logging
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING
from uuid import UUID

import numpy as np
from PySide6.QtCore import QTimer

from loudspeakerstudio.application.delay import inputs
from loudspeakerstudio.application.editing import State
from loudspeakerstudio.application.extension import identity as extension_identity
from loudspeakerstudio.application.live import Request
from loudspeakerstudio.application.simulation import (
    effective_project,
    elements,
    reference_axis,
)
from loudspeakerstudio.application.sonogram import directional_field
from loudspeakerstudio.application.spatial import SpatialSettings
from loudspeakerstudio.models import MeasurementPlane, Project
from loudspeakerstudio.simulation.spatial import Direction

from .diagram_layout import Kind
from .preferences import Side
from .result_plots import Curve
from .sonogram import SonogramDiagram
from .spatial_details import INDEX, NAMES, curve_hint

if TYPE_CHECKING:
    from loudspeakerstudio.simulation.sonogram import Sonogram

    from .results import ResultsController

H, V = MeasurementPlane.HORIZONTAL, MeasurementPlane.VERTICAL
PLANES = {Kind.HORIZONTAL: H, Kind.VERTICAL: V}
MAPS = {Kind.HORIZONTAL_SONOGRAM: H, Kind.VERTICAL_SONOGRAM: V}


def version_label(project: Project, uid: UUID | None = None) -> str:
    versions = project.crossover_versions
    v = versions.get(uid) if uid else project.active_version
    if v.name == "Reference" or any(
        other.name == v.name and other.version_id != v.version_id
        for other in versions.versions
    ):
        return f"{v.name} (#{v.number})"
    return v.name


def evidence(project: Project) -> frozenset[object]:
    active = effective_project(project)
    return frozenset(
        (
            part.driver_id,
            active.get_driver(part.driver_id).definition.acoustic_measurements,
            active.get_driver(part.driver_id).definition.specifications.horizontal,
            active.get_driver(part.driver_id).definition.specifications.vertical,
            active.get_driver(part.driver_id).settings.target_distance_m,
            active.get_driver(part.driver_id).settings.horizontal_symmetry,
        )
        for part in elements(active)
        if part.driver_id
    )


@dataclass(frozen=True)
class Demand:
    kinds: frozenset[Kind]
    settings: SpatialSettings
    driver: UUID | None
    metric: str
    angles: tuple[float, ...]


@dataclass
class Output:
    curves: dict[Kind, list[Curve]]
    fields: "dict[MeasurementPlane, Sonogram]"


def _unit(absolute: bool) -> str:
    return "dB SPL" if absolute else "dB rel."


def calculate(state: State, demand: Demand) -> Output:
    """Worker boundary. No graphics, widgets, shared mutable caches or callbacks."""
    p = state.project
    if p.electrical_problem(p.active_version.version_id):
        return Output({}, {})
    owner = state.workspace()
    owner.direction = reference_axis(p)
    result = owner.refresh(p)
    curves: dict[Kind, list[Curve]] = {}
    fields: dict[MeasurementPlane, Sonogram] = {}
    e = result.electrical
    if e and Kind.IMPEDANCE in demand.kinds:
        curves[Kind.IMPEDANCE] = [
            Curve(
                "System",
                e.frequency_hz,
                e.impedance_magnitude_ohm,
                e.impedance_phase_deg,
            )
        ]
    a = result.acoustic
    if a and demand.kinds.intersection((Kind.SPL, Kind.PHASE, Kind.DELAY)):
        path = None
        name = "System"
        if demand.driver is not None:
            matches = [
                c
                for c in elements(effective_project(p))
                if c.driver_id == demand.driver
            ]
            if len(matches) == 1:
                path = matches[0].component_id
                name = matches[0].reference + " · " + p.get_driver(demand.driver).name
        if path is not None or demand.driver is None:
            trace = a.individuals.get(path) if path else a.total
            if trace:
                absolute = (
                    a.individuals[path].reference.absolute
                    if path
                    else bool(a.total and a.total.absolute)
                )
                line = Curve(
                    name,
                    trace.frequency_hz,
                    trace.level_db,
                    trace.phase_deg,
                    total=path is None,
                    path=path,
                    level_unit=_unit(absolute),
                )
                curves[Kind.SPL] = [line]
                if np.isfinite(trace.phase_deg).any():
                    curves[Kind.PHASE] = [line]
                if Kind.DELAY in demand.kinds:
                    source = inputs(p, result).get(path)
                    if source and not source.unavailable:
                        delay = source.measured().seconds * 1000
                        if np.isfinite(delay).any():
                            curves[Kind.DELAY] = [
                                replace(
                                    line,
                                    hz=source.hz,
                                    magnitude=delay,
                                    phase=np.full_like(delay, np.nan),
                                )
                            ]
    planes = frozenset(
        plane for k, plane in (PLANES | MAPS).items() if k in demand.kinds
    )
    spin = Kind.SPINORAMA in demand.kinds
    if not spin and not planes:
        return Output(curves, fields)
    # Keep the original component identities across both refreshes. The
    # workspace projects the driven circuit and records inactive branches.
    snapshot, sweep = Request(
        owner, p, demand.settings, None, None if spin else planes
    ).calculate()
    if spin:
        metric = demand.metric
        q = snapshot.quality[metric]
        c = q.curve
        if q.available and c.frequency_hz is not None and c.level_db is not None:
            curves[Kind.SPINORAMA] = [
                Curve(
                    NAMES.get(metric, metric),
                    c.frequency_hz,
                    c.level_db,
                    np.empty(0),
                    metric=metric,
                    index=metric in INDEX,
                    origin=curve_hint(q),
                    level_unit=_unit(c.reference.absolute) if c.reference else "dB",
                )
            ]
    for kind, plane in MAPS.items():
        if kind in demand.kinds:
            try:
                fields[plane] = directional_field(plane, sweep, snapshot)
            except ValueError:
                # The field requires valid off-axis sums, unlike a line view.
                continue
    for kind, plane in PLANES.items():
        if kind not in demand.kinds:
            continue
        measured = {
            Direction(pl, angle).key[1]: r.acoustic
            for (pl, angle), r in sweep.items()
            if pl == plane
        }
        for angle in demand.angles:
            record = measured.get(angle)
            origin = "Measured direction · system sum"
            if record and record.total:
                if any(path.mirrored for path in record.individuals.values()):
                    origin = "Driver symmetry"
                total = record.total
                hz, db, absolute = total.frequency_hz, total.level_db, total.absolute
            elif angle not in measured:
                query = snapshot.directions.get(Direction(plane, angle).key)
                axis = angle in (0, 180)
                if (
                    not query
                    or not query.spectrum
                    or query.method != ("measured" if axis else "symmetry")
                ):
                    continue
                spec = query.spectrum
                hz, db, absolute = (
                    spec.frequency_hz,
                    spec.level_db,
                    spec.reference.absolute,
                )
                origin = "Shared measured axis" if axis else "System symmetry"
            else:
                continue
            curves.setdefault(kind, []).append(
                Curve(
                    f"{angle:g}°",
                    hz,
                    db,
                    np.empty(0),
                    angle=angle,
                    plane=plane.value.capitalize(),
                    origin=origin,
                    level_unit=_unit(absolute),
                )
            )
    return Output(curves, fields)


@dataclass(eq=False)
class Job:
    key: tuple[object, ...]
    state: State
    demand: Demand
    output: Output | None = None


class Overlays:
    """At most three desired jobs plus one running, possibly superseded request."""

    def __init__(self, controller: "ResultsController") -> None:
        self.controller = controller
        self.executor = ThreadPoolExecutor(1, thread_name_prefix="comparison")
        self.timer = QTimer(controller.workspace)
        self.timer.timeout.connect(self.poll)
        self.timer.setInterval(12)
        self.jobs: dict[int, Job] = {}
        self.running: tuple[Job, Future[Output]] | None = None
        self.driver: UUID | None = None
        self.metric = "On Axis"
        self.angles: tuple[float, ...] = (0.0,)
        self.reference: State | None = None
        self.settings = SpatialSettings()
        self.owner = controller.model
        self.closed = False
        controller.workspace.destroyed.connect(self.shutdown)

    def select(self, driver: UUID | None) -> None:
        self.driver = driver
        self.refresh()

    def choose_metric(self, name: str) -> None:
        self.metric = name
        self.refresh()

    def choose_angle(self, angle: float, selected: bool) -> None:
        self.angles = tuple(
            sorted(
                set(self.angles) | {angle} if selected else set(self.angles) - {angle}
            )
        )
        self.refresh()

    def refresh(self) -> None:
        if self.closed:
            return
        c = self.controller
        s = c.session
        if self.owner is not c.model:
            self.jobs.clear()
            self.reference = None
            if c.active:
                self.display()
            self.owner = c.model
            self.driver = None
            self.angles = (0.0,)
            self.metric = "On Axis"
        if self.reference is not s.reference:
            self.reference = s.reference
            self.settings = c.preferences.spatial
        if not c.active:
            return
        if self.driver and not any(
            d.driver_id == self.driver for d in s.project.electrical_drivers
        ):
            self.driver = None
        if not (s.reference or s.comparisons or self.jobs or c.maps.enabled):
            return
        kinds = frozenset(c.workspace.kinds[pos] for pos in c.workspace.plots)
        wanted = {}
        for slot, uid in enumerate((*s.comparisons, None), 1):
            if uid is None:
                if not s.reference:
                    continue
                slot = 3
                state = s.reference
                settings = self.settings
                visible = kinds
            else:
                state = replace(s.state(), project=s.project.activate_version(uid))
                settings = c.preferences.spatial
                visible = kinds.difference(MAPS)
            if not visible:
                continue
            demand = Demand(visible, settings, self.driver, self.metric, self.angles)
            v = state.project.active_version
            used = state.assignments
            drivers = tuple(d for d in state.project.drivers if d.driver_id in used)
            choices = tuple(
                (k, r) for k, r in state.choices if k.version_id == v.version_id
            )
            # Only this version's extension may depend on the edited enclosure.
            key = (
                demand,
                v,
                drivers,
                state.metadata,
                state.confirmed,
                choices,
                extension_identity(state.project),
            )
            old = self.jobs.get(slot)
            wanted[slot] = old if old and old.key == key else Job(key, state, demand)
        self.jobs = wanted
        self.display()
        self.poll()

    def poll(self) -> None:
        if self.closed:
            return
        if self.running:
            job, future = self.running
            if not future.done():
                return
            self.running = None
            if job in self.jobs.values():
                try:
                    job.output = future.result()
                except Exception:
                    logging.exception("Comparison calculation failed")
                    job.output = Output({}, {})
                self.display()
        for job in self.jobs.values():
            if job.output is None:
                self.running = (
                    job,
                    self.executor.submit(calculate, job.state, job.demand),
                )
                self.timer.start()
                return
        self.timer.stop()

    def display(self) -> None:
        c = self.controller
        active = c.session.project
        label = version_label(active) if self.jobs else ""
        ref = self.jobs.get(3)
        compatible = bool(ref and evidence(active) == evidence(ref.state.project))
        assignments = {part.component_id: part.driver_id for part in elements(active)}
        spatial = compatible and self.settings == c.preferences.spatial
        c.maps.set_reference(
            self.reference is not None,
            ref.output.fields if ref and ref.output else {},
            spatial,
        )
        for pos, panel in c.workspace.plots.items():
            if isinstance(panel, SonogramDiagram):
                continue
            kind = c.workspace.kinds[pos]
            extra = []
            for slot, job in self.jobs.items():
                if not job.output:
                    continue
                owner = (
                    "Reference"
                    if slot == 3
                    else version_label(
                        active, job.state.project.active_version.version_id
                    )
                )
                valid = (
                    spatial if kind in PLANES or kind == Kind.SPINORAMA else compatible
                )
                for curve in job.output.curves.get(kind, ()):
                    if kind in PLANES and curve.angle not in (0, 180, None):
                        side = c.sides[pos]
                        if side != Side.BOTH and (curve.angle > 0) != (
                            side == Side.POSITIVE
                        ):
                            continue
                    extra.append(
                        replace(
                            curve,
                            owner=owner,
                            slot=slot,
                            comparable=(
                                valid
                                and (
                                    curve.path is None
                                    or assignments.get(curve.path) == self.driver
                                )
                            )
                            or kind == Kind.IMPEDANCE,
                        )
                    )
            panel.overlays(label, extra)

    def shutdown(self) -> None:
        if not self.closed:
            self.closed = True
            self.timer.stop()
            self.jobs.clear()
            self.reference = None
            self.running = None
            self.executor.shutdown(wait=False, cancel_futures=True)
