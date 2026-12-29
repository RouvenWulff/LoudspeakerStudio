"""Partition complete pytest collection by module on isolated hosted runners."""

import hashlib
import os
import sys

import pytest

# Balance measured GUI suites. New modules always belong to exactly one runner.
SECOND = {"test_flexible_layouts.py", "test_axis_links.py"}


def partition(name: str) -> int:
    if name in SECOND:
        return 2
    return 1 + hashlib.sha256(name.encode()).digest()[0] % 2


class Selection:
    def __init__(self, number: int, batch: str = "") -> None:
        if batch and (number != 2 or batch not in {"first", "second"}):
            raise ValueError("Invalid Intel CI batch")
        self.number = number
        self.batch = batch
        self.unexpected: list[str] = []

    def pytest_collection_modifyitems(
        self, config: pytest.Config, items: list[pytest.Item]
    ) -> None:
        selected: list[pytest.Item] = []
        other: list[pytest.Item] = []
        for item in items:
            # A node ID can start with a drive letter when the temporary
            # test is on a different Windows volume from the checkout.
            group = partition(item.path.name)
            matches = self.number == group and self.in_batch(item.path.name)
            (selected if matches else other).append(item)
        config.hook.pytest_deselected(items=other)
        items[:] = selected

    def in_batch(self, name: str) -> bool:
        # Keep each module together. Bit zero already determines the partition.
        if not self.batch:
            return True
        first = hashlib.sha256(name.encode()).digest()[0] & 2 == 0
        return first == (self.batch == "first")

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        if report.skipped and "longdouble" not in str(report.longrepr):
            self.unexpected.append(report.nodeid)


if __name__ == "__main__":
    plugin = Selection(int(sys.argv[1]), os.environ.pop("LSS_INTEL_BATCH", ""))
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
