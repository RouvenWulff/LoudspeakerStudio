"""Record only the tested application's windows on a Windows desktop."""

import ctypes
import os
import subprocess
import sys
import time
from ctypes import wintypes as wt
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtGui import QImage


def trace(exe: Path, folder: Path, label: str, *, baseline: bool = False) -> None:
    """Observe the real launcher without reading unrelated titles or desktop pixels."""
    if sys.platform != "win32":
        raise RuntimeError("Requires Windows")
    import struct

    user = ctypes.windll.user32
    kernel = ctypes.windll.kernel32
    kernel.OpenProcess.restype = wt.HANDLE
    gdi = ctypes.windll.gdi32
    for func in (gdi.CreateCompatibleDC, gdi.CreateDIBSection, gdi.SelectObject):
        func.restype = wt.HANDLE
    user.SetProcessDPIAware()
    folder.mkdir(parents=True, exist_ok=True)
    visible: dict[int, tuple[str, int, int]] = {}
    moments: dict[str, int] = {}
    children: set[int] = set()
    start = time.perf_counter()

    def elapsed() -> int:
        return round((time.perf_counter() - start) * 1000)

    def grab(hwnd: int, name: str, width: int, height: int) -> None:
        if not (0 < width <= 8192 and 0 < height <= 8192):
            return
        header = struct.pack("<IiiHH6I", 40, width, -height, 1, 32, 0, 0, 0, 0, 0, 0)
        bits = ctypes.c_void_p()
        dc = wt.HDC(gdi.CreateCompatibleDC(None))
        bmp = wt.HBITMAP(
            gdi.CreateDIBSection(dc, header, 0, ctypes.byref(bits), None, 0)
        )
        old = wt.HGDIOBJ(gdi.SelectObject(dc, bmp))
        try:
            if bits.value and user.PrintWindow(wt.HWND(hwnd), dc, 2):
                gdi.GdiFlush()
                data = ctypes.string_at(bits, width * height * 4)
                im = QImage(data, width, height, QImage.Format.Format_RGB32)
                if not im.save(str(folder / f"{label}-{elapsed():05d}-{name}.png")):
                    raise RuntimeError("Cannot save startup capture")
        finally:
            gdi.SelectObject(dc, old)
            gdi.DeleteObject(bmp)
            gdi.DeleteDC(dc)

    handles: list[int] = []

    def collect(hwnd: int, _: int) -> bool:
        handles.append(hwnd)
        return True

    visit = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)(collect)
    seen: set[int] = set()
    frames = 0
    last = -200
    popups = 0
    with TemporaryDirectory() as working:
        start = time.perf_counter()
        with subprocess.Popen(
            [str(exe), "--internal-visible-test"],
            cwd=working,
            env={**os.environ, "QT_QPA_PLATFORM": "windows", "LSS_BUILD_TEST": "1"},
        ) as proc:
            moments["process"] = elapsed()
            while proc.poll() is None:
                if elapsed() > 90000:
                    subprocess.run(
                        ["taskkill", "/PID", str(proc.pid), "/T", "/F"], check=True
                    )
                    raise TimeoutError("Visible test timed out")
                handles.clear()
                user.EnumWindows(visit, 0)
                visible.clear()
                for hwnd in handles:
                    handle = wt.HWND(hwnd)
                    if not user.IsWindowVisible(handle):
                        continue
                    cls = ctypes.create_unicode_buffer(256)
                    user.GetClassNameW(handle, cls, len(cls))
                    if not cls.value.startswith(("Qt", "LoudspeakerStudioStartup")):
                        continue
                    pid = wt.DWORD()
                    user.GetWindowThreadProcessId(handle, ctypes.byref(pid))
                    if pid.value != proc.pid and pid.value not in children:
                        h = wt.HANDLE(kernel.OpenProcess(0x1000, False, pid))
                        if not h:
                            continue
                        try:
                            buf = ctypes.create_unicode_buffer(32768)
                            n = wt.DWORD(len(buf))
                            if (
                                not kernel.QueryFullProcessImageNameW(
                                    h, 0, buf, ctypes.byref(n)
                                )
                                or Path(buf.value) != exe.parent / "app" / exe.name
                            ):
                                continue
                            children.add(pid.value)
                        finally:
                            kernel.CloseHandle(h)
                    rect = wt.RECT()
                    if not user.GetWindowRect(handle, ctypes.byref(rect)):
                        continue
                    width, height = rect.right - rect.left, rect.bottom - rect.top
                    title = ctypes.create_unicode_buffer(512)
                    user.GetWindowTextW(handle, title, len(title))
                    kind = (
                        "splash"
                        if pid.value == proc.pid
                        else "main"
                        if "LoudspeakerStudio" in title.value and width > 500
                        else "other"
                    )
                    visible[hwnd] = (kind, width, height)
                    moments.setdefault(kind, elapsed())
                    if hwnd not in seen:
                        seen.add(hwnd)
                        if kind == "other":
                            popups += 1
                            if baseline and popups == 1 and width <= 500:
                                grab(hwnd, kind, width, height)
                        if kind == "splash" and (
                            user.GetForegroundWindow() == hwnd
                            or not user.GetWindowLongW(handle, -20) & 0x08000000
                        ):
                            raise RuntimeError("Splash activation")
                    if kind == "splash" and elapsed() - last >= 120 and frames < 14:
                        grab(hwnd, kind, width, height)
                        frames += 1
                        last = elapsed()
                    if kind == "main" and "paint" not in moments:
                        grab(hwnd, kind, width, height)
                        moments["paint"] = elapsed()
                time.sleep(0.008)
            if proc.returncode:
                raise RuntimeError(f"Launcher exited {proc.returncode}")
        root = Path(working)
        if not (root / "visible.txt").is_file() or "main" not in moments:
            raise RuntimeError(f"No visible main window {moments}")
        marker = root / "ready.txt"
        if marker.is_file():
            moments["ready"] = round((float(marker.read_text()) - start) * 1000)
        print(label, moments, "transient windows", popups, "frames", frames, flush=True)
        if not baseline and popups:
            raise RuntimeError("Unexpected application window during startup")


if __name__ == "__main__":
    trace(
        Path(sys.argv[1]).resolve(),
        Path(sys.argv[2]),
        sys.argv[3],
        baseline="--baseline" in sys.argv,
    )
