"""Drive real desktop code with isolated storage and synthetic inputs only."""

import json
import logging
import os
import sys
import traceback
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from typing import TextIO

import numpy as np
from PySide6.QtCore import QEventLoop, QSettings, Qt, QTimer
from PySide6.QtGui import QAccessible, QImage, QInputMethodEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QLineEdit
from scipy.special import expit  # type: ignore[import-untyped]

from loudspeakerstudio import diagnostics
from loudspeakerstudio.__main__ import application
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import Confirmation
from loudspeakerstudio.dev_crossover import validation_project
from loudspeakerstudio.io import MeasurementSource, import_measurement
from loudspeakerstudio.models import (
    AcousticMeasurement,
    ImpedanceMeasurement,
    MeasurementPlane,
)
from loudspeakerstudio.ui.bom_dialog import BillDialog
from loudspeakerstudio.ui.graphics_dialog import GraphicsDialog
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.recovery import Recovery
from loudspeakerstudio.ui.sonogram import palette


def hosted_intel_cocoa() -> bool:
    return bool(
        sys.platform == "darwin"
        and os.environ.get("LSS_INTEL_VM_SMOKE") == "1"
        and QApplication.platformName() == "cocoa"
        and diagnostics.bundle()
    )


def desktop_resources() -> None:
    """Check resources affected by desktop packaging without opening a native dialog."""
    edit = QLineEdit()
    QTest.keyClick(edit, Qt.Key.Key_A)
    event = QInputMethodEvent()
    event.setCommitString("Ü音")
    QApplication.sendEvent(edit, event)
    if edit.text() != "aÜ音" or not QAccessible.queryAccessibleInterface(edit):
        raise RuntimeError("Text input or accessibility")
    if os.environ.get("LSS_RUNNER_CLIPBOARD_TEST") == "1" and diagnostics.bundle():
        edit.selectAll()
        edit.copy()
        edit.clear()
        edit.paste()
        if edit.text() != "aÜ音":
            raise RuntimeError("Clipboard")
    dialog = QFileDialog()
    if hosted_intel_cocoa():
        # macos.test_copy also requires this executable's offscreen run.
        # Avoid the hosted Intel icon service when testing the native dialog.
        with TemporaryDirectory(prefix="Übertragung ") as folder:
            dialog.setDirectory(folder)
            dialog.selectFile("Übertragung.lss")
            if not Path(dialog.directoryUrl().toLocalFile()).samefile(folder):
                raise RuntimeError("Cocoa Unicode directory")
    else:
        # The Windows shell has no selection until its modal dialog is opened.
        # Exercise Qt's widget backend here and check shell integration on a desktop.
        dialog.setOption(QFileDialog.Option.DontUseNativeDialog)
        dialog.selectFile("Übertragung.lss")
        selection = dialog.selectedFiles()
        if len(selection) != 1 or Path(selection[0]).name != "Übertragung.lss":
            raise RuntimeError("Unicode file selection")
    dialog.reject()
    if palette(False).shape != (256, 4):
        raise RuntimeError("Turbo palette")
    if not np.array_equal(np.fft.fft([1.0, 0.0]), [1.0, 1.0]):
        raise RuntimeError("NumPy FFT")


