"""Terminal-normalized bass extension and measured-path separation."""

import json
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
from uuid import UUID
from zipfile import ZipFile

import numpy as np
import pytest
from test_acoustic import A, B, element, project_for
from test_enclosure_tuning import DIRECT, ROUND
from test_passive import TSP

from loudspeakerstudio.application import extension
from loudspeakerstudio.application.enclosure_response import response
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import elements
from loudspeakerstudio.models import (
    AcousticMeasurement,
    DriverDefinition,
    ImpedanceMeasurement,
    MeasurementPlane,
    Polarity,
    ProjectDriver,
    Resistor,
    ThieleSmallParameters,
)
from loudspeakerstudio.models.circuits import BassExtension
from loudspeakerstudio.models.enclosure import Capacitor, Enclosures, Principle, Role
from loudspeakerstudio.simulation.acoustic import AcousticReference
from loudspeakerstudio.simulation.closed_box import Spectrum
from loudspeakerstudio.simulation.extension import splice

H = MeasurementPlane.HORIZONTAL
DELAY = 0.0008
REF = AcousticReference(phase_mode="wrapped")


def setup(
    principle: Principle = Principle.CLOSED, *, cut: bool = False
) -> tuple[ProjectSession, UUID, BassExtension, Spectrum]:
    driver = ProjectDriver(
        name="Woofer",
        definition=DriverDefinition(
            model="D",
            thiele_small=TSP,
            impedance_measurement=ImpedanceMeasurement([20, 20000], [8, 8], [0, 0]),
        ),
    )
    speaker = element(driver, B)
    series = Resistor(
        reference="R1", resistance_ohm=2, positive_node_id=A, negative_node_id=B
    )
    p = project_for([driver], [speaker, series])
    boxes = (
        Enclosures()
        .add_variant()
        .configure(principle)
        .set_volume(DIRECT)
        .assign(driver.driver_id, Role.DRIVER)
    )
    if principle == Principle.PASSIVE:
        pr = ProjectDriver(
            name="PR",
            definition=DriverDefinition(
                model="PR",
                classification="Passive Radiator",
                thiele_small=ThieleSmallParameters(
                    mms_kg=0.04, cms_m_per_n=0.001, sd_m2=0.015, rms_kg_per_s=1.0
                ),
            ),
        )
        p = p.add_driver(pr)
        boxes = boxes.assign(pr.driver_id, Role.RADIATOR)
    assert boxes.variant and boxes.chamber
    chamber = replace(boxes.chamber, port=ROUND)
    variant = replace(
        boxes.variant,
        chambers=(chamber,),
        voltage_rms_v=9.0,
        capacitor=Capacitor(enabled=True, farads=0.00033, esr=2),
        resistance_ohm=3,
    )
    p = replace(p, enclosures=replace(boxes, variants=(variant,)))
    prediction = response(
        p, chamber, DIRECT.manual_m3, 1.0, capacitor=Capacitor(), resistance_ohm=0.0
    )
    assert prediction.prediction and prediction.prediction.spectrum, prediction.message
    spectrum = prediction.prediction.spectrum
    # Original data on a different grid, artificially gated below 180 Hz.
    f = np.unique(
        np.r_[
            150 if cut else 20,
            spectrum.hz[(spectrum.hz >= (150 if cut else 20))],
            np.arange(1010.0, 20001.0, 10.0),
        ]
    )
    db = (
        np.interp(f, spectrum.hz, 20 * np.log10(abs(spectrum.pressure_per_volt))) + 93.0
    )
    db[f < 180] -= 20
    phase = (
        np.interp(
            f, spectrum.hz, np.rad2deg(np.unwrap(np.angle(spectrum.pressure_per_volt)))
        )
        - 360 * DELAY * f
    )
    m = AcousticMeasurement(f, db, (phase + 180) % 360 - 180, plane=H, angle_deg=0)
    angle = AcousticMeasurement(f, db - 2, phase, plane=H, angle_deg=30)
    p = p.update_driver(
        replace(
            driver,
            definition=replace(driver.definition, acoustic_measurements=(m, angle)),
        )
    )
    return (
        ProjectSession(p),
        speaker.component_id,
        BassExtension(enabled=True, design=variant.id, chamber=chamber.id),
        spectrum,
    )


