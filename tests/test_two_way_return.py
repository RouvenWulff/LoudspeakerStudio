"""An attenuated two-way crossover with a common return and two shunt traps."""

from math import fsum

import numpy as np
import pytest
from numpy.testing import assert_allclose
from numpy.typing import NDArray

from loudspeakerstudio.simulation import _mna, frequency_grid

# Passive loads followed by the single source. Node 10 is the common return.
P = np.array([0, 1, 1, 2, 3, 2, 4, 0, 5, 5, 6, 7, 8, 6, 9, 9, 0])
N = np.array([1, 10, 2, 3, 10, 4, 10, 5, 10, 6, 7, 8, 10, 9, 10, 10, 10])
E = np.array([2.83 + 0j])


def branches(low: float, high: float, loss: float) -> _mna.Complex:
    s = 2j * np.pi * frequency_grid()
    return np.column_stack(
        np.broadcast_arrays(
            s * 1.2e-3 + loss,
            1 / (s * 47e-6) + loss,
            s * 390e-6 + loss,
            1 / (s * 68e-6) + loss,
            3.3,
            1 / (s * 1e-3) + loss,
            low,
            1 / (s * 6.8e-6) + loss,
            s * 560e-6 + loss,
            1 / (s * 33e-6) + loss,
            s * 560e-6 + loss,
            1 / (s * 560e-9) + loss,
            27,
            1,
            15,
            high,
        )
    )


@pytest.mark.parametrize(
    "low,high", [(2, 2), (4, 4), (6, 6), (8, 8), (16, 16), (4, 8), (16, 2)]
)
@pytest.mark.parametrize("loss", [0, 0.12])
def test_two_way_return(low: float, high: float, loss: float) -> None:
    z = branches(low, high, loss)
    # Independent ladder reduction. Use current division to retain the trap
    # current even where almost all of the high path flows through L3.
    a, b, c, d, r, e, w, f, g, h, j, k, t, u, v, y = z.T
    zx = 1 / (1 / (d + r) + 1 / (e + w))
    za = 1 / (1 / b + 1 / (c + zx))
    i1 = 2.83 / (a + za)
    i2 = i1 * za / (c + zx)
    ir = i2 * zx / (d + r)
    iw = i2 * zx / (e + w)
    load = v * y / (v + y)
    zb = 1 / (1 / (j + k + t) + 1 / (u + load))
    zc = 1 / (1 / g + 1 / (h + zb))
    i3 = 2.83 / (f + zc)
    i4 = i3 * zc / (h + zb)
    notch = i4 * zb / (j + k + t)
    pad = i4 * zb / (u + load)
    expected = np.column_stack(
        (
            i1,
            i1 * za / b,
            i2,
            ir,
            ir,
            iw,
            iw,
            i3,
            i3 * zc / g,
            i4,
            notch,
            notch,
            notch,
            pad,
            pad * load / v,
            pad * load / y,
            -(i1 + i3),
        )
    )
    for reverse in (False, True):
        order = np.arange(16)[::-1] if reverse else np.arange(16)
        nodes = np.r_[np.arange(10)[::-1], 10] if reverse else np.arange(11)
        seq = np.r_[order, 16]
        volts, _, currents = _mna.solve_batch(
            10, nodes[P[seq]], nodes[N[seq]], z[:, order], E
        )
        assert_allclose(currents, expected[:, seq], rtol=2e-10, atol=0)
        assert_allclose(volts[:, nodes[4]], iw * w, rtol=2e-10, atol=0)
        assert_allclose(volts[:, nodes[9]], pad * load, rtol=2e-10, atol=0)


def test_update_roundoff_cannot_authorize_corrupt_currents(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    z = branches(4, 4, 0)[:1]
    verify = _mna._validate

    def intercept(
        v: _mna.Complex,
        p: _mna.Indices,
        n: _mna.Indices,
        imp: _mna.Complex,
        src: _mna.Complex,
        drops: _mna.Complex,
        i: _mna.Complex,
        *,
        failed: NDArray[np.bool_] | None = None,
        update_tail: _mna.Complex | None = None,
    ) -> None:
        verify(v, p, n, imp, src, drops, i, failed=failed, update_tail=update_tail)
        if update_tail is None:
            return
        summed = [*i[0, n == 10], *update_tail[0, n == 10]]
        assert (
            abs(complex(fsum(s.real for s in summed), fsum(s.imag for s in summed)))
            < 3.08e-18
        )
        for edge, error in (
            (12, -i[0, 12]),
            (12, 1e-14j),
            (16, 1e-15j),
            (16, np.spacing(abs(i[0, 16].real))),
        ):
            wrong = i.copy()
            wrong[0, edge] += error
            assert wrong[0, edge] != i[0, edge]
            with pytest.raises(_mna.NumericalFailure):
                verify(v, p, n, imp, src, drops, wrong, update_tail=update_tail)

    monkeypatch.setattr(_mna, "_validate", intercept)
    _mna.solve_batch(10, P, N, z, E)
