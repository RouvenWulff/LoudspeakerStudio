"""Physical directions, shared evidence and analytical crossover controls."""

from dataclasses import replace
from math import inf, log10, nextafter
from pathlib import Path

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal
from pytestqt.qtbot import QtBot
from test_live_spatial import AX, H, V, sample, system

from loudspeakerstudio.application.bom import bill
from loudspeakerstudio.application.live import Request
from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import WorkspaceSimulation
from loudspeakerstudio.application.sonogram import directional_field
from loudspeakerstudio.application.spatial import SpatialSettings
from loudspeakerstudio.io import (
    BatchImportError,
    ImportSettings,
    MeasurementImportError,
    MeasurementSource,
    import_batch,
    import_measurement,
    preview_batch,
)
from loudspeakerstudio.models import (
    AcousticMeasurement,
    ImpedanceMeasurement,
    MeasurementPlane,
    Polarity,
    Project,
)
from loudspeakerstudio.models.specifications import MeasurementDetails, Setup
from loudspeakerstudio.simulation import AcousticReference, ReferenceGroup
from loudspeakerstudio.simulation.coil_resistance import CURVES
from loudspeakerstudio.simulation.sonogram import _at
from loudspeakerstudio.simulation.spatial import (
    Direction,
    DirectionalResponse,
    SpatialReference,
)
from loudspeakerstudio.ui.bom_pdf import print_table
from loudspeakerstudio.ui.results import feedback


@pytest.mark.parametrize("plane", [H, V])
@pytest.mark.parametrize(("a", "b"), [(0, 360), (-10, 350), (180, -180)])
@pytest.mark.parametrize("same", [True, False])
def test_aliases(plane: MeasurementPlane, a: int, b: int, same: bool) -> None:
    key = Direction(plane, a).key
    for first, second in ((a, b), (b, a)):
        rows = [
            sample(Direction(plane, x), 80 if x == a or same else 72)
            for x in (first, second)
        ]
        rows.append(sample(Direction(plane, 10), 75))
        if a:
            rows.append(sample(Direction(plane, 0), 85))
        p = system(rows)
        model = WorkspaceSimulation()
        for prepared in (None, model.angular_results(p)):
            snap, sweep = Request(model, p, SpatialSettings(), prepared).calculate()
            field = directional_field(plane, sweep, snap)
            assert (snap.directions[key].spectrum is not None) == same
            assert (key[1] in field.rows) == same
            if same:
                assert_array_equal(field.rows[key[1]].level_db, 80)
            elif not a:
                assert field.read(1000, 10, normalized=True, interpolate=False) is None
                assert "direction" in feedback(model.current).lower()


@pytest.mark.parametrize(("a", "b"), [(0, 360), (-10, 350), (180, -180)])
def test_complementary_directions(a: int, b: int) -> None:
    p = system([sample(Direction(H, a))], [sample(Direction(H, b))])
    model = WorkspaceSimulation()
    r = model.angular(p, (H, a)).acoustic
    assert r and r.total
    assert_allclose(r.total.level_db, 20 * log10(2), atol=1e-12, rtol=0)


def test_conflicting_import(tmp_path: Path) -> None:
    paths = [tmp_path / f"case_{x}.frd" for x in (350, -10)]
    for i, path in enumerate(paths):
        path.write_text(f"20 80 0\n20000 {80 + i} 0", encoding="ascii")
    for items in (paths, paths[::-1]):
        with pytest.raises(BatchImportError):
            import_batch(preview_batch(items, plane=H))
    paths[1].write_bytes(paths[0].read_bytes())
    assert len(import_batch(preview_batch(paths, plane=H)).measurements) == 2


def dataset(p: Project, index: int, details: MeasurementDetails) -> Project:
    d = p.drivers[index]
    spec = replace(d.definition.specifications, horizontal=details)
    return p.update_driver(
        replace(d, definition=replace(d.definition, specifications=spec))
    )