@pytest.mark.parametrize("principle", list(Principle))
@pytest.mark.parametrize("end", [250.0, 350.0])
def test_terminal_path(principle: Principle, end: float) -> None:
    s, uid, link, spectrum = setup(principle)
    assert (link.start_hz, link.end_hz) == (200, 250)
    link = replace(link, end_hz=end)
    model = s.simulation
    original = model.refresh(s.project)
    assert original.electrical and original.acoustic and original.acoustic.total
    before = original.acoustic.total.values
    off = model.angular(s.project, (H, 30))
    s.set_extension(uid, link)
    changed = model.refresh(s.project)
    assert changed.electrical and changed.acoustic and changed.acoustic.total, (
        changed.extension_warning
    )
    assert not changed.extension_warning
    np.testing.assert_array_equal(
        changed.electrical.input_impedance_ohm, original.electrical.input_impedance_ohm
    )
    assert changed.electrical.drivers[uid] is original.electrical.drivers[uid]
    hz = changed.electrical.frequency_hz
    values = changed.acoustic.total.values
    np.testing.assert_array_equal(values[hz >= end], before[hz >= end])
    np.testing.assert_allclose(abs(values[hz < 150] / before[hz < 150]), 10, rtol=0.001)
    low = hz <= end
    # Analytic path gain 8/(8+2), independently known delay and level.
    h = spectrum.pressure_per_volt
    reference = (
        10 ** (93 / 20)
        * 0.8
        * np.exp(-2j * np.pi * DELAY * hz[low])
        * (
            np.interp(hz[low], spectrum.hz, h.real)
            + 1j * np.interp(hz[low], spectrum.hz, h.imag)
        )
    )
    np.testing.assert_allclose(values[low], reference, rtol=0.001, atol=1e-10)
    for angle, baseline in [(0, original), (30, off)]:
        angular = model.angular(s.project, (H, angle))
        assert (
            angular.acoustic
            and angular.acoustic.total
            and baseline.acoustic
            and baseline.acoustic.total
        )
        np.testing.assert_array_equal(
            angular.acoustic.total.values, baseline.acoustic.total.values
        )
    assert (
        s.project.enclosures.variant
        and s.project.enclosures.variant.resistance_ohm == 3
    )
    s.set_extension(uid, replace(link, enabled=False))
    result = model.refresh(s.project)
    assert result.acoustic and result.acoustic.total
    np.testing.assert_array_equal(result.acoustic.total.values, before)


@pytest.mark.parametrize("end", [250.0, 350.0])
def test_limited_recording_and_overlap(end: float) -> None:
    s, uid, link, spectrum = setup(cut=True)
    link = replace(link, end_hz=end)
    s.set_extension(uid, link)
    result = s.simulation.refresh(s.project)
    assert (
        result.acoustic
        and result.acoustic.total
        and result.acoustic.total.frequency_hz[0] == 20
    )
    m = s.project.drivers[0].definition.acoustic_measurements[0]
    guide = result.guides[uid][0]
    assert guide and 150 <= guide.hz[0] < 155
    f = np.array([20, 199.999999, 200, 200.000001, end - 1e-6, end, end + 1e-6, 1000])
    out = splice(m, REF, spectrum, f, link).merged
    for values in (out.level, out.phase):
        diff = np.diff(np.frombuffer(values, np.float64))
        assert np.max(abs(diff[[1, 2, 4, 5]])) < 1e-5
    for change in (replace(link, start_hz=100), replace(link, end_hz=200.001)):
        with pytest.raises(ValueError, match="shared band"):
            splice(m, REF, spectrum, f, change)
    assert m.phase_deg is not None
    for phase in (None, m.phase_deg + 180):
        with pytest.raises(ValueError, match="phase|polarity"):
            splice(
                AcousticMeasurement(m.frequency_hz, m.spl_db, phase),
                REF,
                spectrum,
                f,
                link,
            )
    with pytest.raises(ValueError):
        replace(link, start_hz=350)


