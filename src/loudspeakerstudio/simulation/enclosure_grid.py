"""Common logarithmic sample grid and array types for enclosure predictions."""

import numpy as np
from numpy.typing import NDArray

type Real = NDArray[np.float64]
type Complex = NDArray[np.complex128]
GRID = np.geomspace(10.0, 1000.0, 1025)
GRID.flags.writeable = False
