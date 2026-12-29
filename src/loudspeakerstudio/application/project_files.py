"""Qt-free handoff between native files and simulation reference state."""

from dataclasses import replace
from pathlib import Path

from loudspeakerstudio.models import DriverElement, Project
from loudspeakerstudio.persistence import PersistenceError as PersistenceError
from loudspeakerstudio.persistence import project as storage

from .simulation import (
    AcousticReference,
    Confirmation,
    WorkspaceSimulation,
    recordings,
    scope,
)


def save_project(
    path: Path, project: Project, workspace: WorkspaceSimulation | None = None
) -> None:
    """Save an immutable project and optional recording declarations without edits."""
    if workspace is None:
        storage.save(path, storage.Snapshot(project))
        return
    storage.save(path, _snapshot(project, workspace), validate=_restore)


SizeCache = storage.SizeCache


def validate_size(
    project: Project, workspace: WorkspaceSimulation, cache: SizeCache | None = None
) -> None:
    snapshot = _snapshot(project, workspace)
    _check_decisions(snapshot)
    storage.validate_size(snapshot, cache)


def _check_decisions(snapshot: storage.Snapshot) -> None:
    if not snapshot.decisions:
        return
    if len(snapshot.decisions) > storage.MAX_DECISIONS:
        raise ValueError(
            f"At most {storage.MAX_DECISIONS} measurement confirmations per project."
        )
    project = snapshot.project
    # Small archives can repeatedly refer to the same large measurement
    # series. Bound the total work before expanding those relationships.
    counts = {
        d.driver_id: len(d.definition.acoustic_measurements) for d in project.drivers
    }
    work = {
        v.version_id: sum(
            1 + len(counts) + counts[part.driver_id]
            for part in v.circuit.components
            if isinstance(part, DriverElement) and part.driver_id is not None
        )
        for v in project.crossover_versions.versions
    }
    if sum(work[c.version_id] for c in snapshot.decisions) > 2_000_000:
        raise ValueError(
            "Too many measurement references. Reduce the number of versions."
        )


def _snapshot(project: Project, workspace: WorkspaceSimulation) -> storage.Snapshot:
    if workspace.project_id != project.project_id:
        raise PersistenceError(
            "reference",
            "Reference state belongs to another project or is not initialized",
        )
    valid = {m for d in project.drivers for m in d.definition.acoustic_measurements}
    declarations = tuple(
        storage.Declaration(
            m, r.calibration, r.voltage_rms_v, r.phase_mode, r.preserve_level
        )
        for m, r in workspace.metadata.items()
        if m in valid
    )
    versions = {v.version_id for v in project.crossover_versions.versions}
    decisions = []
    for context, choice in workspace.context_choices.items():
        if context.version_id not in versions:
            continue
        version = project.activate_version(context.version_id)
        if context == scope(version, context.direction):
            if context.direction is not None and not context.recordings:
                raise ValueError("Check measurement directions before confirming.")
            decisions.append(
                storage.Decision(
                    context.version_id,
                    context.direction,
                    choice.repeated,
                    choice.reduced,
                )
            )
    return storage.Snapshot(
        project, declarations, workspace.confirmed.intersection(valid), tuple(decisions)
    )


def load_project(path: Path) -> tuple[Project, WorkspaceSimulation]:
    """Return a fresh project and reference workspace. No calculations or UI edits."""
    return _restore(storage.load(path))


def validate_layout_edit(project: Project) -> None:
    """Check that open planning volumes can still resolve on the next load.

    Constructed chambers were already synchronized during the edit. Preserve
    the current planning data and validate only the unpartitioned shells.
    """
    from .rooms import resolve

    designs = project.enclosures
    changes = {}
    for v in designs.variants:
        if v.shell and not v.constructed and v.shell.geometry().clear:
            changes[v.id] = resolve(project, v)
    if changes:
        # Assigning explicit port IDs can also exceed the total project limit.
        replace(designs, variants=tuple(changes.get(v.id, v) for v in designs.variants))


def open_snapshot(path: Path) -> tuple[Project, WorkspaceSimulation, bool]:
    """Resolve legacy geometry before prompting or replacing the current session."""
    from .chambers import sync
    from .rooms import protect_links, resolve

    project, workspace = load_project(path)
    designs = project.enclosures
    try:
        variants = []
        for v in designs.variants:
            if v.shell and v.shell.geometry().clear:
                v = sync(project, v) if v.constructed else resolve(project, v)
            elif not v.shell and len(v.chambers) == 1:
                c = v.chambers[0].physical_loading()
                if c is not v.chambers[0]:
                    v = replace(v, chambers=(c,))
            variants.append(v)
        if tuple(variants) == designs.variants:
            return project, workspace, False
        updated = replace(
            project, enclosures=replace(designs, variants=tuple(variants))
        )
        return protect_links(project, updated), workspace, True
    except (ValueError, TypeError, LookupError, ArithmeticError) as exc:
        raise PersistenceError(
            "geometry", f"Cannot resolve cabinet geometry. {exc}"
        ) from exc


def _restore(snapshot: storage.Snapshot) -> tuple[Project, WorkspaceSimulation]:
    project = snapshot.project
    for variant in project.enclosures.variants:
        if variant.constructed:
            from .chambers import ledger

            try:
                accounts = ledger(project, variant)
                if any(
                    c.id in accounts
                    and (not c.volume or c.volume.manual_m3 != accounts[c.id].net)
                    for c in variant.chambers
                ):
                    raise ValueError("Chamber volumes do not match partition geometry.")
            except (TypeError, ValueError, LookupError, ArithmeticError) as exc:
                raise PersistenceError(
                    "reference", f"Invalid chamber layout. {exc}"
                ) from exc
    workspace = WorkspaceSimulation(project.project_id)
    try:
        for d in snapshot.declarations:
            workspace.metadata[d.recording] = AcousticReference(
                calibration=d.calibration,
                voltage_rms_v=d.voltage_rms_v,
                phase_mode=d.phase_mode,
                preserve_level=d.preserve_level,
            )
        workspace.confirmed = snapshot.confirmed
        _check_decisions(snapshot)
        for c in snapshot.decisions:
            version = project.activate_version(c.version_id)
            context = scope(version, c.direction)
            if (
                context in workspace.context_choices
                or not (c.repeated or c.reduced)
                or (c.direction is not None and not recordings(version, c.direction))
            ):
                raise ValueError("Invalid or duplicate confirmation scope")
            workspace.context_choices[context] = Confirmation(
                repeated=c.repeated, reduced=c.reduced
            )
    except (ValueError, TypeError, KeyError) as exc:
        raise PersistenceError(
            "reference", f"Invalid measurement references: {exc}"
        ) from exc
    return project, workspace