@pytest.mark.parametrize(
    "case", ["record", "dataset", "mixed", "conflict", "setup", "axis"]
)
def test_reference_mismatch_and_cache(case: str) -> None:
    model = WorkspaceSimulation()
    p = system(
        [sample(AX, distance=None if case == "dataset" else 1)],
        [sample(AX, -20 * log10(2), distance=2 if case == "record" else None)],
    )
    if case == "dataset":
        p = dataset(p, 0, MeasurementDetails(distance_m=1))
    if case in {"setup", "axis"}:
        p = dataset(p, 0, MeasurementDetails(setup=Setup.FREE, axis="A"))
    baseline = model.refresh(p)
    before = model.spatial(p)
    if case != "record":
        assert baseline.acoustic and baseline.acoustic.total
        assert_allclose(
            baseline.acoustic.total.level_db, 20 * log10(1.5), rtol=0, atol=1e-12
        )
        assert before.directions[AX.key].spectrum
        d = {
            "axis": MeasurementDetails(axis="B"),
            "setup": MeasurementDetails(setup=Setup.ENCLOSURE),
        }.get(case, MeasurementDetails(distance_m=2))
        p = dataset(p, 0 if case == "conflict" else 1, d)
    r = model.refresh(p)
    assert r.electrical and r.acoustic and not r.acoustic.total
    assert len(r.acoustic.individuals) == 2
    assert feedback(r)
    assert model.spatial(p).directions[AX.key].spectrum is None


def delayed(
    n: int, header: str = "", wrapped: bool = False, delay: float = 1 / 343.2
) -> AcousticMeasurement:
    hz = np.geomspace(20, 20000, 1 + round(n * np.log2(1000)))
    phase = -360 * hz * delay
    if wrapped:
        phase = (phase + 180) % 360 - 180
    data = header + "".join(
        f"{h:.17g} 80 {p:.17g}\n" for h, p in zip(hz, phase, strict=True)
    )
    m = import_measurement(
        MeasurementSource("a.frd", data.encode()), ImportSettings(angle_deg=0, plane=H)
    ).measurement
    assert isinstance(m, AcousticMeasurement)
    assert_array_equal(m.phase_deg, phase)
    return m


@pytest.mark.parametrize("wrapped", [True, False])
def test_short_arc_warning_preserves_old_data(wrapped: bool) -> None:
    a, b = delayed(24, wrapped=wrapped), delayed(48, wrapped=wrapped)
    p = system([a], [b])
    model = WorkspaceSimulation()
    r = model.refresh(p)
    assert r.acoustic and r.acoustic.total
    delta = 80 + 20 * log10(2) - r.acoustic.total.level_db
    assert np.count_nonzero(delta > 3) == 76
    assert max(delta) == pytest.approx(12.40002143169, abs=1e-9, rel=0)
    assert "phase" in feedback(r).lower()
    if not wrapped:
        model.declare([a, b], AcousticReference(phase_mode="unwrapped"))
        r = model.refresh(p)
        assert r.acoustic and r.acoustic.total and not feedback(r)
        assert_allclose(
            r.acoustic.total.level_db, 80 + 20 * log10(2), atol=1e-12, rtol=0
        )


@pytest.mark.parametrize("inverted", [False, True])
def test_explicit_multiturn_phase(inverted: bool) -> None:
    header = "* Phase: unwrapped\n"
    p = system([delayed(24, header)], [delayed(48, header)])
    if inverted:
        p = p.set_polarity(
            p.active_version.version_id, p.drivers[1].driver_id, Polarity.INVERTED
        )
    r = WorkspaceSimulation().refresh(p)
    assert r.acoustic and r.acoustic.total
    total = r.acoustic.total
    expected = (0 if inverted else 2e4) * np.exp(
        -2j * np.pi * total.frequency_hz / 343.2
    )
    assert_allclose(total.values, expected, rtol=0, atol=5e-9)


@pytest.mark.parametrize(
    "declaration",
    [
        "Phase units: radians",
        "Phase in cycles",
        "Phase in turns",
        "Phase angle in turns",
        "Phase angle units: turns",
        "Phase angle units: radians",
        "SPL units: Pa",
        "Frequency units: kilohertz",
        "Phase: wrapped\n# Phase: unwrapped",
        "Phase units = cycles",
        "SPL unit: pascal",
        "Phase mode: contradictory",
    ],
)
def test_invalid_declarations(declaration: str) -> None:
    source = MeasurementSource(
        "a.frd", f"* {declaration}\nHz SPL deg\n20 1 0.5".encode()
    )
    with pytest.raises(MeasurementImportError):
        import_measurement(source)


