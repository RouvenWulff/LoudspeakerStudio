# Internal acoustic modes

The 8.6-A1 check uses clear H × W × D of 492 × 197 × 302 mm.
At 343.2 m/s, applying integer multiples of c/(2L) up to 1500 Hz gives
four height modes (348.7805, 697.5610, 1046.3415, 1395.1220 Hz), one
width mode (871.0660 Hz) and two depth modes (568.2119, 1136.4238 Hz).
[Example 33](../../tools/acceptance_examples.py) adds a separate 158 mm
duct with 68 mm bore. Its isolated root is about 846.24 Hz. These are
frequency checks only. Source movement does not predict level changes.

## Quantity and boundary conditions

Phase 8.5 solves the source-free acoustic pressure eigenproblem in one
homogeneous, stationary, lossless air volume. Reflecting walls imply zero
normal particle velocity and hence zero normal pressure gradient for
nonzero angular frequency. With real sound speed c and angular frequency
ω, separation of the linear wave equation gives

```text
−∇²φ = (ω/c)² φ                ∂φ/∂n = 0 on all six faces
ki = ni π/Li                  ni = 0,1,2,…
φ(x,y,z) = cos(kx x) cos(ky y) cos(kz z)
f = ω/(2π) = c/2 √[(nx/Lx)² + (ny/Ly)² + (nz/Lz)²]
```

