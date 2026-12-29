"""Portable Windows GUI entry point. Keep worker startup ahead of Qt imports."""

import multiprocessing
import os
import sys


def smoke_test() -> int:
    """Expose failures of the console-free test process to the build job."""
    import faulthandler
    import traceback

    with open("smoke-trace.txt", "x", encoding="utf-8") as trace:
        faulthandler.dump_traceback_later(60, file=trace)
        try:
            from smoke import run

            return run(trace)
        except Exception:
            # Avoid a windowed bootloader dialog on an unattended runner.
            traceback.print_exc(file=trace)
            return 1
        finally:
            faulthandler.cancel_dump_traceback_later()


if __name__ == "__main__":
    multiprocessing.freeze_support()
    if os.environ.get("LSS_LOCAL_BUNDLE") == "1" and sys.argv[1:] in (
        ["--internal-smoke-test"],
        ["--internal-visible-test"],
    ):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from local_profile import isolate

        with TemporaryDirectory() as temp:
            isolate(Path(temp))
            if sys.argv[1:] == ["--internal-smoke-test"]:
                sys.exit(smoke_test())
            from visible import run

            sys.exit(run())
    if sys.argv[1:] == ["--internal-smoke-test"]:
        sys.exit(smoke_test())
    if sys.argv[1:] == ["--internal-visible-test"]:
        from visible import run

        sys.exit(run())
    if sys.argv[1:] == ["--internal-setup-check"]:
        # Return a diagnostic exit status instead of a windowed bootloader dialog.
        try:
            from loudspeakerstudio.__main__ import application

            app = application()
            native = app.platformName() == "windows" and not app.windowIcon().isNull()
        except Exception:
            sys.exit(2)
        sys.exit(0 if native else 1)

    from loudspeakerstudio.__main__ import main

    sys.exit(main(arguments=sys.argv[1:]))