@pytest.mark.parametrize(
    ("phase", "warn"), [(180, True), (179, True), (90, False), (-90, False), (0, False)]
)
def test_load_quality(phase: float, warn: bool) -> None:
    p = system([sample(AX)], [sample(AX)])
    load = ImpedanceMeasurement([20, 20000], [8, 8], [phase, phase])
    for d in p.drivers:
        p = p.update_driver(
            replace(d, definition=replace(d.definition, impedance_measurement=load))
        )
    r = WorkspaceSimulation().refresh(p)
    assert r.electrical and r.acoustic and r.acoustic.total
    assert_allclose(r.electrical.impedance_magnitude_ohm, 4, rtol=1e-13, atol=0)
    assert ("Hz" in feedback(r)) == warn
    assert_array_equal(load.phase_deg, phase)


def test_dcr_purchase_origin() -> None:
    s = ProjectSession()
    for i in range(2):
        uid = s.place_symbol(Tool.L, (10, 6 + i * 7))
        s.edit_component(uid, "coil_type", "Air Core")
        s.edit_component(uid, "wire_um", "1000")
        s.edit_component(uid, "inductance_h", "100")
        if i:
            s.edit_component(uid, "dcr_link", "manual")
            s.edit_component(uid, "dcr_ohm", "7.84")
    order = bill(s.project)
    assert len(order.lines) == 1 and order.lines[0].spec.dcr == 7.84
    assert order.lines[0].estimates == ("L1",)
    assert "1 of 2" in order.lines[0].description(False)[1]
    for table in (order.table(), print_table(order, frozenset(), ".")):
        assert any("extrapolated" in text.lower() and "L1" in text for text in table[1])
    assert b"extrapolated" in order.csv_bytes().lower()


@pytest.mark.parametrize("base", [20.0, 1000.0, 20000.0])
def test_adjacent_knots(base: float) -> None:
    hz = np.array([base, nextafter(base, inf)])
    ref = SpatialReference(ReferenceGroup("test", "known"), False)
    response = DirectionalResponse(AX, ref, hz, [0, 3])
    with np.errstate(all="raise"):
        assert_array_equal(_at(response, hz[:1]), [0])
        assert_array_equal(_at(response, hz), [0, 3])


def test_extreme_coils() -> None:
    with np.errstate(all="raise"):
        for curve in CURVES.values():
            for value in (np.finfo(float).max, np.finfo(float).smallest_subnormal):
                assert curve.resistance(float(value)) == curve.resistance(
                    np.float64(value)
                )
            for bad in (0, -1, np.nan, np.inf, -np.inf):
                assert curve.resistance(np.float64(bad)) is None


@pytest.mark.parametrize(
    ("tab", "name", "data", "hint"),
    [
        (0, "angle_0.frd", b"20 80 -36\n220 80 -396\n420 80 -756", "Phase"),
        (2, "load.zma", b"20 8 179\n20000 8 180", "Negative resistance"),
    ],
)
def test_precommit_warning(
    qtbot: QtBot, tmp_path: Path, tab: int, name: str, data: bytes, hint: str
) -> None:
    from PySide6.QtWidgets import QWidget

    from loudspeakerstudio.application.measurement_import import ImportPlan
    from loudspeakerstudio.application.measurement_target import Group
    from loudspeakerstudio.models import DriverDefinition, ProjectDriver
    from loudspeakerstudio.ui.appearance import LIGHT
    from loudspeakerstudio.ui.measurement_dialog import (
        MeasurementDialog,
        ReviewRequired,
        import_checked,
    )

    d = ProjectDriver(name="Test", definition=DriverDefinition())
    p = Project(drivers=[d])
    s = ProjectSession(p)
    path = tmp_path / name
    path.write_bytes(data)
    parent = QWidget()
    qtbot.addWidget(parent)
    plan = ImportPlan(
        s.measurement_target(d.driver_id),
        Group.HORIZONTAL if tab == 0 else Group.IMPEDANCE,
        [path],
    )
    with pytest.raises(ReviewRequired, match=hint):
        import_checked(parent, plan, s, lambda: True)
    assert s.project is p and not s.modified
    dialog = MeasurementDialog(parent, LIGHT, plan, s, lambda: True)
    dialog.show()
    assert hint in dialog.info.toPlainText()
    dialog.submit.click()
    assert s.modified and not dialog.isVisible()
    s.undo()
    assert not s.modified and s.project is p


