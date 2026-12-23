"""Partition complete pytest collection by module on isolated hosted runners."""

import hashlib
import sys
from pathlib import Path

import pytest

# Balance measured GUI suites. New modules always belong to exactly one runner.
SECOND = {"test_flexible_layouts.py", "test_axis_links.py"}


def partition(name: str) -> int:
    if name in SECOND:
        return 2
    return 1 + hashlib.sha256(name.encode()).digest()[0] % 2


class Selection:
    def __init__(self, number: int) -> None:
        self.number = number
        self.unexpected: list[str] = []

    def pytest_collection_modifyitems(
        self, config: pytest.Config, items: list[pytest.Item]
    ) -> None:
        selected: list[pytest.Item] = []
        other: list[pytest.Item] = []
        for item in items:
            group = partition(Path(item.nodeid.split("::")[0]).name)
            (selected if self.number == group else other).append(item)
        config.hook.pytest_deselected(items=other)
        items[:] = selected

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        if report.skipped and "longdouble" not in str(report.longrepr):
            self.unexpected.append(report.nodeid)


if __name__ == "__main__":
    plugin = Selection(int(sys.argv[1]))
    result = pytest.main(
        # Avoid repr() on Qt frame arguments during failure reporting. Keep
        # test IDs and a stack dump for stalled event loops on hosted runners.
        [
            "-vv",
            "--tb=short",
            "-o",
            "faulthandler_timeout=90",
            "-rs",
            "-W",
            "error",
            "--durations=12",
            *sys.argv[2:],
        ],
        plugins=[plugin],
    )
    if plugin.unexpected:
        sys.exit(f"Review unexpected skips {plugin.unexpected}")
    sys.exit(result)