def test_history_cache_and_removal(tmp_path: Path) -> None:
    s, uid, link, _ = setup()
    s.set_extension(uid, link)
    s.duplicate_version()
    assert elements(s.project)[0].extension == link
    s.set_extension(uid, replace(link, start_hz=210))
    s.undo()
    assert elements(s.project)[0].extension == link
    s.redo()
    saved = s.project
    path = tmp_path / "bass.lss"
    s.save(path)
    with ZipFile(path) as archive:
        assert json.loads(archive.read("manifest.json"))["schema"] == 9
    s.new_project()
    assert s.open_project(path)
    assert saved.crossover_versions == s.project.crossover_versions
    s.simulation.terminal = extension.TerminalResponses()
    with patch.object(extension, "response", wraps=response) as kernel:
        s.set_extension(uid, replace(link, start_hz=215))
        a = s.simulation.refresh(s.project)
        assert a.acoustic and a.acoustic.total
        r = next(
            c
            for c in s.project.active_version.circuit.components
            if isinstance(c, Resistor)
        )
        s.edit_component(r.component_id, "resistance_ohm", "3")
        s.simulation.refresh(s.project)
        s.set_extension(uid, replace(link, start_hz=220))
        b = s.simulation.refresh(s.project)
        assert kernel.call_count == 1 and b.acoustic and b.acoustic.total
        s.edit_enclosure(
            s.project.enclosures.set_volume(replace(DIRECT, manual_m3=Decimal(".06"))),
            "Volume",
        )
        c = s.simulation.refresh(s.project)
        assert c.acoustic and c.acoustic.total and kernel.call_count == 2
        assert abs(b.acoustic.total.values[0] - c.acoustic.total.values[0]) > 1
    s.edit_enclosure(s.project.enclosures.delete_variant(), "Delete")
    gone = s.simulation.refresh(s.project)
    assert gone.extension_warning and gone.acoustic is gone.original
    s.undo()
    assert not s.simulation.refresh(s.project).extension_warning
    s.edit_enclosure(s.project.enclosures.quantity(2), "Multiple drivers")
    assert s.simulation.refresh(s.project).extension_warning


@pytest.mark.parametrize("principle", [Principle.REFLEX, Principle.PASSIVE])
def test_design_and_motor_updates(principle: Principle) -> None:
    s, uid, link, _ = setup(principle)
    s.set_extension(uid, link)
    model = s.simulation
    first = model.refresh(s.project)
    boxes = s.project.enclosures
    chamber = boxes.chamber
    assert chamber and first.acoustic and first.acoustic.total
    if principle == Principle.REFLEX:
        updated = replace(chamber, port=replace(chamber.port, length_m=0.25))
    else:
        updated = replace(
            chamber,
            instances=tuple(
                replace(item, added_kg=0.02) if item.role == Role.RADIATOR else item
                for item in chamber.instances
            ),
        )
    s.edit_enclosure(boxes.set_tuning(updated), "Tuning")
    second = model.refresh(s.project)
    assert second.acoustic and second.acoustic.total and not second.extension_warning
    assert abs(first.acoustic.total.values[0] - second.acoustic.total.values[0]) > 1
    driver = s.project.drivers[0]
    changed = s.project.update_driver(
        replace(
            driver,
            definition=replace(
                driver.definition, thiele_small=replace(TSP, le_h=0.0009)
            ),
        )
    )
    third = model.refresh(changed)
    assert third.acoustic and third.acoustic.total and not third.extension_warning
    assert abs(third.acoustic.total.values[0] - second.acoustic.total.values[0]) > 0.01
    assert third.electrical is first.electrical


def test_relative_timing_and_spatial_axis() -> None:
    s, uid, link, _ = setup()
    d = s.project.drivers[0]
    assert d.definition.impedance_measurement
    other = ProjectDriver(
        name="Second",
        definition=DriverDefinition(
            impedance_measurement=d.definition.impedance_measurement,
            acoustic_measurements=(
                AcousticMeasurement(
                    [20, 20000], [71, 71], [15, 15], plane=H, angle_deg=0
                ),
            ),
        ),
    )
    p = s.project.add_driver(other)
    version = p.active_version
    extra = element(other, A)
    p = p.set_circuit(
        version.version_id,
        replace(version.circuit, components=(*version.circuit.components, extra)),
    )
    s = ProjectSession(p)
    s.set_extension(uid, link)
    model = s.simulation
    original = model.refresh(s.project)
    assert original.acoustic and original.acoustic.total
    moved = s.project.set_driver_settings(
        d.driver_id, replace(d.settings, time_offset_s=0.0012)
    )
    shifted = model.refresh(moved)
    assert shifted.acoustic and shifted.acoustic.total
    first = original.acoustic.individuals[uid]
    second = original.acoustic.individuals[extra.component_id]
    np.testing.assert_allclose(
        shifted.acoustic.total.values,
        first.values * np.exp(-2j * np.pi * first.frequency_hz * 0.0012)
        + second.values,
        rtol=2e-12,
        atol=1e-8,
    )
    snapshot = model.spatial(moved)
    measured = shifted.original
    assert measured and measured.total
    axis = snapshot.directions["axis", 0].spectrum
    assert axis and axis.source and axis.source.total
    np.testing.assert_array_equal(axis.source.total.values, measured.total.values)


