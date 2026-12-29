"""Shared conventional delays for the current on-axis publication."""

from typing import TYPE_CHECKING
from uuid import UUID

import numpy as np

from loudspeakerstudio.application.delay import Path, Source, inputs
from loudspeakerstudio.application.simulation import (
    Results,
    effective_project,
    elements,
)
from loudspeakerstudio.models import Project

from .delay_diagram import DelayDiagram, describe
from .diagram_workspace import DiagramWorkspace
from .result_plots import Curve, sample_batch

if TYPE_CHECKING:
    from loudspeakerstudio.simulation.group_delay import Delay
    from loudspeakerstudio.simulation.summation import SummationResult


class DelayResults:
    """Differentiate each requested path once per acoustic publication."""

    def __init__(self, workspace: DiagramWorkspace) -> None:
        self.workspace = workspace
        self.record: SummationResult | None = None
        self.sources: dict[Path, Source] = {}
        self.cache: dict[Path, Delay] = {}
        self.curves: dict[Path, Curve] = {}
        self.error = ""
        self.closed = False
        workspace.destroyed.connect(self.shutdown)

    def panels(self) -> list[DelayDiagram]:
        return [p for p in self.workspace.panels if isinstance(p, DelayDiagram)]

    def clear(self) -> None:
        self.record = None
        self.sources.clear()
        self.cache.clear()
        self.curves.clear()

    def update(
        self,
        project: Project,
        result: Results,
        ranks: dict[UUID, int],
        reason: str,
    ) -> None:
        panels = self.panels()
        if not panels or self.closed:
            self.clear()
            return
        self.error = reason
        new = result.acoustic is not self.record or self.record is None
        if new:
            self.clear()
            self.sources = inputs(project, result)
            self.record = result.acoustic
        labels: dict[Path, tuple[str, int]] = {None: ("System", 0)}
        for part in elements(effective_project(project)):
            if part.driver_id:
                name = project.get_driver(part.driver_id).name
                labels[part.component_id] = (
                    f"{part.reference} · {name}",
                    ranks.get(part.component_id, 0),
                )
        for panel in panels:
            if new or panel.labels != labels:
                panel.dismiss_details()
                panel.menu.close()
                if panel.labels and panel.labels != labels:
                    self.curves.clear()
                panel.labels = labels.copy()
        self.request()

    @sample_batch()
    def request(self) -> None:
        if self.closed:
            return
        panels = self.panels()
        if not panels:
            self.clear()
            return
        problems: dict[Path, str] = {}
        reports: dict[Path, str] = {}
        for path, (name, rank) in panels[0].labels.items():
            source = self.sources.get(path)
            if source is None:
                problems[path] = self.error
                continue
            if source.unavailable:
                problems[path] = source.unavailable
                reports[path] = "\n".join((source.unavailable, *source.notes))
                continue
            if path not in self.cache and any(p.selected(path) for p in panels):
                self.cache[path] = source.measured()
            result = self.cache.get(path)
            if result is not None:
                reports[path] = describe(source, result)
                if not np.isfinite(result.seconds).any():
                    problems[path] = "No valid interval"
                elif path not in self.curves:
                    self.curves[path] = Curve(
                        name,
                        source.hz,
                        result.seconds * 1000,
                        np.full(source.hz.shape, np.nan),
                        rank,
                        path is None,
                        path=path,
                    )

        for panel in panels:
            panel.reports = reports.copy()
            panel.unavailable = problems.copy()
            visible = [
                self.curves[path]
                for path in panel.labels
                if panel.selected(path) and path in self.curves
            ]
            if not visible or panel.primary != visible:
                reason = next(
                    (why for path, why in problems.items() if panel.selected(path)),
                    "No curves selected",
                )
                panel.display(visible, "ms", reason)

    def shutdown(self) -> None:
        self.closed = True
        self.clear()
