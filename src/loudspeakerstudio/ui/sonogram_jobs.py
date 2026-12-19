"""One running image batch and the current set of visible replacement requests."""

import logging
from concurrent.futures import Future, ThreadPoolExecutor

import numpy as np
from PySide6.QtCore import QTimer

from loudspeakerstudio.application.live import Sweep
from loudspeakerstudio.application.sonogram import directional_field
from loudspeakerstudio.application.spatial import SpatialSnapshot
from loudspeakerstudio.models import MeasurementPlane
from loudspeakerstudio.simulation.sonogram import Sonogram

from .diagram_workspace import DiagramWorkspace
from .sonogram import SonogramDiagram, palette
from .sonogram_raster import Grids, Key, Raster, Samples, prepare


class SonogramJobs:
    """Qt owns the pictures. Workers receive only detached numerical inputs."""

    def __init__(self, workspace: DiagramWorkspace) -> None:
        self.workspace = workspace
        self.timer = QTimer(workspace)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.poll)
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="sonogram")
        self.future: Future[dict[Key, Raster]] | None = None
        self.pending: dict[SonogramDiagram, Key] = {}
        self.samples: Grids = {}
        self.running: set[Key] = set()
        self.closed = False
        workspace.destroyed.connect(self.shutdown)

    @property
    def busy(self) -> bool:
        return bool(self.pending or self.future)

    def panels(self) -> list[SonogramDiagram]:
        return [p for p in self.workspace.panels if isinstance(p, SonogramDiagram)]

    def suspend(self, compatible: bool, message: str) -> None:
        self.pending.clear()
        self.samples.clear()
        for panel in self.panels():
            panel.suspend(compatible, message)

    def publish(
        self, sweep: Sweep, snapshot: SpatialSnapshot | None, message: str
    ) -> None:
        panels = self.panels()
        fields: dict[MeasurementPlane, Sonogram] = {}
        for panel in panels:
            if panel.field:
                fields[panel.plane] = panel.field
        for panel in list(self.pending):
            if panel not in panels:
                del self.pending[panel]
        for panel in panels:
            if panel.field or not snapshot:
                if not snapshot and panel.image.pixmap().isNull():
                    panel.clear_image(message or "No angles measured")
                continue
            try:
                if panel.plane not in fields:
                    fields[panel.plane] = directional_field(
                        panel.plane, sweep, snapshot
                    )
                panel.field = fields[panel.plane]
            except ValueError as exc:
                panel.clear_image(message or str(exc))
            else:
                self.request(panel)

        self._trim()

    def _trim(self) -> None:
        active = {(p.field, p.options.interpolate) for p in self.panels()}
        for key in self.samples.keys() - active:
            del self.samples[key]

    def request(self, panel: SonogramDiagram) -> None:
        if self.closed or panel not in self.workspace.panels:
            return
        self.pending.pop(panel, None)
        self._trim()
        field = panel.field
        if not field:
            return
        reference = field.rows.get(0)
        if panel.options.normalized and (
            reference is None or not np.isfinite(reference.level_db).any()
        ):
            panel.clear_image("No 0° reference")
            return
        if field.band[0] >= field.band[1]:
            panel.clear_image("No frequency span")
            return
        for other in self.panels():
            if (
                other is not panel
                and other.field is field
                and other.options == panel.options
                and not other.inspection.paused
                and not other.image.pixmap().isNull()
            ):
                panel.share_image(other)
                return
        panel.inspection.pause()
        self.pending[panel] = field, panel.options
        if not self.timer.isActive():
            self.timer.start(0)

    def poll(self) -> None:
        if self.closed:
            return
        if self.future is not None:
            if not self.future.done():
                self.timer.start(4)
                return
            done, self.future = self.future, None
            try:
                batch = done.result()
            except Exception:
                logging.exception("Sonogram rendering failed")
                batch = {}
            displayed: dict[Key, SonogramDiagram] = {}
            for panel, key in list(self.pending.items()):
                if key not in self.running:
                    continue
                del self.pending[panel]
                if key in displayed:
                    panel.share_image(displayed[key])
                elif key in batch:
                    panel.display_raster(batch[key])
                    displayed[key] = panel
                else:
                    panel.clear_image("Rendering failed")
            self.running.clear()
        if self.pending:
            jobs = {key: palette(key[1].classic) for key in self.pending.values()}
            self.running = set(jobs)
            for field, options in jobs:
                self.samples.setdefault((field, options.interpolate), Samples())
            self.future = self.executor.submit(prepare, jobs, self.samples.copy())
            self.timer.start(4)

    def shutdown(self) -> None:
        self.closed = True
        self.samples.clear()
        self.running.clear()
        self.pending.clear()
        self.executor.shutdown(wait=False, cancel_futures=True)
        self.future = None
