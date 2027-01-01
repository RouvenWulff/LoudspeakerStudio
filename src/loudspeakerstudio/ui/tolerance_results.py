"""Share one version's optional trials across the diagram grid and component list."""

from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import UUID

import numpy as np
from PySide6.QtCore import QSettings, QTimer

from loudspeakerstudio.application.component_fields import FIELDS, tolerance_values
from loudspeakerstudio.application.simulation import effective_project
from loudspeakerstudio.application.spatial import SpatialCache
from loudspeakerstudio.application.tolerance import (
    Envelope,
    SensitivityRow,
    participants,
)
from loudspeakerstudio.application.tolerance_jobs import (
    Experiment,
    Jobs,
    Outcome,
    Task,
    Work,
)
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
        self.focus: UUID | None = None
        self.jobs = Jobs()
        self.labels: dict[SolvedDiagram, UpdateIndicator] = {}
        self.timer = QTimer(owner.workspace)
        self.timer.setInterval(32)
        self.timer.timeout.connect(self.poll)
        self.delay = QTimer(owner.workspace)
        self.delay.setSingleShot(True)
        self.delay.timeout.connect(self._submit)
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
        self._failed: dict[Task, str] = {}
        self.computing: set[SolvedDiagram] = set()
        self._partial: Envelope | None = None
        self._retained: tuple[Project, object, Outcome] | None = None
        self._settings()
        owner.workspace.destroyed.connect(self.jobs.shutdown)
        if crossover:
            crossover.canvas.selection.connect(self._selection_changed)
            crossover.canvas.view.symbol_clicked.connect(self._symbol_clicked)

    def _settings(self) -> None:
        project = self.owner.session.project
        version = project.active_version.version_id
        key = f"diagrams/tolerances/{project.project_id}/{version}"
        if key != self.key:
            self.options = Options.load(self.store, key)
            self.key = key
            self.focus = self.selected

    def configure(self, options: Options) -> None:
        self.owner.flush()
        self.options = options
        options.save(self.store, self.key)
        self.refresh()

    def _read_selection(self) -> bool:
        if not self.owner.canvas:
            return False
        view = self.owner.canvas.view
        chosen = view.selected()
        uid = next(iter(chosen)) if len(chosen) == 1 and not view.wires else None
        if uid == self.selected:
            # Property edits and worker publications are not selection gestures.
            return False
        self.selected = self.focus = uid
        return True

    def _selection_changed(self) -> None:
        if not self.owner.active or self.jobs.closed or not self._read_selection():
            return
        if self.project is not self.owner.session.project:
            return
        if self.options.selected:
            self.refresh()
        else:
            self._display_focus()

    def _symbol_clicked(self, uid: UUID) -> None:
        if self.owner.active and uid == self.selected and self.focus is None:
            self.focus = uid
            self._display_focus()

    def _display_focus(self) -> None:
        for binding in self.owner._active.values():
            menu = binding.sensitivity
            if menu and menu.available and not menu.panel.inspection.paused:
                menu.available = {
                    uid: replace(curve, emphasis=uid == self.focus)
                    for uid, curve in menu.available.items()
                }
                menu._display()

    @property
    def busy(self) -> bool:
        return self.delay.isActive() or self.jobs.busy

    def invalidate(self) -> None:
        self.delay.stop()
        self.jobs.cancel()

    def suspend(self) -> None:
        self._collect()
        self.invalidate()
        if self.project and self.sound:
            self._retained = (self.project, self.sound, self.data)
        self.project = self.sound = None
        self._failed.clear()
        self.data = Outcome()
        self.curves = []
        self._partial = None
        self.preview = False
        for label in self.labels.values():
            label.finish()

    def shutdown(self) -> None:
        self.suspend()
        self._retained = None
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

    def _choose(self, uid: UUID | None) -> None:
        crossover = self.crossover
        if (
            not crossover
            or not self.owner.active
            or self.project is not self.owner.session.project
        ):
            return
        canvas = crossover.canvas
        if uid is None or uid == self.focus:
            if self.focus is not None:
                self.focus = None
                self._display_focus()
            return
        if uid in canvas.symbols:
            crossover.toggle.setChecked(True)
            if uid == self.selected:
                self._symbol_clicked(uid)
            else:
                canvas.select_symbol(uid)
            canvas.view.setFocus()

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
        if self._retained:
            self.project, self.sound, self.data = self._retained
            self._retained = None
        self._read_selection()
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
        previous = self.project
        same_version = bool(
            previous
            and previous.project_id == p.project_id
            and previous.active_version.version_id == p.active_version.version_id
        )
        # Nominal simulation deliberately ignores tolerance edits. Its acoustic
        # identity covers the circuit, recordings, simulation settings and grid.
        if not same_version or self.sound is not sound:
            self.invalidate()
            self.data = Outcome()
            self._failed.clear()
        elif previous and previous is not p:
            before = self._tolerances(previous)
            after = self._tolerances(p)
            if before != after:
                self._tolerances_changed(before, after)
        self.project, self.sound = p, sound
        self.experiment, self.rank, self.display = exp, rank, self.options.display
        # An action may arrive between worker completion and the next timer tick.
        self._collect()
        self._schedule(interactive)
        self._render(same_version)
        if not (
            exp
            or rank
            or self.data.endpoints
            or self.data.rows
            or self.data.samples
            or self.data.worst
        ):
            self.project = self.sound = None

    @staticmethod
    def _tolerances(project: Project) -> dict[UUID, float]:
        return {
            part.component_id: float(part.tolerance_percent)
            for part in effective_project(project).active_version.circuit.components
            if isinstance(part, (Resistor, Inductor, Capacitor))
            and part.tolerance_percent is not None
        }

    def _tolerances_changed(
        self, before: dict[UUID, float], after: dict[UUID, float]
    ) -> None:
        # Zero and unspecified both exclude a part from the joint experiments.
        joint = any(
            before.get(k, 0) != after.get(k, 0) for k in before.keys() | after.keys()
        )
        changed = {
            k for k in before.keys() | after.keys() if before.get(k) != after.get(k)
        }
        active = self.jobs.pending or self.jobs.running
        if active and (
            active.task in changed if isinstance(active.task, UUID) else joint
        ):
            self.invalidate()
        self._failed.clear()
        edges = {k: v for k, v in self.data.endpoints.items() if k not in changed}
        self.data = replace(Outcome() if joint else self.data, endpoints=edges)

    def _schedule(self, interactive: bool = False) -> None:
        exp = self.experiment or Experiment()
        self.data = self.data.reuse(exp, self.display)
        needed = self.data.missing(exp, self.rank)
        self._failed = {k: v for k, v in self._failed.items() if k in needed}
        self.error = next(iter(self._failed.values()), "")
        tasks = [task for task in needed if task not in self._failed]
        current = self.jobs.pending or self.jobs.running
        self._partial = None
        self.preview = False
        if current and not current.cancelled.is_set() and current.task in tasks:
            # Finish compatible work first. Derive remaining work from the
            # latest demand after publication, never from a queued snapshot.
            if current.display == self.display:
                self._partial = current.partial
                self.preview = self._partial is not None
            return
        self.invalidate()
        if tasks:
            if interactive and exp.selected is None:
                self.delay.start(160)
            else:
                self._submit()

    def _submit(self) -> None:
        if self.project is None or self.jobs.closed:
            return
        exp = self.experiment or Experiment()
        for task in self.data.missing(exp, self.rank):
            if task not in self._failed:
                self.jobs.request(
                    Work(
                        self.project,
                        self.owner.model.detached(SpatialCache()),
                        task,
                        self.display,
                        self.data,
                    )
                )
                self.timer.start()
                break

    def _collect(self) -> bool:
        current = self.jobs.running
        try:
            done = self.jobs.poll()
        except (ValueError, ArithmeticError, MemoryError) as error:
            assert current
            self._failed[current.task] = str(error) or "Tolerance analysis unavailable."
            return True
        if done is None:
            return False
        assert current
        # Unrelated tolerance edits can preserve a running endpoint solve.
        # Publish only that pair, never the old snapshot it started with.
        if isinstance(current.task, UUID):
            uid = current.task
            self.data = replace(
                self.data, endpoints={**self.data.endpoints, uid: done.endpoints[uid]}
            )
        else:
            self.data = replace(done, endpoints=self.data.endpoints)
        return True

    def poll(self) -> None:
        if (
            self.project is not self.owner.session.project
            or self.sound is not self.owner.model.current.acoustic
            or not self.owner.active
        ):
            if not self.jobs.busy:
                self.jobs.poll()
                if self.jobs.future is None:
                    self.timer.stop()
            return
        if self._collect():
            self._schedule()
            self._render()
        if self.jobs.future is None:
            self.timer.stop()
        current = self.jobs.running
        if current and not current.cancelled.is_set():
            partial = current.partial
            if (
                partial
                and partial is not self._partial
                and current.display == self.display
            ):
                self._partial = partial
                self.preview = True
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
        state = (
            replace(self.data, envelope=self._partial) if self._partial else self.data
        )
        waiting = self.jobs.busy
        active = self.jobs.pending or self.jobs.running
        ranking_active = active is not None and active.task == "rank"
        ranking = state.rows or ()
        status = self._failed.get("rank", self.rank_issue)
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
                issue = next(
                    (v for k, v in self._failed.items() if k != "rank"), self.band_issue
                )
                hint = issue if self.experiment or self.band_issue else ""
                if self.curves and any(
                    not np.isfinite(c.magnitude).all() for c in self.curves
                ):
                    hint = "Undefined levels at pressure nulls appear as gaps."
                self._status(
                    spl.panel,
                    "Updating…"
                    if waiting and self.experiment and not ranking_active
                    else hint,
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
                        if waiting and not ranking and ranking_active
                        else status
                        if ranking
                        else ""
                    ),
                )
                if waiting and not ranking and retain and menu.available:
                    menu.panel.inspection.pause()
                    continue
                menu.panel.inspection.paused = False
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
                emphasis=self.focus == r.component_id,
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

        if state.worst and cfg.worst:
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
