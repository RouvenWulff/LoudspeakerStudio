"""Qt-free handoff between native files and simulation reference state."""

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
            decisions.append(
                storage.Decision(
                    context.version_id,
                    context.direction,
                    choice.repeated,
                    choice.reduced,
                )
            )
    storage.save(
        path,
        storage.Snapshot(
            project,
            declarations,
            workspace.confirmed.intersection(valid),
            tuple(decisions),
        ),
        validate=_restore,
    )


def load_project(path: Path) -> tuple[Project, WorkspaceSimulation]:
    """Return a fresh project and reference workspace. No calculations or UI edits."""
    return _restore(storage.load(path))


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
            except (TypeError, ValueError, KeyError) as exc:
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
        # Small archives can repeatedly refer to the same large measurement
        # series. Bound the total work before expanding those relationships.
        counts = {
            d.driver_id: len(d.definition.acoustic_measurements)
            for d in project.drivers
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
            raise PersistenceError("limit", "Excessive reference scope expansion")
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
