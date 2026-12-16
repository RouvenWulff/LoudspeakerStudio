"""Development only. Start a separate two-way session without measurement data."""

import argparse
import sys
from uuid import uuid4

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import (
    ACVoltageSource,
    Capacitor,
    Circuit,
    CircuitNode,
    DriverDefinition,
    DriverElement,
    Inductor,
    Polarity,
    Project,
    ProjectDriver,
)


def validation_project(args: list[str]) -> Project:
    """A low-pass and high-pass branch in parallel across a single RMS source."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--volts", type=float, default=2.83, help="source V RMS")
    parser.add_argument("--invert-tweeter", action="store_true")
    for band, inductance, capacitance in (("low", 1.0, 10.0), ("high", 0.33, 6.8)):
        for key, value in (
            ("mh", inductance),
            ("uf", capacitance),
            ("dcr", 0.0),
            ("esr", 0.0),
        ):
            parser.add_argument(f"--{band}-{key}", type=float, default=value)
    values = parser.parse_args(args)
    if not values.volts > 0:
        parser.error("Use a positive RMS source voltage.")
    w, t = [
        ProjectDriver(name=name, definition=DriverDefinition())
        for name in ("Woofer", "Tweeter")
    ]
    a, g, b, h = [uuid4() for _ in range(4)]
    try:
        circuit = Circuit(
            nodes=[CircuitNode(node_id=n) for n in (a, g, b, h)],
            ground_node_id=g,
            components=[
                ACVoltageSource(
                    reference="V1",
                    positive_node_id=a,
                    negative_node_id=g,
                    voltage_rms_v=values.volts,
                ),
                Inductor(
                    reference="L1",
                    positive_node_id=a,
                    negative_node_id=b,
                    inductance_h=values.low_mh * 1e-3,
                    dcr_ohm=values.low_dcr,
                ),
                Capacitor(
                    reference="C1",
                    positive_node_id=b,
                    negative_node_id=g,
                    capacitance_f=values.low_uf * 1e-6,
                    esr_ohm=values.low_esr,
                ),
                DriverElement(
                    reference="LF",
                    positive_node_id=b,
                    negative_node_id=g,
                    driver_id=w.driver_id,
                ),
                Capacitor(
                    reference="C2",
                    positive_node_id=a,
                    negative_node_id=h,
                    capacitance_f=values.high_uf * 1e-6,
                    esr_ohm=values.high_esr,
                ),
                Inductor(
                    reference="L2",
                    positive_node_id=h,
                    negative_node_id=g,
                    inductance_h=values.high_mh * 1e-3,
                    dcr_ohm=values.high_dcr,
                ),
                DriverElement(
                    reference="HF",
                    positive_node_id=h,
                    negative_node_id=g,
                    driver_id=t.driver_id,
                ),
            ],
        )
    except ValueError as exc:
        parser.error(str(exc))
    p = Project(name="Development · Two-way validation", drivers=[w, t])
    v = p.active_version.version_id
    p = p.set_circuit(v, circuit)
    return (
        p.set_polarity(v, t.driver_id, Polarity.INVERTED)
        if values.invert_tweeter
        else p
    )


if __name__ == "__main__":
    from .__main__ import main

    sys.exit(main(ProjectSession(validation_project(sys.argv[1:]))))