The two end conditions on each interval suppress the sine solution and
require an integer number of half waves. See [Rindel, 2015, §2.1, Eq. 1](https://odeon.dk/pdf/A25-ActaAcustica_101_2015_Rindel.pdf)
and [Illinois acoustics notes, chapter 9](https://jontallen.ece.illinois.edu/uploads/473.F18/Lectures/Chapter_9.pdf).
Only the boundary value problem transfers from rectangular room acoustics.
The domain here is inside one cabinet. Use metres, Hz and the same
343.2 m/s as [port tuning](../../src/loudspeakerstudio/models/ports.py).
X increases to the right, Y down and Z towards the rear, starting at the
clear upper left front corner of that chamber.

Remove the constant (0,0,0) from the resonance list. It represents the
uniform pressure degree of freedom already important to box compliance.
Never add these modes to the lumped response. A vent tuning, a structural
panel mode, driver mechanics and listening-room effects are separate
problems. The rigid reference closes even the port and radiator faces.
It cannot model energy loss through the opening, stuffing, leakage, a
flexible boundary or a coupled pole shift.

One, two and three positive indices mean axial, tangential and oblique.
Retain all orders at a common frequency. In a degenerate subspace the
Cartesian basis is one choice. Small asymmetries can split
roots and change the observed pattern. Signs are relative within one
shape. The peak absolute value is one, with no factor of √2 per nonzero
index as would be required for unit volume mean square. At a node of
the slice normal, the entire section vanishes. This is an internal analytical check only.

## Geometry and excitation

Use independent panel thicknesses and bottom recess, then the existing
partition and insert air cells. A single residual rectangular slab can
use its own extents. Multiple pieces or modelled braces require explicit
permission to ignore obstacles and show only a reference cuboid.
An open brace does not split a cavity. Conflicting geometry blocks the
calculation. No aspect ratio follows from litres alone. Displacement
totals never define surface coordinates. Even the rectangular reference
ignores intrusions by the actual baskets, wiring and duct bodies.

For a prescribed spatially uniform normal velocity over an aperture S,
projection of the boundary forcing onto a mode contains the surface
integral of φ. Dividing by area isolates a **signed spatial mean** for
the same volume velocity. This is a geometric factor in [−1,1]. It is
independent of voltage and does not include modal mass, frequency response,
mechanical motion or radiation. A port mouth here samples that same
idealized field. No port volume velocity is inferred.

Use axes u,v in the aperture and centre r. Reflection symmetry cancels
all terms odd in either local coordinate. The mean is φ(r) times

- one for a point sample when Sd is unknown,
- sinc(ku W/2) sinc(kv H/2) for clear rectangular width W and height H,
  where sinc(t) = sin(t)/t, or
- 2 J₁(a q)/(a q) for a disk of radius a with q² = ku² + kv².

Both kernels have limit one at zero. The disk result follows by rotating
each in-plane Fourier term to its wave vector, integrating over angle
to get 2πJ₀(qr), then integrating r J₀(qr) radially and dividing by πa².
Compare the same disk integral in the [baffled piston reference, p. 3](https://www.comsol.com/model/download/1512251/models.aco.baffled_piston_radiation.pdf#page=3).
No exterior piston radiation model is applied here.

For a driver j and port i, the pair weight isolates the geometric
coefficient of the rigid modal impedance. If b is the peak-basis
aperture mean above and r counts nonzero indices, the coefficient at
one computed eigenfrequency f is

```text
W_ij(f) = Σ_{n : f_n = f} 2^r(n) b_ni b_nj
```

Integrating cos² over the chamber gives half the length on each active
axis. Each volume-normalized mean therefore contributes √2 per active
axis. The product gives the factor above. This is the symmetric numerator
from the independent coupled-cavity derivation (review 12), excluding
air constants, the frequency-dependent denominator and loading. It can
exceed one. Include all exactly coincident computed roots even if the UI
hides some families. Do not merge nearby roots by their rounded labels.
This is basis-independent within that complete eigenspace. Keep driver
pairs separate because their complex velocities are unknown.

The independent replay (review 13) used a 197 × 732 × 302 mm cavity,
a 120 mm square source centred at (0.42W, 0.8H, 0) and a 50 mm square
inlet centred at (0.5W, 0.12H, 161 mm). For the first height root the
signed coefficient is −1.484986 to six decimals. Moving the inlet to
0.5H gives zero. [Tests](../../tests/test_modes.py) also use the nine
orders at index norm five in a cube, and resolve near coincidences.

Use equivalent circular area Sd at the internal panel plane for drivers
and passive radiators. For a straight port use the clear bore at its
physical inner end, without acoustic end correction. A drag previews coordinates until release. A valid move updates
the construction immediately. Omit openings outside the
reference cell with a diagnostic. The orthographic cabinet drawings
show construction and placement. Individual pressure maps, signed means
and coupling percentages are absent from the workspace. The numerical
basis and aperture tests remain. Contributions from different sources
depend on their relative complex flows.

The [KEF LS50 study, Appendix 2](https://assets.kef.com/documents/ls50/20-KEF-LS50-Collection-WhitePapers.pdf)
and [Reference study, §§4.2.1 and 4.3.1](https://assets.kef.com/documents/reference/REF_White_Paper_preview_path_200514.pdf)
motivate examining inlet position and absorption. Those examples do not
supply an isolated universal position-to-dB correction.

## Frequency overview

[Resonances](../../src/loudspeakerstudio/simulation/resonances.py) shows
root locations. A lossless eigenproblem has no finite peak response.
To make nearby locations legible, draw the magnitude of the normalized
second-order band-pass H(s) = s / (Q s² + s + Q), with s = j f/fₙ.
Thus each display lobe is

```text
A(f) = 1 / sqrt(1 + Q² (f/fₙ − fₙ/f)²)
```

Q = 20 is a fixed **drawing convention** with fractional half-power
bandwidth 1/20. It is independent of every acoustic Q in the project
and of the test fixture below. A is bounded by one and equals one at
the root. The upper envelope within a family uses the nearest root in
log frequency. Adjacent lobes intersect at their geometric mean. The
sample grid includes those intersections and every distinct peak.
Degenerate orders coincide visually and retain their multiplicity in
the solver. There is no energy sum, driving voltage, loss estimate or
relative peak-height information. A future loaded response must retain a
common physical reference across all cases, without peak normalization.

## Longitudinal duct frequencies

Use physical clear length L in metres, sound speed c = 343.2 m/s and
k = 2πf/c. In the exp(+jωt) convention, an outgoing plane wave propagates
as exp(−jkL). A negative-pressure reflection at each open end has
phase π − 2kℓᵢ. The positive-real round-trip phase condition gives

```text
k (L + ℓ₁(k) + ℓ₂(k)) = nπ     n = 1, 2, …
```

For a straight circular bore of radius a use x = ka and the harmonic
phase fit in [Silva et al., Table 1](https://arxiv.org/pdf/0811.3625#page=12).
The ratio ℓ/a is η(1 + b₁x²)/(1 + b₂x² + b₃x⁴ + b₄x⁶).
Use the isolated thin unflanged and infinite-baffle limits, one of
each for mixed ends. At zero frequency the ratios tend to 0.6133 and
0.8216 respectively. This is a frequency-domain fit only. The code
brackets each positive root below the open-tube value and the first
transverse cut-on, then bisects. Radiation magnitude and loaded resonance
width are outside this calculation. A phase match is neither a complex
pole nor necessarily a local maximum of emitted sound.

Rigid sidewalls require zero transverse normal derivative. For a circle,
the first nonconstant cross-section mode has J′₁(ka) = 0 at about
1.84118. For a rectangle with clear sides w and h the first transverse
wavenumber is π/max(w,h). Exclude the cut-on itself and higher roots.
Rectangular ducts and manual low-frequency corrections have no validated
frequency-dependent outlet model here. Report only ideal pressure-release
ends with ℓ₁ = ℓ₂ = 0 and fₙ = nc/(2L), explicitly labelled. Length
and cross-section must be known. Identical parallel ducts have coincident
reference roots, with no inferred gain. The actual inner end faces a
cavity. Nearby walls, flares, mutual radiation, evanescent end interaction
in short tubes and bends can invalidate the isolated-end interpretation.
No estimate of those corrections is inferred from mount or panel distances.

Helmholtz Fb remains a separate low-frequency calculation. The tuning
solver may supply a physical length from a target. Never substitute its
effective length here, or add the radiation phase twice. For example 24
the 158 mm long, 68 mm diameter mixed-end reference has its first phase
match at 846.24 Hz, while the system tuning is about 32 Hz.

## Position and port output

**Implemented with limits.** The existing [bass-reflex model](bass-reflex.md)
supplies complex driver, port and total pressures and port velocity.
At a common phase reference use p = p_driver + p_port (or radiator)
before converting RMS pressure to 20 log₁₀(|p| / 20 µPa). The
10–1000 Hz prediction at 1 m into half-space has no placement correction.
Moving a mount inside the same air volume changes the drawing. It cannot
shift rigid rectangular roots or independently alter the lumped result.

**Investigated.** The earlier mode explorer and the independent cavity
replay used specified sources, losses and terminations. The reproduced
25.88 dB difference at 234.426 Hz was a change in outlet volume flow
relative to imposed driver flow in one synthetic fixture. It was neither
a measured SPL benefit nor attenuation attributable to a single mode.
The independent replay checked numerical agreement under the same
assumptions. Those experimental curves and the illustrative V3 absorber
curves have no production data path.

For the 912 mm clear height, 68 mm bore and 19 mm top panel of example
24, moving the rear centre from 785 to 475 mm changes the first height
mean from approximately −0.875 to zero. The second moves from +0.532
to −0.993. Source and receiver overlaps alone cannot predict broadband
leakage. Each driver needs its own complex volume velocity.

**Research required.** Couple finite-aperture self and mutual impedances
to the moving drivers and a distributed duct with inlet and external
radiation loads. Include the uniform compliance exactly once. Resolve
wall proximity, duct resonances, losses and all relevant mode interactions.
Check convergence of truncated sums and residuals, power balance and
phase. Validate across several placements using matched cone motion,
inlet pressure, outlet flow and external complex pressure measurements.
A practical next experiment
is one rigid test cabinet with interchangeable inlet positions, known
termination and fixed drive. Fit losses on one configuration, predict
the others without refitting and check the low-frequency limit against
the existing model before extending to multiple sources and ducts.

### Absorber and material evidence still needed

An internal Helmholtz absorber requires a second compliance and a lossy
neck at a specified aperture. Track occupied board and neck stock,
air assigned to the absorber, neck air and remaining main chamber air
separately. Exclude each volume once. A nominal isolated neck tuning
cannot establish the installed target, length correction near walls,
pole splitting or attenuation. Validate automatic sizing against feasible
diameters, wall thicknesses, physical and effective lengths, then compare
untreated, sealed-off and open-neck variants with the same external
drive. Measure impedance, cone motion, port flow, internal pressure and
complex total response. No absorption control or notch is offered.

A wall lining needs boundary impedance, loose fill needs effective
propagation and compressibility, and a local patch also needs position
and extent. Require measured frequency-dependent material data and
geometry, including thickness, density and fill distribution. Validate
modal linewidths and shifts, broadband transfer and low-frequency tuning
on matched empty and treated boxes. Existing leakage, compression and
port Qs are lumped inputs. Retain them and avoid accounting for the same
loss in both a fitted Q and a distributed model. The reviewed transmission
line and lined-box observations do not calibrate arbitrary cabinet fills.

## Independent checks

[Frequency tests](../../tests/test_duct_bands.py) compare the envelope
with the complex transfer, check scale invariance and test open ends,
flanges and transverse cut-on. The external R2 check solved the full
complex round-trip imaginary zero with positive real part via Brent's
method across five circular geometries and three end combinations.
All 75 phase matches agreed within 2 × 10⁻¹² Hz. Reflection magnitudes
were passive. This tests implementation agreement for the same fit,
not the accuracy of the assumed physical terminations.

Replaying the independent square fixture with 512 nonconstant modes,
a static residual and a resistive 0.05ρc/S termination reproduced the
local flow change above. At modal Q = 20, moving the inlet from 0.12H
to 0.50H raised the second-root flow by 2.81 dB and the RMS flow ratio
over 220–1500 Hz by 3.90 dB (1 Hz trapezoids of squared magnitude with
uniform linear frequency weight). Q = 6 and 40 also gave broadband
increases. The real input power exceeded or equalled terminal power and
the lossless line conserved power within 10⁻⁹ W at unit RMS input flow.
These are synthetic checks only. A single modal node is insufficient
to choose the best broadband position.

For 250 × 1000 × 300 mm clear and **343 m/s** the fundamental height,
depth and width frequencies are 171.5, 571.6666667 and 686 Hz. The fourth
height order coincides with the width fundamental. At **343.2 m/s** the
same dimensions in local example 23 give 171.6, 572 and 686.4 Hz.

[Analytical regressions](../../tests/test_modes.py) combine independent
one-axis frequencies, check exact and near degeneracy, thin and tall
domains, inset and partition clear dimensions, mirrored sources and
numerical area quadrature. They compare slice intersections and use a
one-sided finite-difference derivative at the rigid faces. These checks
validate the ideal calculation. No measured cabinet validation is claimed.

The interactive enumeration reports a limit instead of truncating roots
above 4096 results or 50000 candidate triples. Reduce the upper frequency
when the limit is reached. The internal section sampler retains its
separate order bound of 256 per axis.

## Follow-up for nonrectangular domains

A Cartesian second-order finite difference stencil is economical on a
box. Stair steps change thin apertures and connectivity. In one dimension
the discrete-to-continuous wavenumber ratio is sin(kh/2)/(kh/2), about
0.9886 at 12 intervals per wavelength. That estimate covers only regular
interior dispersion. It cannot certify geometric accuracy. A conservative
finite volume method balances shared-face fluxes and cell volumes,
including cut faces. Small cells require robust treatment and a consistent
mass matrix. See [Bilbao and Hamilton on finite volume acoustics](https://www.pure.ed.ac.uk/ws/portalfiles/portal/28188217/ICA_2016_bilbaohamilton.pdf).
A conforming acoustic finite element mesh handles openings and curved
edges more naturally, at the cost of mesh generation, validation and
larger sparse stencils. See the [FEM review](https://www.mdpi.com/2624-599X/5/2/22).
This concerns the air alone.

For example, at 2 kHz and 12 intervals per shortest wavelength the
regular spacing is at most 14.3 mm. Resolving a 10 mm gap with five
cells instead requires 2 mm there. Uniform 2 mm spacing across the
reference box gives 9,375,000 cells. A seven-entry CSR stencil with
64-bit values and 32-bit indices costs about 825 MB decimal including
row pointers. Thirty double precision vectors add 2.25 GB before
factorization or temporary arrays. One matrix pass alone reads hundreds
of MB. Such iterations cannot have a guaranteed interactive deadline.
These are storage estimates, with no numerical runtime claim.

A future solver should compare symmetric sparse generalized eigenpairs
Kp = λMp via projected Lanczos or block methods with preconditioning.
Account for one constant per connected component before shift-invert.
Avoid a singular zero shift. Check mass-weighted residuals, orthogonality,
cluster subspaces, connected throats, sealed splits and successive local
and global refinements. Require independent complex-domain benchmarks
and measured uncertainty before publication. Time and profile on target
hardware. Run expensive solves off the UI thread, retain the last valid
display, use delayed progress and reject stale generations. Until then
only the rigid analytical reference is available.