def test_limited_defaults_and_bad_links() -> None:
    m = AcousticMeasurement([240, 280, 340, 500], [80] * 4, [0] * 4)
    limits = extension.initial_limits(m)
    assert limits.start_hz == 240 and limits.end_hz == 290
    s, uid, link, _ = setup()
    with pytest.raises(ValueError):
        replace(link, start_hz=float("nan"))
    with pytest.raises(ValueError):
        replace(link, design=None)
    s.set_extension(uid, replace(link, start_hz=249.99))
    result = s.simulation.refresh(s.project)
    assert "three measured samples" in result.extension_warning
    assert result.acoustic is result.original and result.electrical


def test_duplicate_chamber_claims() -> None:
    s, uid, link, _ = setup()
    s.set_extension(uid, link)
    project = s.project
    version = project.active_version
    other = replace(element(project.drivers[0], A), reference="Other", extension=link)
    project = project.set_circuit(
        version.version_id,
        replace(version.circuit, components=(*version.circuit.components, other)),
    )
    result = s.simulation.refresh(project)
    assert result.extension_warning.count("only once") == 2
    assert result.acoustic is result.original and result.electrical


@pytest.mark.parametrize("end", [250.0, 350.0])
def test_log_fade_with_phase_wrap_and_nonuniform_samples(end: float) -> None:
    # Choose each delay so the measured phase wraps within the fade.
    _, _, link, spectrum = setup()
    flat = replace(spectrum, pressure_per_volt=np.ones_like(spectrum.pressure_per_volt))
    link = replace(link, end_hz=end)
    sampled = np.array([200.0, 204.0, 217.0, end - 10, end])
    level = 76 + 8 * np.log(sampled / 200) / np.log(end / 200)
    slope = 360 * (0.0026 if end == 250 else 0.002)
    measured = AcousticMeasurement(
        sampled, level, (30 - slope * sampled + 180) % 360 - 180
    )
    hz = np.geomspace(200.0, end, 5)
    result = splice(measured, REF, flat, hz, link).merged
    # Quarter points distinguish the raised cosine from a linear crossfade.
    q = (2 - np.sqrt(2.0)) / 4
    weights = np.array([0.0, q, 0.5, 1 - q, 1.0])
    np.testing.assert_allclose(
        np.frombuffer(result.level, np.float64),
        80 + weights * np.arange(-4, 5, 2),
        rtol=0,
        atol=1e-11,
    )
    phase = np.unwrap(np.frombuffer(result.phase, np.float64), period=360)
    np.testing.assert_allclose(phase, 30 * weights - slope * hz, rtol=0, atol=1e-10)


@pytest.mark.parametrize("principle", list(Principle))
@pytest.mark.parametrize(
    "step, gain, delay",
    [(1.0, 93.0, 0.0024), (10.0, -7.0, -0.00083), (25.0, 25.0, 0.0018)],
)
def test_narrow_and_wide_alignment(
    principle: Principle, step: float, gain: float, delay: float
) -> None:
    _, _, link, spectrum = setup(principle)
    # Known time origin and gain on a linear measurement grid. Test both
    # widths against the same complex model samples on the output grid.
    raw = spectrum.pressure_per_volt
    phase = np.rad2deg(np.unwrap(np.angle(raw)))
    levels = 20 * np.log10(abs(raw))
    f = np.arange(200.0, 401.0, step)
    angles = np.interp(f, spectrum.hz, phase) - 360 * delay * f
    m = AcousticMeasurement(
        f,
        np.interp(np.log(f), np.log(spectrum.hz), levels) + gain,
        (angles + 180) % 360 - 180,
    )
    low = (spectrum.hz >= 20) & (spectrum.hz <= 200)
    for end in (250.0, 350.0):
        x = np.r_[spectrum.hz[low], np.arange(201.0, end + 1)]
        out = splice(m, REF, spectrum, x, replace(link, end_hz=end)).merged
        db = np.frombuffer(out.level, np.float64)
        angle = np.frombuffer(out.phase, np.float64)
        n = int(np.sum(low))
        reconstructed = 10 ** ((db[:n] - gain) / 20) * np.exp(
            1j * np.deg2rad(angle[:n] + 360 * delay * x[:n])
        )
        np.testing.assert_allclose(reconstructed, raw[low], rtol=1e-12, atol=1e-14)
        # A fade between estimates of the same source must not introduce a notch.
        np.testing.assert_allclose(
            db[n:] - gain,
            np.interp(np.log(x[n:]), np.log(spectrum.hz), levels),
            rtol=0,
            atol=0.1,
        )
    if step == 25:
        sparse = AcousticMeasurement(f[::2], m.spl_db[::2], angles[::2])
        with pytest.raises(ValueError, match="three measured samples"):
            splice(sparse, REF, spectrum, x, link)
        splice(sparse, REF, spectrum, x, replace(link, end_hz=350))


