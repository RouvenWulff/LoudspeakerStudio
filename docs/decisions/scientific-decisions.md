# Scientific decisions

- **Implemented.** Use measured complex impedance to load the
  [passive RLC network](../network-solver.md). Preserve measured
  [acoustic phase](../acoustic-response.md) and compatible timing
  references for [coherent summation](../acoustic-summation.md).
  Adding magnitudes loses interference information.
- **Required throughout.** Keep independent reference cases, extreme
  regressions and justified tolerances. Reject unreliable solves and
  identify [result limitations](../result-quality.md). General-purpose
  SPICE and arbitrary precision are outside the approved scope.
- **Implemented.** [Horizontal symmetry](../measurement-import.md#horizontal-symmetry)
  is a driver decision. Automatic infers missing counterparts for eligible
  positive-only horizontal data. A real negative angle ends that assumption.
  Enabled fills gaps and Disabled adds none. Preserve vertical behavior,
  original recordings and the distinction between derived and measured angles.
- **Physical constraint.** Missing coverage limits [spatial analysis](../live-spatial.md)
  and [Spinorama](../spinorama.md). Identify [rear estimates](../rear-energy.md).
  Interpolation and mirroring cannot establish actual measurements.
- **Pending independent validation.** Follow the [post-Alpha comparisons](../product-vision.md)
  for VituixCAD, the observed phase discrepancy, directional responses,
  Spinorama and AAEA. Match definitions and timing before attributing error.
- **Requires research.** Independently validate each [cabinet model](../enclosure.md),
  including port corrections. Separate absorber frequency from coupled
  response and attenuation. Low-frequency merging remains unresolved.
