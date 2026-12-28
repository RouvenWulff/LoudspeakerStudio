"""Non-blocking checks on original evidence. No measurement is modified."""

import math

import numpy as np

from loudspeakerstudio.models import AcousticMeasurement, ImpedanceMeasurement
from loudspeakerstudio.models.measurement_evidence import declaration


def phase_warning(m: AcousticMeasurement, mode: str = "unknown") -> str:
    """Identify observable violations of the shortest-arc assumption.

    At a fold of a sampled delay the principal increments can jump from
    near -180 to near +180 degrees. A jump is evidence to inspect spacing,
    never proof of a particular missing turn count.
    """
    phase = m.phase_deg
    if phase is None:
        return ""
    imported = declaration(m, "phase_mode")
    if mode != "unknown" and imported and mode != imported:
        return "Phase declarations disagree. Check the export."
    if declaration(m, "phase_type") == "minimum":
        return "Minimum phase. Check relative timing before summing."
    if mode == "unwrapped" or imported == "unwrapped":
        return ""
    with np.errstate(over="ignore", invalid="ignore"):
        raw = np.diff(phase)
        delta = np.fmod(raw, 360.0)
        delta[delta > 180] -= 360
        delta[delta < -180] += 360
        if (
            not np.isfinite(delta).all()
            or np.any(np.abs(delta) == 180)
            or np.any(np.abs(np.diff(delta)) >= 180)
            or (np.any(np.abs(phase) > 180) and np.any(np.abs(raw) > 180))
        ):
            return "Phase uses short arcs. Check spacing or export unwrapped."
    return ""


def load_warning(m: ImpedanceMeasurement) -> str:
    """Test Re(Z)/|Z|. Ignore the numerical neighborhood of quadrature."""
    phase = m.phase_deg
    if phase is None:
        return ""
    # No calibrated measurement uncertainty is supplied. The square root
    # of epsilon suppresses last-place sign noise in the normalized ratio.
    with np.errstate(under="ignore"):
        ratio = np.cos(np.deg2rad(np.fmod(phase, 360.0)))
    bad = np.flatnonzero(ratio < -math.sqrt(np.finfo(float).eps))
    if not bad.size:
        return ""
    hz = m.frequency_hz
    band = f"{hz[bad[0]]:g}"
    if bad.size > 1:
        band += f"–{hz[bad[-1]]:g}"
    return f"Negative resistance at {band} Hz. Check load phase and calibration."
