"""Compare live chambers through the shared Simulation solver caches."""

from uuid import UUID

from loudspeakerstudio.models.enclosure import Chamber, Principle, Variant
from loudspeakerstudio.models.project import Project
from loudspeakerstudio.models.volume import effective_volume, resolve_port

from .box_alignment import aligned
from .enclosure_response import Response, response
from .rooms import geometry_error


class Comparison:
    """Cache visible chambers independently of other designs and view state."""

    def __init__(self) -> None:
        self.results: dict[UUID, tuple[object, Response]] = {}

    def solve(
        self, p: Project, v: Variant, c: Chamber, voltage: float | None
    ) -> Response:
        if c.linked or c.principle == Principle.CLOSED:
            match = aligned(c, p, v.resistance_ohm)
            if match.error:
                return Response(match.error)
            c = match.chamber
        net = effective_volume(c, p).net_m3
        port = resolve_port(c, p) if c.principle == Principle.REFLEX else None
        key = (
            c,
            net,
            port,
            voltage,
            v.capacitor,
            v.resistance_ohm,
            geometry_error(p, c),
            tuple(p.get_driver(i.driver_id).definition for i in c.instances),
        )
        old = self.results.get(c.id)
        if old and old[0] == key:
            return old[1]
        result = response(p, c, net, voltage, port, v.capacitor, v.resistance_ohm)
        self.results[c.id] = key, result
        return result
