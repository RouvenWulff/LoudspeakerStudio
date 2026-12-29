"""Manual release entry points. Run from a clean GitHub Actions checkout."""

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any
from zipfile import ZipFile

from .package import APP, HERE, Target, digest, inventory, require

REPO = "RouvenWulff/LoudspeakerStudio"
API = f"repos/{REPO}/"
OUT = Path("release-files")
PLATFORMS = ("macos-26-intel", "macos-26", "windows-2025")
SHARDS = ("1", "2")
type Record = dict[str, Any]


def api(path: str, method: str = "GET", data: Record | None = None) -> Any:
    command = ["gh", "api", API + path, "--method", method]
    if data:
        command.extend(["--input", "-"])
    return json.loads(
        subprocess.check_output(
            command, input=json.dumps(data).encode() if data else None, timeout=60
        )
    )


def check_origin(run: Record, t: Target, workflow: str, event: str) -> None:
    require(
        run["head_sha"] == t.revision
        and run["head_branch"] == "main"
        and run["head_repository"]["full_name"] == REPO
        and run["event"] == event
        and run["path"] == f".github/workflows/{workflow}.yml",
        "Untrusted workflow origin",
    )


def check_run(run: Record, t: Target, workflow: str, event: str) -> None:
    check_origin(run, t, workflow, event)
    require(
        run["conclusion"] == "success",
        f"Missing successful {workflow} evidence for {t.revision}",
    )


def ci(t: Target, wait: bool = False) -> None:
    deadline = time.monotonic() + 35 * 60
    queued_since: dict[int, float] = {}
    while True:
        runs = api(
            f"actions/workflows/ci.yml/runs?head_sha={t.revision}&branch=main&event=push"
        )["workflow_runs"]
        require(runs, "No push CI for this revision")
        run = runs[0]
        if run["status"] == "completed" or not wait:
            check_run(run, t, "ci", "push")
            jobs = api(f"actions/runs/{run['id']}/jobs?filter=latest")["jobs"]
            expected = {
                f"Python 3.13 ({os_name}, {part})"
                for os_name in PLATFORMS
                for part in SHARDS
            }
            require(
                {
                    j["name"]
                    for j in jobs
                    if j["conclusion"] == "success" and j["head_sha"] == t.revision
                }
                == expected
                and len(jobs) == len(expected),
                "Missing or failed platform partition",
            )
            if run["run_attempt"] > 1:
                # A rerun after the independent check must not hide an earlier
                # crash. Repeat at each existing full publication checkpoint.
                from .readiness import inspect_jobs

                history = api(f"actions/runs/{run['id']}/jobs?filter=all&per_page=100")
                pending, shortages = inspect_jobs(run, history, api)
                require(not pending and not shortages, "Incomplete CI history")
            print("Verified CI", run["html_url"])
            return
        jobs = api(f"actions/runs/{run['id']}/jobs?filter=latest")["jobs"]
        now = time.monotonic()
        print("Waiting for full CI", run["html_url"], flush=True)
        for job in jobs:
            status = job["conclusion"] or job["status"]
            print(job["name"], status, flush=True)
            require(
                job["conclusion"] in (None, "success"),
                f"CI blocked by {job['name']} ({status}). Inspect before retrying",
            )
            if status == "queued":
                queued_since.setdefault(job["id"], now)
                if now - queued_since[job["id"]] >= 600:
                    raise TimeoutError(
                        f"{job['name']} queued for 10 minutes. Check capacity. "
                        "Resume validation once CI succeeds"
                    )
            else:
                queued_since.pop(job["id"], None)
        if now >= deadline:
            raise TimeoutError("Full CI still pending after 35 minutes. Resume later")
        time.sleep(30)


