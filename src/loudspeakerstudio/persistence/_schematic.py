"""Strict schema 2 drawing records. The version validates the circuit binding."""

from typing import Any

from loudspeakerstudio.models.schematic import (
    Junction,
    Layout,
    Placement,
    Point,
    Route,
    Target,
)

from ._archive import Object, fields, sequence, uid


def encode_layout(layout: Layout | None) -> Object | None:
    if layout is None:
        return None

    def placement(p: Placement) -> Object:
        return dict(owner=str(p.owner), position=p.position, rotation=p.rotation)

    def target(t: Target) -> Object:
        return dict(owner=str(t.owner), role=t.role)

    return {
        "parts": [placement(p) for p in layout.parts],
        "grounds": [placement(p) for p in layout.grounds],
        "junctions": [
            dict(owner=str(j.owner), node=str(j.node), position=j.position)
            for j in layout.junctions
        ],
        "routes": [
            dict(
                id=str(r.route_id),
                start=target(r.start),
                end=target(r.end),
                bends=r.bends,
            )
            for r in layout.routes
        ],
    }


def _point(raw: Any) -> Point:
    x, y = sequence(raw, 2)
    return x, y


def _placement(raw: Any) -> Placement:
    p = fields(raw, "owner position rotation")
    return Placement(uid(p["owner"]), _point(p["position"]), p["rotation"])


def _target(raw: Any) -> Target:
    t = fields(raw, "owner role")
    return Target(uid(t["owner"]), t["role"])


def _junction(raw: Any) -> Junction:
    j = fields(raw, "owner node position")
    return Junction(uid(j["node"]), _point(j["position"]), uid(j["owner"]))


def _route(raw: Any) -> Route:
    r = fields(raw, "id start end bends")
    return Route(
        _target(r["start"]),
        _target(r["end"]),
        tuple(_point(p) for p in sequence(r["bends"])),
        uid(r["id"]),
    )


def decode_layout(raw: Any) -> Layout | None:
    if raw is None:
        return None
    data = fields(raw, "parts grounds junctions routes")
    return Layout(
        tuple(_placement(p) for p in sequence(data["parts"])),
        tuple(_placement(p) for p in sequence(data["grounds"])),
        tuple(_junction(p) for p in sequence(data["junctions"])),
        tuple(_route(p) for p in sequence(data["routes"])),
    )
