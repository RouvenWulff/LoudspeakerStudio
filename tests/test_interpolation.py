"""Independent references for log-frequency Cartesian electrical interpolation."""

import math
from decimal import Decimal, localcontext
from fractions import Fraction
from sys import float_info

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal

from loudspeakerstudio.models import (
    AcousticMeasurement,
    Capacitor,
    ImpedanceMeasurement,
    Inductor,
    MeasurementMetadata,
    MeasurementOrigin,
    Resistor,
)
from loudspeakerstudio.simulation import (
    component_impedance,
    frequency_grid,
    interpolate_impedance,
    measured_impedance,
)


def test_complex_log_midpoint_and_quarter_points() -> None:
    # Construct polar inputs independently from the Cartesian reference.
    m = ImpedanceMeasurement(
        [100, 400],
        [math.sqrt(20), math.sqrt(68)],
        [math.degrees(math.atan(0.5)), -math.degrees(math.atan(0.25))],
    )
    targets = [200, 100 * math.sqrt(2), 200 * math.sqrt(2)]
    actual = interpolate_impedance(m, targets)
    assert actual.dtype == np.complex128
    assert_allclose(actual.real, [6, 5, 7], rtol=0, atol=2e-15)
    assert_allclose(actual.imag, [0, 1, -1], rtol=0, atol=2e-15)


def test_constant_complex_and_unsorted_queries() -> None:
    m = ImpedanceMeasurement([20, 100, 20000], [2] * 3, [-45] * 3)
    targets = np.array([10000.0, 20, 300, 120, 300])
    original = targets.copy()
    result = interpolate_impedance(m, targets)
    assert result.shape == targets.shape
    assert_allclose(result, np.full(5, math.sqrt(2) * (1 - 1j)), atol=0, rtol=1e-15)
    assert_array_equal(targets, original)


def test_original_samples_and_metadata_are_preserved() -> None:
    raw = b"10 2 0\n11 3 81\n100 7 -90\n4000 8 540"
    metadata = MeasurementMetadata(
        original_filename="z.zma", origin=MeasurementOrigin("z.zma", raw)
    )
    m = ImpedanceMeasurement(
        [10, 11, 100, 4000], [2, 3, 7, 8], [0, 81, -90, 540], metadata=metadata
    )
    original = measured_impedance(m)
    result = interpolate_impedance(m, [4000, 10, 11, 90, 100, 10])
    assert result[[0, 1, 2, 4, 5]].tobytes() == original[[3, 0, 1, 2, 0]].tobytes()
    assert interpolate_impedance(m, m.frequency_hz).tobytes() == original.tobytes()
    result[:] = 0
    assert_array_equal(m.frequency_hz, [10, 11, 100, 4000])
    assert_array_equal(m.magnitude_ohm, [2, 3, 7, 8])
    assert_array_equal(m.phase_deg, [0, 81, -90, 540])
    assert m.metadata is metadata and metadata.origin and metadata.origin.content is raw


def test_wrapped_and_unwrapped_crossing() -> None:
    wrapped = ImpedanceMeasurement([100, 400], [8, 8], [179, -179])
    unwrapped = ImpedanceMeasurement([100, 400], [8, 8], [179, 181])
    grid = frequency_grid(100, 400, 4)
    z = interpolate_impedance(wrapped, grid)
    assert_array_equal(z, interpolate_impedance(unwrapped, grid), strict=True)
    assert_allclose(z.real, -8 * math.cos(math.radians(1)), rtol=1e-15, atol=0)
    assert z[4].imag == 0 and -8 < z[4].real < 0
    assert z[3].imag > 0 and z[5].imag < 0


def test_zero_is_not_regularized() -> None:
    m = ImpedanceMeasurement([10, 40], [8, 8], [0, 180])
    assert interpolate_impedance(m, [20])[0] == 0j


def test_phase_is_mandatory_even_at_original_point() -> None:
    with pytest.raises(ValueError, match="phase"):
        interpolate_impedance(ImpedanceMeasurement([30], [8]), [30])
    with pytest.raises(TypeError, match="ImpedanceMeasurement"):
        interpolate_impedance(AcousticMeasurement([30], [80], [0]), [30])  # type: ignore[arg-type]


def test_single_point_and_adjacent_outside_boundaries() -> None:
    single = ImpedanceMeasurement([30], [8], [90])
    assert_array_equal(interpolate_impedance(single, [30, 30]), [8j, 8j])
    for m in (single, ImpedanceMeasurement([30, 300], [8, 9], [90, 0])):
        for outside in (
            math.nextafter(30, 0),
            math.nextafter(float(m.frequency_hz[-1]), math.inf),
        ):
            with pytest.raises(ValueError, match=r"frequency_hz\[1\].*outside"):
                interpolate_impedance(m, [30, outside])


