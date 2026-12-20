"""Bound spatial work to one running snapshot and the latest replacement."""

from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass

from loudspeakerstudio.models import MeasurementPlane, Project
from loudspeakerstudio.simulation.spatial import Direction as Polar

from .simulation import (
    Direction,
    Results,
    WorkspaceSimulation,
    directions,
)
from .spatial import SpatialCache, SpatialSettings, SpatialSnapshot

type Sweep = dict[Direction, Results]
type Publication = tuple[SpatialSnapshot, Sweep]


@dataclass(frozen=True)
class Request:
    owner: WorkspaceSimulation
    project: Project
    settings: SpatialSettings
    sweep: Sweep | None
    planes: frozenset[MeasurementPlane] | None = None

    def calculate(self) -> Publication:
        owner = self.owner
        if self.planes is None:
            snapshot = owner.spatial(self.project, self.settings)
        else:
            snapshot = owner.directional_snapshot(
                self.project, self.settings, self.planes
            )
        sweep = self._originals(snapshot) if self.sweep is None else self.sweep
        # The GUI may have prepared a small measured-only sweep. Replace
        # incomplete mixed paths and add virtual directions only at publication.
        reflected: Sweep = {}
        for query in snapshot.directions.values():
            if query.method != "driver_symmetry" or not query.spectrum:
                continue
            total = query.spectrum.source
            if total and total.total:
                hz = total.total.frequency_hz
                band = (float(hz[0]), float(hz[-1]))
                reflected[total.plane, total.angle_deg] = Results(
                    snapshot.electrical[band], total, inactive=snapshot.inactive
                )
        return snapshot, sweep | reflected if reflected else sweep

    def _originals(self, snapshot: SpatialSnapshot) -> Sweep:
        owner = self.owner
        sweep: Sweep = {}
        for direction in directions(self.project):
            # Keep scoped decisions and conflicting physical axes independent.
            key = Polar(*direction).key
            if (
                self.planes is not None
                and key[0] != "axis"
                and direction[0] not in self.planes
            ):
                continue
            query = snapshot.directions.get(key)
            total = query.spectrum.source if query and query.spectrum else None
            if (
                total
                and (total.plane, total.angle_deg) == direction
                and total.total
                and owner.current.electrical
                and not owner.current.reduction
                and len(total.individuals) == len(snapshot.originals)
                and not owner.context_choices
            ):
                sweep[direction] = Results(
                    owner.current.electrical, total, inactive=snapshot.inactive
                )
            else:
                sweep[direction] = owner.angular(self.project, direction)
        return sweep


class LiveAnalysis:
    """Only the calling thread schedules and publishes. One worker owns the cache."""

    def __init__(self) -> None:
        self.cache = SpatialCache()
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="spatial")
        self.future: Future[Publication] | None = None
        self.pending: Request | None = None
        self.discard = False
        self.closed = False

    def invalidate(self) -> None:
        self.pending = None
        self.discard = True

    def submit(
        self,
        owner: WorkspaceSimulation,
        project: Project,
        settings: SpatialSettings,
        sweep: Sweep | None,
        planes: frozenset[MeasurementPlane] | None = None,
    ) -> None:
        if self.closed:
            return
        self.pending = Request(
            owner.detached(self.cache), project, settings, sweep, planes
        )
        if self.future is None:
            self._start()

    def _start(self) -> None:
        assert self.pending is not None
        self.future = self.executor.submit(self.pending.calculate)
        self.pending = None
        self.discard = False

    def poll(self) -> Publication | None:
        if not self.future or not self.future.done():
            return None
        done, self.future = self.future, None
        if self.pending:
            self._start()
            return None
        if self.discard:
            return None
        return done.result()

    def release_cache(self) -> None:
        """Detach obsolete buffers. Any running request still owns its cache."""
        self.cache = SpatialCache()

    def shutdown(self) -> None:
        self.closed = True
        self.release_cache()
        self.invalidate()
        self.executor.shutdown(wait=False, cancel_futures=True)
        # No timer will poll again. Let the executor finish an in-flight job
        # without retaining its publication for the life of the closed window.
        self.future = None
