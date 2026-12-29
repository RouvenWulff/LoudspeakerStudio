"""Read-only native ARM evidence, with explicit dispatch and bounded capacity retry."""

import json
import subprocess
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote
from zipfile import ZipFile

from .hybrid_tests import check
from .package import Target, digest, git, inventory, require
from .pipeline import API, REPO, api
from .readiness import capacity

type Record = dict[str, Any]
JOB = "Native ARM release"
STEPS = {
    "Pin native environment",
    "Complete native suite",
    "Freeze and verify native DMG",
    "Upload verified ARM evidence",
}


def lookup(target: Target, branch: str) -> Record | None:
    data = api(
        f"actions/workflows/ci.yml/runs?head_sha={target.revision}&event=workflow_dispatch&per_page=100"
    )
    runs = data["workflow_runs"]
    require(
        data["total_count"] == len(runs) <= 1,
        "Review multiple dispatches for this revision",
    )
    if not runs:
        return None
    run: Record = runs[0]
    require(
        run["path"] == ".github/workflows/ci.yml"
        and run["head_sha"] == target.revision
        and run["head_repository"]["full_name"] == REPO
        and run["head_branch"] == branch
        and run["event"] == "workflow_dispatch",
        "Wrong ARM origin",
    )
    return run


def dispatch(target: Target, root: Path) -> None:
    branch = git("branch", "--show-current").decode().strip()
    require(
        branch
        and api("branches/" + quote(branch, safe=""))["commit"]["sha"]
        == target.revision,
        "Push reviewed revision first",
    )
    require(api("actions/workflows/ci.yml")["state"] == "active", "Inactive workflow")
    if lookup(target, branch) is not None:
        return
    require(
        not (root / "dispatch.json").exists(),
        "Unconfirmed dispatch. Reconcile GitHub run history before resubmitting",
    )
    with (root / "dispatch.json").open("x") as f:
        json.dump({"branch": branch, "revision": target.revision}, f)
    subprocess.run(
        [
            "gh",
            "workflow",
            "run",
            "ci.yml",
            "--repo",
            REPO,
            "--ref",
            branch,
            "-f",
            f"revision={target.revision}",
        ],
        check=True,
    )


def inspect(run: Record, attempts: list[Record]) -> bool:
    """True only for a proven final success. False permits a capacity retry."""
    require(
        1 <= len(attempts) == run["run_attempt"] <= 3, "Incomplete ARM attempt history"
    )
    for number, data in enumerate(attempts, 1):
        jobs = data["jobs"]
        require(data["total_count"] == len(jobs), "Truncated job history")
        active = [j for j in jobs if j["conclusion"] != "skipped"]
        require(
            len(active) == 1 and active[0]["name"] == JOB,
            "Unexpected runner allocation",
        )
        job = active[0]
        require(
            job["run_id"] == run["id"]
            and job["head_sha"] == run["head_sha"]
            and job["run_attempt"] == number
            and job["status"] == "completed",
            "Inconsistent ARM job",
        )
        if job["conclusion"] == "success":
            steps = {s["name"] for s in job["steps"] if s["conclusion"] == "success"}
            require(
                number == len(attempts)
                and run["conclusion"] == "success"
                and STEPS <= steps
                and job["runner_id"] > 0
                and job["labels"] == ["macos-15"],
                "Incomplete ARM verification",
            )
            return True
        require(capacity(job, api, arm_job=JOB), "Failed or unexplained ARM attempt")
    require(
        len(attempts) < 3 and run["conclusion"] in ("failure", "cancelled"),
        "Capacity retry exhausted",
    )
    return False


def download(target: Target, root: Path, run: Record) -> None:
    n = run["id"]
    attempt = run["run_attempt"]
    listing = api(f"actions/runs/{n}/artifacts?per_page=100")
    require(
        listing["total_count"] == len(listing["artifacts"]) == 1,
        "Missing or ambiguous ARM artifact",
    )
    item = listing["artifacts"][0]
    require(
        not item["expired"]
        and item["name"] == f"hybrid-{target.revision}-{n}-{attempt}"
        and item["workflow_run"]["id"] == n
        and item["workflow_run"]["head_sha"] == target.revision,
        "Expired or unrelated ARM artifact",
    )
    path = root / "arm.zip"
    if not path.exists():
        temp = root / f"arm-{time.time_ns()}.partial"
        with temp.open("xb") as stream:
            subprocess.run(
                [
                    "gh",
                    "api",
                    "--allow-escape-sequences",
                    API + f"actions/artifacts/{item['id']}/zip",
                ],
                stdout=stream,
                check=True,
            )
        require("sha256:" + digest(temp) == item["digest"], "ARM transfer corrupted")
        temp.replace(path)
    require(
        path.stat().st_size == item["size_in_bytes"]
        and "sha256:" + digest(path) == item["digest"],
        "ARM digest mismatch",
    )
    name = target.macs["arm64"]
    out = root / "arm"
    (out / "files").mkdir(parents=True, exist_ok=True)
    with ZipFile(path) as z:
        require(
            inventory(z)
            == {
                "tests.json",
                "files/" + name,
                "files/" + name + ".sha256",
                "files/verification.json",
            }
            and sum(i.file_size for i in z.infolist()) < 1024**3,
            "Invalid ARM inventory",
        )
        for p in z.namelist():
            data = z.read(p)
            dest = out / p
            if dest.exists():
                require(
                    not dest.is_symlink() and dest.read_bytes() == data,
                    "Conflicting ARM copy",
                )
            else:
                dest.write_bytes(data)
    check(json.loads((out / "tests.json").read_bytes()), target.revision, "arm")
    receipt = out / "artifact.json"
    if receipt.exists():
        require(
            json.loads(receipt.read_bytes())["digest"] == item["digest"],
            "Changed remote digest",
        )
    else:
        with receipt.open("x") as f:
            json.dump(item, f, sort_keys=True)


def collect(target: Target, root: Path) -> str | None:
    branch = git("branch", "--show-current").decode().strip()
    run = lookup(target, branch)
    if run is None or run["status"] != "completed":
        print("ARM pending", run and run["html_url"], flush=True)
        return None
    n = run["id"]
    count = run["run_attempt"]
    require(1 <= count <= 3, "Review attempt count")
    attempts = [
        api(f"actions/runs/{n}/attempts/{i}/jobs?per_page=100")
        for i in range(1, count + 1)
    ]
    (root / f"attempts-{count}-{time.time_ns()}.json").write_text(
        json.dumps(attempts, sort_keys=True)
    )
    if not inspect(run, attempts):
        with (root / f"retry-{count}").open("x") as f:
            f.write(str(n))
        subprocess.run(
            ["gh", "run", "rerun", str(n), "--failed", "--repo", REPO], check=True
        )
        return None
    download(target, root, run)
    return f"{n}.{count}"
