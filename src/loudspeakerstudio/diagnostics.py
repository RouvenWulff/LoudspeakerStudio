"""Offline build identity and bounded diagnostics without user content."""

import json
import logging
import platform
import re
import sys
import threading
from importlib.metadata import version
from logging.handlers import RotatingFileHandler
from pathlib import Path
from types import TracebackType

VERSION = version("loudspeakerstudio")
DISPLAY_VERSION = re.sub(r"a(\d+)$", r" Alpha \1", VERSION)
LOG_NAME = "errors.log"


def bundle() -> Path | None:
    root = getattr(sys, "_MEIPASS", None)
    return Path(root) if root else None


def build_id() -> str:
    """Only trust a revision supplied by the isolated build job."""
    root = bundle()
    if root is None:
        return "Development"
    try:
        data = json.loads((root / "build.json").read_text(encoding="utf-8"))
        if (
            data["version"] == VERSION
            and re.fullmatch(r"[0-9a-f]{40}", data["revision"])
            and re.fullmatch(r"[0-9]+\.[0-9]+", data["run"])
        ):
            target = (
                f"macOS {platform.machine()}"
                if sys.platform == "darwin" and data.get("platform") == "macOS"
                else "Windows x64"
            )
            return f"{target} #{data['run']} · {data['revision'][:12]}"
    except (OSError, ValueError, TypeError, KeyError):
        return "Unknown package"
    return "Unknown package"


def system_info() -> str:
    """Safe to display and copy without user, host, project or path details."""
    return (
        f"Build {build_id()}\n"
        f"{platform.system()} {platform.release()} · {platform.machine()}\n"
        f"Python {platform.python_version()} · PySide6 {version('PySide6')}\n"
        f"NumPy {version('numpy')} · SciPy {version('scipy')}"
    )


class ErrorLog(RotatingFileHandler):
    """Allowlist exception type and frame locations. Never format user data."""

    def handleError(self, record: logging.LogRecord) -> None:
        # A read-only folder or locked log must not break editing or print
        # the original (potentially private) record to a console.
        self.failed = True

    def __init__(self, path: Path) -> None:
        self.failed = False
        details = " · ".join(system_info().splitlines())
        self.identity = f"LoudspeakerStudio {VERSION} · {details}"
        super().__init__(
            path, maxBytes=256 * 1024, backupCount=2, encoding="utf-8", delay=True
        )
        self.setLevel(logging.ERROR)

    def format(self, record: logging.LogRecord) -> str:
        stamp = logging.Formatter().formatTime(record)
        lines = [f"{stamp} {self.identity}"]
        if record.exc_info and record.exc_info[0]:
            lines.append(record.exc_info[0].__name__)
            tb = record.exc_info[2]
            while tb:
                frame = tb.tb_frame
                module = frame.f_globals.get("__name__", "")
                if isinstance(module, str) and module.startswith("loudspeakerstudio."):
                    lines.append(f"  {module}.{frame.f_code.co_name}:{tb.tb_lineno}")
                tb = tb.tb_next
        else:
            lines.append("Application error")
        return "\n".join(lines[:40])


def install(directory: Path) -> ErrorLog:
    """Capture existing logging.exception sites and uncaught UI/worker errors."""
    directory.mkdir(parents=True, exist_ok=True)
    handler = ErrorLog(directory / LOG_NAME)
    logger = logging.getLogger()
    logger.addHandler(handler)
    previous = sys.excepthook
    worker = threading.excepthook

    def uncaught(
        kind: type[BaseException], error: BaseException, tb: TracebackType | None
    ) -> None:
        logger.error("Unhandled exception", exc_info=(kind, error, tb))
        previous(kind, error, tb)

    def threaded(args: threading.ExceptHookArgs) -> None:
        if args.exc_type is not SystemExit and args.exc_value is not None:
            logger.error(
                "Worker exception",
                exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
            )
        worker(args)

    sys.excepthook = uncaught
    threading.excepthook = threaded
    return handler
