"""Link nominal inductor edits to a versioned offline resistance estimate."""

from dataclasses import replace

from loudspeakerstudio.models.circuits import Coil, Inductor
from loudspeakerstudio.simulation.coil_resistance import CURVES, REVISION, estimate


def _resolve(
    part: Inductor,
    coil: Coil,
    henry: float,
    *,
    dcr: bool = True,
    tolerance: bool = True,
) -> Inductor:
    resistance = part.dcr_ohm
    percent = part.tolerance_percent
    # Only a changed inductance or construction can consume a pending link.
    if dcr and (
        coil.auto_dcr or (coil.relink_dcr_on_edit and coil.family and coil.wire_um)
    ):
        resistance = estimate(coil.family, coil.wire_um, henry)
        coil = replace(
            coil,
            auto_dcr=True,
            relink_dcr_on_edit=False,
            source="Empirical" if resistance is not None else None,
            article=None,
            revision=REVISION,
        )
    if tolerance and coil.auto_tolerance:
        # Editable inductance default, independent of model uncertainty.
        percent = 3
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


def _manual(coil: Coil, *, cleared: bool = False) -> Coil:
    return replace(
        coil,
        auto_dcr=False,
        relink_dcr_on_edit=cleared,
        source=None,
        article=None,
        revision=None,
    )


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
        if value is None:
            coil = _manual(coil or Coil(), cleared=True)
        elif coil:
            coil = _manual(coil)
        return replace(part, dcr_ohm=value, coil=coil)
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
        if estimate(coil.family, coil.wire_um, henry) is None:
            raise ValueError("Select a coil type and wire diameter.")
        return _resolve(
            part,
            replace(coil, auto_dcr=True, relink_dcr_on_edit=False, revision=REVISION),
            henry,
            tolerance=False,
        )
    if key == "tolerance_link":
        if auto == coil.auto_tolerance:
            return part
        return _resolve(part, replace(coil, auto_tolerance=auto), henry, dcr=False)
    raise ValueError("Unknown coil setting")


def extrapolated(part: Inductor) -> bool:
    """Only flag automatic empirical estimates beyond their validated interval."""
    coil = part.coil
    return bool(
        coil
        and coil.auto_dcr
        and coil.source == "Empirical"
        and coil.family
        and coil.wire_um
        and not CURVES[coil.family, coil.wire_um].validated(float(part.inductance_h))
    )


def origin(part: Inductor) -> str:
    coil = part.coil
    if coil and coil.relink_dcr_on_edit:
        return (
            "Cleared. Changing inductance, coil type or wire diameter "
            "restores automatic DCR."
        )
    if not coil or not coil.auto_dcr:
        return "Manual" if part.dcr_ohm is not None else "Unspecified"
    if not coil.source:
        return "No saved estimate. Enter DC resistance to simulate this branch."
    if coil.source == "Empirical":
        assert coil.family and coil.wire_um
        if extrapolated(part):
            return (
                "Estimated DC resistance extrapolated beyond the validated "
                "reference range. A measured value can be entered manually."
            )
        return (
            "Estimated DC resistance based on the coil type, wire diameter "
            "and inductance."
        )
    if coil.source == "Interpolation":
        return f"Interpolated DC resistance · reference {coil.revision}"
    article = f" {coil.article}" if coil.article else ""
    return f"{coil.source}{article} · exact reference {coil.revision}"
