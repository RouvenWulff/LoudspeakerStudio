"""Compute numerical and electroacoustic results from in-memory inputs."""

from .frequency import (
    MAX_GRID_POINTS,
    CoverageLimit,
    FrequencyCoverage,
    common_frequency_coverage,
    frequency_grid,
)
from .impedance import SimulationDiagnostic, component_impedance, measured_impedance
from .interpolation import interpolate_impedance
from .network import NetworkError, NetworkResult, ResolvedImpedance, solve_network

__all__ = [
    "NetworkError",
    "NetworkResult",
    "ResolvedImpedance",
    "solve_network",
    "MAX_GRID_POINTS",
    "CoverageLimit",
    "FrequencyCoverage",
    "SimulationDiagnostic",
    "common_frequency_coverage",
    "component_impedance",
    "frequency_grid",
    "interpolate_impedance",
    "measured_impedance",
]
