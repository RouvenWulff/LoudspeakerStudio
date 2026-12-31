"""Bounded latest-request execution for optional crossover analysis."""

from collections.abc import Callable
from concurrent.futures import CancelledError, Future, ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from threading import Event
from uuid import UUID

from loudspeakerstudio.models import Project
from loudspeakerstudio.simulation.extrema import Extremes, include

from .simulation import WorkspaceSimulation
from .tolerance import Analysis, Envelope, SampleSet, SensitivityRow


@dataclass(frozen=True)
class Experiment:
    selected: UUID | None = None
    samples: int = 0
    seed: int = 0
    normal: bool = False
    worst: bool = False


@dataclass(frozen=True)
class Outcome:
    rows: tuple[SensitivityRow, ...] | None = None
    envelope: Envelope | None = None
    samples: SampleSet | None = None
    edges: Envelope | None = None
    worst: Extremes | None = None
    refined: bool = False
    witnesses: Extremes | None = None


@dataclass
class Work:
    project: Project
    owner: WorkspaceSimulation
    experiment: Experiment | None
    display: int
    rank: bool
    previous: Outcome
    cancelled: Event = field(default_factory=Event)
    progress: tuple[str, int, int] = ("", 0, 0)
    partial: Outcome | None = None

    def calculate(self) -> Outcome:
        state = self.previous

        def progress(stage: str) -> Callable[[int, int], None]:
            def update(done: int, count: int) -> None:
                self.progress = (stage, done, count)

            return update

        analysis = Analysis(self.project, self.owner, self.cancelled.is_set)
        analysis.witnesses = state.witnesses
        exp = self.experiment
        if exp and exp.selected is not None and not state.edges:
            state = replace(state, edges=Envelope(*analysis.endpoints(exp.selected)))
            self.partial = state
        if self.rank and state.rows is None:
            analysis.progress = progress("Tolerance Analysis")
            state = replace(state, rows=analysis.sensitivity())
            self.partial = state
        if exp:
            if exp.samples and state.envelope is None:
                analysis.progress = progress("Monte Carlo")

                def preview(samples: SampleSet) -> None:
                    self.partial = replace(
                        state, envelope=samples.display(self.display)
                    )

                draws = state.samples or analysis.monte_carlo(
                    exp.samples, exp.seed, exp.normal, preview
                )
                if self.cancelled.is_set():
                    raise CancelledError
                state = replace(
                    state,
                    samples=draws,
                    envelope=draws.display(self.display),
                    witnesses=analysis.witnesses,
                )
                self.partial = state
            if exp.worst and (
                state.worst is None or (exp.samples and not state.refined)
            ):
                analysis.progress = progress("Estimated Worst Case")
                bounds = analysis.worst_case()
                if state.worst is not None:
                    bounds = include(state.worst, bounds)
                state = replace(state, worst=bounds, refined=state.samples is not None)
        return state


class Jobs:
    """The worker publishes immutable partial snapshots, never Qt objects."""

    def __init__(self) -> None:
        self.executor = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="tolerance"
        )
        self.running: Work | None = None
        self.future: Future[Outcome] | None = None
        self.pending: Work | None = None
        self.closed = False

    @property
    def busy(self) -> bool:
        return bool(
            self.pending or (self.running and not self.running.cancelled.is_set())
        )

    def cancel(self) -> None:
        self.pending = None
        if self.running:
            self.running.cancelled.set()

    def request(self, work: Work) -> None:
        if self.closed:
            return
        self.cancel()
        self.pending = work
        self._start()

    def _start(self) -> None:
        if self.future is None and self.pending:
            self.running, self.pending = self.pending, None
            self.future = self.executor.submit(self.running.calculate)

    def poll(self) -> Outcome | None:
        if not self.future or not self.future.done():
            return None
        future, self.future = self.future, None
        work, self.running = self.running, None
        self._start()
        if work and not work.cancelled.is_set():
            return future.result()
        return None

    def shutdown(self) -> None:
        self.closed = True
        self.cancel()
        self.executor.shutdown(wait=False, cancel_futures=True)
        self.running = self.pending = None
        self.future = None
