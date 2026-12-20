"""Cross-process transfer of real imports and independent complex references."""

import json
import os
import shutil
import subprocess
import sys
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
import pytest

from loudspeakerstudio import models as m
from loudspeakerstudio.application.measurement_import import ImportPlan
from loudspeakerstudio.application.measurement_target import Group
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import AcousticReference, Confirmation
from loudspeakerstudio.dev_crossover import validation_project

H, V = m.MeasurementPlane.HORIZONTAL, m.MeasurementPlane.VERTICAL
DIRECTIONS = ((H, 0), (H, 30), (V, 30))


def imported(folder: Path, schema: int) -> ProjectSession:
    s = ProjectSession(
        validation_project(
            [
                "--low-dcr",
                "0.35",
                "--low-esr",
                "0.08",
                "--high-dcr",
                "0.21",
                "--high-esr",
                "0.13",
            ]
        )
    )
    for i, d in enumerate(s.project.drivers):
        s.edit_driver_field(d.driver_id, "fs_hz", str(45 + i * 500))
        s.edit_driver_field(d.driver_id, "level_adjustment_db", str(-i))
        for group, angle, magnitude, phase in (
            (Group.HORIZONTAL, 0, 80 + i, 15 * i),
            (Group.HORIZONTAL, 30, 78 + i, 15 * i - 12),
            (Group.VERTICAL, 30, 74 + i, 15 * i + 30),
            (Group.IMPEDANCE, 0, 6 + i, 12 - 20 * i),
        ):
            suffix = "zma" if group is Group.IMPEDANCE else "frd"
            file = folder / f"測定 & {i} {group.value}_{angle}.{suffix}"
            file.write_bytes(
                f"20 {magnitude} {phase}\r\n20000 {magnitude} {phase}".encode()
            )
            s.import_measurements(
                ImportPlan(s.measurement_target(d.driver_id), group, [file])
            )
    # Exercise the original schema 3/4 transfer paths with real imported bytes.
    if schema < 5:
        s = ProjectSession(
            replace(
                s.project,
                drivers=[
                    replace(d, settings=replace(d.settings, horizontal_symmetry=None))
                    for d in s.project.drivers
                ],
            )
        )
    s.simulation.refresh(s.project)
    s.simulation.declare(
        [r for d in s.project.drivers for r in d.definition.acoustic_measurements],
        AcousticReference(
            calibration="absolute", voltage_rms_v=2.83, phase_mode="wrapped"
        ),
    )
    s.simulation.confirm(s.project, Confirmation(compatible=True))
    s.duplicate_version()
    # Both versions share the woofer. The second uses its own tweeter settings.
    copy = s.duplicate_driver(s.project.drivers[1].driver_id)
    high = next(
        c for c in s.project.active_version.circuit.components if c.reference == "HF"
    )
    s.assign_driver(high.component_id, copy)
    s.edit_driver_field(copy, "fs_hz", "570")
    for part in s.project.active_version.circuit.components:
        if isinstance(part, (m.Inductor, m.Capacitor)):
            s.edit_component(part.component_id, "tolerance_percent", "5")
            if schema == 4 and part.reference in ("L1", "C1"):
                s.set_component_state(
                    part.component_id,
                    m.ComponentState.BYPASSED
                    if part.reference == "L1"
                    else m.ComponentState.OPEN_CIRCUIT,
                )
    return s


@pytest.mark.parametrize("schema", [3, 4, 5])
def test_lossy_filter_with_measured_phase(tmp_path: Path, schema: int) -> None:
    """Independent series/shunt branch reduction, including a direct woofer."""
    s = imported(tmp_path, schema)
    s.simulation.direction = (H, 0)
    result = s.simulation.refresh(s.project)
    e, a = result.electrical, result.acoustic
    assert e and a and a.total and a.total.absolute
    jw = 2j * np.pi * e.frequency_hz
    woofer = 6 * np.exp(1j * np.deg2rad(12))
    tweeter = 7 * np.exp(-1j * np.deg2rad(8))
    low = 1 / (1 / woofer + 1 / (0.08 + 1 / (jw * 10e-6)))
    low_branch = 0.35 + jw * 1e-3 + low
    high = 1 / (1 / tweeter + 1 / (0.21 + jw * 0.33e-3))
    high_branch = 0.13 + 1 / (jw * 6.8e-6) + high
    if schema == 4:
        low_branch = low = woofer
    ratios = {"LF": low / low_branch, "HF": high / high_branch}
    # Use the network regression's complex relative bound, no magnitude floor.
    np.testing.assert_allclose(
        e.input_impedance_ohm,
        1 / (1 / low_branch + 1 / high_branch),
        rtol=2e-12,
        atol=0,
    )
    for p in s.project.active_version.circuit.components:
        if isinstance(p, m.DriverElement):
            np.testing.assert_allclose(
                e.drivers[p.component_id].transfer,
                ratios[p.reference],
                rtol=2e-12,
                atol=0,
            )
    # Both recordings are 80 dB after gain, i.e. 0.2 Pa at 2.83 V.
    expected = 0.2 * (ratios["LF"] + np.exp(1j * np.pi / 12) * ratios["HF"])
    np.testing.assert_allclose(a.total.values, expected, rtol=2e-12, atol=0)


