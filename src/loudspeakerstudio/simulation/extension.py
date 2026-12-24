"""On-axis terminal response splice, before any electrical filtering."""

from dataclasses import dataclass, replace
from uuid import UUID

import numpy as np

from loudspeakerstudio.models import AcousticMeasurement, Project
from loudspeakerstudio.models.circuits import BassExtension

from .acoustic import AcousticReference, PreparedRecording, _filter, prepare_recording
from .closed_box import Spectrum
from .electrical import ElectricalResponse
from .enclosure_grid import Real
from .summation import SummationResult, _total


def _model(spectrum: Spectrum, hz: Real) -> tuple[Real, Real]:
    """Log-frequency level, continuous phase interpolated in linear Hz."""
    pressure = spectrum.pressure_per_volt
    if hz[0] < spectrum.hz[0] or hz[-1] > spectrum.hz[-1]:
        raise ValueError("Transition outside the enclosure frequency range.")
    if not np.all(np.isfinite(pressure)) or np.any(abs(pressure) == 0):
        raise ValueError("Undefined enclosure phase.")
    return (
        np.interp(np.log(hz), np.log(spectrum.hz), 20 * np.log10(abs(pressure))),
        np.interp(hz, spectrum.hz, np.rad2deg(np.unwrap(np.angle(pressure)))),
    )


@dataclass(frozen=True)
class Splice:
    merged: PreparedRecording
    spectrum: Spectrum
    gain_db: float
    slope_deg_hz: float
    link: BassExtension


@dataclass(frozen=True, eq=False)
class Guide:
    hz: Real
    level_db: Real


def splice(
    measurement: AcousticMeasurement,
    reference: AcousticReference,
    spectrum: Spectrum,
    hz: Real,
    link: BassExtension,
) -> Splice:
    """Match measured level and time origin, retaining original samples above end."""
    start, end = link.start_hz, link.end_hz
    f = measurement.frequency_hz
    if measurement.phase_deg is None or reference.phase_mode == "unknown":
        raise ValueError("A measured phase and phase convention are required.")
    band = (f >= start) & (f <= end)
    if f[0] > start or f[-1] < max(end, hz[-1]) or np.count_nonzero(band) < 3:
        raise ValueError("Choose a shared band with at least three measured samples.")
    # Integrate over log frequency. Clipped edge cells make the fit vary
    # continuously during a drag even for irregularly spaced measurements.
    x = np.unique(np.r_[start, f[band], end])
    samples = prepare_recording(measurement, x, reference)
    db, phase = _model(spectrum, x)
    shift = np.frombuffer(samples.phase, np.float64) - phase
    if not np.all(np.isfinite(shift)):
        raise ValueError("Undefined phase in the transition.")
    widths = np.diff(np.log(x))
    weights = (np.r_[0, widths] + np.r_[widths, 0]) / (2 * widths.sum())
    if reference.phase_mode == "wrapped":
        if np.any(np.abs((np.diff(shift) + 180) % 360 - 180) == 180):
            raise ValueError("Ambiguous phase in the transition.")
        shift = np.unwrap(shift, period=360)
    centered = x - weights @ x
    slope = float(
        (weights * centered)
        @ (shift - weights @ shift)
        / ((weights * centered) @ centered)
    )
    gain = float(weights @ (np.frombuffer(samples.level, np.float64) - db))
    # A delay is physically meaningful. Never fit a free polarity rotation.
    residual = (shift - slope * x + 180) % 360 - 180
    if (
        not np.isfinite(gain)
        or not np.isfinite(slope)
        or not np.all(abs(residual) < 90)
    ):
        raise ValueError("Check measurement polarity, timing and overlap.")
    # Never ask the measurement interpolator to extrapolate into the bass.
    upper = hz > start
    measured = hz[upper] if upper.any() else x
    recording = prepare_recording(measurement, measured, reference)
    levels = np.frombuffer(recording.level, np.float64)
    phases = np.frombuffer(recording.phase, np.float64)
    level = np.empty_like(hz)
    angle = np.empty_like(hz)
    if upper.any():
        level[upper] = levels
        angle[upper] = phases
    low = hz < end
    if low.any():
        model_db, model_phase = _model(spectrum, hz[low])
        model_db += gain
        model_phase += slope * hz[low]
        middle = hz[low] > start
        mixed = low & upper
        weight = 0.5 - 0.5 * np.cos(
            np.pi * np.log(hz[mixed] / start) / np.log(end / start)
        )
        delta = (angle[mixed] - model_phase[middle] + 180) % 360 - 180
        if not np.all(abs(delta) < 90):
            raise ValueError("Incompatible phase in the transition.")
        model_db[middle] += weight * (level[mixed] - model_db[middle])
        model_phase[middle] += weight * delta
        level[low] = model_db
        angle[low] = model_phase
    if not np.all(np.isfinite(level)) or not np.all(np.isfinite(angle)):
        raise ValueError("Undefined acoustic samples or phase.")
    merged = replace(
        recording,
        hz=hz.tobytes(),
        level=level.tobytes(),
        phase=angle.tobytes(),
        interpolated=True,
    )
    return Splice(merged, spectrum, gain, slope, link)


