"""Bounded latest-request execution for optional crossover analysis."""

from concurrent.futures import CancelledError, Future, ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from threading import Event
from typing import Literal
from uuid import UUID

from loudspeakerstudio.models import Project
from loudspeakerstudio.simulation.extrema import Extremes, include

from .simulation import WorkspaceSimulation
from .tolerance import Analysis, Envelope, SampleSet, SensitivityRow


@dataclass(frozen=True)
class Sampling:
    count: int
    seed: int
    normal: bool


# A UUID requests the endpoints of just that component.
type Task = Literal["rank", "worst"] | UUID | Sampling


@dataclass(frozen=True)
class Experiment:
    selected: UUID | None = None
    samples: int = 0
    seed: int = 0
    normal: bool = False
    worst: bool = False

    @property
    def sampling(self) -> Sampling | None:
        return Sampling(self.samples, self.seed, self.normal) if self.samples else None


@dataclass(frozen=True)
class Outcome:
    rows: tuple[SensitivityRow, ...] | None = None
    envelope: Envelope | None = None
    samples: SampleSet | None = None
    endpoints: dict[UUID, Envelope] = field(default_factory=dict)
    worst: Extremes | None = None
    witnesses: Extremes | None = None
    sampling: Sampling | None = None
    coverage: int | None = None
    selected: UUID | None = None

    @property
    def edges(self) -> Envelope | None:
        return self.endpoints.get(self.selected) if self.selected else None

    def reuse(self, exp: Experiment, display: int) -> "Outcome":
        """Keep hidden analyses for this snapshot, excluding stale inputs."""
        state = (
            self
            if exp.selected == self.selected
            else replace(self, selected=exp.selected)
        )
        if exp.sampling and exp.sampling != self.sampling:
            state = replace(
                state, samples=None, envelope=None, sampling=None, coverage=None
            )
        elif exp.samples and display != self.coverage:
            state = replace(state, envelope=None, coverage=None)
        return state

    def missing(self, exp: Experiment, rank: bool) -> list[Task]:
        tasks: list[Task] = []
        if exp.selected and exp.selected not in self.endpoints:
            tasks.append(exp.selected)
        if rank and self.rows is None:
            tasks.append("rank")
        if exp.sampling and not self.envelope:
            tasks.append(exp.sampling)
        if exp.worst and not self.worst:
            tasks.append("worst")
        return tasks


@dataclass
class Work:
    project: Project
    owner: WorkspaceSimulation
    task: Task
    display: int
    previous: Outcome
    cancelled: Event = field(default_factory=Event)
    progress: tuple[str, int, int] = ("", 0, 0)
    partial: Envelope | None = None

    def calculate(self) -> Outcome:
        state = self.previous

        task = self.task
        if isinstance(task, Sampling) and state.samples is not None:
            return replace(
                state,
                envelope=state.samples.display(self.display),
                coverage=self.display,
            )

        def progress(done: int, count: int) -> None:
            self.progress = (stage, done, count)

        analysis = Analysis(self.project, self.owner, self.cancelled.is_set)
        analysis.witnesses = state.witnesses
        if isinstance(task, UUID):
            pair = Envelope(*analysis.endpoints(task))
            return replace(state, endpoints={**state.endpoints, task: pair})
        analysis.progress = progress
        if task == "rank":
            stage = "Tolerance Analysis"
            return replace(state, rows=analysis.sensitivity())
        if task == "worst":
            stage = "Estimated Worst Case"
            return replace(state, worst=analysis.worst_case())

        stage = "Monte Carlo"

        def preview(samples: SampleSet) -> None:
            self.partial = samples.display(self.display)

        draws = analysis.monte_carlo(task.count, task.seed, task.normal, preview)
        if self.cancelled.is_set():
            raise CancelledError
        worst = state.worst
        evidence = analysis.witnesses
        # These are feasible estimates, never certified bounds. Carry the
        # realizing offsets with improved levels, without another search.
        if (
            worst
            and evidence
            and (
                (evidence.lower < worst.lower).any()
                or (evidence.upper > worst.upper).any()
            )
        ):
            worst = include(worst, evidence)
        return replace(
            state,
            samples=draws,
            sampling=task,
            envelope=draws.display(self.display),
            coverage=self.display,
            witnesses=evidence,
            worst=worst,
        )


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
