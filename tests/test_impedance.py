"""Analytical and floating-point checks for the Qt-independent impedance API."""

import cmath
import math
import subprocess
import sys
from sys import float_info

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal

from loudspeakerstudio.models import (
    ACVoltageSource,
    Capacitor,
    ImpedanceMeasurement,
    Inductor,
    MeasurementMetadata,
    MeasurementOrigin,
    Resistor,
    ValueAdjustmentMode,
)
from loudspeakerstudio.simulation import (
    SimulationDiagnostic,
    component_impedance,
    measured_impedance,
)

SMALLEST = math.ulp(0.0)
LARGEST = float_info.max


def test_measured_axes_and_original_data() -> None:
    raw = b"10 2 0\n20 3 90\n30 4 -90\n40 5 180\n50 6 -540"
    metadata = MeasurementMetadata(
        original_filename="driver.zma", origin=MeasurementOrigin("driver.zma", raw)
    )
    measurement = ImpedanceMeasurement(
        [10, 20, 30, 40, 50],
        [2, 3, 4, 5, 6],
        [0, 90, -90, 180, -540],
        metadata=metadata,
    )
    result = measured_impedance(measurement)
    assert_array_equal(result, [2 + 0j, 3j, -4j, -5 + 0j, -6 + 0j], strict=True)
    result[:] = 0
    assert_array_equal(measurement.frequency_hz, [10, 20, 30, 40, 50])
    assert_array_equal(measurement.magnitude_ohm, [2, 3, 4, 5, 6])
    assert_array_equal(measurement.phase_deg, [0, 90, -90, 180, -540])
    assert measurement.metadata is metadata and metadata.origin is not None
    assert metadata.origin.content is raw


def test_wrapped_and_unwrapped_triangles() -> None:
    # Equilateral and isosceles right triangles give independent projections.
    angles = [30, -30, 390, -750, 135, 495, -225]
    z = measured_impedance(
        ImpedanceMeasurement(np.arange(1, 8), [2] * 4 + [math.sqrt(2)] * 3, angles)
    )
    root = math.sqrt(3)
    expected = [complex(root, 1), complex(root, -1)] * 2 + [-1 + 1j] * 3
    assert_allclose(z.real, np.real(expected), rtol=1e-15, atol=0)
    assert_allclose(z.imag, np.imag(expected), rtol=1e-15, atol=0)


def test_large_angles_against_integer_modulo_and_scalar_phasors() -> None:
    phases = [LARGEST, -LARGEST, 2.0**1000, -(2.0**64), 90 + 2**-46, -1e-18]
    expected = [
        cmath.rect(8, math.radians(int(p) % 360 if abs(p) > 360 else p)) for p in phases
    ]
    z = measured_impedance(
        ImpedanceMeasurement(
            np.arange(1, len(phases) + 1), np.full(len(phases), 8), phases
        )
    )
    assert_allclose(z, expected, rtol=2e-15, atol=0)
    assert z.real[-2] < 0
    assert z.imag[-1] < 0


def test_extreme_magnitudes_and_tiny_phase() -> None:
    measurement = ImpedanceMeasurement(
        [1, 2, 3, 4],
        [LARGEST, SMALLEST, LARGEST, LARGEST],
        [90, 180, SMALLEST, -SMALLEST],
    )
    with np.errstate(all="raise"):
        z = measured_impedance(measurement)
    assert z[0] == complex(0, LARGEST) and z[1] == -SMALLEST
    # max_float * smallest_subnormal = (2 - 2**-52) * 2**-51
    expected = math.radians((2 - 2**-52) * 2**-51)
    assert_allclose(z.imag[2:], [expected, -expected], rtol=1e-15, atol=0)
    assert_array_equal(z.real[2:], [LARGEST, LARGEST])


def test_incomplete_or_unrepresentable_measurement() -> None:
    with pytest.raises(ValueError, match="phase"):
        measured_impedance(ImpedanceMeasurement([100], [8]))
    with pytest.raises(ValueError, match="underflow.*1"):
        measured_impedance(ImpedanceMeasurement([1, 2], [8, SMALLEST], [0, 10]))
    with pytest.raises(TypeError, match="ImpedanceMeasurement"):
        measured_impedance(None)  # type: ignore[arg-type]