@pytest.mark.parametrize(("a", "b"), [(0, 360), (-10, 350), (180, -180)])
@pytest.mark.parametrize("plane", [H, V])
def test_physical_record_index(a: int, b: int, plane: MeasurementPlane) -> None:
    from loudspeakerstudio.models.measurement_evidence import indexed

    key = ("axis" if a in (0, 180) else plane.name, a)
    for conflict in (False, True):
        records = [
            sample(Direction(plane, x), 73 if x == b and conflict else 80)
            for x in (a, b)
        ]
        for order in (records, records[::-1]):
            accepted, disputed = indexed(order)
            if conflict:
                assert not accepted and disputed == {key}
            else:
                assert not disputed and set(accepted) == {key}


def test_warning_controls() -> None:
    from loudspeakerstudio.application.measurement_warnings import (
        load_warning,
        phase_warning,
    )

    assert phase_warning(delayed(24, wrapped=True))
    assert not phase_warning(delayed(96))
    assert not phase_warning(delayed(192, wrapped=True))
    assert phase_warning(delayed(24, "* Phase: minimum\n"))
    assert not phase_warning(delayed(24, "* Phase: unwrapped\n"))
    assert not load_warning(ImpedanceMeasurement([100], [8], [nextafter(90, inf)]))


@pytest.mark.parametrize("delay", [0.005, -0.003, 0.0])
def test_phase_evidence_persistence(tmp_path: Path, delay: float) -> None:
    from loudspeakerstudio.application.project_files import load_project, save_project

    p = system(
        [delayed(24, "* Phase mode: unwrapped\n", delay=delay)],
        [delayed(48, "* Phase: unwrapped\n", delay=0)],
    )
    file = tmp_path / "phase.lss"
    save_project(file, p)
    q, ws = load_project(file)
    result = ws.refresh(q)
    assert result.acoustic and result.acoustic.total
    total = result.acoustic.total
    expected = 1e4 * (1 + np.exp(-2j * np.pi * total.frequency_hz * delay))
    assert_allclose(total.values, expected, rtol=0, atol=5e-9)
    for loaded, original in zip(q.drivers, p.drivers, strict=True):
        m = loaded.definition.acoustic_measurements[0]
        raw = original.definition.acoustic_measurements[0]
        assert m.metadata == raw.metadata and m.metadata and m.metadata.origin
        assert_array_equal(m.phase_deg, raw.phase_deg)


def test_common_normalization() -> None:
    from loudspeakerstudio.models import MeasurementMetadata

    def source(distance: float, declared: float) -> AcousticMeasurement:
        header = f"* Level and timing reference: {declared} m\n* Phase units: degrees\n"
        data = MeasurementSource("a.frd", (header + "20 80 0\n20000 80 0").encode())
        m = import_measurement(
            data,
            ImportSettings(
                metadata=MeasurementMetadata(distance_m=distance), angle_deg=0, plane=H
            ),
        ).measurement
        assert (
            isinstance(m, AcousticMeasurement)
            and m.metadata
            and m.metadata.distance_m == distance
        )
        return m

    ws = WorkspaceSimulation()
    a = source(1, 1)
    p = system([a], [source(2, 1)])
    total = ws.refresh(p).acoustic
    assert total and total.total
    assert_allclose(total.total.level_db, 80 + 20 * log10(2), rtol=0, atol=1e-12)
    assert ws.spatial(p).directions[AX.key].spectrum is not None
    p = system([a], [source(1, 2)])
    total = ws.refresh(p).acoustic
    assert total and not total.total
    assert ws.spatial(p).directions[AX.key].spectrum is None


def test_collision_interior() -> None:
    lo = 1000.0
    mid = nextafter(lo, inf)
    hi = nextafter(mid, inf)
    ref = SpatialReference(ReferenceGroup("test", "known"), False)
    response = DirectionalResponse(AX, ref, [lo, hi], [0, 20])
    with np.errstate(all="raise"):
        assert_allclose(_at(response, np.array([mid])), [10], atol=1e-13, rtol=0)
        assert_array_equal(_at(response, np.array([hi, lo])), [20, 0])


@pytest.mark.parametrize("mh", [0.016, 1.0, 34.0])
def test_dcr_interpolation_no_extrapolation(mh: float) -> None:
    s = ProjectSession()
    uid = s.place_symbol(Tool.L, (10, 6))
    s.edit_component(uid, "coil_type", "Air Core")
    s.edit_component(uid, "wire_um", "1000")
    s.edit_component(uid, "inductance_h", str(mh))
    assert b"extrapolated" not in bill(s.project).csv_bytes().lower()


