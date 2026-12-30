"""Dense, frequency-batched modified nodal analysis for independent sources."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass
from fractions import Fraction
from math import fsum
from threading import Lock

import numpy as np
from numpy.typing import NDArray

from ._branch_residual import current_defect, voltage_tail

type Complex = NDArray[np.complex128]
type Real = NDArray[np.float64]
type Indices = NDArray[np.intp]


@dataclass
class NumericalFailure(Exception):
    """Location within a batch. The caller maps indices to Hz and identities."""

    code: str
    sample: int
    branch: int | None = None


def _check(mask: NDArray[np.bool_], code: str, *, branch: bool = False) -> None:
    if mask.any():
        i = int(np.argmax(mask.reshape(len(mask), -1).any(axis=1)))
        raise NumericalFailure(code, i, int(np.argmax(mask[i])) if branch else None)


def _divide(a: Complex, scale: Real) -> Complex:
    """Divide by a positive real scale without forming its reciprocal."""
    out = np.empty_like(a)
    np.divide(a.real, scale, out=out.real)
    np.divide(a.imag, scale, out=out.imag)
    return out


def _admittance(z: Complex) -> Complex:
    # Normalize first. Squaring either an extreme Z or its reciprocal is unsafe.
    scale = np.maximum(abs(z.real), abs(z.imag))
    _check(scale == 0, "zero_impedance", branch=True)
    unit = _divide(z, scale)
    y = _divide(_divide(unit.conj(), unit.real**2 + unit.imag**2), scale)
    lost = ((z.real != 0) & (y.real == 0)) | ((z.imag != 0) & (y.imag == 0))
    _check(~np.isfinite(y) | lost, "admittance_range", branch=True)
    return y


def _equilibrate(
    a: Complex, envelope: Real, b: Complex
) -> tuple[Complex, Complex, Real, Real]:
    """Equilibrate by absolute stamps, including contributions that cancel."""
    row = envelope.max(axis=2)
    _check(~np.isfinite(row) | ~np.isfinite(a).all(axis=2), "stamp_overflow")
    _check(row == 0, "singular")
    normalized = _divide(a, row[..., None])
    _check((normalized == 0) & (a != 0), "scaling_underflow")
    a = normalized
    b = _divide(b, row)
    envelope /= row[..., None]
    col = envelope.max(axis=1)
    _check(col == 0, "singular")
    # The normalized matrix is private to this solve.
    a.real /= col[:, None, :]
    a.imag /= col[:, None, :]
    envelope /= col[:, None, :]

    return a, b, row, col


# Only the independent frequency dimension is split. Never nest another
# parallel batch or queue one behind a competing plot or export.
_workers = ThreadPoolExecutor(max_workers=2, thread_name_prefix="frequency")
_batch_slot = Lock()


def _factor[T: (Real, Complex)](
    operation: Callable[[Complex, Complex], T], a: Complex, b: Complex
) -> T:
    if len(a) < 256 or not _batch_slot.acquire(blocking=False):
        return operation(a, b)
    try:
        split = len(a) // 3
        jobs = []
        try:
            for start in (0, split):
                section = slice(start, start + split)
                jobs.append(_workers.submit(operation, a[section], b[section]))
            last = operation(a[2 * split :], b[2 * split :])
        finally:
            # Even a failed submission or a caller-side LAPACK error must
            # drain the jobs before another batch or the diagnostic replay.
            wait(jobs)
        return np.concatenate((jobs[0].result(), jobs[1].result(), last))
    finally:
        _batch_slot.release()


def _smallest(a: Complex, _: Complex) -> Real:
    with np.errstate(all="ignore"):
        return np.linalg.svd(a, compute_uv=False)[:, -1]


def _solve(a: Complex, b: Complex) -> Complex:
    with np.errstate(all="ignore"):
        return np.linalg.solve(a, b[..., None])[..., 0]


def _linear_solve(a: Complex, envelope: Real, b: Complex, branches: int) -> Complex:
    # Estimate perturbations against the absolute stamp envelope, not just
    # the potentially much smaller rounded sum. See docs/network-solver.md.
    eps = np.finfo(np.float64).eps
    budget = 8 * (a.shape[1] + branches) * eps
    try:
        smallest = _factor(_smallest, a, b)
        _check(~np.isfinite(smallest), "condition_range")
        _check(smallest == 0, "singular")
        uncertainty = budget * np.linalg.norm(envelope, axis=(1, 2))
        _check(uncertainty > np.sqrt(eps) * smallest, "ill_conditioned")
        scaled = _factor(_solve, a, b)
    except np.linalg.LinAlgError as error:
        # Batched LAPACK errors do not identify the failing matrix.
        for i in range(len(a)):
            try:
                np.linalg.svd(a[i], compute_uv=False)
                np.linalg.solve(a[i], b[i])
            except np.linalg.LinAlgError as cause:
                raise NumericalFailure("factorization", i) from cause
        raise NumericalFailure("batch_factorization", 0) from error
    _check_residual(a, envelope, b, scaled, budget)
    return scaled


def _check_residual(
    a: Complex, envelope: Real, b: Complex, scaled: Complex, budget: float
) -> None:
    _check(~np.isfinite(scaled), "solution_range")
    residual = abs(np.matvec(a, scaled) - b)
    # Normwise backward error also covers rows whose true solution entries
    # all vanish (for example a floating supply referenced by one resistor).
    bound = envelope.sum(axis=2) * abs(scaled).max(axis=1, keepdims=True) + abs(b)
    _check(
        ~np.isfinite(residual) | ~np.isfinite(bound) | (residual > budget * bound),
        "residual",
    )


def _unscale(scaled: Complex, col: Real) -> Complex:
    solution = _divide(scaled, col)
    _check(~np.isfinite(solution) | ((solution == 0) & (scaled != 0)), "solution_range")
    return solution


def _sum(terms: list[Complex], tolerance: Real | None = None) -> Complex:
    """Compensate both Cartesian sums and revisit sensitive samples with fsum."""
    if len(terms) == 1:
        return terms[0]
    if len(terms) == 2:
        return terms[0] + terms[1]

    # Knuth TwoSum on real and imaginary parts in parallel. Each addition
    # returns its own rounding remainder. Only the sum of remainders and
    # the last addition are still rounded.
    total = terms[0]
    correction = np.zeros_like(total)
    size = np.zeros(len(total))
    for term in terms[1:]:
        updated = total + term
        part = updated - total
        tail = (total - (updated - part)) + (term - part)
        correction += tail
        size += abs(tail)
        total = updated
    result = total + correction
    eps = np.finfo(np.float64).eps
    # Allow for rounding in the sum of tails. For a stamp require accuracy
    # on each Cartesian axis. For KCL only the comparison needs resolving.
    error = 2 * len(terms) * eps * size
    if tolerance is None:
        sensitive = error > eps * np.minimum(abs(result.real), abs(result.imag))
    else:
        sensitive = (error > 0) & (
            abs(abs(result) - tolerance) <= error + 4 * eps * abs(result)
        )
    sensitive |= ~np.isfinite(result) | ~np.isfinite(error)
    if sensitive.any():
        indices = np.flatnonzero(sensitive)
        for imaginary in (False, True):
            columns = [
                (term.imag if imaginary else term.real)[indices].tolist()
                for term in terms
            ]
            output = result.imag if imaginary else result.real
            for i, row in zip(indices, zip(*columns, strict=True), strict=True):
                try:
                    output[i] = fsum(row)
                except (OverflowError, ValueError) as cause:
                    raise NumericalFailure("sum_range", int(i)) from cause
    return result


def _exact_admittance(values: tuple[complex, ...], sample: int) -> complex:
    """Reference sum of reciprocals of the actual stored binary values."""
    real = imag = Fraction(0)
    bits = 0
    for value in values:
        a, b = Fraction(value.real), Fraction(value.imag)
        square = a * a + b * b
        u, v = a / square, -b / square
        # The product of input denominators bounds the common denominator.
        # Limit the work independently of the order of addition.
        bits += u.denominator.bit_length() + v.denominator.bit_length()
        if bits > 65536:
            raise NumericalFailure("admittance_precision", sample)
        real += u
        imag += v
    try:
        result = complex(float(real), float(imag))
    except OverflowError as error:
        raise NumericalFailure("admittance_precision", sample) from error
    if (real and not result.real) or (imag and not result.imag):
        raise NumericalFailure("admittance_precision", sample)
    return result


def _stamp(z: Complex, y: Complex, edges: list[int]) -> tuple[Complex, Real]:
    """Cross-check severe cancellation before accepting a rounded matrix entry."""
    terms = [y[:, k] for k in edges]
    value = _sum(terms)
    scale = np.abs(terms).sum(axis=0)
    _check(~np.isfinite(scale) | ~np.isfinite(value), "stamp_overflow")
    if len(edges) > 1:
        tol = np.sqrt(np.finfo(np.float64).eps)
        # Even exact summation cannot recover bits lost in the reciprocals.
        # Check the result if their rounding could consume the error budget.
        sensitive = 8 * tol * scale > abs(value)
        previous = None
        reference = 0j
        for i in np.flatnonzero(sensitive):
            inputs = tuple(complex(z[i, k]) for k in edges)
            if inputs != previous:
                reference = _exact_admittance(inputs, int(i))
                previous = inputs
            if abs(value[i] - reference) > tol * abs(reference):
                raise NumericalFailure("ill_conditioned", int(i))
    return value, scale


def _validate(
    potentials: Complex,
    positive: Indices,
    negative: Indices,
    z: Complex,
    sources: Complex,
    drops: Complex,
    currents: Complex,
    *,
    failed: NDArray[np.bool_] | None = None,
    update_tail: Complex | None = None,
) -> None:
    """Check returned quantities independently of the scaled solve.

    Only the first pass supplies a mask for finite KCL violations. All
    other violations are fatal, as is any failure on the final pass.
    """
    loads = z.shape[1]
    eps = np.finfo(np.float64).eps
    tol = np.sqrt(eps)
    _check(~np.isfinite(drops) | ~np.isfinite(currents), "branch_range", branch=True)
    _check(
        (drops[:, :loads] != 0) & (currents[:, :loads] == 0),
        "current_underflow",
        branch=True,
    )
    # Check the constitutive law by multiplication with original Z, not
    # another multiplication by the stamped reciprocal.
    recovered = z * currents[:, :loads]
    _check(
        ~np.isfinite(recovered)
        | (abs(recovered - drops[:, :loads]) > tol * abs(drops[:, :loads])),
        "constitutive",
        branch=True,
    )
    source_drop = drops[:, loads:]
    limit = np.where(
        sources == 0, 8 * eps * abs(potentials[:, positive[loads:]]), tol * abs(sources)
    )
    _check(abs(source_drop - sources) > limit, "source_constraint")

    _check_balance(
        potentials,
        positive,
        negative,
        z,
        sources,
        drops,
        currents,
        failed=failed,
        update_tail=update_tail,
    )


def _check_balance(
    potentials: Complex,
    positive: Indices,
    negative: Indices,
    z: Complex,
    sources: Complex,
    drops: Complex,
    currents: Complex,
    *,
    failed: NDArray[np.bool_] | None = None,
    update_tail: Complex | None = None,
) -> None:
    """Check each node within its independent block, including ground."""
    loads = z.shape[1]
    eps = np.finfo(np.float64).eps
    tol = np.sqrt(eps)
    incident: list[list[int]] = [[] for _ in range(potentials.shape[1])]
    for k, (p, n) in enumerate(zip(positive, negative, strict=True)):
        if p != n:
            incident[p].append(k)
            incident[n].append(k)
    for node, edges in enumerate(incident):
        if not edges:
            continue
        terms = [
            currents[:, k] if positive[k] == node else -currents[:, k] for k in edges
        ]
        magnitudes = np.abs(terms)
        largest = magnitudes.max(axis=0)
        smallest = np.where(magnitudes == 0, np.inf, magnitudes).min(axis=0)
        # Compare with the smallest nonzero contribution. Two huge opposing
        # currents must not authorize the loss of a much smaller branch.
        bound = np.where(largest == 0, 0, tol * smallest)
        imbalance = abs(_sum(terms, bound))
        if np.any((imbalance > bound) | ~np.isfinite(imbalance) | ~np.isfinite(bound)):
            # A nominally unloaded node may see only subtraction noise.
            # Estimate it from the weakest incident load in this block.
            passive = [k for k in edges if k < loads]
            if passive:
                budget = 8 * (potentials.shape[1] + len(edges)) * eps
                # An unloaded source can raise the block maximum without
                # driving any load. Never grant a noise allowance larger
                # than the rounding budget of the weakest active excitation.
                excitation = abs(sources[sources != 0])
                scale = excitation.min() if excitation.size else 0.0
                voltage_error = budget * np.minimum(abs(potentials).max(axis=1), scale)
                noise = voltage_error / abs(z[:, passive]).max(axis=1)
                # A roundoff-sized drop can make the smallest current a
                # poor scale. Recompute the comparison scale only. All
                # currents remain in the signed sum, including tiny ones.
                candidates = np.where(magnitudes == 0, np.inf, magnitudes)
                for position, k in enumerate(edges):
                    if k < loads:
                        candidates[position, abs(drops[:, k]) <= voltage_error] = np.inf
                remaining = candidates.min(axis=0)
                allowance = np.minimum(noise, tol * remaining)
                bound = np.where(largest <= noise, noise, np.maximum(bound, allowance))
            _check(~np.isfinite(imbalance) | ~np.isfinite(bound), "current_balance")
            rejected = imbalance > bound
            if failed is not None:
                failed |= rejected
            elif update_tail is None or not rejected.any():
                _check(rejected, "current_balance")
            else:
                # Only a final update can supply actual TwoSum remainders.
                # Require the pre-rounding balance to pass the same local
                # test AND disjoint error disks for a missing contribution.
                tails = [
                    update_tail[:, k] if positive[k] == node else -update_tail[:, k]
                    for k in edges
                ]
                radius = np.abs(tails).sum(axis=0) + bound
                corrected = abs(_sum(terms + tails, bound))
                explained = (
                    (2 * radius < smallest)
                    & (largest > 0)
                    & (imbalance <= radius)
                    & (corrected <= bound)
                )
                _check(rejected & ~explained, "current_balance")


def _refine(
    a: Complex,
    envelope: Real,
    rhs: Complex,
    row: Real,
    col: Real,
    positive: Indices,
    negative: Indices,
    z: Complex,
    sources: Complex,
    potentials: Complex,
    drops: Complex,
    currents: Complex,
) -> tuple[Complex, Complex, Complex]:
    """One mixed-precision correction, only for samples failing finite KCL."""
    nodes = potentials.shape[1] - 1
    loads = z.shape[1]
    tail = voltage_tail(potentials[:, positive], potentials[:, negative], drops)
    defect = current_defect(z, currents[:, :loads], drops[:, :loads], tail[:, :loads])
    _check(~np.isfinite(defect), "current_balance")

    # Eliminate passive current corrections from the original equations.
    # Sum currents and their low parts together with compensation.
    terms: list[list[Complex]] = [[] for _ in range(nodes)]
    for k, (p, n) in enumerate(zip(positive, negative, strict=True)):
        if p == n:
            continue
        for node, sign in ((p, -1), (n, 1)):
            if node != nodes:
                terms[node].append(sign * currents[:, k])
                if k < loads:
                    terms[node].append(sign * defect[:, k])
    residual = np.empty_like(rhs)
    for i, incident in enumerate(terms):
        residual[:, i] = _sum(incident)
    residual[:, nodes:] = (sources - drops[:, loads:]) - tail[:, loads:]
    residual = _divide(residual, row)
    _check(~np.isfinite(residual), "current_balance")
    try:
        step = np.linalg.solve(a, residual[..., None])[..., 0]
    except np.linalg.LinAlgError as error:
        raise NumericalFailure("factorization", 0) from error
    eps = np.finfo(np.float64).eps
    budget = 8 * (a.shape[1] + len(positive)) * eps
    _check_residual(a, envelope, residual, step, budget)
    delta = _unscale(step, col)
    # Reject large changes to the equilibrated solution and to each source
    # current separately, including a spurious zero after the first solve.
    before = np.concatenate((potentials[:, :nodes], currents[:, loads:]), axis=1)
    _check(
        abs(step) > np.sqrt(eps) * abs(before * col).max(axis=1, keepdims=True),
        "current_balance",
    )
    _check(
        abs(delta[:, nodes:]) > np.sqrt(eps) * abs(currents[:, loads:]),
        "current_balance",
    )
    dv = np.zeros_like(potentials)
    dv[:, :nodes] = delta[:, :nodes]
    potentials += dv
    increment = np.empty_like(currents)
    increment[:, loads:] = delta[:, nodes:]
    increment[:, :loads] = (
        defect + (dv[:, positive[:loads]] - dv[:, negative[:loads]]) / z
    )
    updated = currents + increment
    update_tail = voltage_tail(currents, -increment, updated)
    _check(~np.isfinite(update_tail), "current_balance")
    currents = updated
    drops = potentials[:, positive] - potentials[:, negative]
    # A more accurate current cannot rescue a voltage difference lost on
    # conversion to the public pair of binary64 node potentials.
    _check((drops[:, :loads] == 0) & (currents[:, :loads] != 0), "current_balance")
    scaled = np.concatenate((potentials[:, :nodes], currents[:, loads:]), axis=1) * col
    _check_residual(a, envelope, rhs, scaled, budget)
    _validate(
        potentials,
        positive,
        negative,
        z,
        sources,
        drops,
        currents,
        update_tail=update_tail,
    )
    return potentials, drops, currents


def solve_batch(
    nodes: int, positive: Indices, negative: Indices, z: Complex, sources: Complex
) -> tuple[Complex, Complex, Complex]:
    """Return node voltages (ground last), branch voltages and currents.

    Branches are ordered with the independent voltage sources last.
    """
    count, loads = z.shape
    size = nodes + len(sources)
    a = np.zeros((count, size, size), dtype=np.complex128)
    envelope = np.zeros(a.shape, dtype=np.float64)
    rhs = np.zeros((count, size), dtype=np.complex128)
    rhs[:, nodes:] = sources
    y = _admittance(z)
    stamps: dict[tuple[int, int], list[int]] = {}
    for k, (p, n) in enumerate(zip(positive, negative, strict=True)):
        if p == n:
            continue
        for i, j, sign in ((p, n, 1), (n, p, -1)):
            if i == nodes:
                continue
            if k < loads:
                stamps.setdefault((i, i), []).append(k)
                if i < j < nodes:
                    stamps.setdefault((i, j), []).append(k)
            else:
                index = nodes + k - loads
                a[:, i, index] = a[:, index, i] = sign
                envelope[:, i, index] = envelope[:, index, i] = 1
    for (i, j), edges in stamps.items():
        value, scale = _stamp(z, y, edges)
        a[:, i, j] = a[:, j, i] = value if i == j else -value
        envelope[:, i, j] = envelope[:, j, i] = scale

    # A passive loop entirely on the reference node has no unknowns.
    if size:
        a, rhs, row, col = _equilibrate(a, envelope, rhs)
        x = _unscale(_linear_solve(a, envelope, rhs, len(positive)), col)
    else:
        x = rhs
    potentials = np.zeros((count, nodes + 1), dtype=np.complex128)
    potentials[:, :nodes] = x[:, :nodes]
    drops = potentials[:, positive] - potentials[:, negative]
    currents = np.empty_like(drops)
    currents[:, :loads] = drops[:, :loads] * y
    currents[:, loads:] = x[:, nodes:]
    failed = np.zeros(count, dtype=bool)
    _validate(
        potentials, positive, negative, z, sources, drops, currents, failed=failed
    )
    if failed.any():
        assert size  # A passive loop on ground has no incident terms.
        idx = np.flatnonzero(failed)
        try:
            potentials[idx], drops[idx], currents[idx] = _refine(
                a[idx],
                envelope[idx],
                rhs[idx],
                row[idx],
                col[idx],
                positive,
                negative,
                z[idx],
                sources,
                potentials[idx],
                drops[idx],
                currents[idx],
            )
        except NumericalFailure as exc:
            raise NumericalFailure(exc.code, int(idx[exc.sample]), exc.branch) from exc
    return potentials, drops, currents