@pytest.mark.parametrize(
    "bad",
    [
        [],
        1,
        [[20]],
        ["20"],
        [True],
        [20 + 0j],
        [math.inf],
        [math.nan],
        [-1],
        [0],
        [2**53 + 1],
    ],
)
def test_invalid_targets(bad: object) -> None:
    with pytest.raises(ValueError, match="frequency_hz"):
        interpolate_impedance(ImpedanceMeasurement([20], [8], [0]), bad)  # type: ignore[arg-type]


def test_collapsed_absolute_logs_preserve_actual_coordinates() -> None:
    a = 2.0**900
    b = math.nextafter(a, math.inf)
    c = math.nextafter(b, math.inf)
    assert math.log(a) == math.log(b) == math.log(c)
    m = ImpedanceMeasurement([a, c], [2, 6], [0, 0])
    z = interpolate_impedance(m, [a, b, c])
    assert z[0] == 2 and z[2] == 6
    assert_allclose(z[1], 4, atol=1e-15, rtol=0)


def test_extreme_ratio_and_opposing_maxima() -> None:
    low, high = 2.0**-1000, 2.0**1000
    large = float_info.max
    m = ImpedanceMeasurement([low, high], [large, large], [0, 180])
    with np.errstate(all="raise"):
        z = interpolate_impedance(m, [2.0**-500, 1, 2.0**500])
    assert_allclose(z.real, [large / 2, 0, -large / 2], rtol=1e-15, atol=0)
    assert_array_equal(z.imag, np.zeros(3))


def test_subnormal_results_and_underflow() -> None:
    tiny = math.ulp(0.0)
    m = ImpedanceMeasurement([1, 4], [tiny, 3 * tiny], [90, 90])
    with np.errstate(all="raise"):
        assert interpolate_impedance(m, [2])[0] == complex(0, 2 * tiny)
        with pytest.raises(ValueError, match="underflow"):
            interpolate_impedance(
                ImpedanceMeasurement([1, 4], [tiny, tiny], [90, 0]), [2]
            )


@pytest.mark.parametrize("capacitive", [False, True])
def test_sample_density_and_direct_analytical_evaluation(capacitive: bool) -> None:
    # At f=400 Hz both examples have |X|=1 ohm. X scales as f or 1/f.
    part = (
        Capacitor(reference="C", capacitance_f=1 / (800 * math.pi), esr_ohm=0)
        if capacitive
        else Inductor(reference="L", inductance_h=1 / (800 * math.pi), dcr_ohm=0)
    )
    grid = frequency_grid(100, 1600, 1)
    reference = -400 / grid if capacitive else grid / 400
    assert_allclose(component_impedance(part, grid).imag, reference, atol=0, rtol=5e-16)
    assert_array_equal(
        component_impedance(Resistor(reference="R", resistance_ohm=4), grid),
        np.full(5, 4 + 0j),
    )
    errors = []
    for low, high in [(100, 1600), (200, 800), (320, 500)]:
        amplitudes = [400 / low, 400 / high] if capacitive else [low / 400, high / 400]
        measured = ImpedanceMeasurement(
            [low, high], amplitudes, [-90 if capacitive else 90] * 2
        )
        estimate = interpolate_impedance(measured, [400])[0].imag
        errors.append(abs(estimate - reference[2]))
    assert_allclose(errors, [1.125, 0.25, 0.025], rtol=0, atol=5e-16)


def test_near_cancellation_is_not_an_exact_zero() -> None:
    m = ImpedanceMeasurement([100, 400], [1, math.nextafter(1, 0)], [0, 180])
    assert interpolate_impedance(m, [200])[0] == 2.0**-54
    # The two log distances round to the same float at the adjacent point.
    m = ImpedanceMeasurement([2.0**-1000, 2.0**1000], [1, 1], [0, 180])
    next_hz = math.nextafter(1.0, math.inf)
    actual = interpolate_impedance(m, [1.0, next_hz])
    assert actual[0] == 0j
    assert_allclose(actual[1].real, -math.log2(next_hz) / 1000, rtol=1e-15, atol=0)


def test_piecewise_on_irregular_grid_uses_local_neighbors() -> None:
    m = ImpedanceMeasurement([10, 90, 1000, 100000], [3, 15, 4, 20], [0, 90, 180, -90])
    x = math.sqrt(90 * 1000)
    actual = interpolate_impedance(m, [10000, 30, x, 90])
    assert_allclose(actual, [-2 - 10j, 1.5 + 7.5j, -2 + 7.5j, 15j], rtol=0, atol=4e-15)