def test_resistance_unordered_grid_and_nominal_values() -> None:
    resistor = Resistor(
        reference="R1",
        resistance_ohm=4.731,
        tolerance_percent=10,
        adjustment_mode=ValueAdjustmentMode.E6,
    )
    grid = np.array([LARGEST, 10.25, SMALLEST, 10.25])
    before = grid.copy()
    result = component_impedance(resistor, grid)
    assert_array_equal(result, np.full(4, 4.731, dtype=np.complex128), strict=True)
    assert_array_equal(grid, before)
    assert resistor.resistance_ohm == 4.731


@pytest.mark.parametrize("series", [0.0, 0.83])
def test_coil_reference_and_frequency_doubling(series: float) -> None:
    # 1 mH at 500 Hz has π ohms reactance.
    coil = Inductor(
        reference="L1", inductance_h=0.001, dcr_ohm=series, tolerance_percent=5
    )
    z = component_impedance(coil, np.array([1000, 500, 2000], dtype=np.int32))
    assert z.dtype == np.complex128 and z.shape == (3,)
    assert_array_equal(z.real, [series] * 3)
    assert_allclose(z.imag, [2 * math.pi, math.pi, 4 * math.pi], rtol=5e-16, atol=0)
    assert z.imag[2] == 2 * z.imag[0]


@pytest.mark.parametrize("series", [0.0, 0.075])
def test_capacitor_reference_and_frequency_doubling(series: float) -> None:
    # 10 µF at 1 kHz has about 15.9155 ohms capacitive reactance.
    cap = Capacitor(
        reference="C1", capacitance_f=10e-6, esr_ohm=series, tolerance_percent=5
    )
    z = component_impedance(cap, [1000, 2000, 500])
    assert z.dtype == np.complex128 and z.shape == (3,)
    assert_array_equal(z.real, [series] * 3)
    assert_allclose(
        z.imag,
        [-15.915494309189534, -7.957747154594767, -31.830988618379067],
        rtol=5e-16,
        atol=0,
    )
    assert z.imag[1] == z.imag[0] / 2


def test_scalar_references_and_series_resonance() -> None:
    grid = np.geomspace(0.01, 1e9, 91)
    coil = Inductor(reference="L", inductance_h=0.002, dcr_ohm=0.3)
    cap = Capacitor(reference="C", capacitance_f=5e-6, esr_ohm=0.2)
    for part in (coil, cap):
        expected = []
        for f in grid.tolist():
            jw = complex(0, 2 * math.pi * f)
            expected.append(0.3 + jw * 0.002 if part is coil else 0.2 + 1 / (jw * 5e-6))
        assert_allclose(component_impedance(part, grid), expected, rtol=1e-15, atol=0)
    # LC = 10^-8 s². At 10,000 rad/s the two reactances cancel.
    hz = [10000 / math.tau]
    assert_allclose(
        component_impedance(coil, hz) + component_impedance(cap, hz),
        [0.5 + 0j],
        rtol=0,
        atol=1e-14,
    )


def test_scaled_products_and_reciprocals() -> None:
    # Exact powers of two cancel even when 2πf alone would overflow.
    hz = [2.0**1023]
    coil = Inductor(reference="L", inductance_h=2.0**-1023, dcr_ohm=SMALLEST)
    cap = Capacitor(reference="C", capacitance_f=2.0**-1023, esr_ohm=0)
    with np.errstate(all="raise"):
        assert component_impedance(coil, hz)[0] == complex(SMALLEST, math.tau)
        assert component_impedance(cap, hz)[0] == complex(0, -1 / math.tau)
        # 2πfC overflows but its reciprocal is a nonzero subnormal.
        c = Capacitor(reference="C", capacitance_f=1, esr_ohm=0)
        expected = math.ldexp(-1 / math.tau, -1023)
        assert component_impedance(c, hz)[0].imag == expected < 0
        small_coil = Inductor(reference="L", inductance_h=0.125, dcr_ohm=0)
        assert component_impedance(small_coil, [SMALLEST])[0].imag == SMALLEST


@pytest.mark.parametrize(
    ("part", "hz", "reason"),
    [
        (Inductor(reference="L", inductance_h=1, dcr_ohm=0), LARGEST, "overflow"),
        (Inductor(reference="L", inductance_h=0.01, dcr_ohm=0), SMALLEST, "underflow"),
        (Capacitor(reference="C", capacitance_f=1, esr_ohm=0), SMALLEST, "overflow"),
        (Capacitor(reference="C", capacitance_f=1e20, esr_ohm=0), LARGEST, "underflow"),
    ],
)
def test_invalid_reactance(part: Inductor | Capacitor, hz: float, reason: str) -> None:
    with pytest.raises(ValueError, match=reason + r".*\[1\]"):
        component_impedance(part, [10, hz])


