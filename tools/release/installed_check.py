"""Synthetic user files and native window checks for the hosted installer test."""

import getpass
import json
import os
import shutil
import sys
import time
from pathlib import Path
from zipfile import ZipFile

from PySide6.QtCore import QSettings

from loudspeakerstudio.__main__ import application
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import DriverDefinition
from loudspeakerstudio.persistence.library import Library
from loudspeakerstudio.ui.library import database_path

from .package import ROOT, digest, member, require


def fixtures(folder: Path, create: bool) -> None:
    """Check user data independently of the installation directory."""
    app = application()
    settings = QSettings(app.organizationName(), app.applicationName())
    db = database_path()
    backup = db.with_suffix(".sqlite3.v3-test.bak")
    files = [folder / ("Über Test & 測定." + ext) for ext in ("lss", "lssd", "lssl")]
    record = folder / "original.json"
    if create:
        folder.mkdir()
        require(not db.exists() and not backup.exists(), "Existing library")
        ProjectSession().save(files[0])
        store = Library(db)
        store.save(DriverDefinition(model="Synthetic"))
        store.export(files[1], store.entries()[0])
        store.export(files[2])
        shutil.copyfile(db, backup)
        settings.setValue("installer-test", "preserve")
        settings.sync()
    hashes = {str(p): digest(p) for p in [db, backup, *files]}
    if create:
        record.write_text(json.dumps(hashes), encoding="utf-8")
    require(hashes == json.loads(record.read_text("utf-8")), "Changed user files")
    require(settings.value("installer-test") == "preserve", "Lost user setting")
    print("Verified project, driver, archive, database, backup and setting")


def installed(folder: Path) -> None:
    with ZipFile(next(Path("dist/alpha").glob("*.zip"))) as archive:
        expected = {
            p.removeprefix(ROOT): member(archive, p) for p in archive.namelist()
        }
    for ext in ("LSS", "LSSD", "LSSL"):
        expected[f"FileIcons/{ext}.ico"] = digest(Path(f"assets/icons/files/{ext}.ico"))
    actual = {
        p.relative_to(folder).as_posix(): digest(p)
        for p in folder.rglob("*")
        if p.is_file() and p != folder / "payload.sha256"
    }
    require(actual == expected, "Installed files differ from ZIP or approved icons")
    print("Verified", len(actual), "installed files including all three file icons")


def import_caption(caption: str, title: str) -> bool:
    """Qt can append the application display name to a native window title."""
    return caption == title or caption in {
        f"{title} {separator} LoudspeakerStudio" for separator in ("-", "–", "—")
    }


def dismiss(title: str, pid: int) -> None:
    """Cancel only the expected import prompt of the launched GUI process."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        user = ctypes.windll.user32
        windows: dict[int, str] = {}

        def collect(hwnd: int, unused: int) -> bool:
            handle = wintypes.HWND(hwnd)
            owner = wintypes.DWORD()
            user.GetWindowThreadProcessId(handle, ctypes.byref(owner))
            if owner.value == pid and user.IsWindowVisible(handle):
                text = ctypes.create_unicode_buffer(512)
                user.GetWindowTextW(handle, text, len(text))
                windows[hwnd] = text.value
            return True

        callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        seen: set[str] = set()
        for _ in range(240):
            windows.clear()
            user.EnumWindows(callback(collect), 0)
            seen.update(windows.values())
            for hwnd, caption in windows.items():
                if import_caption(caption, title) and user.PostMessageW(
                    wintypes.HWND(hwnd), 0x0010, 0, 0
                ):
                    print("Cancelled import prompt", repr(caption))
                    return
            time.sleep(0.25)
        raise RuntimeError(f"Missing {title} for PID {pid}, observed {sorted(seen)}")
    raise RuntimeError("Windows required")


if __name__ == "__main__":
    require(
        sys.platform == "win32"
        and (
            (
                os.environ.get("GITHUB_ACTIONS") == "true"
                and os.environ.get("LSS_RUNNER_KIND") == "github-hosted"
            )
            or (
                os.environ.get("LSS_DISPOSABLE_VM") == "installer-lifecycle"
                and os.environ.get("LSS_DISPOSABLE_PROFILE") == "1"
                and getpass.getuser() == "LSSReleaseTest"
                and Path.home() == Path(r"C:\Users\LSSReleaseTest")
            )
        ),
        "Disposable Windows runner required",
    )
    match sys.argv[1:]:
        case ["seed" | "check" as action, path]:
            fixtures(Path(path), action == "seed")
        case ["installed", path]:
            installed(Path(path))
        case ["dismiss", caption, process]:
            dismiss(caption, int(process))
        case _:
            raise ValueError("Invalid installer test argument")
