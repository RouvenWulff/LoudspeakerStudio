"""Run all pytest nodes in two fresh processes and attest their exact union."""

import json
import math
import os
import platform
import subprocess
import sys
import time
import tomllib
from importlib.metadata import version
from pathlib import Path
from typing import Any

import pytest

from .package import LOCK, require

ROOT = Path(__file__).resolve().parents[2]
SKIPS = {
    "tests/test_circuits.py::test_extended_precision_cannot_hide_underflow",
    "tests/test_circuits.py::test_conversion_overflow_is_rejected",
    "tests/test_drivers.py::test_extended_range_is_checked_at_storage_precision",
    "tests/test_drivers.py::test_underflow_cannot_turn_a_nonzero_parameter_into_an_explicit_zero",
    "tests/test_measurements.py::test_distinct_frequencies_must_remain_distinct_in_float64[AcousticMeasurement]",
    "tests/test_measurements.py::test_distinct_frequencies_must_remain_distinct_in_float64[ImpedanceMeasurement]",
    "tests/test_measurements.py::test_finite_input_overflow_is_rejected",
    "tests/test_measurements.py::test_positive_quantities_must_remain_positive_in_float64",
}
MACHINES = {
    "intel": ("Darwin", "x86_64"),
    "arm": ("Darwin", "arm64"),
    "windows": ("Windows", "AMD64"),
}
type Record = dict[str, Any]


def pins(lane: str) -> dict[str, str]:
    groups = tomllib.loads((ROOT / "pyproject.toml").read_text())["dependency-groups"]

    def collect(group: str) -> dict[str, str]:
        result = {}
        for dep in groups[group]:
            if isinstance(dep, str):
                key, value = dep.split("==")
                result[key] = value
            else:
                result.update(collect(dep["include-group"]))
        return result

    return collect("dev" if lane == "windows" else "macos-dev")


class Batch:
    """Capture collection before deselection and require a completed test call."""

    def __init__(self, number: int):
        self.number = number
        self.nodes: list[str] = []
        self.passed: list[str] = []
        self.skipped: list[str] = []

    @pytest.hookimpl(trylast=True)
    def pytest_collection_modifyitems(
        self, config: pytest.Config, items: list[pytest.Item]
    ) -> None:
        self.nodes = [item.nodeid for item in items]
        other = [item for i, item in enumerate(items) if i % 2 != self.number]
        config.hook.pytest_deselected(items=other)
        items[:] = items[self.number :: 2]

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        if report.skipped:
            require("longdouble" in str(report.longrepr), "Unexpected skip")
            self.skipped.append(report.nodeid)
        elif report.when == "call" and report.passed:
            self.passed.append(report.nodeid)


def check(record: Record, revision: str, lane: str) -> set[str]:
    """Fail on omitted, duplicated, misrouted or silently skipped cases."""
    require(
        record["revision"] == revision
        and record["lane"] == lane
        and tuple(record["platform"]) == MACHINES[lane]
        and record["python"] == LOCK["python"]
        and record["packages"] == pins(lane),
        "Unexpected test configuration",
    )
    batches = record["batches"]
    require(len(batches) == 2, "Missing test batch")
    nodes = batches[0]["nodes"]
    require(
        len(set(nodes)) == len(nodes) and len(nodes) >= 4404, "Incomplete collection"
    )
    for number, batch in enumerate(batches):
        require(
            batch["nodes"] == nodes
            and type(batch["seconds"]) in (int, float)
            and math.isfinite(batch["seconds"])
            and batch["seconds"] > 0
            and sorted(batch["passed"] + batch["skipped"]) == sorted(nodes[number::2]),
            "Test set mismatch",
        )
    skipped = set(batches[0]["skipped"] + batches[1]["skipped"])
    require(
        skipped == (set() if lane == "intel" else SKIPS), "Unexpected skip inventory"
    )
    return set(nodes)


def _run_batches(lane: str, out: Path) -> list[Record]:
    """Collect all independent test failures, but stop on a process error."""
    batches = []
    failed = []
    for number in range(2):
        receipt = out / f"part-{number}.json"
        require(not receipt.exists(), "Preserve earlier test output")
        env = os.environ | {
            "QT_QPA_PLATFORM": "offscreen",
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        }
        result = subprocess.run(
            [sys.executable, "-m", __spec__.name, lane, str(out), str(number)],
            check=False,
            env=env,
        )
        if result.returncode == pytest.ExitCode.TESTS_FAILED:
            failed.append(number)
            print(f"Failed batch {number} on {lane}. No retry.", flush=True)
            continue
        result.check_returncode()
        batches.append(json.loads(receipt.read_bytes()))
    require(not failed, f"Failed test batches on {lane}: {failed}")
    return batches


def run(lane: str, out: Path) -> None:
    import loudspeakerstudio as app

    require(
        Path(app.__file__).resolve() == ROOT / "src/loudspeakerstudio/__init__.py",
        "Wrong editable source",
    )
    revision = os.environ["LSS_REVISION"]
    require(
        platform.python_version() == LOCK["python"]
        and (platform.system(), platform.machine()) == MACHINES[lane],
        "Wrong interpreter",
    )
    packages = {key: version(key) for key in pins(lane)}
    require(packages == pins(lane), "Unreviewed environment")
    subprocess.run([sys.executable, "-m", "pip", "check"], check=True)
    out.mkdir(parents=True, exist_ok=True)
    batches = _run_batches(lane, out)
    record = dict(
        lane=lane,
        revision=revision,
        platform=MACHINES[lane],
        python=platform.python_version(),
        packages=packages,
        batches=batches,
    )
    nodes = check(record, revision, lane)
    (out / "tests.json").write_text(json.dumps(record, sort_keys=True))
    print("Verified", len(nodes), "distinct tests on", lane)


def _temporary_args(lane: str, out: Path, number: int) -> list[str]:
    """Short Windows paths for this process only, never for a nested pytest."""
    if lane != "windows":
        return []
    work = Path(os.environ["LSS_WINDOWS_ROOT"])
    base = work / f"p{number}"
    # pytest clears an existing basetemp. Only use fresh private paths.
    require(
        out == work / "result" and not os.path.lexists(base),
        "Unsafe guest test directory",
    )
    return [f"--basetemp={base}"]


if __name__ == "__main__":
    if len(sys.argv) == 3:
        run(sys.argv[1], Path(sys.argv[2]))
    else:
        n = int(sys.argv[3])
        batch = Batch(n)
        start = time.monotonic()
        result = pytest.main(
            [
                *_temporary_args(sys.argv[1], Path(sys.argv[2]), n),
                "-p",
                "pytestqt.plugin",
                "-vv",
                "--tb=short",
                "-o",
                "faulthandler_timeout=90",
                "-rs",
                "-W",
                "error",
                "--durations=12",
            ],
            plugins=[batch],
        )
        if result:
            sys.exit(result)
        (Path(sys.argv[2]) / f"part-{n}.json").write_text(
            json.dumps(
                dict(
                    nodes=batch.nodes,
                    passed=batch.passed,
                    skipped=batch.skipped,
                    seconds=time.monotonic() - start,
                )
            )
        )
