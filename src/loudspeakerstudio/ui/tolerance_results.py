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
    participants,
)
from loudspeakerstudio.application.tolerance_jobs import Experiment, Jobs, Outcome, Work
from loudspeakerstudio.models import Capacitor, Inductor, Project, Resistor

from .diagram_layout import Kind, Presentation
from .diagram_view import Samples
from .result_plots import Curve, SolvedDiagram
from .tolerance_menu import DISPLAY, Options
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
        self.crossover = crossover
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
        self._retained: tuple[Project, object, Outcome] | None = None
        self._settings()
        owner.workspace.destroyed.connect(self.jobs.shutdown)
        if crossover:
            crossover.canvas.selection.connect(self._selection_changed)

    def _settings(self) -> None:
        project = self.owner.session.project
        version = project.active_version.version_id
        key = f"diagrams/tolerances/{project.project_id}/{version}"
        if key != self.key:
            self.options = Options.load(self.store, key)
            self.key = key

    def configure(self, options: Options) -> None:
        self.owner.flush()
        self.options = options
        options.save(self.store, self.key)
        self.refresh()

    def _selection_changed(self) -> None:
        if self.owner.active and (self.rank or (self.options.selected)):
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
        self._retained = None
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
        rank = any(b.sensitivity for b in owner._active.values())
        cfg = self.options
        if not any(b.spl for b in owner._active.values()):
            return None, rank
        selected = None
        if cfg.selected:
            if self._selected_part() is None:
                self.band_issue = (
                    "Select an active R, L or C with a specified tolerance."
                )
            else:
                selected = self.selected
        if selected is None and not (cfg.monte or cfg.worst):
            return None, rank
        return Experiment(
            selected=selected,
            samples=cfg.samples if cfg.monte else 0,
            seed=cfg.seed,
            normal=cfg.normal,
            worst=cfg.worst,
        ), rank

    def _choose(self, uid: UUID) -> None:
        crossover = self.crossover
        if (
            not crossover
            or not self.owner.active
            or self.project is not self.owner.session.project
        ):
            return
        canvas = crossover.canvas
        if item := canvas.symbols.get(uid):
            crossover.toggle.setChecked(True)
            canvas.view.clear_selection()
            item.setSelected(True)
            canvas.view.setFocus()
            self.selection_timer.start(0)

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
        if self._retained and (
            self._retained[0] is not owner.session.project
            or self._retained[1] is not owner.model.current.acoustic
        ):
            self._retained = None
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
            if not participants(p):
                self.rank_issue = (
                    "Specify a positive tolerance on a connected component."
                )
                if exp and (exp.samples or exp.worst):
                    self.band_issue = self.rank_issue
                    exp = Experiment(selected=exp.selected) if exp.selected else None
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
        if self._partial is not None:
            self.data = self._partial
            if self.preview:
                self.data = replace(self.data, envelope=None)
        self.invalidate()
        self._partial = None
        self.error = ""
        self.preview = False
        if changed:
            self.data = self._retained[2] if self._retained else Outcome()
            self._retained = None
        else:
            old = self.experiment
            if exp is None:
                self.data = Outcome(rows=self.data.rows, witnesses=self.data.witnesses)
            else:
                if not old or old.selected != exp.selected:
                    self.data = replace(self.data, edges=None)
                if not old or (exp.samples, exp.seed, exp.normal) != (
                    old.samples,
                    old.seed,
                    old.normal,
                ):
                    self.data = replace(
                        self.data, envelope=None, samples=None, refined=False
                    )
                if not exp.worst:
                    self.data = replace(self.data, worst=None, refined=False)
                if display != self.display:
                    self.data = replace(self.data, envelope=None)
        if not rank:
            self.data = replace(self.data, rows=None)
        self.experiment, self.rank, self.display = exp, rank, display
        self.project = p if (rank or exp) else None
        self.sound = sound if self.project else None
        if not self.project and self.data.witnesses:
            self._retained = (p, sound, Outcome(witnesses=self.data.witnesses))
            self.data = Outcome()
        need = exp and (
            (exp.selected and not self.data.edges)
            or (exp.samples and not self.data.envelope)
            or (
                exp.worst
                and (not self.data.worst or (exp.samples and not self.data.refined))
            )
        )
        if need or (rank and self.data.rows is None):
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
        self.curves = self._band(state)
        for panel in self.labels.keys() - set(self.owner.workspace.plots.values()):
            self.labels[panel].finish()
        for pos, binding in self.owner._active.items():
            if spl := binding.spl:
                issue = self.error or self.band_issue
                hint = issue if self.experiment or self.band_issue else ""
                if self.curves and any(
                    not np.isfinite(c.magnitude).all() for c in self.curves
                ):
                    hint = "Undefined levels at pressure nulls appear as gaps."
                self._status(
                    spl.panel,
                    "Updating…" if waiting and self.experiment else hint,
                )
                if spl.available:
                    spl._display()
            elif menu := binding.sensitivity:
                prefs = Presentation(self.store, pos, Kind.SENSITIVITY)
                key = prefs.prefix + self.key
                if menu.panel not in self._selection and self.crossover:
                    from .result_plots import SensitivityDiagram

                    assert isinstance(menu.panel, SensitivityDiagram)
                    menu.panel.component_clicked.connect(self._choose)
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
                tolerance=True,
                peak=r.peak,
                peak_hz=r.frequency,
                emphasis=self.selected == r.component_id,
            )
            for r in rows
        }

    def _band(self, state: Outcome) -> list[Curve]:
        sound = self.owner.model.current.acoustic
        if not sound or not sound.total or not self.experiment:
            return []
        hz = sound.total.frequency_hz
        phase = np.zeros_like(hz)
        cfg = self.options
        curves: list[Curve] = []

        def pair(
            low: Samples,
            high: Samples,
            names: tuple[str, str],
            band: str = "",
            title: str = "",
        ) -> None:
            for name, levels, rank in zip(names, (low, high), (3, 4), strict=True):
                curves.append(
                    Curve(
                        name,
                        hz,
                        levels,
                        phase,
                        rank=rank,
                        dashed=True,
                        tolerance=True,
                        band=band,
                        coverage=cfg.display if band == "mc" else 95,
                        origin=title,
                    )
                )

        if state.worst and cfg.worst and (not cfg.monte or state.refined):
            title = "Estimated Worst Case"
            pair(
                state.worst.lower,
                state.worst.upper,
                (title + " low", title + " high"),
                "worst",
                title,
            )
        if cfg.monte and (env := state.envelope):
            title = "Preview · 24" if self.preview else "Monte Carlo"
            if env.individuals:
                for i, row in enumerate(env.individuals):
                    curves.append(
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
                    )
            else:
                title += f" · {DISPLAY[cfg.display]}"
                pair(
                    env.lower, env.upper, (title + " low", title + " high"), "mc", title
                )
        if state.edges and cfg.selected and (part := self._selected_part()):
            lo, hi, unit = tolerance_values(part)
            tag = part.reference
            percent = float(part.tolerance_percent or 0)
            pair(
                state.edges.lower,
                state.edges.upper,
                (
                    f"{tag} −{percent:g}% · {lo} {unit}",
                    f"{tag} +{percent:g}% · {hi} {unit}",
                ),
            )
        return curves

    def decorate(self, shown: list[Curve]) -> list[Curve]:
        if not self.experiment or self.project is not self.owner.session.project:
            return shown
        if None in self.owner.curves and not any(c.total for c in shown):
            shown = [*shown, self.owner.curves[None]]
        if self.experiment.selected and self.curves and (part := self._selected_part()):
            field = FIELDS[type(part)][0]
            text = field.display(getattr(part, field.key))
            title = f"{part.reference} nominal · {text} {field.unit}"
            shown = [
                replace(c, name=title) if c.total and not c.slot else c for c in shown
            ]
        return [*shown, *self.curves]
