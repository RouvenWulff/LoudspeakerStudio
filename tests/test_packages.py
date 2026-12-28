"""Check the package layout and the simulation import boundary."""

import subprocess
import sys
from importlib import import_module
from importlib.metadata import distribution
from pathlib import Path

import pytest


def test_distribution_and_package_name() -> None:
    assert distribution("loudspeakerstudio").name == "loudspeakerstudio"
    assert import_module("loudspeakerstudio").__name__ == "loudspeakerstudio"


@pytest.mark.parametrize(
    "name", ["application", "models", "simulation", "persistence", "io", "ui"]
)
def test_package_import(name: str) -> None:
    import_module(f"loudspeakerstudio.{name}")


def test_simulation_import_is_independent() -> None:
    # pytest-qt can already have loaded Qt in the test runner.
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            "import sys, loudspeakerstudio as package; from pathlib import Path; "
            "assert Path(package.__file__).resolve() == Path(sys.argv[1]); "
            "import sys, loudspeakerstudio.simulation; print(*sys.modules, sep='\\n')",
            str(
                Path(__file__).resolve().parents[1]
                / "src/loudspeakerstudio/__init__.py"
            ),
        ],
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    forbidden = {
        "PySide6",
        "pyqtgraph",
        "sqlite3",
        "loudspeakerstudio.application",
        "loudspeakerstudio.io",
        "loudspeakerstudio.persistence",
        "loudspeakerstudio.ui",
    }
    assert not forbidden.intersection(result.stdout.splitlines())
