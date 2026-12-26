"""Independent rigid-cavity references with SI inputs."""

from dataclasses import replace
from math import pi, sqrt

import numpy as np
import pytest
from test_interactive_cabinet import BOX, example

from loudspeakerstudio.application.cavity import cavity
from loudspeakerstudio.application.chambers import change_wall, split
from loudspeakerstudio.application.construction import add_airspace
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models.enclosure import (
    Chamber,
    Variant,
    VolumeDefinition,
    VolumeMode,
)
from loudspeakerstudio.models.partitions import Internal
from loudspeakerstudio.models.project import Project
from loudspeakerstudio.simulation.modes import (
    Aperture,
    Family,
    modes,
    pair_weight,
    section,
)


def test_roots() -> None:
    roots = modes((0.25, 1.0, 0.30), 1200, 343.0)
    assert roots == tuple(sorted(roots))
    by_order = {m.order: m for m in roots}
    assert (0, 0, 0) not in by_order
    assert roots[0].hz == 171.5
    assert by_order[0, 0, 1].hz == pytest.approx(571.6667, abs=0.00004)
    assert by_order[1, 0, 0].hz == by_order[0, 4, 0].hz == 686
    assert by_order[1, 1, 0].hz == pytest.approx(sqrt(686**2 + 171.5**2), rel=1e-14)
    assert by_order[1, 1, 1].hz == pytest.approx(
        sqrt(686**2 + 171.5**2 + (343 / 0.6) ** 2), rel=1e-14
    )
    assert by_order[1, 1, 0].family == Family.TANGENTIAL
    assert by_order[1, 1, 1].family == Family.OBLIQUE
    assert roots[0].family == Family.AXIAL
    assert modes((1.0, 1.0, 1.0), 171.5, 343.0) == modes((1.0, 1.0, 1.0), 200.0, 343.0)
    assert [m.order for m in modes((1.0, 1.0, 1.0), 171.5, 343.0)] == [
        (0, 0, 1),
        (0, 1, 0),
        (1, 0, 0),
    ]
    assert len({m.hz for m in modes((1.0, 1.00001, 0.99999), 200.0, 343.0)}) == 3
    assert all(m.order[2] == 0 for m in modes((0.25, 0.25, 0.002), 2000))
    assert modes((0.12, 1.3, 0.24), 1500)[0].hz == pytest.approx(132)
    with pytest.raises(ValueError):
        modes((0.2, 0.3, 0.0), 1300)
    with pytest.raises(ValueError):
        modes((1e6, 1e6, 1e6), 20000)


def test_driver_port_weight() -> None:
    # Independent rectangular replay fixture. Only the geometric residue,
    # never its assumed damping, line termination or imposed volume flow.
    size = 0.197, 0.732, 0.302
    piston = Aperture((0.42 * size[0], 0.8 * size[1], 0), (0, 1, 2), 0.12, 0.12, False)
    inlet = Aperture((size[0] / 2, 0.12 * size[1], 0.161), (0, 1, 2), 0.05, 0.05, False)
    m = modes(size, 235)[0]
    assert m.order == (0, 1, 0)
    weight = pair_weight(size, m, piston, inlet)
    assert weight == pytest.approx(-1.484986, rel=0, abs=5e-7)
    assert pair_weight(size, m, inlet, piston) == pytest.approx(weight, abs=1e-14)
    centre = replace(inlet, center=(size[0] / 2, size[1] / 2, 0.161))
    assert pair_weight(size, m, piston, centre) == pytest.approx(0, abs=1e-14)
    with pytest.raises(ValueError):
        pair_weight((1.0, 1.0, 1.0), m, inlet, piston)


def test_weight_includes_the_whole_root() -> None:
    size = (1.0, 1.0, 1.0)
    point = Aperture((0, 0, 0), (0, 1, 2))
    roots = {m.order: m for m in modes(size, 900)}
    # At the origin, three axial orders of norm 5 plus the six
    # permutations of (0,3,4) contribute 3*2 + 6*4, even if filtered.
    for order in [(0, 0, 5), (3, 4, 0)]:
        assert pair_weight(size, roots[order], point, point) == 30
    assert pair_weight(size, roots[1, 1, 1], point, point) == 8
    split_box = (1.0, 1.00001, 0.99999)
    for m in modes(split_box, 180):
        assert pair_weight(split_box, m, point, point) == 2


