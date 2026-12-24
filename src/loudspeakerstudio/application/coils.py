"""Offline inductor references. See docs/development/coil-references.md."""

from bisect import bisect_left
from dataclasses import dataclass, replace
from math import ulp
from types import MappingProxyType

from loudspeakerstudio.models.circuits import Coil, Inductor

REVISION = "2026-12-24.1"


@dataclass(frozen=True, slots=True)
class Reference:
    """One selected specification, keyed by construction, µm and µH."""

    milliohm: int
    source: str = "Quint Audio"
    article: str | None = None
    tolerance_percent: int = 3
    dcr_tolerance_percent: int | None = 3

    @property
    def ohm(self) -> float:
        return self.milliohm / 1000


# Independent engineering checkpoints, not a reconstruction of either catalog.
REFERENCES = MappingProxyType(
    {
        ("Air Core", 700, 1000): Reference(850),
        ("Air Core", 700, 2200): Reference(1380),
        ("Air Core", 1000, 470): Reference(330),
        ("Air Core", 1000, 680): Reference(410),
        ("Air Core", 1000, 820): Reference(430),
        ("Air Core", 1000, 1000): Reference(480),
        ("Air Core", 1000, 1200): Reference(550),
        ("Air Core", 1000, 1500): Reference(640),
        ("Air Core", 1000, 1800): Reference(700),
        ("Air Core", 1000, 2200): Reference(800),
        ("Air Core", 1400, 600): Reference(220, "Jantzen Audio", "000-1444"),
        ("Air Core", 1400, 610): Reference(220, "Jantzen Audio", "000-0987"),
        ("Air Core", 1400, 620): Reference(220, "Jantzen Audio", "000-0988"),
        ("Air Core", 1400, 630): Reference(230, "Jantzen Audio", "000-0165"),
        ("Air Core", 1400, 640): Reference(230, "Jantzen Audio", "000-1731"),
        ("Air Core", 1400, 650): Reference(240, "Jantzen Audio", "000-1416"),
        ("Air Core", 1400, 665): Reference(250, "Jantzen Audio", "000-0916"),
        ("Air Core", 1400, 670): Reference(250, "Jantzen Audio", "000-0982"),
        ("Air Core", 1400, 1000): Reference(300),
        ("Air Core", 1400, 2200): Reference(390),
        ("I-Core", 700, 1000): Reference(450),
        ("I-Core", 700, 2200): Reference(570),
        ("I-Core", 1000, 1000): Reference(210),
        ("I-Core", 1000, 2200): Reference(400),
        ("I-Core", 1400, 1000): Reference(170, "Jantzen Audio", "000-2106"),
        ("I-Core", 1400, 2200): Reference(200, "Jantzen Audio", "000-2067"),
        ("H-Core", 700, 1000): Reference(330),
        ("H-Core", 700, 2200): Reference(530),
        ("H-Core", 1000, 1000): Reference(170),
        ("H-Core", 1000, 2200): Reference(300),
        ("H-Core", 1400, 1000): Reference(100),
        ("H-Core", 1400, 2200): Reference(160),
        ("H-Core", 1400, 5100): Reference(240, "Jantzen Audio", "000-5819"),
        ("H-Core", 1400, 5250): Reference(250, "Jantzen Audio", "000-5483"),
        ("H-Core", 1400, 5300): Reference(250, "Jantzen Audio", "000-5494"),
        ("H-Core", 1400, 5400): Reference(250, "Jantzen Audio", "000-5528"),
        ("H-Core", 1400, 5500): Reference(260, "Jantzen Audio", "000-5489"),
        ("H-Core", 1400, 5600): Reference(260),
    }
)


# Only these contiguous, dimension-matched series passed holdout checks.
# Never infer eligibility from the presence of two surrounding checkpoints.
_INTERPOLATION = {
    ("Air Core", 1400): (600, 610, 620, 630, 640, 650, 665, 670),
    ("H-Core", 1400): (5100, 5250, 5300, 5400, 5500, 5600),
}