@pytest.mark.parametrize(("raw", "angle"), [(360, 0), (350, -10), (-180, 180)])
def test_raw_confirmation_preserved_not_extended(
    raw: int, angle: int, tmp_path: Path
) -> None:
    from test_acoustic import A, element, project_for

    from loudspeakerstudio.application.simulation import Confirmation, scope

    d = system([sample(Direction(H, raw))]).drivers[0]
    p = project_for([d], [replace(element(d, A), reference=f"D{i}") for i in range(2)])
    s = ProjectSession(p)
    choice = Confirmation(repeated=True)
    s.simulation.set_decision(p, (H, raw), choice)
    file = tmp_path / "legacy.lss"
    s.save(file)
    s = ProjectSession()
    assert s.open_project(file)
    p = s.project
    ws = s.simulation
    assert ws.context_choices == {scope(p, (H, raw)): choice}
    assert not scope(p, (H, raw + 720)).recordings
    r = ws.angular(p, (H, angle)).acoustic
    assert r and not r.total
    ws.set_decision(p, (H, angle), choice)
    r = ws.angular(p, (H, angle)).acoustic
    assert r and r.total
    assert_allclose(r.total.level_db, 20 * log10(2), atol=1e-12, rtol=0)
    assert p.drivers[0].definition.acoustic_measurements[0].angle_deg == raw


@pytest.mark.parametrize("plane", [H, V])
@pytest.mark.parametrize("count", [11, 12])
def test_reference_and_live_sweeps(plane: MeasurementPlane, count: int) -> None:
    from loudspeakerstudio.application.editing import State
    from loudspeakerstudio.application.simulation import direction_counts
    from loudspeakerstudio.application.spatial import SpatialCache
    from loudspeakerstudio.simulation.sonogram import Difference
    from loudspeakerstudio.ui.comparison import Demand, calculate
    from loudspeakerstudio.ui.diagram_layout import Kind

    series = [(0, 85), (350, 64), (-10, 80), (10, 77)] + [
        (30 + 10 * i, 70) for i in range(count - 4)
    ]
    p = system([sample(Direction(plane, x), level) for x, level in series])
    assert direction_counts(p)[plane, -10] == 1
    w = WorkspaceSimulation(p.project_id)
    w.refresh(p)
    planes = frozenset({plane})
    settings = SpatialSettings()
    pre = w.angular_results(p, planes=planes) if count == 11 else None
    snap, sweep = Request(
        w.detached(SpatialCache()), p, settings, pre, planes
    ).calculate()
    kind, son = (
        (Kind.HORIZONTAL, Kind.HORIZONTAL_SONOGRAM)
        if plane == H
        else (Kind.VERTICAL, Kind.VERTICAL_SONOGRAM)
    )
    ref = calculate(
        State.read(p, w),
        Demand(frozenset([kind, son]), settings, None, "On Axis", (-10.0, 0.0, 10.0)),
    )
    current = directional_field(plane, sweep, snap)
    delta = Difference(current, ref.fields[plane])
    for normalized in (True, False):
        assert delta.read(1200, -10, normalized=normalized, interpolate=True) is None
        for x in (0, 10):
            val = delta.read(1200, x, normalized=normalized, interpolate=False)
            assert val and val[0] == 0
    assert not any(c.angle == -10 for c in ref.curves[kind])


def test_mirror_conflict_is_local_to_radiator() -> None:
    from loudspeakerstudio.models import HorizontalSymmetry

    conflict = [
        sample(Direction(H, x), level) for x, level in [(10, 81), (-10, 79), (350, 83)]
    ]
    p = system(conflict, [sample(Direction(H, -10), 81)])
    for d in p.drivers:
        p = p.update_driver(
            replace(
                d,
                settings=replace(
                    d.settings, horizontal_symmetry=HorizontalSymmetry.ENABLED
                ),
            )
        )
    snap = WorkspaceSimulation().spatial(p)
    assert snap.directions[Direction(H, -10).key].spectrum is None
    valid = snap.directions[Direction(H, 10).key].spectrum
    assert valid
    assert_allclose(valid.level_db, 81 + 20 * log10(2), rtol=0, atol=1e-12)


