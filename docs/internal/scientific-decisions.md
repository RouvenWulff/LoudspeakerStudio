# Scientific decisions

- **Alpha 7 crossover.** Retain the smallest-current balance test.
  Check [actual final rounding tails](../science/current-balance.md#alpha-7-final-current-rounding)
  only after refinement. Reject overlap with a missing branch. No source
  replacement, physical regularization or general tolerance increase.

- **8.3.2-D.** Include common ohmic resistance once in the
  [array input](../science/enclosure-alignment.md#source-resistance).
  Keep EBP intrinsic. Select the acoustic principle separately from
  construction. Evaluate actual whole-mm ducts and use the proposed
  operating point only for a linear screening comparison.

- **8.3.2-A.** Use a [bounded shape fit](../science/enclosure-alignment.md)
  with the actual coil and loss paths. Keep the optional common series
  capacitor and its ESR out of that fit. Evaluate its complex loading and phase
  derivative in the same determinant as the motor and cavity.

- **8.3.2.** Use [one pressure node](../science/bass-reflex.md).
  Ql, Qa and Qp refer to blocked geometric Fb. Default to an estimated
  Ql of 7 alone. Treat 17 m/s as an adjustable peak speed guide.
  [Target Qtc](../science/closed-box.md#target-qtc) inverts the resistive
  sealed alignment. Preserve the earlier low-frequency discrepancies for
  [joint review](backlog.md).

- **8.3.1.** Use the [ideal shared air spring](../science/closed-box.md),
  loaded moving mass and ideal compact 2π output. Retain complex RMS
  quantities. Display one-way peak travel. Require a unique passive
  [lossy coil estimate](../science/impedance-models.md) or report the
  fallback. No automatic fit from measurements.

- **Phase 8.1.1.** [Library specifications](../development/driver-library.md)
  retain partial manufacturer data, one-way Xmax and independent measurement
  provenance. Flag potential inconsistencies for review. Geometry, nominal
  impedance and ratings remain descriptive. Keep measured arrays, reference
  declarations and all simulation algorithms unchanged. Acoustic and impedance
  plots use their own provenance. A dimensional drawing, attachment or URL
  supplies no calculated geometry or automatic correction.
- **Implemented.** Use measured complex impedance to load the
  [passive RLC network](../science/network-solver.md). Preserve measured
  [acoustic phase](../science/acoustic-response.md) and compatible timing
  references for [coherent summation](../science/acoustic-summation.md).
  Adding magnitudes loses interference information.
- **Required throughout.** Keep independent reference cases, extreme
  regressions and justified tolerances. Reject unreliable solves and
  identify [result limitations](../science/result-quality.md). General-purpose
  SPICE and arbitrary precision are outside the approved scope.
- **Implemented.** [Horizontal symmetry](../user-guide/measurement-import.md#horizontal-symmetry)
  is a driver decision. Automatic infers missing counterparts for eligible
  positive-only horizontal data. A real negative angle ends that assumption.
  Enabled fills gaps and Disabled adds none. Preserve vertical behavior,
  original recordings and the distinction between derived and measured angles.
- **Physical constraint.** Missing coverage limits [spatial analysis](../science/live-spatial.md)
  and [Spinorama](../science/spinorama.md). Identify [rear estimates](../science/rear-energy.md).
  Interpolation and mirroring cannot establish actual measurements.
- **Pending independent validation.** Follow the [post-Alpha comparisons](roadmap.md)
  for VituixCAD, the observed phase discrepancy, directional responses,
  Spinorama and AAEA. Match definitions and timing before attributing error.
- **Requires research.** Independently validate each [cabinet model](enclosure.md),
  including port corrections. Separate absorber frequency from coupled
  response and attenuation. Low-frequency merging remains unresolved.
- **Implemented.** [Conventional group delay](../science/group-delay.md)
  uses phase with its stated reference. Minimum-phase reconstruction
  remains research. A matching magnitude alone cannot establish delay.
- **Reliability boundary.** Preserve the [current balance correction](../science/current-balance.md)
  and its independent checks. Unsupported or incomplete data must remain
  explicit. A retained [visual frame](../science/live-spatial.md#presentation-during-live-edits)
  supplies no new calculation evidence.
