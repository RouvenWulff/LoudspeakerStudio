"""Windowed native entry point without shell argument emulation."""

import multiprocessing
import sys

if __name__ == "__main__":
    multiprocessing.freeze_support()
    if sys.argv[1:] == ["--internal-smoke-test"]:
        import faulthandler
        import os
        import traceback
        from pathlib import Path

        with Path("trace.log").open("x") as trace:
            print("Entered Intel smoke", file=trace, flush=True)
            faulthandler.dump_traceback_later(35, repeat=True, file=trace)
            try:
                from PySide6.QtCore import (
                    QCoreApplication,
                    QSettings,
                    QStandardPaths,
                    Qt,
                )

                QCoreApplication.setAttribute(
                    Qt.ApplicationAttribute.AA_DontUseNativeDialogs
                )
                QStandardPaths.setTestModeEnabled(True)
                QCoreApplication.setOrganizationDomain("test.invalid")
                QSettings.setDefaultFormat(QSettings.Format.IniFormat)
                QSettings.setPath(
                    QSettings.Format.IniFormat,
                    QSettings.Scope.UserScope,
                    os.environ["HOME"],
                )
                from smoke import run

                print("Running Intel smoke", file=trace, flush=True)
                result = run(trace)
                print("Returned from Intel smoke", result, file=trace, flush=True)
                faulthandler.cancel_dump_traceback_later()
                sys.exit(result)
            except Exception:
                traceback.print_exc(file=trace)
                sys.exit(1)
    from loudspeakerstudio.__main__ import main

    sys.exit(main(arguments=sys.argv[1:]))
