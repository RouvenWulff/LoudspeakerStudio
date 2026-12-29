"""Only read-only Windows evidence may finish before the full matrix."""

from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from release import pipeline as pipe
from release import readiness as ready
from release.package import Target

SHA = "a" * 40
ARM = "Python 3.13 (macos-26, 1)"
WIN = "Python 3.13 (windows-2025, 1)"
type Record = dict[str, Any]


def run() -> Record:
    return dict(
        id=19,
        head_sha=SHA,
        head_branch="main",
        head_repository=dict(full_name=pipe.REPO),
        event="push",
        path=".github/workflows/ci.yml",
        status="completed",
        conclusion="success",
        run_attempt=1,
        html_url="example",
    )


def matrix() -> Record:
    jobs = [
        dict(
            id=i,
            run_id=19,
            head_sha=SHA,
            name=n,
            run_attempt=1,
            status="completed",
            conclusion="success",
            steps=[
                dict(name=step, conclusion="success")
                for step in ("Check installed dependencies", "Run tests")
            ],
        )
        for i, n in enumerate(sorted(ready.EXPECTED), 1)
    ]
    return dict(total_count=len(jobs), jobs=jobs)


def cancelled(data: Record, name: str = ARM) -> Record:
    job: Record = next(j for j in data["jobs"] if j["name"] == name)
    job.update(conclusion="cancelled", runner_id=0, runner_name="", steps=[])
    return job


def annotations(path: str) -> list[Record]:
    assert path.startswith("check-runs/") and path.endswith("/annotations?per_page=100")
    return [
        dict(
            annotation_level="failure",
            message="The job was not acquired by "
            "Runner of type hosted even after multiple attempts",
        ),
        dict(
            annotation_level="notice",
            message="Due to capacity constraints, "
            "jobs targeting macOS arm64 runners may experience longer queue times.",
        ),
    ]


def test_capacity_is_evidence_only() -> None:
    data = matrix()
    cancelled(data)
    failed = run() | dict(conclusion="failure")
    assert ready.inspect_jobs(failed, data, annotations) == (set(), {ARM})
    with (
        patch.object(pipe, "api", return_value=dict(workflow_runs=[failed])),
        pytest.raises(ValueError, match="successful"),
    ):
        pipe.ci(target())


@pytest.mark.parametrize(
    "change",
    [
        "assigned",
        "started",
        "windows",
        "timeout",
        "missing",
        "extra",
        "failed",
        "intel",
    ],
)
def test_unexplained_result_blocks(change: str) -> None:
    data = matrix()
    job = cancelled(
        data,
        {"windows": WIN, "intel": "Python 3.13 (macos-26-intel, 1)"}.get(change, ARM),
    )
    if change == "assigned":
        job["runner_id"] = 7
    if change == "started":
        job["steps"] = [{"name": "Run tests"}]
    if change == "timeout":
        job["conclusion"] = "timed_out"
    if change == "failed":
        job["conclusion"] = "failure"

    def read(path: str) -> list[Record]:
        result = annotations(path)
        if change == "missing":
            return result[:1]
        if change == "extra":
            return result + [dict(annotation_level="failure", message="crash")]
        return result

    with pytest.raises(ValueError, match="Unresolved"):
        ready.inspect_jobs(run() | dict(conclusion="failure"), data, read)


@pytest.mark.parametrize("first", ["failure", "cancelled"])
def test_prior_crash_or_interrupted_tests_survive_green_retry(first: str) -> None:
    data = matrix()
    initial = next(j for j in data["jobs"] if j["name"] == ARM)
    data["jobs"].append(initial | dict(run_attempt=2, id=90))
    initial["conclusion"] = first
    data["total_count"] += 1
    current = run() | dict(run_attempt=2)
    with (
        patch.object(
            pipe, "api", side_effect=[dict(workflow_runs=[current]), matrix(), data]
        ),
        pytest.raises(ValueError, match="attempt 1"),
    ):
        pipe.ci(target())


@pytest.mark.parametrize(
    "change",
    ["duplicate", "missing", "sha", "other_run", "step", "truncated", "attempt"],
)
def test_history_integrity(change: str) -> None:
    data = matrix()
    job = data["jobs"][0]
    if change == "duplicate":
        job["name"] = data["jobs"][1]["name"]
    if change == "missing":
        data["jobs"].pop()
        data["total_count"] -= 1
    if change == "sha":
        job["head_sha"] = "b" * 40
    if change == "other_run":
        job["run_id"] = 23
    if change == "step":
        job["steps"][1]["conclusion"] = "skipped"
    if change == "truncated":
        data["total_count"] += 1
    if change == "attempt":
        job["run_attempt"] = 2
    with pytest.raises(ValueError):
        ready.inspect_jobs(run(), data, annotations)


def target() -> Target:
    with patch(
        "release.package.git",
        side_effect=[SHA.encode(), Path("pyproject.toml").read_bytes()],
    ):
        import tomllib

        return Target(
            SHA, tomllib.loads(Path("pyproject.toml").read_text())["project"]["version"]
        )


def artifact(**overrides: Any) -> Record:
    item = dict(
        id=14,
        name="verified-28-1",
        workflow_run=dict(head_sha=SHA, id=28),
        expired=False,
        size_in_bytes=400,
        digest="sha256:" + "b" * 64,
    )
    return dict(artifacts=[item | overrides], total_count=1)