@pytest.mark.parametrize(
    "grid",
    [
        [],
        1,
        [[1, 2]],
        [True],
        [True, 100],
        [0],
        [-10],
        [np.inf],
        [-np.inf],
        [np.nan],
        ["100"],
        [1 + 0j],
        [2**53 + 1],
        [1.0, 2**53 + 1],
        np.ma.array([1, 2], mask=[False, True]),
    ],
)
def test_invalid_frequency_grid(grid: object) -> None:
    with pytest.raises(ValueError, match="frequency_hz"):
        component_impedance(Resistor(reference="R", resistance_ohm=1), grid)  # type: ignore[arg-type]


def test_simulation_runs_without_qt_or_application() -> None:
    code = """
import sys
from loudspeakerstudio.models import Resistor, ImpedanceMeasurement
from loudspeakerstudio.simulation import component_impedance, measured_impedance
assert component_impedance(Resistor(reference='R', resistance_ohm=3), [1])[0] == 3
assert measured_impedance(ImpedanceMeasurement([1],[4],[90]))[0] == 4j
print(*sys.modules, sep='\\n')
"""
    modules = subprocess.check_output(
        [sys.executable, "-I", "-c", code], text=True
    ).splitlines()
    assert not set(modules).intersection(
        {
            "PySide6",
            "PyQt6",
            "pyqtgraph",
            "sqlite3",
            "loudspeakerstudio.application",
            "loudspeakerstudio.io",
            "loudspeakerstudio.persistence",
            "loudspeakerstudio.ui",
        }
    )


def test_assumed_and_explicit_zero_are_distinct() -> None:
    coil = Inductor(reference="L1", inductance_h=0.001)
    cap = Capacitor(reference="C1", capacitance_f=1e-5)
    notes: list[SimulationDiagnostic] = []
    grid = [20, 1000, 20000]
    for part, ideal, field in (
        (coil, Inductor(reference="L2", inductance_h=0.001, dcr_ohm=0), "dcr_ohm"),
        (cap, Capacitor(reference="C2", capacitance_f=1e-5, esr_ohm=0), "esr_ohm"),
    ):
        explicit = component_impedance(ideal, grid, diagnostics=notes)
        assert not notes
        assumed = component_impedance(part, grid, diagnostics=notes)
        assert_array_equal(assumed, explicit, strict=True)
        assert_array_equal(assumed.real, np.zeros(3))
        assert_array_equal(component_impedance(part, grid), explicit)
        (note,) = notes
        assert note.code == "assumed_zero_series_resistance"
        assert note.field == field and note.assumed_value_ohm == 0
        assert (
            note.reference == part.reference and note.component_id == part.component_id
        )
        notes.clear()
    assert coil.dcr_ohm is None and cap.esr_ohm is None
    with pytest.raises(ValueError, match="overflow"):
        component_impedance(cap, [SMALLEST], diagnostics=notes)
    assert not notes


def test_largest_components_at_tiny_frequencies() -> None:
    # f = 2^-1023 cancels the exponent of the largest binary64 value.
    hz = np.array([2.0**-1023])
    coil = Inductor(reference="L", inductance_h=LARGEST, dcr_ohm=LARGEST)
    cap = Capacitor(reference="C", capacitance_f=LARGEST, esr_ohm=SMALLEST)
    with np.errstate(all="raise"):
        zl = component_impedance(coil, hz)
        zc = component_impedance(cap, hz)
    assert zl.real[0] == LARGEST and zc.real[0] == SMALLEST
    assert_allclose(zl.imag, [12.566370614359172], rtol=5e-16, atol=0)
    assert_allclose(zc.imag, [-0.07957747154594768], rtol=5e-16, atol=0)


def test_diagnostics_collector_rejects_invalid_type() -> None:
    part = Inductor(reference="L", inductance_h=0.1)
    with pytest.raises(TypeError, match="diagnostics"):
        component_impedance(part, [10], diagnostics=True)  # type: ignore[arg-type]


def test_source_has_no_passive_impedance() -> None:
    source = ACVoltageSource(reference="V1", voltage_rms_v=2.83)
    with pytest.raises(TypeError, match="Resistor"):
        component_impedance(source, [1000])  # type: ignore[arg-type]
