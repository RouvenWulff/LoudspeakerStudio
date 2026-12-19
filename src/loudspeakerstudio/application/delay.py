"""On-axis delay inputs from the published electrical and acoustic results."""

from dataclasses import dataclass, replace
from uuid import UUID

import numpy as np

from loudspeakerstudio.models import Project
from loudspeakerstudio.simulation.acoustic import AcousticResponse
from loudspeakerstudio.simulation.group_delay import (
    Complex,
    Delay,
    Mask,
    ambiguous_steps,
    frequency_gaps,
    group_delay,
)
from loudspeakerstudio.simulation.spatial import Real
from loudspeakerstudio.simulation.summation import AcousticTotal

from .simulation import Results, effective_project, elements

type Path = UUID | None


@dataclass(frozen=True, eq=False, slots=True)
class Source:
    hz: Real
    magnitude: Real
    values: Complex
    offset: float
    notes: tuple[str, ...]
    sparse: Mask
    unwrapped: Real | None = None
    unavailable: str = ""

    def measured(self) -> Delay:
        delay = group_delay(
            self.hz,
            self.values,
            known_delay_s=self.offset,
            unwrapped_rad=self.unwrapped,
        )
        return self._quality(delay)

    def reconstructed(self) -> Delay:
        """Research only. The diagram needs no reconstruction imports or results."""
        from loudspeakerstudio.simulation.minimum_phase import (
            minimum_delay,
            minimum_phase,
        )

        phase = minimum_phase(self.hz, self.magnitude)
        return self._quality(minimum_delay(self.hz, phase))

    def _quality(self, delay: Delay) -> Delay:
        return replace(
            delay, reduced=delay.reduced | (self.sparse & np.isfinite(delay.seconds))
        )


def _interrupted(hz: Real, f: Real, intervals: Mask) -> Mask:
    """Break even coarse target grids that skip an entire unsafe interval."""
    cut = np.zeros(hz.shape, dtype=bool)
    if intervals.any():
        begin = f[:-1][intervals]
        end = f[1:][intervals]
        start = np.searchsorted(hz, begin, side="right")
        stop = np.searchsorted(hz, end)
        inside = (start < len(hz)) & (stop > 0)
        cut[start[inside]] = True
        cut |= np.searchsorted(begin, hz) > np.searchsorted(end, hz, side="right")
    return cut


def _source(
    project: Project,
    response: AcousticResponse | AcousticTotal,
    paths: list[AcousticResponse],
    notes: list[str],
) -> Source:
    hz = response.frequency_hz
    magnitude = response.magnitude
    values = response.values
    sparse = np.zeros(hz.shape, dtype=bool)
    missing = sparse.copy()
    ambiguous = sparse.copy()
    offsets = set()
    unwrapped = None
    strongest = np.zeros_like(magnitude)
    for path in paths:
        offsets.add(float(project.get_driver(path.driver_id).settings.time_offset_s))
        strongest = np.maximum(strongest, path.magnitude)
        m = path.measurement
        f = m.frequency_hz
        if path.frequency_interpolated:
            notes.append("Frequency alignment uses interpolated measurements.")
        if len(f) < 2:
            continue
        i = np.clip(np.searchsorted(f, hz), 1, len(f) - 1)
        sparse |= f[i] > f[i - 1] * 2 ** (1 / 12)
        # Disallow crossing isolated holes even after upstream grid alignment.
        gap = frequency_gaps(f)
        missing |= _interrupted(hz, f, gap)
        if (
            len(paths) == 1
            and m.phase_deg is not None
            and path.reference.phase_mode == "unwrapped"
        ):
            unwrapped = np.deg2rad(np.interp(hz, f, m.phase_deg))
        if m.phase_deg is not None and path.reference.phase_mode == "wrapped":
            notes.append(
                "Measured phase uses shortest arcs. Hidden turns are possible."
            )
            delta = (np.diff(m.phase_deg) + 180) % 360 - 180
            delta[gap] = np.nan
            unsafe = ambiguous_steps(np.deg2rad(delta))
            sparse |= (abs(delta[i - 1]) > 90) & ~unsafe[i - 1]
            ambiguous |= _interrupted(hz, f, unsafe)
    if sparse.any():
        notes.append("Sparse samples. Interpolation adds no resolution.")
    scale = np.maximum(strongest, np.max(magnitude))
    null = magnitude <= np.sqrt(np.finfo(float).eps) * scale
    if null.any():
        notes.append("Null or near cancellation. No magnitude floor applied.")
    if missing.any():
        notes.append("A gap in the original frequency grid interrupts coverage.")
    if ambiguous.any():
        notes.append("Near half-turn ambiguity in a recording.")
    if len(paths) > 1:
        # Relative phase affects even the magnitude of the sum.
        missing |= ambiguous
    if np.any(missing | null):
        magnitude = np.where(missing | null, np.nan, magnitude)
    if np.any(missing | null | ambiguous):
        values = values.copy()
        values[missing | null | ambiguous] = np.nan
    common = offsets.pop() if len(offsets) == 1 else 0.0
    return Source(
        hz,
        magnitude,
        values,
        common,
        tuple(dict.fromkeys(notes)),
        sparse,
        unwrapped,
        "Missing phase" if any(p.measurement.phase_deg is None for p in paths) else "",
    )


def inputs(project: Project, result: Results) -> dict[Path, Source]:
    """A missing multi-driver sum cannot be reconstructed from level traces."""
    a = result.acoustic
    if not result.electrical or not a or a.angle_deg != 0:
        return {}
    sources: dict[Path, Source] = {}
    general = ["Active paths only."] if result.inactive else []
    general.extend(
        dict.fromkeys(
            d.code.replace("_", " ").capitalize() + "."
            for d in a.diagnostics
            if d.code.startswith("assumed_")
        )
    )
    if result.reduction:
        general.append("Reduced frequency coverage.")
    for key, r in a.individuals.items():
        ref = a.references[key]
        timing = ref.timing.origin if ref.timing else "unknown"
        sources[key] = _source(
            project,
            r,
            [r],
            [
                *general,
                "Filtered driver response.",
                f"Time reference {timing}.",
                *(" ".join(i.split("_")).capitalize() + "." for i in r.issues),
            ],
        )
        if not ref.timing:
            sources[key] = replace(
                sources[key],
                values=np.full_like(r.values, np.nan),
                unavailable=sources[key].unavailable or "Missing time reference",
            )
    if a.total:
        timing_groups = {
            r.timing.origin if r.timing else "unknown" for r in a.references.values()
        }
        sources[None] = _source(
            project,
            a.total,
            list(a.individuals.values()),
            [
                *general,
                "Coherent sum at 0°.",
                f"Time reference {', '.join(sorted(timing_groups))}.",
            ],
        )
    elif (
        len(sources) == 1
        and len(elements(effective_project(project))) == 1
        and a.status == "incomplete"
    ):
        only = next(iter(sources.values()))
        sources[None] = replace(
            only,
            values=np.full_like(only.values, np.nan),
            unavailable=only.unavailable or "Incomplete response",
            notes=only.notes
            + ("Single active driver supplies system magnitude only.",),
        )
    return sources
