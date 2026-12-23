"""One-pass datasheet consistency checks. See docs/science/quick-entry.md."""

from dataclasses import dataclass, fields
from decimal import Decimal, localcontext
from math import isclose, isfinite, tau

from .drivers import ThieleSmallParameters


def interval(value: float, exponent: int = 0) -> tuple[float, float]:
    """Half a unit of the last retained decimal place in the entry unit."""
    number = Decimal(str(value)).scaleb(-exponent).normalize()
    digit = number.as_tuple().exponent
    assert isinstance(digit, int)
    radius = float(Decimal("0.5").scaleb(min(0, digit) + exponent))
    return max(value / 2, value - radius), value + radius


@dataclass(frozen=True)
class Suggestions:
    derived: dict[str, float]
    conflicts: frozenset[str]


def suggestions(parameters: ThieleSmallParameters | None) -> Suggestions:
    """Solve each identity from entered values only. Never feed an estimate back."""
    raw = {
        f.name: Decimal(str(v))
        for f in fields(ThieleSmallParameters)
        if (v := getattr(parameters, f.name, None)) is not None
    }
    conflicts: set[str] = set()
    proposed: dict[str, float] = {}

    def rounded_total(candidate: float) -> bool:
        # Keep the one-pass proposal checks strict for inferred Q values.
        if not all(k in raw for k in ("qms", "qes", "qts")):
            return False
        lo, hi = interval(float(raw["qts"]))
        return lo <= candidate <= hi

    def offer(key: str, value: Decimal) -> None:
        candidate = float(value)
        if not isfinite(candidate) or candidate <= 0:
            conflicts.add(key)
            return
        if key in raw:
            if key == "qts" and rounded_total(candidate):
                return
            if not isclose(float(raw[key]), candidate, rel_tol=1e-12):
                conflicts.add(key)
        elif key in proposed and not isclose(proposed[key], candidate, rel_tol=1e-12):
            conflicts.add(key)
        else:
            proposed[key] = candidate

    def electrical(ratio: Decimal) -> None:
        # The mechanical impedance scale has units kg/s. Use Re, never nominal Ω.
        re, bl = raw.get("re_ohm"), raw.get("bl_n_per_a")
        if re and bl:
            offer("qes", re * ratio / bl**2)
        elif qe and re:
            offer("bl_n_per_a", (re * ratio / qe).sqrt())
        elif qe and bl:
            offer("re_ohm", qe * bl**2 / ratio)

    with localcontext(prec=50):
        qm, qe, qt = (raw.get(k) for k in ("qms", "qes", "qts"))
        if qm and qe:
            offer("qts", qm * qe / (qm + qe))
        elif qt and (qm or qe):
            other = qm or qe
            assert other
            if other > qt:
                offer("qes" if qm else "qms", qt * other / (other - qt))
            else:
                conflicts.add("qts")
        mass, compliance, loss, fs = (
            raw.get(k) for k in ("mms_kg", "cms_m_per_n", "rms_kg_per_s", "fs_hz")
        )
        turn = Decimal(str(tau))
        if mass and compliance:
            offer("fs_hz", 1 / (turn * (mass * compliance).sqrt()))
            ratio = (mass / compliance).sqrt()
            electrical(ratio)
            if loss:
                offer("qms", ratio / loss)
            elif qm:
                offer("rms_kg_per_s", ratio / qm)
        elif fs:
            product = 1 / (turn * fs) ** 2
            if mass:
                offer("cms_m_per_n", product / mass)
            elif compliance:
                offer("mms_kg", product / compliance)
        if loss and qm:
            electrical(loss * qm)
            if mass and not compliance:
                offer("cms_m_per_n", mass / (loss * qm) ** 2)
            elif compliance and not mass:
                offer("mms_kg", compliance * (loss * qm) ** 2)
            elif fs and not mass and not compliance:
                offer("mms_kg", loss * qm / (turn * fs))
                offer("cms_m_per_n", 1 / (loss * qm * turn * fs))
        if fs and (mass or compliance):
            impedance = (
                turn * fs * mass if mass else 1 / (turn * fs * raw["cms_m_per_n"])
            )
            electrical(impedance)
            if loss and not qm:
                offer("qms", impedance / loss)
            elif qm and not loss:
                offer("rms_kg_per_s", impedance / qm)
        # Check a redundant Q triplet even if both component values were
        # independently predicted. This check must never seed another offer.
        mechanical = raw.get("qms") or proposed.get("qms")
        electrical_q = raw.get("qes") or proposed.get("qes")
        if qt and mechanical and electrical_q:
            a, b = Decimal(str(mechanical)), Decimal(str(electrical_q))
            total = float(a * b / (a + b))
            if not rounded_total(total) and not isclose(
                float(qt), total, rel_tol=1e-12
            ):
                conflicts.add("qts")
    return Suggestions(
        {k: v for k, v in proposed.items() if k not in conflicts}, frozenset(conflicts)
    )
