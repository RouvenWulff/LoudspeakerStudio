"""Bound spatial work to one running snapshot and the latest replacement."""

from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass

from loudspeakerstudio.models import Project
from loudspeakerstudio.simulation.spatial import Direction as Polar

from .simulation import Direction, Results, WorkspaceSimulation, directions
from .spatial import SpatialCache, SpatialSettings, SpatialSnapshot

type Sweep = dict[Direction, Results]
type Publication = tuple[SpatialSnapshot, Sweep]


@dataclass(frozen=True)
class Request:
    owner: WorkspaceSimulation
    project: Project
    settings: SpatialSettings
    sweep: Sweep | None

    def calculate(self) -> Publication:
        owner = self.owner
        snapshot = owner.spatial(self.project, self.settings)
        if self.sweep is not None:
            return snapshot, self.sweep
        sweep: Sweep = {}
        for direction in directions(self.project):
            # Keep scoped decisions and conflicting physical axes independent.
            query = snapshot.directions.get(Polar(*direction).key)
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
        return snapshot, sweep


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
    ) -> None:
        if self.closed:
            return
        self.pending = Request(owner.detached(self.cache), project, settings, sweep)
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