def artifact_record(run: str, t: Target, prefix: str) -> Record:
    """Select the same hosted artifact for preflight and checked download."""
    require(re.fullmatch("[1-9][0-9]*", run), "Invalid run ID")
    response = api(f"actions/runs/{run}/artifacts?per_page=100")
    records: list[Record] = response["artifacts"]
    require(len(records) == response["total_count"], "Truncated artifact list")
    matches = [
        r for r in records if re.fullmatch(f"{prefix}-{run}-[1-9][0-9]*", r["name"])
    ]
    require(matches, "Missing artifact " + prefix)
    record = max(matches, key=lambda r: r["id"])
    require(
        record["workflow_run"]["head_sha"] == t.revision
        and record["workflow_run"]["id"] == int(run)
        and record["size_in_bytes"] > 0
        and re.fullmatch("sha256:[0-9a-f]{64}", record["digest"] or "")
        and not record["expired"],
        "Wrong or expired artifact",
    )
    return record


def artifact(
    run: str, t: Target, prefix: str, dest: Path, *, arch: str | None = None
) -> None:
    record = artifact_record(run, t, prefix)
    path = Path(prefix + ".zip")
    with path.open("wb") as stream:
        subprocess.run(
            ["gh", "api", API + f"actions/artifacts/{record['id']}/zip"],
            stdout=stream,
            check=True,
        )
    require(
        "sha256:" + digest(path) == record["digest"],
        "GitHub artifact checksum mismatch",
    )
    with ZipFile(path) as z:
        names = inventory(z)
        expected = t.files if dest == OUT else t.windows_files
        if arch is not None:
            image = t.macs[arch]
            expected = {image, image + ".sha256", "verification.json"}
        require(names == expected, "Incomplete artifact or unexpected files")
        dest.mkdir()
        for name in names:
            with z.open(name) as src, (dest / name).open("xb") as dst:
                shutil.copyfileobj(src, dst, 1024 * 1024)
    if arch is not None:
        attempt = record["name"].rsplit("-", 1)[1]
        image = t.macs[arch]
        t.mac_receipt(
            arch,
            run + "." + attempt,
            (dest / "verification.json").read_bytes(),
            digest(dest / image),
            (dest / (image + ".sha256")).read_bytes(),
        )
        for item in (image, image + ".sha256"):
            require(not (OUT / item).exists(), "Duplicate image")
            (dest / item).rename(OUT / item)
    print("Verified artifact", record["id"], record["digest"])


def notes(t: Target) -> str:
    return (
        (HERE / "notes.md")
        .read_text()
        .format(
            repo=REPO,
            tag=t.tag,
            revision=t.revision,
            windows=t.binary,
            setup=t.setup,
            source=t.source,
        )
        .strip()
    )


def existing(t: Target, assets: dict[str, tuple[int, str]]) -> Record | None:
    tags = api("git/matching-refs/tags/" + t.tag)
    exact = [tag["object"]["sha"] for tag in tags if tag["ref"] == "refs/tags/" + t.tag]
    matches = [r for r in api("releases?per_page=100") if r["tag_name"] == t.tag]
    require(len(matches) <= 1, "Conflicting releases")
    if not matches:
        require(not exact, "Tag already exists without the matching release")
        return None
    r: Record = matches[0]
    require(
        r["prerelease"]
        and r["target_commitish"] == t.revision
        and r["name"] == APP + " " + t.display
        and r["body"].replace("\r\n", "\n").strip() == notes(t),
        "Conflicting existing release",
    )
    require(exact == [t.revision] or r["draft"] and not exact, "Conflicting tag")
    found = {
        a["name"]: (a["size"], a["digest"])
        for a in r["assets"]
        if a["state"] == "uploaded"
    }
    require(
        len(found) == len(r["assets"]) and found.items() <= assets.items(),
        "Unexpected/incomplete release asset. Inspect draft before retrying",
    )
    require(r["draft"] or found == assets, "Published inventory mismatch")
    return r


