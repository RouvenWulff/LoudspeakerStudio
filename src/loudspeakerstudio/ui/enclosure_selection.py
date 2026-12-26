"""Driver-specific views over existing project references. No new ownership."""

import re
from collections.abc import Callable
from dataclasses import dataclass, replace
from uuid import UUID

from loudspeakerstudio.application.box_alignment import aligned, tune_project
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models.cabinet import Cabinet
from loudspeakerstudio.models.enclosure import (
    Chamber,
    Enclosures,
    Principle,
    Role,
    SealedTuning,
    Variant,
    VolumeDefinition,
    VolumeMode,
)
from loudspeakerstudio.models.project import Project
from loudspeakerstudio.models.tuning import radiator_result
from loudspeakerstudio.models.volume import effective_volume, resolve_port

from .driver_assignment import driver_names
from .enclosure_form import litres, number

PRINCIPLES = {
    Principle.CLOSED: "Closed Box",
    Principle.REFLEX: "Bass Reflex",
    Principle.PASSIVE: "Passive Radiator",
}


@dataclass(frozen=True, slots=True)
class DesignRow:
    driver: UUID | None
    variant: UUID | None
    title: str
    model: str
    category: str
    summary: str
    short: str

    @property
    def text(self) -> str:
        return "\n".join(
            " ".join(line.splitlines())
            for line in (self.title, self.model, self.category, self.summary)
        )


def custom_name(name: str) -> str:
    return "" if re.fullmatch(r"Variant [0-9]+(?: copy(?: [0-9]+)?)*", name) else name


def _summary(chamber: Chamber, project: Project) -> str:
    pending = chamber.linked and aligned(chamber, project).error
    parts = [
        PRINCIPLES[chamber.principle],
        litres(None if pending else effective_volume(chamber, project).net_m3),
    ]
    if chamber.principle != Principle.CLOSED:
        fb = (
            resolve_port(chamber, project).fb_hz
            if chamber.principle == Principle.REFLEX
            else None
            if chamber.legacy_radiators
            else radiator_result(chamber, project).fb_hz
        )
        parts.append(number(fb, 2) + " Hz" if fb else "— Hz")
    return " · ".join(parts)


class DriverSelection:
    """Remember each driver's last variant during navigation, including empty lists."""

    def __init__(self) -> None:
        self.driver: UUID | None = None
        self.last: dict[UUID | None, UUID] = {}
        self.groups: dict[UUID | None, list[Variant]] = {}
        self._selection: tuple[UUID, UUID | None] | None = None

    def preferred(self, uid: UUID | None) -> Variant | None:
        options = self.groups.get(uid, [])
        return next(
            (v for v in options if v.id == self.last.get(uid)),
            options[0] if options else None,
        )

    @property
    def variants(self) -> list[Variant]:
        return self.groups.get(self.driver, [])

    def refresh(self, project: Project) -> Variant | None:
        designs = project.enclosures
        marker = project.project_id, designs.selected
        previous = self.variants
        had_variant = bool(previous)
        self.groups = {d.driver_id: [] for d in project.electrical_drivers}
        for v in designs.variants:
            drivers = v.driver_ids.intersection(self.groups.keys()) - {None}
            for uid in drivers or {None}:
                self.groups.setdefault(uid, []).append(v)
        current = designs.variant
        if self._selection is None or marker[0] != self._selection[0]:
            self.last.clear()
            self.driver = None
        # Undoing a first edit can restore another driver's persisted selection.
        # Keep the now empty driver active when its last variant was removed.
        if (
            self._selection
            and marker[0] == self._selection[0]
            and self.driver in self.groups
            and not self.variants
            and previous
            and all(v.id != previous[0].id for v in designs.variants)
        ):
            self._selection = marker
            return None
        if (
            self.driver not in self.groups
            or marker != self._selection
            or ((had_variant or self.variants) and current not in self.variants)
        ):
            if current and current not in self.variants:
                self.driver = next(
                    uid for uid, variants in self.groups.items() if current in variants
                )
            elif not current and self.driver not in self.groups:
                self.driver = next(iter(self.groups), None)
        self._selection = marker
        if current and current in self.variants:
            self.last[self.driver] = current.id
            return current
        return None

    def rows(
        self, project: Project, starts: dict[UUID, Principle] | None = None
    ) -> list[DesignRow]:
        """One selectable row per saved design and each unused driver."""
        names = driver_names(project)
        rows = []
        for uid, variants in self.groups.items():
            driver = project.get_driver(uid) if uid else None
            model = category = ""
            if driver:
                d = driver.definition
                model = " ".join(filter(None, (d.manufacturer, d.model)))
                category = d.classification or "Active driver"
            options: tuple[Variant | None, ...] = tuple(variants) or (None,)
            for v in options:
                c = v.chamber if v else None
                if v and uid:
                    # Follow the same driver as the field editor, including
                    # explicit choices in multi-driver legacy projects.
                    primary = (
                        self.driver
                        if v == project.enclosures.variant
                        and self.driver in v.driver_ids
                        else next((d for d in self.groups if d in v.driver_ids), None)
                    )
                    if primary != uid:
                        continue
                custom = custom_name(v.name) if v else ""
                label = names[uid] if uid else "Unassigned"
                summary = (
                    _summary(c, project)
                    if c
                    else "Empty design"
                    if v
                    else PRINCIPLES[
                        starts.get(uid, Principle.CLOSED)
                        if starts and uid
                        else Principle.CLOSED
                    ]
                    + " · Preview"
                )
                short = (
                    summary.replace("Closed Box", "CB")
                    .replace("Bass Reflex", "BR")
                    .replace("Passive Radiator", "PR")
                )
                title = custom or label
                details = (
                    " · ".join(
                        dict.fromkeys(x for x in (label, model) if x and x != title)
                    )
                    or category
                )
                kind = (
                    category
                    if category != details
                    else "Project driver"
                    if uid
                    else "Assign a driver"
                )
                if v and len(v.chambers) > 1:
                    kind = (
                        f"{len(v.chambers)} chambers"
                        if v.shell
                        else f"Legacy · {len(v.chambers)} volumes"
                    )
                compact = " · ".join(
                    filter(
                        None,
                        (
                            custom,
                            driver.definition.model
                            if driver and driver.definition.model
                            else label,
                            short,
                        ),
                    )
                )
                rows.append(
                    DesignRow(
                        uid,
                        v.id if v else None,
                        title,
                        details or "Legacy design",
                        kind,
                        summary,
                        compact,
                    )
                )
        # Reordering saved designs leaves unused driver previews in their slots.
        saved = {r.variant: r for r in rows if r.variant}
        ordered = iter(saved[v.id] for v in project.enclosures.variants)
        rows = [next(ordered) if r.variant else r for r in rows]
        # Also distinguish identical copies before a user gives them names.
        seen: dict[str, int] = {}
        for i, row in enumerate(rows):
            seen[row.short] = count = seen.get(row.short, 0) + 1
            if count > 1:
                prefix = f"#{count} · "
                rows[i] = replace(
                    row, title=prefix + row.title, short=prefix + row.short
                )
        return rows


