"""Translate a design into a measurement-free, immutable simulation request."""

from dataclasses import dataclass
from decimal import Decimal

from loudspeakerstudio.models import Project, ThieleSmallParameters
from loudspeakerstudio.models.enclosure import (
    Capacitor,
    Chamber,
    Principle,
    Role,
    WiringState,
)
from loudspeakerstudio.models.ports import PortResult
from loudspeakerstudio.models.volume import resolve_port
from loudspeakerstudio.simulation.bass_reflex import Vent
from loudspeakerstudio.simulation.closed_box import Drive, Prediction, predict


@dataclass(frozen=True, slots=True)
class Response:
    message: str
    prediction: Prediction | None = None
    xmax: float | None = None
    xmech: float | None = None
    velocity_limit: float | None = None


def response(
    project: Project,
    chamber: Chamber | None,
    net_m3: Decimal | None,
    voltage: float | None,
    port: PortResult | None = None,
    capacitor: Capacitor | None = None,
    resistance_ohm: float | None = None,
) -> Response:
    if chamber is None:
        return Response("Check cabinet inputs")
    if chamber.principle == Principle.PASSIVE:
        return Response("Passive Radiator\nSimulation pending")
    vent = None
    if chamber.principle == Principle.REFLEX:
        geometry = port or resolve_port(chamber, project)
        if geometry.error:
            return Response(geometry.error)
        if not geometry.area_m2 or not geometry.fb_hz or geometry.net_m3 != net_m3:
            return Response("Check port geometry and net volume")
        duct = chamber.port
        vent = Vent(
            geometry.fb_hz,
            float(geometry.area_m2),
            duct.count,
            duct.ql,
            duct.qa,
            duct.qp,
        )
    if not chamber.drivers:
        return Response("Select a driver")
    uid = chamber.drivers[0].driver_id
    wiring = chamber.wiring(None, compatible=project.chamber_role(uid) == Role.DRIVER)
    if wiring.state == WiringState.INCOMPATIBLE:
        return Response("Resolve driver assignments")
    if not wiring.series or not wiring.parallel:
        return Response("Select driver connection")
    if not net_m3 or net_m3 <= 0:
        return Response("Enter positive net volume")
    if voltage is None:
        return Response("Enter positive input voltage")
    if capacitor is None or resistance_ohm is None:
        v = next(
            (
                v
                for v in project.enclosures.variants
                if any(c.id == chamber.id for c in v.chambers)
            ),
            None,
        )
        if capacitor is None:
            capacitor = v.capacitor if v else Capacitor()
        if resistance_ohm is None:
            resistance_ohm = v.resistance_ohm if v else 0.0
    if capacitor.enabled and not capacitor.farads:
        return Response("Enter series capacitance in µF.")
    d = project.get_driver(uid).definition
    t = d.thiele_small or ThieleSmallParameters()
    try:
        p = predict(
            t,
            Drive(
                float(net_m3),
                voltage,
                wiring.series,
                wiring.parallel,
                capacitor if capacitor.enabled else Capacitor(),
                resistance_ohm,
            ),
            vent,
        )
    except ValueError as exc:
        return Response(str(exc))
    return Response(
        p.issue,
        p,
        float(t.xmax_m) if t.xmax_m is not None else None,
        d.specifications.xmech_m,
        chamber.port.velocity_limit if vent else None,
    )
