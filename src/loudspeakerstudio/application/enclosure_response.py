"""Translate a design into a measurement-free, immutable simulation request."""

from dataclasses import dataclass
from decimal import Decimal

from loudspeakerstudio.models import Project, ThieleSmallParameters
from loudspeakerstudio.models.enclosure import (
    Capacitor,
    Chamber,
    Principle,
    Role,
    VolumeMode,
    WiringState,
)
from loudspeakerstudio.models.ports import PortResult
from loudspeakerstudio.models.tuning import Radiator, radiator_result
from loudspeakerstudio.models.volume import effective_volume, resolve_port
from loudspeakerstudio.simulation.bass_reflex import Vent
from loudspeakerstudio.simulation.closed_box import Drive, Prediction, predict
from loudspeakerstudio.simulation.passive import (
    Diaphragm,
    Load,
    balanced_mass,
    passive_response,
)

from .rooms import geometry_error


@dataclass(frozen=True, slots=True)
class Response:
    message: str
    prediction: Prediction | None = None
    xmax: float | None = None
    xmech: float | None = None
    velocity_limit: float | None = None


@dataclass(frozen=True, slots=True)
class MassRequest:
    """Inputs that invalidate an earlier balanced radiator proposal."""

    model: Prediction
    original: float
    xmax: float | None
    xmech: float | None

    @classmethod
    def prepare(cls, result: Response, unit: Radiator) -> "MassRequest | None":
        model = result.prediction
        if model and model.spectrum and unit.original_kg and unit.resistance:
            return cls(model, unit.original_kg, result.xmax, result.xmech)
        return None

    def same_balance_inputs(self, previous: "MassRequest") -> bool:
        """Compare every input consumed by balanced_mass, independent of plot arrays."""
        a, b = self.model.spectrum, previous.model.spectrum
        return bool(
            a
            and b
            and a.passive
            and b.passive
            and a.passive.load == b.passive.load
            and self.model.driver.parameters == previous.model.driver.parameters
            and self.model.drive == previous.model.drive
            and self.original == previous.original
            and self.xmax == previous.xmax
            and self.xmech == previous.xmech
        )

    def suggest(self) -> float | None:
        """A missing proposal leaves the current manual mass unchanged."""
        try:
            return balanced_mass(self.model, self.original, self.xmax, self.xmech)
        except (ArithmeticError, ValueError):
            return None


def passive_load(project: Project, chamber: Chamber) -> Load:
    if chamber.legacy_radiators:
        raise ValueError("Legacy radiators · Select one model or remove assignments.")
    result = radiator_result(chamber, project)
    if result.error:
        raise ValueError(result.error)
    definition = project.get_driver(chamber.radiators[0].driver_id).definition
    t = definition.thiele_small
    row = result.rows[0]
    if not (row.total_kg and row.compliance and row.area_m2):
        raise ValueError("Check passive radiator parameters.")
    unit = Diaphragm(
        row.total_kg,
        row.compliance,
        row.area_m2,
        row.resistance,
        float(t.xmax_m) if t and t.xmax_m is not None else None,
        definition.specifications.xmech_m,
    )
    return Load(unit, len(chamber.radiators), chamber.radiator_ql, chamber.radiator_qa)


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

    if (
        chamber.principle == Principle.PASSIVE
        and chamber.legacy_radiators
        and not any(
            v.constructed and chamber in v.chambers for v in project.enclosures.variants
        )
        and chamber.volume_mode == VolumeMode.NET
    ):
        return Response("Legacy radiators · Select one model and a common added mass.")
    problem = chamber.issue or geometry_error(project, chamber)
    if problem:
        return Response(problem)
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
    if (
        chamber.principle == Principle.PASSIVE
        and effective_volume(chamber, project).net_m3 != net_m3
    ):
        return Response("Check passive radiator tuning and net volume")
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
        drive = Drive(
            float(net_m3),
            voltage,
            wiring.series,
            wiring.parallel,
            capacitor if capacitor.enabled else Capacitor(),
            resistance_ohm,
        )
        p = (
            passive_response(t, drive, passive_load(project, chamber))
            if chamber.principle == Principle.PASSIVE
            else predict(t, drive, vent)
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
