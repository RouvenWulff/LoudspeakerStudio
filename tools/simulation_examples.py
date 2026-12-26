"""Generate independent GPL project examples from synthetic SI inputs only."""

import argparse
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.studies import start
from loudspeakerstudio.models import (
    DriverDefinition,
    ProjectDriver,
    ThieleSmallParameters,
)
from loudspeakerstudio.models.enclosure import (
    Balanced,
    Connection,
    Principle,
    Role,
    Topology,
    VolumeDefinition,
    VolumeMode,
)
from loudspeakerstudio.models.ports import Port, TuningMode
from loudspeakerstudio.models.specifications import Specifications

EXAMPLES = {
    26: "Single driver simulation",
    27: "Alignment comparison",
    28: "Driver comparison",
    29: "Multiple driver configurations",
}


def example(number: int) -> ProjectSession:
    """Synthetic design exercises, unrelated to any commercial transducer."""
    session = ProjectSession()

    def driver(
        model: str, fs: float, qes: float, vas: float, stroke: float
    ) -> ProjectDriver:
        d = ProjectDriver(
            name=model,
            definition=DriverDefinition(
                manufacturer="Synthetic",
                model=model,
                classification="Woofer",
                thiele_small=ThieleSmallParameters(
                    fs_hz=fs,
                    qms=4,
                    qes=qes,
                    vas_m3=vas,
                    sd_m2=0.022,
                    re_ohm=6,
                    le_h=0.0004,
                    xmax_m=stroke,
                ),
                specifications=Specifications(
                    nominal_ohm=8, xmech_m=round(stroke * 1.5, 6)
                ),
            ),
        )
        session.adopt_study(
            session.project, session.project.add_driver(d), "Example driver"
        )
        return d

    woofer = driver("W22", 30, 4 / 9, 0.05, 0.006)

    def add(
        name: str,
        d: ProjectDriver = woofer,
        *,
        litres: int = 35,
        hz: int | None = None,
        qty: int = 1,
        wiring: Topology | None = None,
        passive: ProjectDriver | None = None,
    ) -> None:
        designs = start(session.project.enclosures, d.driver_id).rename_variant(name)
        if wiring:
            designs = designs.quantity(qty).connect(wiring)
        if number != 26:
            principle = (
                Principle.REFLEX
                if hz
                else Principle.PASSIVE
                if passive
                else Principle.CLOSED
            )
            designs = designs.configure(principle).set_volume(
                VolumeDefinition(VolumeMode.NET, Decimal(litres) / 1000)
            )
            if hz:
                c = designs.chamber
                assert c
                designs = designs.set_tuning(
                    replace(
                        c,
                        port=Port(
                            mode=TuningMode.TARGET,
                            target_hz=hz,
                            diameter_m=0.065,
                            wall_m=0.002,
                        ),
                    )
                )
            elif passive:
                designs = designs.assign(
                    passive.driver_id, Role.RADIATOR
                ).radiator_quantity(passive.driver_id, 2)
                c = designs.chamber
                assert c
                designs = designs.set_tuning(c.with_added_mass(0.015))
        session.edit_enclosure(designs, "Example simulation")

    if number == 26:
        add("Automatic alignment")
    elif number == 27:
        add("Sealed", litres=30)
        add("Compact", hz=35)
        add("Large", litres=48, hz=35)
        add("Low tuning", litres=48, hz=30)
        pr = ProjectDriver(
            name="PR22",
            definition=DriverDefinition(
                manufacturer="Synthetic",
                model="PR22",
                classification="Passive Radiator",
                thiele_small=ThieleSmallParameters(
                    mms_kg=0.060,
                    cms_m_per_n=0.001,
                    sd_m2=0.021,
                    rms_kg_per_s=1.3,
                    xmax_m=0.010,
                ),
            ),
        )
        session.adopt_study(session.project, session.project.add_driver(pr), "Radiator")
        add("Twin radiators", litres=48, passive=pr)
    elif number == 28:
        add("Standard", hz=35)
        add("Long throw", driver("W22-L", 26, 0.38, 0.062, 0.010), hz=35)
        add("High resonance", driver("W22-H", 38, 0.49, 0.038, 0.004), hz=35)
    elif number == 29:
        add("Single")
        add("Series", qty=2, wiring=Connection.SERIES)
        add("Parallel", qty=2, wiring=Connection.PARALLEL)
        add("Series-parallel", qty=4, wiring=Balanced(2, 2))
    else:
        raise ValueError("Choose example 26–29.")
    return session


def generate(folder: Path) -> dict[int, Path]:
    """Never overwrite the user's local copies."""
    folder.mkdir(parents=True, exist_ok=True)
    files = {}
    for number, name in EXAMPLES.items():
        path = folder / f"{number} - {name}.lss"
        if not path.exists():
            example(number).save(path)
        files[number] = path
    return files


def run() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("build/examples"))
    parser.add_argument("--open", type=int, choices=EXAMPLES)
    args = parser.parse_args()
    files = generate(args.output)
    if args.open:
        from PySide6.QtCore import QTimer

        from loudspeakerstudio.__main__ import application, main
        from loudspeakerstudio.ui.main_window import MainWindow

        session = ProjectSession()
        if not session.open_project(files[args.open]):
            raise ValueError("Could not open the project.")
        app = application()

        def select_simulation() -> None:
            for window in app.topLevelWidgets():
                if isinstance(window, MainWindow):
                    window.enclosure_button.click()

        QTimer.singleShot(0, select_simulation)
        return main(session)
    for path in files.values():
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
