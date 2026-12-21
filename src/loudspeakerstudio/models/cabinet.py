"""Rectangular chamber geometry in metres and cubic metres, independent of Qt."""

from dataclasses import asdict, dataclass, fields, replace
from decimal import Decimal
from math import isfinite
from typing import NamedTuple

AXES = ("height", "width", "depth")
PANELS = ("front", "rear", "left", "right", "top", "bottom")
EXTRAS = ("bracing", "crossover", "additional")


def check_quantity(value: float | None) -> None:
    if value is not None and (
        type(value) not in (int, float) or not isfinite(value) or value < 0
    ):
        raise ValueError("Enter a finite, non-negative quantity.")


def exact(value: float) -> Decimal:
    """Use the stored decimal representation for panel sums and volume differences."""
    return Decimal(str(value))


class Dimensions(NamedTuple):
    height: float
    width: float
    depth: float


@dataclass(frozen=True, slots=True, kw_only=True)
class Cabinet:
    """Outer dimensions are canonical. A missing panel override inherits thickness."""

    height: float | None = None
    width: float | None = None
    depth: float | None = None
    thickness: float | None = None
    recess: float = 0.0
    front: float | None = None
    rear: float | None = None
    left: float | None = None
    right: float | None = None
    top: float | None = None
    bottom: float | None = None
    bracing: float | None = None
    crossover: float | None = None
    additional: float | None = None

    def __post_init__(self) -> None:
        for f in fields(self):
            value = getattr(self, f.name)
            check_quantity(value)
            if value is not None and (value > 1e6 or 0 < value < 1e-15):
                raise ValueError("Quantity exceeds the supported cabinet range.")
        if self.recess is None:
            raise ValueError("Specify the bottom recess, including zero.")

    def panel(self, name: str) -> float | None:
        override: float | None = getattr(self, name)
        return self.thickness if override is None else override

    def allowance(self, axis: str) -> Decimal | None:
        pair = {
            "height": ("top", "bottom"),
            "width": ("left", "right"),
            "depth": ("front", "rear"),
        }
        a, b = map(self.panel, pair[axis])
        if a is None or b is None:
            return None
        return exact(a) + exact(b) + (exact(self.recess) if axis == "height" else 0)

    def dimension(self, key: str, internal: bool) -> float | None:
        value: float | None = getattr(self, key)
        if value is None or not internal or key not in AXES:
            return value
        extra = self.allowance(key)
        return None if extra is None else float(exact(value) - extra)

    def _with(self, key: str, value: float | None) -> "Cabinet":
        data = asdict(self)
        data[key] = value
        return Cabinet(**data)

    def change(
        self, key: str, value: float | None, internal: bool = False
    ) -> "Cabinet":
        """Internal panel edits hold clear sizes. Recess moves only the floor."""
        check_quantity(value)
        if not internal or key in EXTRAS or key == "recess":
            return self._with(key, value)
        if key in AXES:
            extra = self.allowance(key)
            if extra is None:
                raise ValueError("Enter panel thickness before clear dimensions.")
            return self._with(
                key, None if value is None else float(exact(value) + extra)
            )
        updated = self._with(key, value)
        for axis in AXES:
            old, new = self.allowance(axis), updated.allowance(axis)
            outer = self.dimension(axis, False)
            if outer is not None and old != new and old is not None:
                if new is None:
                    raise ValueError(
                        "Keep a common thickness while editing clear dimensions."
                    )
                updated = replace(updated, **{axis: float(exact(outer) - old + new)})
        return updated

    def geometry(self) -> "Geometry":
        if self.thickness == 0 or any(self.panel(k) == 0 for k in PANELS):
            return Geometry(error="Panel thickness must be positive.")
        if any(self.panel(k) is None for k in PANELS):
            return Geometry(error="Enter panel thickness and dimensions.", missing=True)
        if self.height is None or self.width is None or self.depth is None:
            return Geometry(error="Enter height, width and depth.", missing=True)
        outer = Dimensions(self.height, self.width, self.depth)
        inner = []
        for axis, value in zip(AXES, outer, strict=True):
            extra = self.allowance(axis)
            assert extra is not None
            clear = exact(value) - extra
            if value <= 0:
                return Geometry(error=f"External {axis} must be positive.")
            if clear <= 0:
                if axis == "height" and clear + exact(self.recess) > 0:
                    return Geometry(error="Bottom recess leaves no clear height.")
                return Geometry(error=f"Panels leave no clear {axis}. Check thickness.")
            inner.append(clear)
        volume = inner[0] * inner[1] * inner[2]
        if float(volume) == 0:
            return Geometry(error="Volume is below the supported range.")
        return Geometry(outer, Dimensions(*map(float, inner)), volume)


@dataclass(frozen=True, slots=True)
class Geometry:
    outer: Dimensions | None = None
    clear: Dimensions | None = None
    gross: Decimal | None = None
    error: str = ""
    missing: bool = False