def lookup(coil: Coil, henry: float) -> Reference | None:
    """Prefer exact keys within one SI conversion ULP, then validated brackets."""
    if not coil.family or not coil.wire_um or not 0 < henry < 1e6:
        return None
    micro = round(henry * 1e6)
    series = (coil.family, coil.wire_um)
    if abs(micro / 1e6 - henry) <= ulp(henry):
        exact = REFERENCES.get((*series, micro))
        if exact:
            return exact
    knots = _INTERPOLATION.get(series)
    x = henry * 1e6
    if not knots or not knots[0] < x < knots[-1]:
        return None
    i = bisect_left(knots, x)
    left, right = knots[i - 1], knots[i]
    low = REFERENCES.get((*series, left))
    high = REFERENCES.get((*series, right))
    if not low or not high:
        return None
    # Round once to mΩ. This estimate carries no manufacturer DCR guarantee.
    value = low.milliohm + (high.milliohm - low.milliohm) * (x - left) / (right - left)
    return Reference(round(value), "Interpolation", dcr_tolerance_percent=None)


def _resolve(
    part: Inductor,
    coil: Coil,
    henry: float,
    *,
    dcr: bool = True,
    tolerance: bool = True,
) -> Inductor:
    ref = lookup(coil, henry)
    resistance = part.dcr_ohm
    percent = part.tolerance_percent
    if dcr and coil.auto_dcr:
        resistance = ref.ohm if ref else None
        coil = replace(
            coil,
            source=ref.source if ref else None,
            article=ref.article if ref else None,
            revision=REVISION,
        )
    if tolerance and coil.auto_tolerance:
        # All supported families specify ±3% even without a DCR checkpoint.
        percent = ref.tolerance_percent if ref else 3
    return replace(
        part,
        coil=coil,
        inductance_h=henry,
        dcr_ohm=resistance,
        tolerance_percent=percent,
    )


def new_inductor(reference: str) -> Inductor:
    part = Inductor(reference=reference, inductance_h=1e-3)
    coil = Coil(
        family="Air Core",
        wire_um=1000,
        auto_dcr=True,
        auto_tolerance=True,
        revision=REVISION,
    )
    return _resolve(part, coil, 1e-3)


def _manual(coil: Coil) -> Coil:
    return replace(coil, auto_dcr=False, source=None, article=None, revision=None)


def numeric(part: Inductor, key: str, value: float | None) -> Inductor:
    """Only a genuine change to a dependent value breaks its own link."""
    if value == getattr(part, key):
        return part
    coil = part.coil
    if key == "inductance_h":
        if value is None:
            raise ValueError("Inductance is required.")
        if coil is None:
            return replace(part, inductance_h=value)
        return _resolve(part, coil, value)
    if key == "dcr_ohm":
        return replace(part, dcr_ohm=value, coil=_manual(coil) if coil else None)
    if key == "tolerance_percent":
        return replace(
            part,
            tolerance_percent=value,
            coil=replace(coil, auto_tolerance=False) if coil else None,
        )
    raise ValueError("Unknown inductor field")


def configure(part: Inductor, key: str, text: str) -> Inductor:
    """Resolve on deliberate construction changes or relink, never on load."""
    coil = part.coil or Coil()
    henry = float(part.inductance_h)
    if key in ("coil_type", "wire_um"):
        updated = (
            replace(coil, family=text)
            if key == "coil_type"
            else replace(coil, wire_um=int(text))
        )
        return part if updated == coil else _resolve(part, updated, henry)
    if text not in ("auto", "manual"):
        raise ValueError("Select automatic or manual.")
    auto = text == "auto"
    if key == "dcr_link":
        if auto == coil.auto_dcr:
            return part
        if not auto:
            if part.missing_dcr:
                raise ValueError("Enter DC resistance to switch to a manual value.")
            return replace(part, coil=_manual(coil))
        if lookup(coil, henry) is None:
            raise ValueError(
                "No reliable resistance reference. Keep or enter a manual value."
            )
        return _resolve(
            part,
            replace(coil, auto_dcr=True, revision=REVISION),
            henry,
            tolerance=False,
        )
    if key == "tolerance_link":
        if auto == coil.auto_tolerance:
            return part
        return _resolve(part, replace(coil, auto_tolerance=auto), henry, dcr=False)
    raise ValueError("Unknown coil setting")


def origin(part: Inductor) -> str:
    coil = part.coil
    if not coil or not coil.auto_dcr:
        return "Manual" if part.dcr_ohm is not None else "Unspecified"
    if not coil.source:
        return "No reliable reference. Enter DC resistance to simulate this branch."
    if coil.source == "Interpolation":
        return f"Interpolated DC resistance · reference {coil.revision}"
    article = f" {coil.article}" if coil.article else ""
    return f"{coil.source}{article} · exact reference {coil.revision}"