def comparison(
    project: Project,
    electrical: ElectricalResponse,
    result: SummationResult,
    uid: UUID,
    fit: Splice,
    *,
    simulated: bool,
) -> Guide | None:
    """Replace one complex path using its original terminal transfer and fit."""
    total = result.total
    if total is None:
        return None
    hz = electrical.frequency_hz
    start, end = fit.link.start_hz, fit.link.end_hz
    merged = fit.merged
    record = merged.measurement
    domain = fit.spectrum.hz if simulated else record.frequency_hz
    lower = max(start if simulated else start / 2, domain[0], hz[0])
    upper = min(2 * end if simulated else end, domain[-1], hz[-1])
    if upper <= lower:
        return None
    # Retain one available neighbor for clipping between plot samples.
    lo = max(hz.searchsorted(domain[0]), hz.searchsorted(lower) - 1)
    hi = min(hz.searchsorted(domain[-1], "right"), hz.searchsorted(upper, "right") + 1)
    region = slice(lo, hi)
    x = hz[region]
    if x.size < 2:
        return None
    levels = np.frombuffer(merged.level, np.float64).copy()
    phase = np.frombuffer(merged.phase, np.float64).copy()
    if simulated:
        db, angle = _model(fit.spectrum, x)
        levels[region] = db + fit.gain_db
        phase[region] = angle + fit.slope_deg_hz * x
    else:
        raw = prepare_recording(record, x, merged.reference)
        levels[region] = np.frombuffer(raw.level, np.float64)
        phase[region] = np.frombuffer(raw.phase, np.float64)
    alternative = _filter(
        project,
        project.active_version.version_id,
        electrical,
        uid,
        replace(merged, level=levels.tobytes(), phase=phase.tobytes()),
    )
    # Reuse the compensated complex sum, avoiding subtraction of nearly
    # equal totals at cancellation notches. Never filter the other paths again.
    summed = _total(
        [
            alternative if key == uid else path
            for key, path in result.individuals.items()
        ]
    )
    y = summed.level_db[region]
    a, b = max(lower, x[0]), min(upper, x[-1])
    if b <= a:
        return None
    # Clip only the display line in log Hz. At the shared endpoint match
    # the exact displayed sum even when the marker falls between samples.
    inside = (x > a) & (x < b)
    grid = np.r_[a, x[inside], b]
    edge = np.interp(np.log([a, b]), np.log(x), y)
    boundary = start if simulated else end
    if (a if simulated else b) == boundary:
        edge[0 if simulated else 1] = np.interp(
            np.log(boundary), np.log(hz), total.level_db
        )
    values = np.r_[edge[0], y[inside], edge[1]]
    grid.setflags(write=False)
    values.setflags(write=False)
    return Guide(grid, values)
