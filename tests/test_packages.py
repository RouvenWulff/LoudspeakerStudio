"""Check the package layout and the simulation import boundary."""

import subprocess
import sys
from importlib import import_module

import pytest


@pytest.mark.parametrize(
    "name", ["application", "models", "simulation", "persistence", "io", "ui"]
)
def test_package_import(name: str) -> None:
    import_module(f"sonicforge.{name}")


def test_simulation_import_is_independent() -> None:
    # pytest-qt can already have loaded Qt in the test runner.
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            "import sys, sonicforge.simulation; print(*sys.modules, sep='\\n')",
        ],
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    forbidden = {
        "PySide6",
        "pyqtgraph",
        "sqlite3",
        "sonicforge.application",
        "sonicforge.io",
        "sonicforge.persistence",
        "sonicforge.ui",
    }
    assert not forbidden.intersection(result.stdout.splitlines())
