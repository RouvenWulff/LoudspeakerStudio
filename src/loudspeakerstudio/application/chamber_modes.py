"""Prepare selected chamber markers, retaining usable bands on partial failure."""

from dataclasses import dataclass

from loudspeakerstudio.models.enclosure import Chamber, Principle
from loudspeakerstudio.models.ports import TuningMode
from loudspeakerstudio.models.project import Project
from loudspeakerstudio.models.volume import resolve_port
from loudspeakerstudio.simulation.resonances import (
    GROUPS,
    Band,
    cabinet_bands,
    duct_band,
)

from .cavity import Cavity
from .rooms import geometry_error


@dataclass(frozen=True, slots=True)
class ChamberModes:
    bands: tuple[Band, ...] = ()
    notes: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    cavity_available: bool = False
    has_port: bool = False


def chamber_modes(
    project: Project,
    chamber: Chamber,
    room: Cavity | None,
    limit: int,
    *,
    idealize: bool,
    selected: set[str],
) -> ChamberModes:
    """Resolve rigid cavity and isolated duct markers independently."""
    bands: list[Band] = []
    notes: list[str] = []
    warnings: list[str] = []
    available = bool(room and (not room.approximate or idealize))
    if room:
        if available:
            try:
                bands.extend(cabinet_bands(room.lengths, limit))
            except ValueError as exc:
                warnings.append(f"Cabinet modes unavailable. {exc}")
        elif selected.intersection(GROUPS[:-1]):
            warnings.append("Complex cavity · enable idealization for cabinet modes.")

    has_port = chamber.principle == Principle.REFLEX
    if has_port:
        result = resolve_port(chamber, project)
        ports = (
            [(chamber.port, result.physical_m)]
            if not chamber.individual
            else [
                (p, p.length_m)
                for p in chamber.individual
                if p.mode == TuningMode.FIXED
            ]
        )
        roots: set[float] = set()
        for port, length in ports:
            if not length or result.impossible:
                continue
            try:
                branch = duct_band(port, float(length), limit)
                roots.update(branch.hz)
                notes.append(branch.note)
                if "Port" in selected and limit >= branch.cutoff_hz:
                    warnings.append("Port modes stop at transverse cut-on.")
            except ValueError as exc:
                warnings.append(str(exc))
        if roots:
            bands.append(Band("Port", tuple(sorted(roots))))
            if "Port" in selected and geometry_error(project, chamber):
                warnings.append("Isolated duct only. Check fit in Cabinet Designer.")
        if not notes and "Port" in selected:
            warnings.append("Check physical port length.")

    return ChamberModes(
        tuple(band for band in bands if band.group in selected),
        tuple(dict.fromkeys(notes)),
        tuple(dict.fromkeys(warnings)),
        available,
        has_port,
    )
