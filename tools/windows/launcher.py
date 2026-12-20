"""Portable Windows GUI entry point. Keep worker startup ahead of Qt imports."""

import multiprocessing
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
    if sys.argv[1:] == ["--internal-smoke-test"]:
        sys.exit(smoke_test())
    if sys.argv[1:] == ["--internal-visible-test"]:
        from visible import run

        sys.exit(run())
    from loudspeakerstudio.__main__ import main

    sys.exit(main())