def publish(t: Target, assets: dict[str, tuple[int, str]]) -> None:
    require(assets.keys() == t.public_files, "Missing platform assets")
    current = existing(t, assets)
    if current is None:
        current = api(
            "releases",
            "POST",
            {
                "name": APP + " " + t.display,
                "tag_name": t.tag,
                "target_commitish": t.revision,
                "body": notes(t),
                "draft": True,
                "prerelease": True,
                "make_latest": "false",
            },
        )
    assert current is not None
    if current["draft"]:
        rid = current["id"]
        uploaded = {a["name"] for a in current["assets"]}
        for name in sorted(t.public_files - uploaded):
            url = f"https://uploads.github.com/{API}releases/{rid}/assets?name={name}"
            mime = {
                ".zip": "application/zip",
                ".dmg": "application/x-apple-diskimage",
                ".exe": "application/octet-stream",
            }.get(Path(name).suffix, "text/plain")
            subprocess.run(
                [
                    "gh",
                    "api",
                    "--method",
                    "POST",
                    url,
                    "-H",
                    "Content-Type: " + mime,
                    "--input",
                    str(OUT / name),
                    "--silent",
                ],
                check=True,
            )
        ready = existing(t, assets)
        require(
            ready
            and ready["id"] == rid
            and ready["draft"]
            and len(ready["assets"]) == len(t.public_files),
            "Incomplete draft",
        )
        ci(t)
        api(
            f"releases/{rid}",
            "PATCH",
            {
                "draft": False,
                "prerelease": True,
                "make_latest": "false",
                "target_commitish": t.revision,
            },
        )
    public = existing(t, assets)
    require(public and not public["draft"], "Verify published release")
    assert public
    for name in sorted(t.public_files):
        url = f"https://github.com/{REPO}/releases/download/{t.tag}/{name}"
        subprocess.run(
            [
                "curl",
                "-fsSL",
                "--retry",
                "4",
                "--retry-all-errors",
                "--range",
                "0-0",
                "-o",
                os.devnull,
                url,
            ],
            check=True,
        )
    print(public["html_url"])


def main(action: str) -> None:
    env = os.environ
    require(
        env["GITHUB_REPOSITORY"] == REPO
        and env["GITHUB_REF"] == "refs/heads/main"
        and env["GITHUB_EVENT_NAME"] == "workflow_dispatch"
        and env["GITHUB_SHA"] == env["REVISION"],
        "Use trusted main at the requested revision",
    )
    t = Target(env["REVISION"], env["RELEASE_VERSION"])
    run = env["GITHUB_RUN_ID"]
    prior = env.get("REHEARSAL", "")
    if action == "check":
        require(
            not prior
            or env["PUBLISH"] == "true"
            and re.fullmatch("[1-9][0-9]*", prior),
            "Expected numeric rehearsal for promotion",
        )
        print(t.tag, t.revision, notes(t))
    elif action == "windows-evidence":
        from .readiness import validate

        validate(t, run, prior)
    elif action == "ci":
        ci(t, True)
    elif action == "assemble":
        build = Path("windows")
        artifact(run, t, "windows-alpha-build", build)
        t.prepare(build, OUT, Path("inputs/dependencies.zip"), run)
        assets = t.verify(OUT, run)
        require(
            existing(t, assets) is None,
            "Release already exists. Retry original publication instead",
        )
        print(assets)
    elif action == "publish":
        require(env["PUBLISH"] == "true", "Publication disabled")
        if prior:
            require(re.fullmatch("[1-9][0-9]*", prior), "Invalid rehearsal")
            check_run(api("actions/runs/" + prior), t, "release", "workflow_dispatch")
        ci(t)
        artifact(prior or run, t, "verified", OUT)
        for arch in t.macs:
            artifact(prior or run, t, "mac-" + arch, Path("mac-" + arch), arch=arch)
        publish(t, t.verify(OUT, prior or run, complete=True))
    else:
        raise ValueError(action)


if __name__ == "__main__":
    main(sys.argv[1])