@pytest.mark.parametrize(
    "change",
    [
        dict(expired=True),
        dict(digest=""),
        dict(size_in_bytes=0),
        dict(workflow_run=dict(head_sha=SHA, id=29)),
        dict(workflow_run=dict(head_sha="c" * 40, id=28)),
    ],
)
def test_bad_reference(change: Record) -> None:
    with (
        patch.object(pipe, "api", return_value=artifact(**change)),
        pytest.raises(ValueError, match="artifact"),
    ):
        pipe.artifact_record("28", target(), "verified")


def test_independent_checks_do_not_download_or_publish() -> None:
    data = matrix()
    for j in data["jobs"]:
        if j["name"] == ARM:
            j.update(status="in_progress", conclusion=None)
    ci_run = run() | dict(status="in_progress", conclusion=None)
    source = run() | dict(
        id=28, event="workflow_dispatch", path=".github/workflows/release.yml"
    )
    responses = [source, dict(total_count=1, workflow_runs=[ci_run]), data]
    with (
        patch.object(pipe, "api", return_value=artifact()) as meta,
        patch.object(ready, "api", side_effect=responses) as get,
        patch.object(pipe, "publish") as publish,
        patch.object(pipe, "artifact") as download,
    ):
        ready.validate(target(), "29", "28")
        publish.assert_not_called()
        download.assert_not_called()
        meta.assert_called_once_with("actions/runs/28/artifacts?per_page=100")
        assert all(
            len(call.args) == 1 and not call.kwargs for call in get.call_args_list
        )


def test_pending_windows_times_out() -> None:
    data = matrix()
    for j in data["jobs"]:
        if j["name"] == WIN:
            j.update(status="queued", conclusion=None)
    current = run() | dict(status="queued", conclusion=None)
    with (
        patch.object(pipe, "api", return_value=artifact()),
        patch.object(
            ready,
            "api",
            side_effect=[dict(total_count=1, workflow_runs=[current]), data],
        ),
        patch("release.readiness.time.monotonic", side_effect=[0, 901]),
        pytest.raises(TimeoutError),
    ):
        ready.validate(target(), "28", "")


def test_release_still_requires_full_ci_and_independent_check() -> None:
    workflow = Path(".github/workflows/release.yml").read_text()
    quality = workflow.split("  quality:\n")[1].split("  windows_validation:\n")[0]
    assert "needs: target" in quality and ": write" not in quality
    windows, publication = workflow.split("  windows_validation:\n")[1].split(
        "  publication:\n"
    )
    assert "contents: read" in windows and ": write" not in windows
    assert "pipeline windows-evidence" in windows
    for cmd in (
        "ruff check .",
        "ruff format --check .",
        "mypy --strict src tests tools",
    ):
        assert cmd in quality
    assert "needs: [target, quality, package]" in windows
    assert "needs.quality.result == 'success'" in windows
    assert "needs.validation.result == 'success'" in publication
    assert "needs.windows_validation.result == 'success'" in publication
    assert "inputs.publish" in publication and "pipeline publish" in publication


def test_full_validation_accepts_success_after_proven_capacity() -> None:
    data = matrix()
    initial = next(j for j in data["jobs"] if j["name"] == ARM)
    retried = initial | dict(id=90, run_attempt=2)
    cancelled(data)
    data["jobs"].append(retried)
    data["total_count"] += 1
    current = run() | dict(run_attempt=2)
    with patch.object(
        pipe,
        "api",
        side_effect=[
            dict(workflow_runs=[current]),
            matrix(),
            data,
            annotations(f"check-runs/{initial['id']}/annotations?per_page=100"),
        ],
    ) as calls:
        pipe.ci(target())
    assert calls.call_count == 4


@pytest.mark.parametrize(
    "change",
    [
        dict(head_sha="b" * 40),
        dict(head_branch="other"),
        dict(event="workflow_dispatch"),
        dict(head_repository=dict(full_name="another/repo")),
        dict(path=".github/workflows/other.yml"),
    ],
)
def test_untrusted_windows_evidence(change: Record) -> None:
    with (
        patch.object(pipe, "api", return_value=artifact()),
        patch.object(
            ready,
            "api",
            return_value=dict(total_count=1, workflow_runs=[run() | change]),
        ),
        pytest.raises(ValueError, match="origin"),
    ):
        ready.validate(target(), "28", "")


def test_rehearsal_skips_full_wait_and_promotion_reuses_build() -> None:
    workflow = Path(".github/workflows/release.yml").read_text()
    validation, rest = workflow.split("  validation:\n")[1].split("  windows:\n")
    assert "    if: inputs.publish\n" in validation
    validation, mac = validation.split("  macos:\n")
    assert "pipeline ci" in validation
    assert "if: inputs.rehearsal == ''" in mac
    assert "needs: target" in mac and "fail-fast: false" in mac
    assert "macos-26-intel" in mac and "arch: arm64" in mac
    assert "tools.release.macos" in mac and ": write" not in mac
    build, rest = rest.split("  package:\n")
    assert "if: inputs.rehearsal == ''" in build
    package, rest = rest.split("  quality:\n")
    assert "needs: windows" in package
    evidence, publication = rest.split("  windows_validation:\n")[1].split(
        "  publication:\n"
    )
    assert "validation" not in evidence.split("    runs-on:")[0]
    for job in (evidence, publication):
        assert "needs.package.result == 'success'" in job
        assert "inputs.rehearsal != '' && needs.package.result == 'skipped'" in job
    assert (
        "needs: [target, validation, package, windows_validation, macos]" in publication
    )
    assert "needs.macos.result == 'success'" in publication
    assert "inputs.rehearsal != '' && needs.macos.result == 'skipped'" in publication
    assert "needs.validation.result == 'success'" in publication
