"""Exercise the hosted failure reporter in a separate interpreter."""

import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest
from ci_tests import Selection, partition


def test_short_traceback_does_not_format_retired_qt_argument(tmp_path: Path) -> None:
    case = tmp_path / "test_retired_argument.py"
    case.write_text(
        """from pathlib import Path
from PySide6.QtCore import QCoreApplication, QEvent, QObject
from shiboken6 import isValid

class Observed(QObject):
    def __repr__(self):
        # Record the attempt without dereferencing any retired native object.
        Path(__file__).with_suffix(".repr").touch()
        return "<observed>"

def fail_with_argument(retired):
    raise RuntimeError("original test failure")

def test_actual_failure():
    app = QCoreApplication.instance() or QCoreApplication([])
    owner = QObject()
    child = Observed(owner)
    assert isValid(child)
    owner.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert not isValid(owner) and not isValid(child)
    fail_with_argument(child)
""",
        encoding="utf-8",
    )
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "tools.ci_tests",
            str(partition(case.name)),
            str(case),
        ],
        cwd=Path(__file__).resolve().parents[1],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=60,
    )
    output = result.stdout.decode(errors="replace")
    assert result.returncode == 1, output
    assert (
        "test_actual_failure" in output
        and "RuntimeError: original test failure" in output
    )
    assert not case.with_suffix(".repr").exists(), output


def test_partition_uses_module_path_across_windows_volumes() -> None:
    name = "test_retired_argument.py"
    item = Mock(spec=pytest.Item)
    item.path = Path(name)
    item.nodeid = f"C:/Temp/{name}::test_actual_failure"
    selected: list[pytest.Item] = [item]
    Selection(partition(name)).pytest_collection_modifyitems(Mock(), selected)
    assert selected == [item]


def test_intel_batches_cover_partition_once() -> None:
    cases = sorted(Path(__file__).parent.rglob("test_*.py"))

    def selected(batch: str) -> set[Path]:
        items: list[pytest.Item] = [Mock(spec=pytest.Item, path=case) for case in cases]
        Selection(2, batch).pytest_collection_modifyitems(Mock(), items)
        return {item.path for item in items}

    first, second = selected("first"), selected("second")
    assert first and second and first.isdisjoint(second)
    assert (
        first | second
        == selected("")
        == {case for case in cases if partition(case.name) == 2}
    )
    with pytest.raises(ValueError):
        Selection(1, "first")
    with pytest.raises(ValueError):
        Selection(2, "unknown")