def test_shapes() -> None:
    order = (1, 2, 3)
    front = section(order, (0, 1, 2), 0.25)
    top = section(order, (0, 2, 1), 0.125)
    side = section(order, (2, 1, 0), 0.75)
    assert front[32, 192] == pytest.approx(top[64, 192], abs=1e-14)
    assert front[32, 192] == pytest.approx(side[32, 64], abs=1e-14)
    assert np.max(abs(front[:, 128])) < 1e-14
    assert np.max(abs(front[64])) < 1e-14
    assert np.max(abs(section(order, (0, 1, 2), 0.5))) < 1e-14
    full = section(order, (0, 1, 2), 0.0)
    assert full.min() == -1 and full.max() == 1
    np.testing.assert_allclose(full, -full[:, ::-1], atol=1e-14)
    np.testing.assert_allclose(full, full[::-1, :], atol=1e-14)
    # Second order one-sided normal derivative on both rigid faces.
    for field in [full, full[:, ::-1], full.T, full.T[:, ::-1]]:
        derivative = (-3 * field[:, 0] + 4 * field[:, 1] - field[:, 2]) * 128
        assert np.max(abs(derivative)) < 0.00003


@pytest.mark.parametrize("disk", [True, False])
def test_aperture_mean(disk: bool) -> None:
    lengths = (0.5, 1.0, 0.3)
    source = Aperture((0.15, 0.25, 0.08), (0, 1, 2), 0.14, 0.14 if disk else 0.08, disk)
    t = np.linspace(-1, 1, 1000, endpoint=False) + 0.001
    u, v = np.meshgrid(t, t)
    if disk:
        mask = u * u + v * v <= 1
        u, v = u[mask], v[mask]
    samples = (
        np.cos(2 * pi * (0.15 + 0.07 * u))
        * np.cos(pi * (0.25 + source.height * v / 2))
        * np.cos(pi * 0.08 / 0.3)
    )
    k = source.mean(lengths, (1, 1, 1))
    assert k == pytest.approx(samples.mean(), abs=2e-6)
    assert replace(source, center=(0.15, 0.75, 0.08)).mean(
        lengths, (1, 1, 1)
    ) == pytest.approx(-k, abs=1e-14)
    assert replace(source, center=(0.15, 0.5, 0.08)).mean(
        lengths, (1, 1, 1)
    ) == pytest.approx(0, abs=1e-14)
    with pytest.raises(ValueError):
        replace(source, center=(0.01, 0.5, 0.08)).mean(lengths, (1, 1, 1))


def test_clear_geometry() -> None:
    s = ProjectSession(example())
    s.edit_enclosure(s.project.enclosures.clear_drivers(), "Remove opening")
    s.edit_enclosure(
        s.project.enclosures.set_cabinet(
            replace(BOX, top=0.018, bottom=0.022, rear=0.030)
        ),
        "Set",
    )
    s.edit_enclosure(add_airspace(s.project), "Allocate")
    v = s.project.enclosures.variant
    assert v
    source, mid = v.chambers
    s.select_enclosure(source.id, chamber=True)
    s.edit_enclosure(split(s.project, True, mid.id), "Divide")
    v = s.project.enclosures.variant
    assert v
    s.edit_enclosure(
        change_wall(s.project, replace(v.partitions[0], position=168, thickness=16)),
        "Move",
    )
    v = s.project.enclosures.variant
    assert v
    assert cavity(s.project, v, v.chambers[0]).lengths == (0.2, 0.284, 0.27)
    assert cavity(s.project, v, v.chambers[1]).lengths == (0.2, 0.15, 0.27)
    volume = VolumeDefinition(VolumeMode.NET, None)
    outer, inner = Chamber("Outer", volume=volume), Chamber("Inner", volume=volume)
    inset = Internal(outer.id, inner.id, "front", 120, 245, 180, 250, 160, 19)
    rooms = Variant(
        "Test",
        (outer, inner),
        outer.id,
        shell=BOX,
        internals=(inset,),
        owners=(outer.id,) * 3,
    )
    assert cavity(Project(), rooms, outer).approximate
    assert cavity(Project(), rooms, inner).lengths == (0.142, 0.212, 0.141)
