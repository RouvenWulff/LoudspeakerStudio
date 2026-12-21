"""Capture only the branded options window on a disposable Windows runner."""

import os
import struct
import subprocess
import sys
import time
from pathlib import Path

from PySide6.QtGui import QImage

from .package import digest, require


def capture(path: Path) -> None:
    """Ask the window to paint into a bitmap, even on a headless desktop."""
    if sys.platform != "win32":
        raise RuntimeError("Windows required")
    import ctypes
    from ctypes import wintypes

    user = ctypes.windll.user32
    gdi = ctypes.windll.gdi32
    title = ctypes.create_unicode_buffer(512)
    for _ in range(120):
        window = wintypes.HWND(user.FindWindowW("TWizardForm", None))
        if window and user.IsWindowVisible(window):
            user.GetWindowTextW(window, title, len(title))
            if "LoudspeakerStudio" in title.value:
                break
        time.sleep(0.25)
    else:
        raise TimeoutError("No visible LoudspeakerStudio wizard")

    time.sleep(1)
    rect = wintypes.RECT()
    require(user.GetWindowRect(window, ctypes.byref(rect)), "No wizard bounds")
    w, h = rect.right - rect.left, rect.bottom - rect.top
    require(0 < w <= 4096 and 0 < h <= 4096, "Invalid wizard size")
    # Top-down, uncompressed 32-bit Windows BITMAPINFOHEADER.
    header = struct.pack("<IiiHH6I", 40, w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
    bits = ctypes.c_void_p()
    dc = wintypes.HDC(gdi.CreateCompatibleDC(None))
    require(dc, "No capture context")
    bitmap = wintypes.HBITMAP(
        gdi.CreateDIBSection(dc, header, 0, ctypes.byref(bits), None, 0)
    )
    try:
        require(bitmap and bits.value, "No capture buffer")
        old = wintypes.HGDIOBJ(gdi.SelectObject(dc, bitmap))
        try:
            require(user.PrintWindow(window, dc, 2), "PrintWindow failed")
            gdi.GdiFlush()
            data = ctypes.string_at(bits, w * h * 4)
            image = QImage(data, w, h, QImage.Format.Format_RGB32)
            require(image.save(str(path)), "Failed to write screenshot")
            print(path, title.value, w, h, "DPI", user.GetDpiForWindow(window))
        finally:
            gdi.SelectObject(dc, old)
    finally:
        gdi.DeleteObject(bitmap)
        gdi.DeleteDC(dc)


def main() -> None:
    if sys.platform != "win32":
        raise RuntimeError("Windows required")
    import winreg

    require(
        os.environ.get("GITHUB_ACTIONS") == "true"
        and os.environ.get("LSS_RUNNER_KIND") == "github-hosted",
        "Disposable Windows runner required",
    )
    setup = next(Path("dist/alpha").glob("*-Setup.exe")).resolve()
    require(
        setup.with_suffix(".exe.sha256").read_text().split()
        == [digest(setup), setup.name],
        "Setup checksum mismatch",
    )
    output = Path("build/wizard")
    output.mkdir(parents=True, exist_ok=True)
    key = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
    name = "AppsUseLightTheme"
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as settings:
        try:
            previous = winreg.QueryValueEx(settings, name)
        except FileNotFoundError:
            previous = None
        try:
            for light, mode in ((1, "light"), (0, "dark")):
                winreg.SetValueEx(settings, name, 0, winreg.REG_DWORD, light)
                with subprocess.Popen([str(setup), "/SP-", "/NORESTART"]) as process:
                    try:
                        capture(output / f"{mode}.png")
                    finally:
                        # Only this preview's loader and its child. Never click Install.
                        if process.poll() is None:
                            subprocess.run(
                                ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                                check=True,
                                timeout=15,
                            )
        finally:
            if previous is None:
                winreg.DeleteValue(settings, name)
            else:
                winreg.SetValueEx(settings, name, 0, previous[1], previous[0])


if __name__ == "__main__":
    main()
