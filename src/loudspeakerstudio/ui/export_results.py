"""Private, demand-driven presentations for hidden plots and other versions."""

from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING
from uuid import UUID
from weakref import ref

from PySide6.QtCore import QRectF, QSettings, QTemporaryDir
from PySide6.QtWidgets import QWidget

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import (
    WorkspaceSimulation,
    effective_project,
    reference_axis,
)
from loudspeakerstudio.application.spatial import SpatialCache
from loudspeakerstudio.models import Project

from .appearance import Theme
from .arrangements import LAYOUT_KEY
from .diagram_layout import Kind, Position, assignment
from .diagram_workspace import PLOTS, DiagramWorkspace
from .export_chart import Chart, capture
from .export_dialog import Waiting
from .results import ResultsController
from .sonogram import SonogramDiagram

if TYPE_CHECKING:
    from .main_window import MainWindow


@dataclass(frozen=True)
class Selection:
    pos: Position
    kind: Kind
    visible: bool = True


def choices(d: DiagramWorkspace) -> list[tuple[str, Selection]]:
    cells = d.arrangement.cells(d.maximum)
    choices = []
    for kind, (name, *_) in PLOTS.items():
        visible = [p for p in d.plots if d.kinds[p] == kind]
        if not visible:
            choices.append((name, Selection(d.retained_position(kind), kind, False)))
        for pos in visible:
            text = name
            if len(visible) > 1:
                row, column, span = cells[pos]
                vertical = (
                    ("Top", "Bottom")
                    if len(d.arrangement.rows) == 2
                    else ("Top", "Middle", "Bottom")
                )
                text += " · " + vertical[row]
                if span == 1:
                    text += " Left" if column == 0 else " Right"
            choices.append((text, Selection(pos, kind)))
    return choices


def solve(model: WorkspaceSimulation, project: Project) -> WorkspaceSimulation:
    model.direction = reference_axis(effective_project(project))
    model.refresh(project)
    return model


class ExportResults:
    """One pending electrical solve and one private presentation per dialog."""

    def __init__(
        self, parent: QWidget, shell: "MainWindow", pool: ThreadPoolExecutor
    ) -> None:
        self.parent = ref(parent)
        self.shell = shell
        self.pool = pool
        self.pending: Future[WorkspaceSimulation] | None = None
        self.version: UUID | None = None
        self.controller: ResultsController | None = None
        self.key: tuple[object, ...] = ()
        self.temp = QTemporaryDir()
        self.store: QSettings | None = None

    def busy(self) -> bool:
        c = self.controller
        return bool(c and (c.busy or c.maps.busy or c.overlays.running))

    def release(self, *, closing: bool = False) -> None:
        # Keep a running worker bounded even during rapid source changes.
        # Only the currently requested selection can consume its publication.
        if not closing and self.busy():
            return
        if self.controller:
            self.controller.shutdown()
            self.controller.workspace.deleteLater()
            self.controller = None
            self.key = ()

    def close(self) -> None:
        self.release(closing=True)
        if self.pending:
            self.pending.cancel()
            self.pending = None

    def _model(self, project: Project) -> WorkspaceSimulation:
        uid = project.active_version.version_id
        if self.pending and not self.pending.done():
            raise Waiting
        if self.version != uid:
            self.version = uid
            model = self.shell.session.simulation.detached(SpatialCache())
            self.pending = self.pool.submit(solve, model, project)
            raise Waiting
        assert self.pending
        return self.pending.result()

    def _prepare(
        self,
        project: Project,
        plots: tuple[Selection, ...],
        compare: bool,
        reference: bool,
    ) -> ResultsController:
        parent = self.parent()
        if parent is None:
            raise RuntimeError("The export dialog has already closed.")
        key = (project.active_version.version_id, plots, compare, reference)
        if self.controller and self.key == key:
            return self.controller
        if self.busy():
            raise Waiting
        self.release()
        model = self._model(project)
        if not self.temp.isValid():
            raise OSError("Temporary diagram settings unavailable")
        if self.store is None:
            self.store = QSettings(
                self.temp.filePath("presentation.ini"), QSettings.Format.IniFormat
            )
        store = self.store
        store.clear()
        source = self.shell.diagrams
        for path in source.store.allKeys():
            if path.startswith(("diagrams/", "spinorama/", "spatial/", "directivity/")):
                store.setValue(path, source.store.value(path))
        store.setValue(LAYOUT_KEY, source.arrangement.name)
        for choice in plots:
            store.setValue(assignment(choice.pos), choice.kind.value)
        single = plots[0].pos if len(plots) == 1 else None
        workspace = DiagramWorkspace(store, single=single)
        workspace.setParent(parent)
        workspace.hide()
        workspace.resize(source.size())
        workspace.grid.activate()
        for choice in plots:
            if choice.visible:
                panel = workspace.plots[choice.pos]
                original = source.plots[choice.pos]
                panel.apply_view(original.state)
                if isinstance(panel, SonogramDiagram) and isinstance(
                    original, SonogramDiagram
                ):
                    panel.options = original.options
        session = ProjectSession(project)
        session.simulation = model
        live = self.shell.session
        if compare:
            session.comparisons = tuple(
                uid for uid in live.comparisons if uid != self.version
            )
        if reference and self.version == live.project.active_version.version_id:
            session.reference = live.reference
        controller = ResultsController(session, workspace, None, None, store)
        self.controller = controller
        self.key = key
        overlays = self.shell.results.overlays
        controller.overlays.angles = overlays.angles
        controller.overlays.driver = overlays.driver
        controller.overlays.metric = overlays.metric
        controller.overlays.reference = session.reference
        controller.overlays.settings = overlays.settings
        controller.ranks = self.shell.results.ranks.copy()
        if self.version == live.project.active_version.version_id:
            controller.tolerances.selected = self.shell.results.tolerances.selected
        controller.refresh()
        return controller

    def charts(
        self,
        project: Project,
        plots: tuple[Selection, ...],
        theme: Theme,
        compare: bool,
        reference: bool,
    ) -> tuple[Chart, ...]:
        live = self.shell.diagrams
        active = (
            project.active_version.version_id
            == self.shell.session.project.active_version.version_id
        )
        if active and all(x.visible for x in plots):
            self.release()
            controller = self.shell.results
        else:
            controller = self._prepare(project, plots, compare, reference)
        if controller.busy or controller.maps.busy or controller.overlays.running:
            raise Waiting
        slots = {0}
        if compare:
            slots.update((1, 2))
        if reference:
            slots.add(3)
        charts = []
        for choice in plots:
            panel = controller.workspace.plots[choice.pos]
            title = PLOTS[choice.kind][0]
            chart = capture(panel, title, theme, slots)
            # An overlay cannot establish scientific availability for the
            # primary version. Explicit Reference/Difference rasters carry
            # their own mode and have no line traces.
            if chart.traces and not panel.primary:
                chart = replace(
                    chart,
                    traces=(),
                    di=None,
                    message=panel.message or "No primary response",
                )
            if choice.visible:
                rect = QRectF(live.plots[choice.pos].geometry())
            else:
                rect = QRectF(live.rect())
            charts.append(replace(chart, rect=rect))
        return tuple(charts)
