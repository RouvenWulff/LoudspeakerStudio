"""Atomic local recovery generations. The project codec validates embedded data."""

import json
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from uuid import uuid4

from .editing import State
from .project_files import (
    PersistenceError,
    load_project,
    save_project,
    validate_layout_edit,
)


@dataclass(frozen=True)
class Point:
    state: State
    original: Path | None
    timestamp: datetime
    migrated: bool = False


class Journal:
    """One exclusively owned directory. Serialize outside the publication lock."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.lock = Lock()
        self.closed = False
        self.valid: list[Path] = []

    def generations(self) -> list[Path]:
        return sorted(
            (
                p
                for p in self.path.iterdir()
                if p.name.isascii()
                and p.name.isdecimal()
                and len(p.name) == 16
                and not p.is_symlink()
            ),
            reverse=True,
        )

    def latest(self) -> Point | None:
        latest = None
        self.valid = []
        entries = self.generations()
        for folder in entries:
            try:
                meta = json.loads((folder / "info.json").read_text(encoding="utf-8"))
                name = meta["path"]
                if name is not None and (
                    not isinstance(name, str)
                    or "\x00" in name
                    or not Path(name).is_absolute()
                ):
                    continue
                original = Path(name) if name is not None else None
                migrated = meta.get("migrated", False)
                if not isinstance(migrated, bool) or (migrated and original is None):
                    continue
                stamp = datetime.fromisoformat(meta["time"])
                # Validate the local time before offering this generation.
                stamp = stamp.astimezone()
                project, owner = load_project(folder / "project.lss")
                validate_layout_edit(project)
            except (
                OSError,
                ValueError,
                TypeError,
                KeyError,
                OverflowError,
                RecursionError,
                PersistenceError,
            ):
                continue
            if latest is None:
                latest = Point(State.read(project, owner), original, stamp, migrated)
            self.valid.append(folder)
            if len(self.valid) == 2:
                break
        if entries and latest is None:
            raise ValueError("No valid recovery generation")
        return latest

    def write(
        self, state: State, original: Path | None, *, migrated: bool = False
    ) -> None:
        if not isinstance(migrated, bool) or (migrated and original is None):
            raise ValueError("Invalid recovery migration metadata")
        if original is not None and (
            not original.is_absolute() or "\x00" in str(original)
        ):
            raise ValueError("Invalid original recovery path")
        with self.lock:
            if self.closed:
                return
            self.path.mkdir(mode=0o700, parents=True, exist_ok=True)
            entries = self.generations()
            number = int(entries[0].name) + 1 if entries else 1
            if number >= 10**16:
                # A damaged directory must not make a new generation
                # undiscoverable while pruning a valid fallback.
                raise OSError("Recovery generation limit reached")
        with TemporaryDirectory(dir=self.path.parent, prefix=".writing-") as tmp:
            folder = Path(tmp) / "generation"
            folder.mkdir(mode=0o700)
            save_project(folder / "project.lss", state.project, state.workspace())
            info = {
                "path": str(original) if original else None,
                "migrated": migrated,
                "time": datetime.now().astimezone().isoformat(),
            }
            (folder / "info.json").write_text(json.dumps(info), encoding="utf-8")
            with self.lock:
                if self.closed:
                    return
                target = self.path / f"{number:016d}"
                folder.rename(target)
                self.valid = [target, *self.valid[:1]]
                for old in entries:
                    if old not in self.valid:
                        shutil.rmtree(old)

    def retire(self) -> None:
        """Invalidate a pending publication before removing this session's files."""
        with self.lock:
            self.closed = True
            if self.path.exists():
                trash = self.path.with_name(".retired-" + uuid4().hex)
                self.path.rename(trash)
                shutil.rmtree(trash)
