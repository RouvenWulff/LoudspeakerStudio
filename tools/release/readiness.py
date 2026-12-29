"""Read-only Windows evidence. Only full successful push CI can authorize promotion."""

import re
import time
from collections.abc import Callable
from typing import Any

from .package import Target, require
from .pipeline import PLATFORMS, SHARDS, api, artifact_record, check_origin, check_run

type Record = dict[str, Any]
WINDOWS = {f"Python 3.13 (windows-2025, {part})" for part in SHARDS}
EXPECTED = {
    f"Python 3.13 ({os_name}, {part})" for os_name in PLATFORMS for part in SHARDS
}


def capacity(
    job: Record, read: Callable[[str], Any], *, arm_job: str | None = None
) -> bool:
    """Require explicit provider evidence and no allocated runner."""
    if (
        (
            job["name"] != arm_job
            if arm_job
            else not job["name"].startswith("Python 3.13 (macos-26,")
        )
        or job["conclusion"] != "cancelled"
        or job.get("runner_id") != 0
        or job.get("runner_name") != ""
        or job.get("steps") != []
    ):
        return False
    annotations = read(f"check-runs/{job['id']}/annotations?per_page=100")
    return len(annotations) == 2 and {
        (a["annotation_level"], a["message"].strip()) for a in annotations
    } == {
        (
            "failure",
            "The job was not acquired by Runner of type hosted "
            "even after multiple attempts",
        ),
        (
            "notice",
            "Due to capacity constraints, jobs targeting macOS arm64 runners "
            "may experience longer queue times.",
        ),
    }


def inspect_jobs(
    run: Record, data: Record, read: Callable[[str], Any]
) -> tuple[set[str], set[str]]:
    """Inspect every attempt, including failures hidden by a later rerun."""
    jobs = data["jobs"]
    require(len(jobs) == data["total_count"], "Truncated CI history")
    require(
        {j["run_attempt"] for j in jobs} == set(range(1, run["run_attempt"] + 1)),
        "Incomplete CI attempts",
    )
    current: dict[str, Record] = {}
    shortages: set[str] = set()
    for job in sorted(jobs, key=lambda j: j["run_attempt"]):
        name = job["name"]
        attempt = job["run_attempt"]
        require(
            job["run_id"] == run["id"]
            and job["head_sha"] == run["head_sha"]
            and name in EXPECTED
            and 1 <= attempt <= run["run_attempt"]
            and (name not in current or current[name]["run_attempt"] < attempt),
            "Wrong or ambiguous CI job identity",
        )
        current[name] = job
        shortages.discard(name)
        if job["status"] != "completed":
            require(
                job["status"] in {"queued", "in_progress", "waiting", "pending"}
                and job["conclusion"] is None
                and attempt == run["run_attempt"]
                and run["status"] != "completed",
                "Inconsistent CI history",
            )
        elif job["conclusion"] == "success":
            steps = {step["name"]: step["conclusion"] for step in job["steps"]}
            require(
                steps.get("Run tests") == "success"
                and steps.get("Check installed dependencies") == "success",
                f"Missing tests for {name}",
            )
        elif capacity(job, read):
            shortages.add(name)
        else:
            raise ValueError(
                f"Unresolved {name}, attempt {attempt}: {job['conclusion']}"
            )
    require(current.keys() == EXPECTED, "Missing CI partitions")
    pending = {name for name, job in current.items() if job["status"] != "completed"}
    if run["status"] == "completed":
        require(
            run["conclusion"] == ("failure" if shortages else "success"),
            "Unexplained CI conclusion",
        )
    return pending, shortages


def validate(t: Target, run_id: str, prior: str) -> None:
    """Check hosted assembly evidence without transferring a second source archive."""
    source = prior or run_id
    require(re.fullmatch("[1-9][0-9]*", source), "Invalid artifact run")
    if prior:
        check_run(api("actions/runs/" + prior), t, "release", "workflow_dispatch")
    record = artifact_record(source, t, "verified")
    print("Hosted assembly", record["id"], record["digest"], flush=True)

    deadline = time.monotonic() + 15 * 60
    while True:
        matches = api(
            f"actions/workflows/ci.yml/runs?head_sha={t.revision}&branch=main&event=push"
        )
        require(
            matches["total_count"] == len(matches["workflow_runs"]) == 1,
            "Expected one matching push CI",
        )
        run = matches["workflow_runs"][0]
        check_origin(run, t, "ci", "push")
        history = api(f"actions/runs/{run['id']}/jobs?filter=all&per_page=100")
        pending, shortages = inspect_jobs(run, history, api)
        print(
            "Pending",
            sorted(pending),
            "Confirmed capacity",
            sorted(shortages),
            flush=True,
        )
        if not pending.intersection(WINDOWS):
            print(
                "Windows evidence complete. Publication requires full push CI.",
                flush=True,
            )
            return
        if time.monotonic() >= deadline:
            raise TimeoutError("Windows CI pending. Resume this check after completion")
        time.sleep(30)