def fingerprint(s: ProjectSession) -> str:
    digest = sha256()
    for d in s.project.drivers:
        info = d.definition
        assert info.impedance_measurement and len(info.acoustic_measurements) == 3
        digest.update(repr((d.driver_id, d.settings, info.thiele_small)).encode())
        for record in (*info.acoustic_measurements, info.impedance_measurement):
            assert isinstance(record, (m.AcousticMeasurement, m.ImpedanceMeasurement))
            meta = record.metadata
            assert meta and meta.origin and record.phase_deg is not None
            digest.update(repr(meta).encode())
            digest.update(meta.origin.content)
            digest.update(record.frequency_hz.tobytes())
            digest.update(record.phase_deg.tobytes())
            values = (
                record.spl_db
                if isinstance(record, m.AcousticMeasurement)
                else record.magnitude_ohm
            )
            digest.update(values.tobytes())
    for version in s.project.crossover_versions.versions:
        p = s.project.activate_version(version.version_id)
        digest.update(repr((p.project_id, version)).encode())
        assert s.simulation.confirmation(p).compatible
        for direction in DIRECTIONS:
            s.simulation.direction = direction
            r = s.simulation.refresh(p)
            assert (
                r.electrical
                and r.acoustic
                and r.acoustic.total
                and r.acoustic.total.absolute
            )
            digest.update(r.electrical.frequency_hz.tobytes())
            digest.update(r.electrical.input_impedance_ohm.tobytes())
            digest.update(r.acoustic.total.values.tobytes())
            for key, transfer in r.electrical.drivers.items():
                digest.update(transfer.transfer.tobytes())
                digest.update(r.acoustic.individuals[key].values.tobytes())
    return digest.hexdigest()


def receive(path: Path, edit: bool) -> list[str]:
    s = ProjectSession()
    assert s.open_project(path)
    original = fingerprint(s)
    if not edit:
        return [original]
    cap = next(
        c for c in s.project.active_version.circuit.components if c.reference == "C2"
    )
    before = s.simulation.current.acoustic
    assert before and before.total
    s.edit_component(cap.component_id, "capacitance_f", "8.2")
    updated = fingerprint(s)
    after = s.simulation.current.acoustic
    assert (
        after
        and after.total
        and not np.array_equal(before.total.values, after.total.values)
    )
    s.save(path.with_name("Revised.lss"))
    return [original, updated]


@pytest.mark.parametrize("schema", [3, 4, 5])
def test_single_file_transfer(tmp_path: Path, schema: int) -> None:
    receiver = tmp_path / "Empfänger 空 #1"
    receiver.mkdir()
    copy = receiver / "Weiche & Ü.lss"
    with TemporaryDirectory(dir=tmp_path, prefix="synthetic-source-") as directory:
        folder = Path(directory)
        s = imported(folder, schema)
        reference = fingerprint(s)
        original = folder / "original.lss"
        s.save(original)
        shutil.copyfile(original, copy)
    assert not folder.exists() and list(receiver.iterdir()) == [copy]
    with ZipFile(copy) as archive:
        assert json.loads(archive.read("manifest.json"))["schema"] == schema
        assert len([n for n in archive.namelist() if n.startswith("sources/")]) == 8
        assert all(
            "\\" not in n and folder.name.encode() not in archive.read(n)
            for n in archive.namelist()
        )
    for i, project in enumerate((copy, receiver / "Revised.lss")):
        home = tmp_path / f"user{i}"
        home.mkdir()
        result = subprocess.run(
            [sys.executable, "-I", str(Path(__file__).resolve()), project.name, str(i)],
            env={
                **os.environ,
                **dict.fromkeys(
                    (
                        "HOME",
                        "USERPROFILE",
                        "APPDATA",
                        "LOCALAPPDATA",
                        "XDG_CONFIG_HOME",
                    ),
                    str(home),
                ),
            },
            cwd=receiver,
            capture_output=True,
            text=True,
            timeout=45,
        )
        assert result.returncode == 0, result.stderr
        values = json.loads(result.stdout)
        assert values[0] == reference
        if not i:
            reference = values[1]


if __name__ == "__main__":
    print(json.dumps(receive(Path(sys.argv[1]), sys.argv[2] == "0")))
