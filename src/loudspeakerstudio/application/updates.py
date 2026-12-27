"""Public release discovery for the project's Python versions and Git tags."""

import json
import re
from dataclasses import dataclass

REPOSITORY = "RouvenWulff/LoudspeakerStudio"
API = f"https://api.github.com/repos/{REPOSITORY}/releases?per_page=100"
TAGS = f"https://github.com/{REPOSITORY}/releases/tag/"
_VERSION = re.compile(
    r"v?(\d+)\.(\d+)\.(\d+)(?:(-alpha\.|a|-beta\.|b)(\d+))?", re.ASCII
)


def version_key(text: str) -> tuple[int, int, int, int, int]:
    """Order by release, stage and numeric ordinal. Final releases sort last."""
    match = _VERSION.fullmatch(text)
    if not match or len(text) > 64:
        raise ValueError("Unsupported release version")
    major, minor, patch, stage, ordinal = match.groups()
    rank = 2 if stage is None else int(stage in ("b", "-beta."))
    return int(major), int(minor), int(patch), rank, int(ordinal or 0)


@dataclass(frozen=True)
class Release:
    tag: str
    notes: str

    @property
    def url(self) -> str:
        # Never pass a URL from a response or release notes to the desktop.
        version_key(self.tag)
        return TAGS + self.tag


def available_release(data: bytes, installed: str) -> Release | None:
    """Select by version, independently of creation order and skipped alphas."""
    entries = json.loads(data.decode("utf-8"))
    if not isinstance(entries, list) or not entries or len(entries) > 100:
        raise ValueError("Expected public releases")
    candidates = []
    for item in entries:
        if not isinstance(item, dict) or type(item.get("draft")) is not bool:
            raise ValueError("Invalid release record")
        if item["draft"]:
            continue
        tag, body = item.get("tag_name"), item.get("body")
        if not isinstance(tag, str) or not item.get("published_at"):
            raise ValueError("Missing release identity")
        if not _VERSION.fullmatch(tag):
            continue
        if body is not None and not isinstance(body, str):
            raise ValueError("Invalid release notes")
        release = Release(tag, body or "No release notes were provided.")
        if item.get("html_url") != release.url:
            raise ValueError("Unexpected release URL")
        candidates.append(release)
    if not candidates:
        raise ValueError("No recognized public release")
    latest = max(candidates, key=lambda r: version_key(r.tag))
    return latest if version_key(latest.tag) > version_key(installed) else None
