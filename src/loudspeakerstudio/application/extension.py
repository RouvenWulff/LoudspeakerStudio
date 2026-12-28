"""Resolve explicit chamber links and cache unit terminal responses."""

from loudspeakerstudio.models import AcousticMeasurement, DriverElement, Project
from loudspeakerstudio.models.circuits import BassExtension
from loudspeakerstudio.models.enclosure import Capacitor, Chamber, Variant
from loudspeakerstudio.models.volume import effective_volume, sealed_drivers
from loudspeakerstudio.simulation.closed_box import Spectrum

from .enclosure_response import response
from .rooms import geometry_error


def initial_limits(record: AcousticMeasurement | None) -> BassExtension:
    """Move the default band only if the recording cannot cover 200–250 Hz."""
    if record is None:
        return BassExtension()
    low = max(20.0, float(record.frequency_hz[0]))
    high = min(1000.0, float(record.frequency_hz[-1]))
    defaults = BassExtension()
    if low >= high or low <= defaults.start_hz and high >= defaults.end_hz:
        return defaults
    width = defaults.end_hz - defaults.start_hz
    start = max(low, min(defaults.start_hz, high - width))
    return BassExtension(start_hz=start, end_hz=min(high, start + width))


def designs(project: Project) -> list[tuple[Variant, Chamber | None]]:
    """Include every variant, even before its first chamber has been added."""
    return [(v, c) for v in project.enclosures.variants for c in v.chambers or (None,)]


def target(project: Project, link: BassExtension) -> Chamber | None:
    return next(
        (
            c
            for v in project.enclosures.variants
            if v.id == link.design
            for c in v.chambers
            if c.id == link.chamber
        ),
        None,
    )


def _inputs(project: Project, chamber: Chamber) -> tuple[object, ...]:
    return (
        chamber,
        geometry_error(project, chamber),
        effective_volume(chamber, project).net_m3,
        sealed_drivers(chamber, project),
        tuple(
            (d.thiele_small, d.specifications, d.passive)
            for i in chamber.active_instances
            for d in (project.get_driver(i.driver_id).definition,)
        ),
    )


def identity(project: Project) -> tuple[object, ...]:
    """Include linked geometry and all chamber drivers, including passive ones."""
    result = []
    for part in project.active_version.circuit.components:
        if (
            isinstance(part, DriverElement)
            and (link := part.extension)
            and (
                link.enabled
                or (link.chamber is not None and target(project, link) is None)
            )
        ):
            chamber = target(project, link)
            result.append(
                (
                    part.component_id,
                    link,
                    _inputs(project, chamber) if chamber else None,
                )
            )
    return tuple(result)


class TerminalResponses:
    """One bounded cache per simulation, independent of crossover and blend edits."""

    def __init__(self) -> None:
        self._entries: list[tuple[tuple[object, ...], Spectrum]] = []

    def get(self, project: Project, link: BassExtension) -> Spectrum:
        chamber = target(project, link)
        if chamber is None:
            raise ValueError("Select an available enclosure chamber.")
        key = _inputs(project, chamber)
        for previous, spectrum in self._entries:
            if key == previous:
                return spectrum
        result = response(
            project,
            chamber,
            effective_volume(chamber, project).net_m3,
            1.0,
            capacitor=Capacitor(),
            resistance_ohm=0.0,
        )
        if not result.prediction or not result.prediction.spectrum:
            raise ValueError(result.message or "Check enclosure and driver parameters.")
        spectrum = result.prediction.spectrum
        self._entries.append((key, spectrum))
        del self._entries[:-16]
        return spectrum
