"""One running image batch and the current set of visible replacement requests."""

import logging
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor

import numpy as np
from PySide6.QtCore import QTimer

from loudspeakerstudio.application.live import Sweep
from loudspeakerstudio.application.sonogram import directional_field
from loudspeakerstudio.application.spatial import SpatialSnapshot
from loudspeakerstudio.models import MeasurementPlane
from loudspeakerstudio.simulation.sonogram import Difference, Sonogram

from .diagram_workspace import DiagramWorkspace
from .sonogram import SonogramDiagram, palette
from .sonogram_raster import Grids, Key, Raster, Samples, prepare
from .update_indicator import UPDATING


class SonogramJobs:
    """Qt owns the pictures. Workers receive only detached numerical inputs."""

    def __init__(self, workspace: DiagramWorkspace) -> None:
        self.workspace = workspace
        self.after_display: Callable[[], None] | None = None
        self.timer = QTimer(workspace)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.poll)
        self.resize_timer = QTimer(workspace)
        self.resize_timer.setSingleShot(True)
        self.resize_timer.setInterval(80)
        self.resize_timer.timeout.connect(self._settle)
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="sonogram")
        self.future: Future[dict[Key, Raster]] | None = None
        self.pending: dict[SonogramDiagram, Key] = {}
        self.samples: Grids = {}
        self.running: set[Key] = set()
        self.reference: dict[MeasurementPlane, Sonogram] = {}
        self.enabled = False
        self.compatible = False
        self.closed = False
        workspace.destroyed.connect(self.shutdown)

    @property
    def busy(self) -> bool:
        return bool(
            self.pending
            or self.future
            or (not self.closed and self.resize_timer.isActive())
        )

    def resized(self) -> None:
        """Keep the current full-domain image and contours during navigation."""
        if self.closed:
            return
        for panel in self.panels():
            key = self.pending.get(panel)
            size = key[2] if key else panel.resolution
            if panel.field and size and size != panel.target_size():
                self.resize_timer.start()
                return
        self.resize_timer.stop()

    def _settle(self) -> None:
        for panel in self.panels():
            if panel.field and (panel.resolution or panel in self.pending):
                self.request(panel)

    def panels(self) -> list[SonogramDiagram]:
        return [p for p in self.workspace.panels if isinstance(p, SonogramDiagram)]

    def suspend(self, compatible: bool, message: str) -> None:
        self.resize_timer.stop()
        self.pending.clear()
        self.samples.clear()
        for panel in self.panels():
            panel.current_field = None
            if panel.mode != "Reference":
                panel.suspend(
                    compatible and (panel.mode == "Current" or self.compatible),
                    message,
                )

    def publish(
        self, sweep: Sweep, snapshot: SpatialSnapshot | None, message: str
    ) -> None:
        panels = self.panels()
        fields: dict[MeasurementPlane, Sonogram] = {}
        for panel in panels:
            if panel.current_field:
                fields[panel.plane] = panel.current_field
        for panel in list(self.pending):
            if panel not in panels:
                del self.pending[panel]
        for panel in panels:
            if panel.mode == "Current" and panel.field and not panel.current_field:
                panel.current_field = panel.field
            if panel.current_field or not snapshot:
                if (
                    not snapshot
                    and panel.mode != "Reference"
                    and panel.image.pixmap().isNull()
                ):
                    panel.clear_image(message or "No angles measured")
                continue
            try:
                if panel.plane not in fields:
                    fields[panel.plane] = directional_field(
                        panel.plane, sweep, snapshot
                    )
                panel.current_field = fields[panel.plane]
            except ValueError as exc:
                if panel.mode != "Reference":
                    panel.clear_image(message or str(exc))
            else:
                if panel.mode != "Reference":
                    self.switch(panel)

        self._trim()

    def set_reference(
        self, enabled: bool, fields: dict[MeasurementPlane, Sonogram], compatible: bool
    ) -> None:
        before = self.reference
        changed = compatible != self.compatible
        self.enabled, self.reference, self.compatible = enabled, fields, compatible
        for panel in self.panels():
            panel.modes.menuAction().setVisible(enabled)
            if not enabled and panel.mode != "Current":
                panel.set_mode("Current")
            elif panel.mode != "Current" and (
                before.get(panel.plane) is not fields.get(panel.plane)
                or (changed and panel.mode == "Difference")
            ):
                self.switch(panel)

    def switch(self, panel: SonogramDiagram) -> None:
        self.pending.pop(panel, None)
        # Keep a compatible live image until its replacement is available.
        # Mode switches and incompatible inputs still withdraw it immediately.
        if not (
            panel.mode != "Reference"
            and panel.inspection.paused
            and panel.field is None
            and panel.current_field
        ):
            panel.clear_image(UPDATING)
        panel.field = None
        ref = self.reference.get(panel.plane)
        if panel.mode == "Current":
            panel.field = panel.current_field
        elif panel.mode == "Reference":
            panel.field = ref
        elif panel.current_field and ref:
            if not self.compatible:
                panel.clear_image("Different measurements or spatial settings")
                self._trim()
                return
            try:
                panel.field = Difference(panel.current_field, ref)
            except ValueError as exc:
                panel.clear_image(str(exc))
                self._trim()
                return
        if panel.field:
            self.request(panel)
        else:
            panel.clear_image("No compatible data")
        self._trim()

    def _trim(self) -> None:
        active = {
            (p.field, p.options.interpolate, p.resolution)
            for p in self.panels()
            if p.resolution and p not in self.pending
        }
        active.update(
            (field, o.interpolate, size) for field, o, size in self.pending.values()
        )
        for key in self.samples.keys() - active:
            del self.samples[key]

    def request(self, panel: SonogramDiagram) -> None:
        if self.closed or panel not in self.workspace.panels:
            return
        self.pending.pop(panel, None)
        field = panel.field
        if not field:
            return
        reference = field.rows.get(0)
        if isinstance(field, Difference) and panel.options.normalized:
            axis = field.reference.rows.get(0)
            if axis is None or not np.isfinite(axis.level_db).any():
                panel.clear_image("No common 0° reference")
                self._trim()
                return
        if panel.options.normalized and (
            reference is None or not np.isfinite(reference.level_db).any()
        ):
            panel.clear_image("No 0° reference")
            self._trim()
            return
        if field.band[0] >= field.band[1]:
            panel.clear_image("No frequency span")
            return
        size = panel.target_size()
        if panel.resolution == size:
            self._trim()
            return
        for other in self.panels():
            if (
                other is not panel
                and other.field is field
                and other.options == panel.options
                and other.resolution == size
                and not other.inspection.paused
                and not other.image.pixmap().isNull()
            ):
                panel.share_image(other)
                self._trim()
                return
        if not panel.resolution:
            panel.pending.wait()
            panel.inspection.pause()
        self.pending[panel] = field, panel.render_options, size
        self._trim()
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
            if self.after_display:
                self.after_display()
            self.running.clear()
            self._trim()
            self.resized()
        if self.pending:
            jobs = {
                key: palette(key[1].classic, isinstance(key[0], Difference))
                for key in self.pending.values()
            }
            self.running = set(jobs)
            for field, options, size in jobs:
                self.samples.setdefault((field, options.interpolate, size), Samples())
            self.future = self.executor.submit(prepare, jobs, self.samples.copy())
            self.timer.start(4)

    def shutdown(self) -> None:
        self.reference.clear()
        self.after_display = None
        self.closed = True
        self.timer.stop()
        self.resize_timer.stop()
        self.samples.clear()
        self.running.clear()
        self.pending.clear()
        self.executor.shutdown(wait=False, cancel_futures=True)
        self.future = None
