"""Shared float64 conversion for physical quantities in domain models."""

from collections.abc import Sequence
from math import isfinite

import numpy as np
from numpy.typing import ArrayLike, NDArray

type Scalar = float | np.float32 | np.float64 | np.longdouble
type Samples = ArrayLike | Sequence[Scalar]


def as_float64(name: str, data: Samples) -> NDArray[np.float64]:
    """Convert finite real inputs to float64, preserving integer values exactly."""
    if np.ma.is_masked(data):
        raise ValueError(f"{name} must contain unmasked samples")
    try:
        values = np.asarray(data)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{name} must contain real numbers") from error
    if values.dtype.kind not in "iuf":
        raise ValueError(f"{name} must contain real numbers")
    if not np.isfinite(values).all():
        raise ValueError(f"{name} must contain only finite numbers")
    if type(data) is np.ndarray and values.dtype == np.float64:
        # No conversion or mixed Python sequence to check in this case.
        return values
    if values.dtype.kind in "iu":
        try:
            result = values.astype(np.float64, casting="same_value", copy=False)
        except ValueError as error:
            raise ValueError(f"{name} loses integer precision in float64") from error
    else:
        # Rounding to zero is checked by the field-specific positivity rules.
        try:
            with np.errstate(over="raise", invalid="raise", under="ignore"):
                result = values.astype(np.float64, copy=False)
        except FloatingPointError as error:
            raise ValueError(f"{name} overflows float64") from error
    if not np.isfinite(result).all():
        raise ValueError(f"{name} must remain finite after conversion to float64")

    # NumPy may promote integers and booleans in a mixed sequence.
    # Compare original integers to the final float64 samples, even for longdouble.
    if isinstance(data, Sequence) and result.ndim == 1:
        for sample, converted in zip(data, result, strict=True):
            if isinstance(sample, (bool, np.bool_)):
                raise ValueError(f"{name} must contain real numbers, not booleans")
            if isinstance(sample, (int, np.integer)) and int(sample) != int(converted):
                raise ValueError(f"{name} loses integer precision during conversion")
    return result


def finite_scalar(name: str, value: Scalar) -> float:
    """Return one finite number at float64 precision."""
    # Direction coordinates are already binary64 Python floats. Other
    # scalar types still need the exact conversion and shape checks below.
    if type(value) is float:
        if not isfinite(value):
            raise ValueError(f"{name} must contain only finite numbers")
        return value
    number = as_float64(name, value)
    if number.ndim != 0:
        raise ValueError(f"{name} must be a single number")
    return float(number)