def exercise(root: Path) -> None:
    desktop_resources()
    if expit(0.0) != 0.5:
        raise RuntimeError("SciPy native extension")
    source = MeasurementSource(
        "test.txt",
        b"* This data was exported from the Dayton Audio Test System: DATS\n"
        b"Re 0 [Ohms]\nFreq Impedance Phase\n20\t8\t0\n20000\t8\t0",
    )
    load = import_measurement(source).measurement
    if not isinstance(load, ImpedanceMeasurement) or load.magnitude_ohm.tolist() != [
        8,
        8,
    ]:
        raise RuntimeError("Frozen impedance import")
    project = validation_project([])
    for driver in project.drivers:
        definition = replace(
            driver.definition,
            acoustic_measurements=[
                AcousticMeasurement(
                    [20, 20000],
                    [82, 82],
                    [0, 0],
                    plane=MeasurementPlane.HORIZONTAL,
                    angle_deg=angle,
                )
                for angle in (0, 15)
            ],
            impedance_measurement=load,
        )
        project = project.update_driver(replace(driver, definition=definition))
    session = ProjectSession(project)
    session.simulation.refresh(project)
    session.simulation.confirm(project, Confirmation(compatible=True))
    file = root / "Übertragung 1.lss"
    session.save(file)
    session.new_project()
    if (
        not session.open_project(file)
        or session.project.project_id != project.project_id
    ):
        raise RuntimeError("Project round trip")
    window = MainWindow(
        session,
        library_path=root / "isolated.db",
        settings=QSettings(str(root / "test.ini"), QSettings.Format.IniFormat),
    )
    window.recovery = Recovery(window, root / "Recovery")
    window.setAttribute(
        Qt.WidgetAttribute.WA_DontShowOnScreen, sys.platform != "darwin"
    )
    if hosted_intel_cocoa():
        # Qt fetches the system application icon on first Cocoa focus. Hosted
        # Intel runners can hang in that synchronous IconServices request.
        window.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        window.setWindowFlag(Qt.WindowType.WindowDoesNotAcceptFocus)
    window.show()
    try:
        canvas = window.crossover.canvas
        if (
            not canvas.view.disconnect_mode
            or not canvas.tools.modes[True].isChecked()
            or canvas.tools.modes[False].isChecked()
            or window.files.settings.contains("schematic/movementMode")
        ):
            raise RuntimeError("Fresh movement preference")
        window.drivers_button.click()
        hint = window.drivers.measurements.pages[0].assumption
        if (
            not hint.isVisible()
            or hint.text() != "ⓘ Negative angles are mirrored."
            or hint.toolTip()
            != (
                "Negative horizontal angles are mirrored from the corresponding "
                "positive measurements. Original measurement data remains unchanged."
            )
            or hint.accessibleDescription() != hint.toolTip()
        ):
            raise RuntimeError("Horizontal symmetry information")
        window.driver_tabs.setCurrentIndex(1)
        if window.library is None or window.pages.currentWidget() is not window.library:
            raise RuntimeError("Driver library")
        window.driver_tabs.setCurrentIndex(0)
        window.enclosure_button.click()
        if window.pages.currentWidget() is not window.enclosure:
            raise RuntimeError("Enclosure workspace")
        window.dark_action.trigger()
        window.light_action.trigger()
        window.workspace.click()
        limit = monotonic() + 30
        c = window.results
        while c.busy or c.maps.busy or c.overlays.running:
            if monotonic() > limit:
                raise TimeoutError("Diagram publication")
            loop = QEventLoop()
            QTimer.singleShot(20, loop.quit)
            loop.exec()
        current = session.simulation.current
        if not (
            window.diagrams.plots
            and window.results.spl.curves
            and current.electrical
            and current.acoustic
            and current.acoustic.total
        ):
            raise RuntimeError("Missing simulation or diagram")
        if not (
            np.all(np.isfinite(current.electrical.input_impedance_ohm))
            and np.all(np.isfinite(current.acoustic.total.values))
        ):
            raise RuntimeError("Invalid simulation")
        graphic = GraphicsDialog(window)
        try:
            graphic.content.setCurrentIndex(1)
            graphic.diagram.setCurrentText("SPL")
            art = graphic.composition()
            if QImage.fromData(art.encode(False)).isNull():
                raise RuntimeError("PNG export")
            if not art.encode(True).rstrip().endswith(b"%%EOF"):
                raise RuntimeError("PDF export")
        finally:
            graphic.reject()
        bill = BillDialog(window)
        try:
            bill.format.setCurrentText("PDF")
            if not bill.encode().startswith(b"%PDF"):
                raise RuntimeError("BOM export")
            bill.render_preview()
        finally:
            bill.reject()
        if sys.platform == "darwin" and diagnostics.bundle():
            from PySide6.QtCore import QUrl
            from PySide6.QtGui import QFileOpenEvent

            from loudspeakerstudio.__main__ import FinderApplication

            app = QApplication.instance()
            if not isinstance(app, FinderApplication) or not window.isVisible():
                raise RuntimeError("Cocoa window unavailable")
            app.owner = window
            try:
                if not QApplication.sendEvent(
                    app, QFileOpenEvent(QUrl.fromLocalFile(str(file)))
                ) or app.waiting != [str(file)]:
                    raise RuntimeError("Local Finder document event")
                session.new_project()
                app.deliver()
                if session.project.project_id != project.project_id:
                    raise RuntimeError("Finder document")
            finally:
                app.owner = None
    finally:
        if not window.close():
            raise RuntimeError("Window shutdown")


def run(trace: TextIO) -> int:
    app = application()
    app.setQuitOnLastWindowClosed(False)
    with TemporaryDirectory() as temp:
        root = Path(temp)
        handler = diagnostics.install(root / "Diagnostics")

        def verify() -> None:
            try:
                exercise(root)
            except Exception:
                traceback.print_exc(file=trace)
                logging.exception("Smoke failed")
                app.exit(1)
            else:
                app.exit(0)

        QTimer.singleShot(0, verify)
        result = app.exec()
        errors = root / "Diagnostics" / diagnostics.LOG_NAME
        handler.close()
        if errors.exists() or handler.failed:
            if sys.stderr and errors.exists():
                print(errors.read_text(encoding="utf-8"), file=sys.stderr)
            return 1
        if result:
            return result
        with Path("smoke.json").open("x", encoding="utf-8") as file:
            json.dump(
                {
                    "version": app.applicationVersion(),
                    "platform": app.platformName(),
                    "frozen": bool(diagnostics.bundle()),
                    "build": diagnostics.build_id(),
                },
                file,
            )
    return 0
