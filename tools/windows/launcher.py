"""Portable Windows GUI entry point. Keep worker startup ahead of Qt imports."""

import multiprocessing
import sys

if __name__ == "__main__":
    multiprocessing.freeze_support()
    if sys.argv[1:] == ["--internal-smoke-test"]:
        from smoke import run

        sys.exit(run())
    from loudspeakerstudio.__main__ import main

    sys.exit(main())