# Documented cabinet example, in metres. Only used until a deliberate edit.
START_CABINET = Cabinet(
    height=0.8,
    width=0.235,
    depth=0.34,
    thickness=0.019,
    bracing=0,
    crossover=0,
    additional=0,
)


def new_design(designs: Enclosures, driver: UUID | None) -> Enclosures:
    """Explicit creation only. Opening older variants must never apply defaults."""
    new = (
        designs.add_variant()
        .set_cabinet(START_CABINET)
        .set_volume(VolumeDefinition(VolumeMode.NET, None))
        .set_sealed(SealedTuning(target=True))
        .start_design()
    )
    return new.assign(driver, Role.DRIVER) if driver else new


class EnclosureEdits:
    """One view of the project's designs shared by the three page editors.

    A provisional variant belongs to the view. Saving, editing driver data
    and looking up electrical assignments always use the real session.
    """

    def __init__(self, session: ProjectSession) -> None:
        self.session = session
        self.fit_geometry: Callable[[Enclosures], Enclosures | None] | None = None
        self._base: Enclosures | None = None
        self._draft: Enclosures | None = None
        self._driver: UUID | None = None
        self.starts: dict[UUID, Principle] = {}
        self._project_id: UUID | None = None
        self._source: Project | None = None
        self._preview: Project | None = None

    def bind(self, driver: UUID | None) -> None:
        designs = self.session.project.enclosures
        if self._project_id != self.session.project.project_id:
            self.starts.clear()
            self._project_id = self.session.project.project_id
        if driver == self._driver and designs is self._base:
            return
        self._source = self._preview = None
        self._driver = driver
        self._base = designs
        self._draft = None
        if driver:
            self._draft = new_design(designs, driver)
            if driver in self.starts:
                self._draft = self._draft.configure(self.starts[driver])

    @property
    def transient(self) -> bool:
        return self._draft is not None and self._base is self.session.project.enclosures

    @property
    def project(self) -> Project:
        project = self.session.project
        if self.transient:
            assert self._draft
            if project is not self._source or not self._preview:
                self._preview = tune_project(replace(project, enclosures=self._draft))
                self._draft = self._preview.enclosures
                c = self._draft.chamber
                if c and not c.initial and self._driver:
                    self.starts[self._driver] = c.principle
                self._source = project
            return self._preview
        return project

    def gesture_boundary(self, begin: bool) -> None:
        self.session.gesture_boundary(begin)

    def edit_enclosure(
        self, designs: Enclosures, label: str, key: object = None
    ) -> None:
        if designs != self.project.enclosures:
            if (
                self.fit_geometry
                and designs.chamber
                and designs.chamber.linked
                and designs.variant
                and designs.variant.constructed
            ):
                fitted = self.fit_geometry(designs)
                if fitted is None:
                    return
                designs = fitted
            self.session.edit_enclosure(designs, label, key)
