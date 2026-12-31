"""Share one version's optional trials across the diagram grid and component list."""

from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import UUID

import numpy as np
from PySide6.QtCore import QSettings, QTimer

from loudspeakerstudio.application.component_fields import FIELDS, tolerance_values
from loudspeakerstudio.application.spatial import SpatialCache
from loudspeakerstudio.application.tolerance import (
    SensitivityRow,
    excessive,
    participants,
)
from loudspeakerstudio.application.tolerance_jobs import Experiment, Jobs, Outcome, Work
from loudspeakerstudio.models import Capacitor, Inductor, Project, Resistor

from .diagram_layout import Kind, Presentation
from .result_plots import Curve, SolvedDiagram
from .tolerance_menu import DISPLAY, Options, ToleranceButton
from .update_indicator import UpdateIndicator

if TYPE_CHECKING:
    from .crossover import CrossoverWorkspace
    from .results import ResultsController


class ToleranceResults:
    def __init__(
        self,
        owner: "ResultsController",
        crossover: "CrossoverWorkspace|None",
        store: QSettings,
    ) -> None:
        self.owner = owner
        self.table = crossover.sensitivity if crossover else None
        self.store = store
        self.options = Options()
        self.key = ""
        self.selected: UUID | None = None
        self.jobs = Jobs()
        self.labels: dict[SolvedDiagram, UpdateIndicator] = {}
        self.timer = QTimer(owner.workspace)
        self.timer.setInterval(32)
        self.timer.timeout.connect(self.poll)
        self.delay = QTimer(owner.workspace)
        self.delay.setSingleShot(True)
        self.delay.timeout.connect(self._submit)
        self.selection_timer = QTimer(owner.workspace)
        self.selection_timer.setSingleShot(True)
        self.selection_timer.timeout.connect(self.refresh)
        self.project: Project | None = None
        self.sound: object | None = None
        self.data = Outcome()
        self.experiment: Experiment | None = None
        self.display = 95
        self.rank = False
        self.error = ""
        self.band_issue = ""
        self.rank_issue = ""
        self.preview = False
        self.curves: list[Curve] = []
        self._selection: dict[SolvedDiagram, str] = {}
        self._highlight: dict[SolvedDiagram, UUID | None] = {}
        self.computing: set[SolvedDiagram] = set()
        self._partial: Outcome | None = None
        self._settings()
        owner.workspace.destroyed.connect(self.jobs.shutdown)
        if crossover:
            crossover.sensitivity.requested.connect(self.refresh)
            crossover.canvas.selection.connect(self._selection_changed)

    def _settings(self) -> None:
        project = self.owner.session.project
        version = project.active_version.version_id
        key = f"diagrams/tolerances/{project.project_id}/{version}"
        if key != self.key:
            self.options = Options.load(self.store, key)
            self.key = key

    def install(self, panel: SolvedDiagram) -> None:
        button = ToleranceButton(lambda: self.options, self.configure, self.extent)
        button.menu().aboutToShow.connect(panel.inspection.clear)
        panel.selector.install_tolerances(button)

    def extent(self) -> str:
        n = len(participants(self.owner.session.project))
        return excessive(n) or f"{n} components · {2**n:,} corners + nominal"

    def configure(self, options: Options) -> None:
        self.owner.flush()
        self.options = options
        options.save(self.store, self.key)
        self.refresh()

    def _selection_changed(self) -> None:
        if self.owner.active and (
            self.rank or (self.options.shown and self.options.selected)
        ):
            self.selection_timer.start(0)

    @property
    def busy(self) -> bool:
        return (
            self.delay.isActive() or self.jobs.busy or self.selection_timer.isActive()
        )

    def invalidate(self) -> None:
        self.delay.stop()
        self.jobs.cancel()

    def suspend(self) -> None:
        self.invalidate()
        self.selection_timer.stop()
        self.project = self.sound = None
        self.data = Outcome()
        self.curves = []
        self._partial = None
        for label in self.labels.values():
            label.finish()

    def shutdown(self) -> None:
        self.suspend()
        self.timer.stop()
        self.jobs.shutdown()

    def _demand(self) -> tuple[Experiment | None, bool]:
        owner = self.owner
        rank = bool(self.table and self.table.enabled_for_analysis()) or any(
            b.sensitivity for b in owner._active.values()
        )
        cfg = self.options
        if not cfg.shown or not any(b.spl for b in owner._active.values()):
            return None, rank
        if cfg.selected:
            if self._selected_part() is None:
                self.band_issue = (
                    "Select an active R, L or C with a specified tolerance."
                )
                return None, rank
            return Experiment(selected=self.selected), rank
        if cfg.monte:
            return Experiment(
                samples=cfg.samples, seed=cfg.seed, normal=cfg.normal
            ), rank
        return Experiment(), rank

    def _selected_part(self) -> Resistor | Inductor | Capacitor | None:
        result = self.owner.model.current
        if not result.electrical or not result.electrical.circuit:
            return None
        return next(
            (
                c
                for c in result.electrical.circuit.components
                if c.component_id == self.selected
                and isinstance(c, (Resistor, Capacitor, Inductor))
                and c.tolerance_percent is not None
            ),
            None,
        )

    def refresh(self, *, interactive: bool = False) -> None:
        owner = self.owner
        if not owner.active or self.jobs.closed:
            return
        self._settings()
        old_selection = self.selected
        if owner.canvas:
            view = owner.canvas.view
            chosen = view.selected()
            self.selected = (
                next(iter(chosen)) if len(chosen) == 1 and not view.wires else None
            )
        self.band_issue = self.rank_issue = ""
        exp, rank = self._demand()
        if not (
            exp
            or rank
            or self.project
            or self.band_issue
            or any(x.waiting for x in self.labels.values())
        ):
            return
        p = owner.session.project
        sound = owner.model.current.acoustic
        if not sound or not sound.total:
            self.rank_issue = self.band_issue = (
                "Resolve the nominal acoustic sum first."
            )
            exp = None
        elif rank or exp:
            count = len(participants(p))
            if count == 0:
                self.rank_issue = (
                    "Specify a positive tolerance on a connected component."
                )
                if exp and exp.selected is None:
                    self.band_issue = self.rank_issue
                    exp = None
            if exp == Experiment() and (warning := excessive(count)):
                self.band_issue = warning
                exp = None
        rank = rank and not self.rank_issue
        changed = self.project is not p or self.sound is not sound
        display = self.options.display if exp and exp.samples else 95
        if (
            not changed
            and exp == self.experiment
            and rank == self.rank
            and display == self.display
            and self.busy
        ):
            if old_selection != self.selected or not interactive:
                self._render()
            return
        previous = self.project
        self.invalidate()
        self._partial = None
        self.error = ""
        self.preview = False
        if changed:
            self.data = Outcome()
        elif exp != self.experiment:
            self.data = Outcome(rows=self.data.rows)
        elif display != self.display:
            self.data = replace(self.data, envelope=None)
        if not rank:
            self.data = replace(self.data, rows=None)
        self.experiment, self.rank, self.display = exp, rank, display
        self.project = p if (rank or exp) else None
        self.sound = sound if self.project else None
        if (exp and not self.data.envelope) or (rank and self.data.rows is None):
            if interactive and (not exp or exp.selected is None):
                self.delay.start(160)
            else:
                self._submit()
        keep = bool(
            previous
            and previous.project_id == p.project_id
            and previous.active_version.version_id == p.active_version.version_id
        )
        self._render(keep)

    def _submit(self) -> None:
        if self.project is None or self.jobs.closed:
            return
        self.jobs.request(
            Work(
                self.project,
                self.owner.model.detached(SpatialCache()),
                self.experiment,
                self.display,
                self.rank,
                self.data,
            )
        )
        self.timer.start()

    def poll(self) -> None:
        try:
            done = self.jobs.poll()
        except (ValueError, ArithmeticError, MemoryError) as error:
            self.error = str(error) or "Tolerance analysis unavailable."
            done = Outcome()
        if self.jobs.future is None:
            self.timer.stop()
        if (
            self.project is not self.owner.session.project
            or self.sound is not self.owner.model.current.acoustic
            or not self.owner.active
        ):
            return
        if done is not None:
            self.data = done
            self._partial = None
            self.preview = False
            self._render()
            return
        current = self.jobs.running
        if current and not current.cancelled.is_set():
            partial = current.partial
            if partial and partial is not self._partial:
                self._partial = partial
                self.preview = bool(
                    partial.samples is None
                    and partial.envelope
                    and self.experiment
                    and self.experiment.samples
                )
                self._render()
            title, count, total = current.progress
            if total:
                self._indicate(f"{title} · {count:,}/{total:,}")

    def _indicate(self, text: str) -> None:
        for panel, label in self.labels.items():
            if label.waiting and panel in self.computing:
                label.setText(text)
                label.adjustSize()
                label.raise_()

    def _status(self, panel: SolvedDiagram, text: str) -> None:
        if not text and panel not in self.labels:
            return
        if panel not in self.labels:
            self.labels[panel] = UpdateIndicator(panel, panel.inspection.overlay)
        indicator = self.labels[panel]
        if text == "Updating…":
            self.computing.add(panel)
        else:
            self.computing.discard(panel)
        if text:
            indicator.setText(text)
            indicator.adjustSize()
            indicator.wait()
            indicator.raise_()
        else:
            indicator.finish()

    def _render(self, retain: bool = True) -> None:
        state = self._partial or self.data
        waiting = self.busy and not self.error
        ranking = state.rows or ()
        status = self.error or self.rank_issue
        if not status and any(not np.isfinite(r.deviation).all() for r in ranking):
            status = "Undefined at pressure nulls. Peaks cover finite frequencies only."
        if not status and any(r.precision_warning for r in ranking):
            status = (
                "Extreme pressure ratio. Numerical precision may limit peak estimates."
            )
        if self.table:
            self.table.set_results(
                ranking, status or ("Updating…" if waiting and not ranking else "")
            )
        if state.envelope:
            self.curves = self._band(state)
        else:
            self.curves = []
        for panel in self.labels.keys() - set(self.owner.workspace.plots.values()):
            self.labels[panel].finish()
        for pos, binding in self.owner._active.items():
            if spl := binding.spl:
                issue = self.error or self.band_issue
                hint = issue if self.options.shown else ""
                if self.curves and any(
                    not np.isfinite(c.magnitude).all() for c in self.curves
                ):
                    hint = "Undefined levels at pressure nulls appear as gaps."
                self._status(
                    spl.panel,
                    hint or ("Updating…" if waiting and self.experiment else ""),
                )
                if spl.available:
                    spl._display()
            elif menu := binding.sensitivity:
                prefs = Presentation(self.store, pos, Kind.SENSITIVITY)
                key = prefs.prefix + self.key
                if self._selection.get(menu.panel) != key:
                    self._selection[menu.panel] = key
                    menu.hidden = set()
                    stored = self.store.value(key)
                    if isinstance(stored, list):
                        menu.hidden = {
                            UUID(n)
                            for n in stored
                            if isinstance(n, str)
                            and len(n) == 32
                            and all(ch in "0123456789abcdef" for ch in n)
                        }
                    menu.save_selection = lambda hidden, k=key: self.store.setValue(
                        k, [u.hex for u in hidden]
                    )
                self._status(
                    menu.panel,
                    (
                        "Updating…"
                        if waiting and not ranking
                        else status
                        if ranking
                        else ""
                    ),
                )
                if waiting and not ranking and retain and menu.available:
                    menu.panel.inspection.pause()
                    continue
                menu.panel.inspection.paused = False
                if ranking and not self.store.contains(key) and len(ranking) > 8:
                    menu.hidden = {r.component_id for r in ranking[8:]}
                if ranking:
                    if self.selected is not None and (
                        self._highlight.get(menu.panel) != self.selected
                        or not self.store.contains(key)
                    ):
                        menu.hidden.discard(self.selected)
                    self._highlight[menu.panel] = self.selected
                menu.update(self._ranked(ranking), "dB", status or "Updating…", [])

    def _ranked(self, rows: tuple[SensitivityRow, ...]) -> dict[UUID, Curve]:
        total = self.owner.model.current.acoustic
        if not total or not total.total:
            return {}
        hz = total.total.frequency_hz
        return {
            r.component_id: Curve(
                f"{r.reference} ±{r.tolerance:g}%",
                hz,
                r.deviation,
                np.zeros_like(hz),
                rank=r.rank,
                path=r.component_id,
                emphasis=self.selected == r.component_id,
            )
            for r in rows
        }

    def _band(self, state: Outcome) -> list[Curve]:
        env = state.envelope
        sound = self.owner.model.current.acoustic
        assert env and sound and sound.total
        hz = sound.total.frequency_hz
        cfg = self.options
        phase = np.zeros_like(hz)
        if cfg.selected:
            part = self._selected_part()
            if part is None:
                return []
            lo, hi, unit = tolerance_values(part)
            tag = f"{part.reference} "
            percent = float(part.tolerance_percent or 0)
            names = (
                f"{tag}−{percent:g}% · {lo} {unit}",
                f"{tag}+{percent:g}% · {hi} {unit}",
            )
        elif cfg.monte:
            title = "Preview · 24" if self.preview else f"MC {cfg.samples:,}"
            if env.individuals:
                return [
                    Curve(
                        f"{title} · trial {i + 1}",
                        hz,
                        row,
                        phase,
                        rank=4,
                        origin=f"{title} · {len(env.individuals)} examples",
                        faint=True,
                        tolerance=True,
                    )
                    for i, row in enumerate(env.individuals)
                ]
            label = f"{title} · {DISPLAY[cfg.display]}"
            names = (label + " low", label + " high")
        else:
            names = ("Limit combinations · min", "Limit combinations · max")
        return [
            Curve(
                label,
                hz,
                row,
                phase,
                rank=rank,
                dashed=True,
                tolerance=True,
                band="range" if cfg.fill or not cfg.selected else "",
            )
            for label, row, rank in zip(
                names, (env.lower, env.upper), (3, 4), strict=True
            )
        ]

    def decorate(self, shown: list[Curve]) -> list[Curve]:
        if not self.options.shown or not self.experiment:
            return shown
        if None in self.owner.curves and not any(c.total for c in shown):
            shown = [*shown, self.owner.curves[None]]
        if self.options.selected and self.curves and (part := self._selected_part()):
            field = FIELDS[type(part)][0]
            text = field.display(getattr(part, field.key))
            title = f"{part.reference} nominal · {text} {field.unit}"
            shown = [
                replace(c, name=title) if c.total and not c.slot else c for c in shown
            ]
        return [*shown, *self.curves]