@pytest.mark.parametrize("difference,expected", [(-2, 0.5), (0, 0.0), (2, -0.5)])
def test_four_octaves_quarter_position_cancellation(
    difference: int, expected: float
) -> None:
    # One octave into four. The first two cases previously gave 0 and -0.5.
    m = ImpedanceMeasurement([100, 1600], [2**52, 3 * 2**52 + difference], [0, 180])
    assert interpolate_impedance(m, [200])[0] == expected


@pytest.mark.parametrize("imaginary", [False, True])
@pytest.mark.parametrize(
    "k,n,scale",
    [(1, 1000, 1.0), (999, 1000, 1.0), (3, 5, 2.0**1022), (7, 11, 2.0**-900)],
)
def test_exact_octave_ratios_and_adjacent_residuals(
    imaginary: bool, k: int, n: int, scale: float
) -> None:
    phases = [90, -90] if imaginary else [0, 180]
    magnitude = (n - k) * scale
    for other in (0.0, magnitude, math.inf):
        m = ImpedanceMeasurement(
            [1, 2.0**n], [k * scale, math.nextafter(magnitude, other)], phases
        )
        # log2(x) = k and log2(high) = n. Use the actual stored binary values.
        a, b = (Fraction(float(v)) for v in m.magnitude_ohm)
        expected = float(((n - k) * a - k * b) / n)
        assert (expected == 0) == (other == magnitude)
        with np.errstate(all="raise"):
            actual = interpolate_impedance(m, [2.0**k])[0]
        assert actual == (complex(0, expected) if imaginary else expected)


@pytest.mark.parametrize("near_high", [False, True])
@pytest.mark.parametrize("imaginary", [False, True])
def test_one_float_from_source_cancellation(near_high: bool, imaginary: bool) -> None:
    low, high = 37.25, 19731.0
    x = math.nextafter(high, low) if near_high else math.nextafter(low, high)
    phases = [90, -90] if imaginary else [0, 180]
    with localcontext() as ctx:
        ctx.prec = 130
        f, a, b = map(Decimal.from_float, (x, low, high))
        before, after = (f / a).log10(), (b / f).log10()
        m = ImpedanceMeasurement([low, high], [1, float(after / before)], phases)
        left, right = (Decimal.from_float(float(v)) for v in m.magnitude_ohm)
        expected = float((after * left - before * right) / (b / a).log10())
    assert expected != 0
    actual = interpolate_impedance(m, [x])[0]
    assert actual == (complex(0, expected) if imaginary else expected)


def test_severe_cancellation_below_float64_range_is_diagnosed() -> None:
    tiny = math.ulp(0.0)
    m = ImpedanceMeasurement([1, 16], [1024 * tiny, 3071 * tiny], [0, 180])
    # The residual is exactly one quarter of the smallest positive float.
    with pytest.raises(ValueError, match="underflow"):
        interpolate_impedance(m, [2])


def test_loudspeaker_impedance_reference() -> None:
    # Synthetic resonance and inductive rise, with a phase sign change.
    m = ImpedanceMeasurement(
        [20, 45, 80, 300, 1200, 20000],
        [7.6, 32, 10.2, 5.9, 6.4, 24.7],
        [27, 0, -35, -4, 12, 61],
    )
    targets = [30, 60, 170, 415, 7200]
    assert m.phase_deg is not None
    polar = [
        float(r) * complex(math.cos(math.radians(p)), math.sin(math.radians(p)))
        for r, p in zip(m.magnitude_ohm, m.phase_deg, strict=True)
    ]
    expected = []
    for i, x in enumerate(targets):
        a, b = m.frequency_hz[i : i + 2]
        t = math.log10(x / a) / math.log10(b / a)
        expected.append((1 - t) * polar[i] + t * polar[i + 1])
    assert_allclose(interpolate_impedance(m, targets), expected, rtol=2e-15, atol=1e-15)


def test_rational_weight_with_non_binary_frequency_ratio() -> None:
    # 6/4 = 3/2 and 13.5/4 = (3/2)**3, so the exact weight is 1/3.
    m = ImpedanceMeasurement([4, 13.5], [1, 2], [90, -90])
    assert interpolate_impedance(m, [6])[0] == 0j


def test_cancellation_exact_rounding_tie() -> None:
    tiny = math.ulp(0.0)
    m = ImpedanceMeasurement([1, 16], [1024 * tiny, 3066 * tiny], [0, 180])
    # The exact result is 1.5 times the smallest float. Round to even.
    assert interpolate_impedance(m, [2])[0] == 2 * tiny