def test_disputed_only_angle_explains_gap() -> None:
    p = system(
        [sample(AX), sample(Direction(H, -10), 70), sample(Direction(H, 350), 71)]
    )
    w = WorkspaceSimulation()
    snap, sweep = Request(w, p, SpatialSettings(horizontal=True), None).calculate()
    with pytest.raises(ValueError, match="Conflicting angles"):
        directional_field(H, sweep, snap)


def test_different_references_across_angles() -> None:
    p = system([sample(AX, distance=1), sample(Direction(H, 10), distance=2)])
    w = WorkspaceSimulation()
    snap, sweep = Request(w, p, SpatialSettings(), None).calculate()
    for x in (0, 10):
        assert snap.directions[Direction(H, x).key].spectrum
    mid = Direction(H, 5).key
    assert not snap.directions[mid].spectrum
    assert not w.spatial(p, driver_phase="shortest_arc").directions[mid].spectrum
    with pytest.raises(ValueError, match="distances"):
        directional_field(H, sweep, snap)


@pytest.mark.parametrize(
    ("a", "b"),
    [(0.0, 360.0), (-0.1, 359.9), (-10.1, 349.9), (-10.0, 350.0), (180.0, -180.0)],
)
def test_exact_alias_conflict_in_low_level_query(a: float, b: float) -> None:
    from loudspeakerstudio.models.measurement_evidence import canonical
    from loudspeakerstudio.simulation.summation import coherent_sum

    assert canonical(a) == canonical(b)
    assert canonical(nextafter(a, inf)) != canonical(b)
    assert canonical(nextafter(b, inf)) != canonical(a)
    for first, second in ((a, b), (b, a)):
        rows = [sample(Direction(H, first), 80), sample(Direction(H, second), 60)]
        p = system(rows)
        model = WorkspaceSimulation()
        r = model.angular(p, (H, first))
        assert r.electrical and r.acoustic and not r.acoustic.total
        refs = {m: model._references({p.drivers[0].driver_id: m})[m] for m in rows}
        direct = coherent_sum(
            p, p.active_version.version_id, r.electrical, H, first, refs
        )
        assert not direct.total
        assert any(d.code == "ambiguous_direction" for d in direct.diagnostics)


@pytest.mark.parametrize("levels", [(0.0, -inf), (-inf, 0.0)])
def test_adjacent_to_null_never_snaps_to_finite_endpoint(
    levels: tuple[float, float],
) -> None:
    ref = SpatialReference(ReferenceGroup("test", "known"), False)
    response = DirectionalResponse(AX, ref, [500, 1000], levels)
    q = np.array([nextafter(500, inf), nextafter(1000, 0)])
    with np.errstate(all="raise"):
        assert np.isnan(_at(response, q)).all()
        assert_array_equal(_at(response, np.array([1000.0, 500.0])), levels[::-1])


def test_flat_contour_before_null() -> None:
    ref = SpatialReference(ReferenceGroup("test", "known"), False)
    response = DirectionalResponse(AX, ref, [50, 500, 1000], [-12, -12, -inf])
    hz = np.geomspace(50, 500, 101)
    assert_array_equal(_at(response, hz), np.full(hz.shape, -12.0))
    assert np.isnan(_at(response, np.array([nextafter(500, inf)]))).all()


@pytest.mark.parametrize("reverse", [True, False])
def test_shared_axis_conflict_and_local_declaration(reverse: bool) -> None:
    h = sample(Direction(H, 0), 80)
    v = sample(Direction(V, 0), 82)
    other = sample(Direction(H, 15), 77)
    ws = WorkspaceSimulation()
    p = system([v, h, other] if reverse else [h, v, other])
    sweep = ws.angular_results(p)
    for plane in (H, V):
        conflict = sweep[plane, 0].acoustic
        assert conflict and conflict.total is None
    valid = sweep[H, 15].acoustic
    assert valid and valid.total
    assert_array_equal(valid.total.level_db, 77)

    v = sample(Direction(V, 0), 80)
    p = system([v, h, other] if reverse else [h, v, other])
    sweep = ws.angular_results(p)
    valid = sweep[H, 0].acoustic
    assert valid and valid.total
    ws.declare([v], AcousticReference(voltage_rms_v=2))
    changed = ws.angular_results(p)
    conflict = changed[H, 0].acoustic
    assert conflict and conflict.total is None
    ws.declare([h], AcousticReference(voltage_rms_v=2))
    restored = ws.angular_results(p)[H, 0].acoustic
    assert restored and restored.total