@pytest.mark.parametrize("start,end", [(200.0, 350.0), (193.1, 317.25), (200.0, 250.0)])
def test_saved_limits_take_precedence(tmp_path: Path, start: float, end: float) -> None:
    s, uid, link, _ = setup()
    old = replace(link, start_hz=start, end_hz=end, enabled=False)
    s.set_extension(uid, old)
    path = tmp_path / "saved.lss"
    s.save(path)
    s.new_project()
    assert s.open_project(path)
    assert elements(s.project)[0].extension == old
    s.duplicate_version()
    assert elements(s.project)[0].extension == old


@pytest.mark.parametrize("principle", list(Principle))
@pytest.mark.parametrize("multiple", [False, True])
def test_comparison_against_two_full_circuits(
    principle: Principle, multiple: bool
) -> None:
    session, uid, link, _ = setup(principle)
    project = session.project
    d = project.drivers[0]
    m = d.definition.acoustic_measurements[0]
    assert m.phase_deg is not None
    f = m.frequency_hz
    # Draw the simulated reference from the known 93 dB, delayed fixture.
    # Give the measurement a distinct upper response outside the fit.
    clean = m.spl_db.copy()
    clean[f < 180] += 20
    measured = m.spl_db.copy()
    measured[f > 380] -= 6
    if multiple:
        link = replace(link, start_hz=215.3, end_hz=342.7)
        other = ProjectDriver(
            name="Second",
            definition=DriverDefinition(
                impedance_measurement=d.definition.impedance_measurement,
                acoustic_measurements=(
                    AcousticMeasurement(
                        [20, 20000], [81, 81], [15, 15], plane=H, angle_deg=0
                    ),
                ),
            ),
        )
        project = project.add_driver(other)
        version = project.active_version
        project = project.set_circuit(
            version.version_id,
            replace(
                version.circuit,
                components=(*version.circuit.components, element(other, A)),
            ),
        )
    from loudspeakerstudio.simulation.summation import AcousticTotal

    cases: list[AcousticTotal] = []
    for levels in (measured, clean, measured):
        recording = AcousticMeasurement(f, levels, m.phase_deg, plane=H, angle_deg=0)
        instance = ProjectSession(
            project.update_driver(
                replace(
                    d,
                    definition=replace(
                        d.definition, acoustic_measurements=(recording,)
                    ),
                    settings=replace(
                        d.settings,
                        level_adjustment_db=-2.3,
                        time_offset_s=0.0012,
                    ),
                )
            )
        )
        if multiple:
            instance.set_component_polarity(uid, Polarity.INVERTED)
        if len(cases) == 2:
            instance.set_extension(uid, link)
        result = instance.simulation.refresh(instance.project)
        assert result.acoustic and result.acoustic.total
        cases.append(result.acoustic.total)
    total = cases[2]
    for i, guide in enumerate(result.guides[uid]):
        assert guide
        start, end = link.start_hz, link.end_hz
        assert (guide.hz[0], guide.hz[-1]) == ((start / 2, end), (start, 2 * end))[i]
        assert np.all(np.diff(guide.hz) > 0)
        edge = 0 if i else -1
        assert guide.level_db[edge] == pytest.approx(
            np.interp(
                np.log(guide.hz[edge]), np.log(total.frequency_hz), total.level_db
            ),
            abs=1e-10,
        )
        ref = cases[i]
        indices = np.searchsorted(ref.frequency_hz, guide.hz[1:-1])
        np.testing.assert_array_equal(ref.frequency_hz[indices], guide.hz[1:-1])
        np.testing.assert_allclose(
            guide.level_db[1:-1], ref.level_db[indices], atol=0.002, rtol=0
        )
        assert np.max(abs(guide.level_db[1:-1] - total.level_db[indices])) > 1


def test_unsupported_distance_does_not_display_a_comparison() -> None:
    s, uid, link, _ = setup()
    s.set_extension(uid, link)
    d = s.project.drivers[0]
    p = s.project.set_driver_settings(
        d.driver_id, replace(d.settings, target_distance_m=1.5)
    )
    result = s.simulation.refresh(p)
    assert not result.guides and result.acoustic and result.acoustic.total is None
