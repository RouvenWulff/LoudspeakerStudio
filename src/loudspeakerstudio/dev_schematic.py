"""Development only. Inspect a routed two-way design and a symbol sheet."""

import sys
from dataclasses import replace
from uuid import uuid4

from . import models as m
from .application.session import ProjectSession
from .dev_crossover import validation_project
from .models.schematic import Junction, Layout, Placement, Route, Target


def routed(circuit: m.Circuit) -> Layout:
    """Fixed artwork for the known validation fixture, never an auto-router."""
    source, l1, c1, lf, c2, l2, hf = circuit.components
    placements = tuple(
        Placement(part.component_id, (x, y), angle)
        for part, x, y, angle in (
            (source, -16, 0, 90),
            (l1, -4, -6, 0),
            (c1, 0, -3, 90),
            (lf, 7, -3, 90),
            (c2, -4, 4, 0),
            (l2, 0, 7, 90),
            (hf, 7, 7, 90),
        )
    )
    grounds = []
    junctions = []
    routes = []

    def ground(x: int, y: int) -> Target:
        g = Placement(uuid4(), (x, y))
        grounds.append(g)
        return Target(g.owner, "ground")

    def junction(node: m.CircuitNode, x: int, y: int) -> Target:
        j = Junction(node.node_id, (x, y))
        junctions.append(j)
        return Target(j.owner, "junction")

    def pin(part: m.Component, role: str = "positive") -> Target:
        return Target(part.component_id, role)

    a, g, b, h = circuit.nodes
    tap = junction(a, -8, -6)
    routes.extend(
        [
            Route(pin(source), tap, ((-16, -6),)),
            Route(pin(source, "negative"), ground(-16, 3)),
            Route(tap, pin(l1)),
            Route(tap, pin(c2), ((-8, 4),)),
        ]
    )
    for series, shunt, load, node, y in ((l1, c1, lf, b, -6), (c2, l2, hf, h, 4)):
        branch = junction(node, 0, y)
        routes.extend(
            [
                Route(pin(series, "negative"), branch),
                Route(branch, pin(shunt)),
                Route(branch, pin(load), ((7, y),)),
            ]
        )
    common = junction(g, 0, 0)
    routes.extend(
        [
            Route(pin(c1, "negative"), common),
            Route(pin(lf, "negative"), common, ((7, 0),)),
            Route(common, ground(0, 1)),
            Route(pin(l2, "negative"), ground(0, 10)),
            Route(pin(hf, "negative"), ground(7, 10)),
        ]
    )
    return Layout(placements, tuple(grounds), tuple(junctions), tuple(routes))


def example() -> m.Project:
    """Use the version selector to switch between two independent layouts."""
    p = validation_project(["--low-mh", "1.2", "--low-uf", "6.8"])
    first = p.active_version
    p = p.update_version(replace(first, name="Two-way", layout=routed(first.circuit)))
    p = p.create_version()
    parts = []
    placements = []
    grounds = []
    g = m.CircuitNode()
    for i in range(4):
        for column, part in enumerate(
            (
                m.Resistor(reference="R", resistance_ohm=4.7),
                *first.circuit.components[:4],
            )
        ):
            item = replace(
                part,
                reference="RVLCD"[column] + str(i + 1),
                component_id=uuid4(),
                positive_node_id=None,
                negative_node_id=None,
            )
            parts.append(item)
            placements.append(
                Placement(item.component_id, ((column - 2) * 9, (i - 2) * 7), 90 * i)
            )
        grounds.append(Placement(uuid4(), (26, (i - 2) * 7), 90 * i))
    circuit = m.Circuit(nodes=(g,), components=parts, ground_node_id=g.node_id)
    layout = Layout(tuple(placements), tuple(grounds))
    p = p.update_version(
        replace(p.active_version, name="Symbols", circuit=circuit, layout=layout)
    )
    return p.activate_version(first.version_id)


if __name__ == "__main__":
    from .__main__ import main

    sys.exit(main(ProjectSession(example())))
