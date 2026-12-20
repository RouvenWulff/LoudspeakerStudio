# Spinorama scientific foundations

Phase 7.1.1 supplies [spatial.py](../src/loudspeakerstudio/simulation/spatial.py)
and [analytical tests](../tests/test_spatial.py). Import directly from
`loudspeakerstudio.simulation.spatial`. This module is independent of Qt,
application state, file formats and diagrams. Phase 7.1.2 adds
[seven calculations](../src/loudspeakerstudio/simulation/spinorama.py) and
[metric tests](../tests/test_spinorama.py). Phases 7.1.3-A and 7.1.3-B
add [local interpolation](#angular-interpolation-713-a) and
[optional reflection](#independent-plane-symmetry-713-b). The
[rear-energy investigation and supplementary metrics](rear-energy.md)
in 7.1.3-C.1 and C.2 leave all seven regular calculations unchanged.
Phase 7.1.3-D adds [per-result quality and provenance](result-quality.md)
for the regular curves, reflection groups and supplementary results.
Phase 7.1.4-A connects these calculations to [live crossover requests](live-spatial.md).

## From drivers to directions

Use the existing [electrical solution](electrical-response.md) on one grid
with unchanged circuit, driver settings, loads and excitation. For each
observation point, obtain the [coherent sum](acoustic-summation.md) of
the complex RMS driver contributions. This retains interference. For two
equal unit contributions the squared magnitude is four in phase, two in
quadrature and zero with exact polarity cancellation. An average of driver
levels would lose all three distinctions.

`DirectionalResponse.from_sum(result, group)` accepts only a complete
`SummationResult`. The source retains its phasors, diagnostic evidence,
recordings and project/version identifiers. Incomplete, unavailable and
invalid sums stay with the caller for diagnosis. The adapter rejects them.
For a directly measured whole system or analytical magnitude spectrum,
construct a `DirectionalResponse` from direction, spatial reference,
frequency in Hz and level in dB. Its source is absent. This path requires
no phase and cannot establish a multi-driver sum from separate magnitudes.
Both paths snapshot read-only float64 vectors.

`SpatialReference` pairs an absolute flag with a caller-supplied
`ReferenceGroup`. Its name identifies compatible system state, excitation,
distance, measurement geometry and gain across directions. Its origin
records known evidence or an explicit assumption. All contributing
references must match, including origin. Relative levels use one agreed
amplitude scale. Absolute levels use RMS pressure relative to 20 µPa.
The module checks project/version identity across engine sources, relative
amplitude group names and known excitation conflicts for preserved levels.
Identifiers alone cannot prove unchanged settings or compatible recordings.
Timing compatibility is essential within each coherent sum. Spatial
averaging consumes no phase across directions.

## Coordinates and support

Use signed degrees on horizontal and vertical great circles with a common
forward axis, consistent sign conventions within each plane and a shared
rear axis. Supply only data expressed in that geometry. The original
`Direction` remains intact. Its physical key uses the IEEE remainder modulo
360° on stored float64 coordinates. Both planes share 0° and 180°, including
full turns, signed zero and either sign of 180°. Other angles retain the
plane and signed remainder. There is no tolerance, rounding to a grid or
symmetry assumption. Decimal coordinates that differ after binary reduction
remain distinct. Resolve ambiguous coordinates explicitly before use.

Pass `energetic_average(required, observations)` an independent sequence of
(direction, weight) pairs and the available system responses for this query.
An equivalent coordinate can satisfy a request. Repeated physical keys
in either sequence raise an error even for agreeing observations. Inspect
the originals and select one explicitly. No original recording is rewritten.
Unrequested observations also raise an error. A zero weight needs no
observation and contributes to neither sum. Only positive-weight entries
participate in reference and grid comparisons. Returned contributions retain
their original weights and source responses in physical key order.

A missing positive-weight direction fails the whole request. A successful
mean covers only the declared support. It establishes no full-sphere
coverage. Do not construct required directions by filtering to available
data. Future metrics must define their own requirements independently.

## Frequency coverage

Use `common_frequency_coverage` across all required impedance and acoustic
records before solving. Obtain consent for any reduction, then evaluate
all directions on the same supported grid using the existing
[frequency and phase rules](acoustic-response.md#frequency-alignment).
The spatial module requires positive, strictly increasing finite Hz with
at least one sample and exact grid equality for contributors. Overlapping
ranges with different samples also fail. There is no extrapolation,
per-bin reweighting, frequency resampling or angular interpolation.
Callers supplying system magnitudes attest coverage at every supplied bin.

## Energy and units

At each frequency let L be the vector of compatible pressure levels and w
the non-negative weights with positive sum. Compute

```text
q_i = 10^(L_i / 10)
q_mean = sum(w_i q_i) / sum(w_i)
L_mean = 10 log10(q_mean)
```

For calibrated data q is mean-square pressure divided by (20 µPa)².
The corresponding equivalent RMS pressure is 20 µPa times sqrt(q_mean).
Relative values retain their agreed reference. The resulting level describes
a spatial energy average. The normalized Spinorama Sound Power curve
additionally requires its prescribed spatial sample and weighting procedure.
Acoustic power in watts requires integration of outward acoustic intensity
over a physical surface. No conversion to watts is provided.

Zero mean-square pressure corresponds to negative infinity in dB. Its
positive weight stays in the denominator. All-silent bins return negative
infinity exactly. Zero dB represents unit relative energy. Missing values,
masked samples, NaN and positive infinity are invalid. No level floor applies.

For each non-silent bin subtract its largest level before conversion to
natural log energy. Shift log weights by their largest value. Reduce both
weighted numerator and denominator with log-add-exp, subtract the resulting
logs, multiply by 10 / ln(10) and restore the peak level. This avoids
overflow in a raw sum of weights and premature loss of tiny weights paired
with high levels. A negative overflow in the difference of opposite finite
extremes has negligible energy even at the largest float64 weight ratio.
Arithmetic uses binary64, including its rounding limits near cancellation
and at extreme offsets. No extended precision is needed. Tests use an
independent decimal power sum for extreme ratios.

## Explicit spherical cells

For colatitude bounds a and b in [0, π] with a < b and azimuth width d in
(0, 2π], all in radians, integrate the unit-sphere element
sin(θ) dθ dφ. The result in steradians is

```text
Ω = d (cos(a) − cos(b)) = 2 d sin((a+b)/2) sin((b−a)/2).
```

`solid_angle_sr` uses the product form with the midpoint measured from the
nearer pole to avoid subtracting nearly equal cosines. A result rounded
to zero raises an error. The caller supplies boundaries and must verify
non-overlap and coverage. Two orthogonal sweeps alone define no cells.

## Spinorama sources and scope

The approved source is [ANSI/CTA-2034-A, February 2015](https://dastereo.ru/uploads/short-url/6QcQrWoqVtKsv21fKxDujux92Th.pdf).
No equivalence with revision B or formal compliance is assumed.

- Section 5.1 describes two 10° sweeps with 72 acquisitions and 70 unique
  directions. Sections 5.1 and 5.3 distinguish acquisition at 2 m from
  reporting at 1 m and specify drive and presentation conditions. A relative
  design curve cannot establish those conditions.
- Sections 5.2 and 13 define the composites and the room estimate.
  Appendix F is explanatory. Appendix C Table 7 supplies 10° weights.
  Table 8 for 5° is separate.
- [KLIPPEL Robotics, CEA2034](https://docs.klippel.de/db-lab/latest/tools/robotics/robotics.html)
  supports the power domain with explicit equations for unweighted and
  weighted RMS. Its rear-wall list differs from the primary source.
- [Devantier, AES paper 5638 (2002)](https://aes.org/publications/elibrary-page/?id=11234)
  provides background on direct sound, early arrivals and reverberation.
  Only the public abstract was used. It does not settle group weights.
  The AES Convention 113 record confirms 5638. Correcting the former
  reference to 5639 has no effect on any calculation.

### Calculation contract

Call `spinorama(observations)` in `loudspeakerstudio.simulation.spinorama`.
Supply complete directional system spectra. Use degrees with positive
vertical up and negative down. Horizontal pairs use both signs. The
full-space procedure covers no special boundary-mounted modes.

Each curve has a name, read-only levels and frequencies, the input pressure
reference and either a spatial average with original contributions or links
to its input curves. The forward contribution retains the exact original
response including complex evidence when available. `groups` exposes the
five reflection curves without another electrical solve.

Each query selects its exact support independently. Extra angles do not
alter results. `duplicate_keys` reports every ambiguous coordinate, including
unused ones. Required duplicates, missing directions, incompatible references
or unequal grids invalidate the affected query. Inspect `reason` on a curve
with no data. Derived curves retain their inputs and report the first failed
dependency. Availability never propagates backwards. For example, removing
vertical −150° leaves both reflection and window results usable but removes
Sound Power, SPDI and PIR. On this grid a complete valid Sound Power set
contains every required reflection angle. No computation substitutes a
different direction or guesses missing data.

### On Axis and Listening Window

Write q for squared pressure relative to the agreed reference, as above.
All averages below operate per frequency in q. Report 10 log10 of the
result. On Axis uses the shared forward direction. Listening Window (LW)
uses equal weights on that axis, horizontal ±10°, ±20°, ±30° and vertical
±10°. Section 5.2 specifies power averaging for composites. For eight unit
pressures and one magnitude of ten, the mean square is 12, yielding
10.7918 dB. Averaging pressure magnitudes gives 6.0206 dB and averaging
dB gives 2.2222 dB.

### Early Reflections

Use the five first-bounce sets from section 5.2.

| Group | Plane | Angles in degrees |
|---|---|---|
| Floor | Vertical | −20, −30, −40 |
| Ceiling | Vertical | +40, +50, +60 |
| Front | Horizontal | 0, ±10, ±20, ±30 |
| Side | Horizontal | ±40, ±50, ±60, ±70, ±80 |
| Rear | Horizontal | ±90, 180 |

Appendix F describes an average of five averages. Combined with the power
rule this supports q_ER = sum_g(mean_g(q)) / 5. For disjoint groups the
implementation uses the equivalent normalized directional weights 1/(5 n_g)
where n_g is group size. The standard gives no separate numerical vector
of group weights. Equal group influence is our reading of that structure.
No independent basis for another unequal group vector was identified.

Pooling all 26 directions would give the sides 10/26 and the floor 3/26
of the result. For constant group energies 1, 2, 3, 4 and 5 in table order,
the selected result is 3 (4.7712 dB). Pooling gives 85/26 (5.1445 dB).
The wider 19-point horizontal rear diagnostic would change the sampled
region too. KLIPPEL lists that wider set under rear bounce, whereas both
section 5.2 and Appendix F separate it from the three first-bounce points.
The implementation follows revision A here.

### Sound Power

Use the two complete 10° orbits, keeping both signs off axis and counting
each shared axis once. The result is a normalized spatial pressure level.
For each direction apply the Table 7 factor once to q, then divide the sum
by the actual sum of factors. Section 5.2 describes RMS and Appendix C
associates weights with areas. An area multiplies energy linearly, as in
KLIPPEL's weighted equation. Squaring the area factors would distort the
angular distribution.

The following geometric reconstruction is an independent way to recover
the coefficients. It is not a derivation prescribed in the standard.
A [square pyramid](https://astro.tobias-westmeier.de/tools_spherical.php)
of half-angle t subtends 4 asin(sin² t) steradians. Divide by four for
one quadrant and by 4π for a fraction of the sphere. In radians define

```text
F(t) = asin(sin² t)/(4π)             for 0 ≤ t ≤ π/2
F(t) = 1/4 − F(π−t)                 for π/2 < t ≤ π
w(a) = F(a+δ) − F(max(0, a−δ))     with δ = 5° in radians
```

Here a is angular distance to the nearer shared axis, folded into 0°–90°.
Both planes and signs use the same function. The equatorial cell straddles
90°. Every reconstructed factor differs from its printed value by less
than 5.1 × 10⁻¹⁰. Rounding to nine decimal places matches all folded
positions except 10°, where the printed factor is one final unit higher.
The implementation applies this explicit publication correction.

With one table entry per distinct direction the exact geometric sum is
1 − 6 F(5°), about 0.9963730833. The printed factors sum to 0.996373088.
The departure from unity is mainly about the two end cells. Four quadrant
shares per axis would close the unrounded geometry but would change the
published per-direction influence. Section 5.2 specifies 70 observations
and gives no endpoint multiplier. Retain the single published factor per
axis and normalize explicitly. A direct comparison with Table 7 checked
all 70 assignments. Automated tests use a separate tangent/atan expression,
point probes and the published sum.

A unit dipole with pressure proportional to cos θ gives a discrete mean
square of 0.36174919435. The continuous spherical mean is the integral of
u²/2 over −1 to 1, or 1/3. The difference reflects spatial sampling and
weighting. The independently reconstructed discrete reference agrees to
within 5 × 10⁻⁹ in mean square.

### Indices and room estimate

SPDI = LW − Sound Power and ERDI = LW − Early Reflections in dB. Keep
the input references for traceability. The indices describe ratios.
Subtract the respective peak levels and the log-energy corrections
separately so huge common offsets do not erase finite differences.
A zero numerator alone gives −∞, a zero denominator alone gives +∞
and two zeros give NaN at that bin. An unrepresentable finite difference
makes the index unavailable with a reason.

Section 13 gives q_PIR = 0.12 q_LW + 0.44 q_ER + 0.44 q_SP. Use the same
stable log-domain reduction as for directions. This is a generalized room
estimate with no specific geometry, placement or room modes. Isotropic
input reproduces the original non-silent levels and zero indices.
An asymmetric test with unit background and energies 9 at vertical +10°
and 4 at horizontal −60° gives LW energy 17/9, ER energy 1.06 and
PIR 0.69610346 dB.

## Angular interpolation (7.1.3-A)

[Angular queries](../src/loudspeakerstudio/simulation/angular.py) operate on
one radiator or one complete system at a time. See the [angular regression
cases](../tests/test_angular.py). This is an engineering approximation for
supported intervals. It cannot certify measured coverage or compliance.

### Contract and support

Wrap original, frequency-aligned spectra in `Observation` and call
`interpolate(observations, requested, max_gap_deg=...)`. Results follow
request order. Query each target directly, including fine display angles
and the 10° metric grid. The API rejects generated spectra as new supports.
Keep originals and request the intended grid again to change resolution.
Different drivers may use different angular grids.

Supply a positive maximum supported spacing below 180° for the dataset
and band. This is a caller constraint, not a measured error bound. An
antipodal pair cannot define a unique short interval. Choose a smaller
limit where radiation or phase varies rapidly. Reject intervals exceeding
the limit. Even a small gap can hide a notch or a complete phase turn.

A physical key match returns the original spectrum by identity. Duplicate
physical keys require explicit resolution first. Sort each plane on the
signed principal interval, bracketing each target locally. Shared axial
observations anchor either plane. A measured rear point anchors both ends
at ±180°. Without it the sweep stays open across that seam, even for
samples at 170° and 190°. There is no implicit circular closure, mirroring,
off-axis plane substitution, extrapolation or rear estimate.

A horizontal 0°–90° sweep in 15° steps provides 19 points on a requested
5° grid and ten on the Spinorama grid including forward. It supplies no
negative or rearward observations and cannot yield full Sound Power.
Use the same original data for both queries. The [sonogram](sonograms.md) reports
the origins of directional sums, estimates and gaps. Its display sampling
never enters the calculation of spatial metrics.

`AngularResult` retains requested direction, actual observations, signed
bracket, method, diagnostics, optional phase and spectrum. Each generated
spectrum retains both original supports so spatial averaging can inspect
underlying engine evidence. No imported data changes. Incompatible
amplitude references, conflicting engine evidence or differing frequency
grids make the interval unavailable. Use existing common coverage and
frequency alignment upstream. Timing disagreement leaves levels usable.
No angular calculation changes the frequency grid or performs frequency
interpolation.

### Local model and phase conditions

For a target x inside [a,b], let t=(x−a)/(b−a). Interpolate RMS magnitude
M=(1−t)M_a+t M_b. This bounded estimate supports irregular spacing,
true zeros and signed angles. Compute the equivalent dB level with shifted
log-add-exp, using both angular distances directly and a factor 20/ln(10).
An exact zero at both supports stays at −∞ dB. A single zero contributes
zero amplitude with its original weight. Missing data never denotes zero.
Converting a valid extreme dB result to an unrepresentable complex pressure
raises a range error. This calculation differs from averaging energy
across distinct directions.

- For angularly continuous, jointly unwrapped phase supplied by the
  caller, use φ=(1−t)φ_a+t φ_b independently per frequency. Unwrapping
  along frequency alone does not align turn counts across directions.
  Preserve the caller's time origin. For a pure delay φ=−360 f τ in
  degrees, this implies a locally linear delay. No delay is estimated,
  removed or added. Binary64 cannot resolve arbitrary turn counts.
- With wrapped phases, require explicit `assume_shortest_arc=True` and
  matching timing groups. Reduce differences modulo 360° to the short
  signed arc. A 180° tie gives unavailable phase in that bin. Hidden
  turns cannot be detected from endpoint phases. Only opt in if true
  changes are below 180° throughout the band. Even a pure delay needs
  |Δτ| < 1/(2f) for this inference. Engine sums supply principal phases.
- Missing phase, unknown or mixed angular conventions, or missing or
  different timing evidence yield a magnitude estimate only. A silent
  endpoint has undefined phase. Supply finite phase arrays for input
  spectra with phase, the code discards phase at silent bins. Generated
  undefined phases are NaN. Exact zero pressure can still be represented
  as complex zero. No minimum-phase reconstruction is used.

A spectrum supports magnitude display. Only a **whole system** spectrum
may enter spatial means or Spinorama. For individual drivers use complex
values and verify complete timing, calibration and excitation evidence
across drivers before summing. The caller must track which sweep represents
a driver. The numerical types cannot determine that fact from amplitudes.
`timing` on a result is absent if a non-silent bin lacks phase. Keep the
angular result alongside the spectrum for method and phase diagnostics.

### Candidate comparison

All local two-point candidates can preserve knots and support irregular
intervals at linear cost in frequency bins. All can miss unresolved lobes.
Cartesian interpolation is linear in complex pressure and commutes with
fixed electrical gains and summation on identical brackets. It can track
a signed zero but joins phase rotations by a chord, reducing amplitude
even for a constant-magnitude delayed source. Polar interpolation avoids
that chord but requires reliable phase branches. Linear dB interpolation
is attractive on smooth exponential slopes. It is undefined across true
zero amplitude without a separate policy and tends to spread deep notches.
Use linear magnitude throughout for explicit zero behavior and exact
linear-amplitude ramps. No automatic method switching is performed.

Known-delay alignment can remove rapid phase motion, interpolate residuals
and restore a physically supplied target delay. The experiment below uses
the exact analytical delay as an ideal reference. It is unavailable from
general sparse measurements. The [DAGA time alignment study](https://pub.dega-akustik.de/DAGA_2023/data/articles/000100.pdf)
concerns HRTFs and motivates comparison only. [Spherical harmonic source
interpolation](https://wydawnictwo.pan.pl/index.php/aa/article/view/17684)
uses a global expansion. Two great circles do not determine general
off-plane modes. A fit would require sampling, order and conditioning
decisions, can smooth measured nulls, and costs a basis solve plus
evaluation. It is outside this local method.

### Analytical validation on ARM64

Run `pytest -s tests/test_angular.py` in the project environment for the
comparison output. The [baffled piston far-field model](https://www.comsol.com/model/download/1340691/models.aco.baffled_piston_radiation.pdf#page=3)
uses 2 J₁(x)/x with unit axial limit. Synthetic test parameters are
x=0.00035 f sin θ and an added relative delay 0.0006 sin θ seconds.
Use 250, 1000, 4000 and 8000 Hz and integer angles −90° through +90°
excluding measured knots. The first lobe has no phase null. Phase error
is the principal angle of estimate divided by truth. Normalized error is
the complex error vector norm divided by the truth norm across all samples.

| 15° candidate | RMS dB | Max abs dB | RMS phase ° | Normalized error |
|---|---:|---:|---:|---:|
| Cartesian | 3.9490 | 28.7998 | 53.57 | 0.60687 |
| Linear magnitude, jointly unwrapped | 0.0568 | 0.2344 | 4.45 | 0.04936 |
| Log magnitude, jointly unwrapped | 0.0508 | 0.2221 | 4.45 | 0.04928 |
| Linear magnitude, exact delay | 0.0568 | 0.2344 | 0.00 | 0.00396 |
| Linear magnitude, shortest arc | 0.0568 | 0.2344 | 53.80 | 0.69365 |

| Linear magnitude, unwrapped | RMS dB | Max abs dB | RMS phase ° | Normalized error |
|---|---:|---:|---:|---:|
| 5° | 0.0069 | 0.0258 | 0.53 | 0.00592 |
| 10° | 0.0258 | 0.1063 | 2.01 | 0.02233 |
| 15° | 0.0568 | 0.2344 | 4.45 | 0.04936 |
| 30° | 0.2159 | 0.8478 | 17.40 | 0.19254 |
| Irregular | 0.0916 | 0.4160 | 8.01 | 0.09287 |

Irregular knots are −90, −73, −50, −34, −10, 0, 9, 25, 48, 57, 79 and
90 degrees. Against direct analytical evaluation of the same interpolation
rule, complex absolute error must stay within 2 × 10⁻¹⁴ for these unit-scale
fixtures. The larger errors above are approximation errors. For the
frequency-independent dipole magnitude |cos θ|, measuring the 90° null
splits the smooth lobes. The linear remainder is bounded by h²/8 for
spacing h in radians. A missed null has no such cross-lobe guarantee.

For a separate complete sphere use pressure magnitude
1 + 0.55 cos θ + b sin θ + 0.2 cos(3θ) f/8000 with b=0.18 horizontal and
−0.13 vertical. Compare directly evaluated 10° reference curves with
those from reduced sweeps. Maximum absolute differences in dB over the
four frequencies follow. Both 5° and 10° contain all evaluation points.

| Input | Axis | LW | ER | SP | SPDI | ERDI | PIR |
|---|---:|---:|---:|---:|---:|---:|---:|
| 5° or 10° | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 15° | 0 | 0.05111 | 0.01173 | 0.00481 | 0.04660 | 0.04473 | 0.01525 |
| 30° | 0 | 0.19466 | 0.04653 | 0.01901 | 0.17846 | 0.17164 | 0.05672 |

The fixture regression bound of 0.5 dB applies only to this smooth pattern.
It provides no general accuracy guarantee for real loudspeakers.

### Coherent simulation and cost

Prefer separate driver interpolation before applying the existing
electrical transfers, polarity and coherent sum when driver grids differ.
Analytical two- and three-source checks use distinct brackets, relative
delays, complex crossover gains and inversion. Interpolating a summed
system in polar coordinates generally fails to commute with that operation.
Two inverted sources with opposite path variations cancel exactly at the
center. Both endpoint magnitudes can be positive. Interpolating the
combined response then misses the null and a half-turn can make phase
unavailable. The magnitude-only route also misses the null. Neither
route can recover internal interference or enable crossover edits.
Avoid phase error metrics at cancellation.

Sorting costs O(N log N) and queries cost O(log N + F) per target for N
directions and F bins. On the MacBook Air, nine timed repetitions after
warm-up used 958 frequencies, 46 originals per driver at 15° and complete
two-plane queries including complex projection. Median elapsed milliseconds
during local testing were 14.1 / 20.9 for two / three drivers at 70 targets
and 28.0 / 43.2 at 142 targets (5°). These are isolated calculation times,
excluding electrical solving, coherent mixing, UI and plotting. Future
live processing could reuse unchanged raw driver estimates across crossover
edits when supports, references, frequency grids and phase policies remain
unchanged. No cache or worker was introduced.

## Independent plane symmetry (7.1.3-B)

For one specified dataset and plane, assume complex pressure
`p(f, −θ) = p(f, θ)` only where the opposite direction is missing.
The acoustic assumption applies in either direction. A real +120° sample
can supply −120°. Neither +60° nor +90° supplies a rear angle. Use
`Symmetry(horizontal=True)`, `Symmetry(vertical=True)`, both flags or
neither. Both default to false. Never infer them from geometry, driver
placement, filenames or gaps. In particular, vertical driver spacing
and crossover interference can produce strongly asymmetric radiation.

Use the existing physical keys. Full turns, signed zero, the shared
forward axis and the shared ±180° rear axis retain their identities.
Resolve duplicate acquisitions explicitly before processing, including
two recordings of 0°. Neither axis produces a copy. Both signs of any
measured pair survive unchanged even when they disagree. Such disagreement
casts doubt on the assumption elsewhere. No level or phase threshold
can establish validity for other angles or frequencies.

### Using the angular API

Call `apply_symmetry(originals, symmetry=policy, unavailable=failed)`
for a deterministic inventory in physical key order. For target angles,
query the originals directly. For example, given compatible system
observations and a justified 15° maximum spacing, use

```python
from loudspeakerstudio.simulation.angular import Symmetry, interpolate
from loudspeakerstudio.simulation.spinorama import SOUND_POWER_WEIGHTS, spinorama

policy = Symmetry(horizontal=True, vertical=True)
results = interpolate(
    originals,
    [d for d, _ in SOUND_POWER_WEIGHTS],
    max_gap_deg=15,
    symmetry=policy,
    unavailable=failed,
)
metrics = spinorama([r.spectrum for r in results if r.spectrum is not None])
```

Keep all results and the upstream causes of failed observations. Supply
their physical directions in `unavailable` so they block replacement
and adjacent interpolation (`unusable_original`). Omitting a failed
acquisition would make it indistinguishable from an unmeasured angle.
Duplicate keys raise an error. A copy retains the source reference,
calibration state, frequency grid, magnitude, phase and timing evidence.
Read-only buffers are shared. There is no conjugation, delay, polarity
change, normalization or phase reconstruction. Missing phase stays missing,
and a coherent null retains its zero pressure and undefined phase.
Combining responses still requires compatible grids, references and
engine evidence. Reflection cannot repair a conflict.

| Result | Evidence |
| --- | --- |
| Exact original | `method == "measured"` identifies the original input, which can itself be a calculated sum. Inspect its source. |
| Direct reflection | `method == "symmetry"`, target in `requested`, original in `observations` and `spectrum.reflected_from` |
| Local interpolation | Original observations, interpolation method and `interval_deg`, empty `symmetry_sources` |
| Both operations | Interpolation with nonempty `symmetry_sources` giving the original plane and angles reflected into the bracket |

Spatial contributions retain the two interpolation supports and any
underlying reflection links. The inventory records `shared_axis`,
`symmetry_disabled`, `opposite_measured`, `opposite_generated` or
`opposite_unusable` on originals. Inspect the requested result for
missing phase, unsupported coverage, excessive spacing and conflicts.
No processing step turns a generated spectrum into a new observation.

### Order and independent references

1. Reserve every original and failed direction. Return any exact original
   first. Use an exact reflection for a missing counterpart to avoid
   another interpolation.
2. At intermediate angles prefer adjacent originals within the allowed
   spacing, even when a reflected sample lies between them. Preserve
   incompatibility diagnostics on that interval.
3. Only for absent or too-wide brackets try adjacent supports including
   direct reflections. Never bridge a missing forward axis with a
   reflected pair. Retain the open rear seam, gap limit, linear pressure
   magnitude and phase rules of 7.1.3-A. No extrapolation is permitted.

The [symmetry tests](../tests/test_symmetry.py) compare three routes on
5° and 10° targets from 15° samples. For a synthetic symmetric field,
let a be the absolute angle in degrees and f the frequency in Hz.
The reference pressure is
`(1 − a f / 1440000) exp(−2πi f (0.0007 + a / 360000))`.
Reflecting samples before interpolation, evaluating the original side
then assigning that value to the opposite target, and interpolating a
separately sampled two-sided field agree within 2 × 10⁻¹⁴ absolute
complex pressure. This equivalence relies on the symmetric field and
matching support. It does not justify recursive processing.

For unit pressure at 0° and +15° but four units at −15°, the measured
bracket gives three at −10° (9.5424 dB). Reflecting the interpolated +10°
would give one (0 dB). An extra +6° observation can supply −6° directly
without displacing the measured bracket at −10°. In a two-driver vertical
test the system cancels at −15° and gives 0.4 Pa at +15°. Both survive.
Only the absent −30° receives the +30° sum of 0.2 + 0.2i Pa.

For isotropic and signed ideal dipole pressure (cos θ), 36 unique
originals including the rear axis plus 34 reflections reproduce all
seven curves of the full 70-direction references exactly. The dipole
checks include zero pressure at ±90° and the rear sign change.

### Practical coverage

Use 0° through +90° in 15° steps per plane with one shared 0° and a 15°
gap limit. H and V denote horizontal and vertical. Counts refer to unique
supported directions on the prescribed 70-point grid. Each case supplies
On Axis. Angles in the last two columns are missing, in degrees.

| Input and enabled planes | Supported | Missing LW | Missing Early Reflections |
| --- | ---: | --- | --- |
| Both sweeps, neither enabled | 19 | H −10 to −30, V −10 | H −10 to −90, floor, 180 |
| A. H sweep only, H enabled | 19 | V ±10 | Floor, ceiling, 180 |
| B. Both sweeps, H enabled | 28 | V −10 | Floor, 180 |
| C. Both sweeps, both enabled | 37 | None | 180 |
| D. C plus asymmetric V −15 and −30 | 37 | None | 180 |
| E. Irregular, both enabled | 7 | H ±30, V ±10 | H ±30, both side sets, floor, ceiling, 180 |

Floor and ceiling denote the complete groups above. In D the two added
pressures are 2 and 3 against unit background. LW is 10 log10(97/81) dB.
E uses H {0, −27, 12, 43, 90} and V {−17, 49}. Only 0 and H ±10, ±20,
±90 are supported on the metric grid.

C expands 13 originals to 25 directions. The forward 5° grid has 73
points (13 original, 12 reflected, 24 interpolated, 24 combined).
The 10° queries use the originals directly and yield 37 points (7, 6,
12, 12 respectively). Neither grid increases measurement resolution.
Every row lacks at least H and V ±100° through ±170° at 10° steps and
the rear axis. Sound Power therefore lacks 51, 51, 42, 33, 33 and 63
directions respectively. SPDI requires LW and Sound Power, ERDI needs
LW and Early Reflections, and PIR needs all three. No incomplete group
is renormalized. These exercises establish no formal CTA-2034-A compliance.

### Integration order for 7.1.4

Scope each call to one driver, one filtered driver or one complete
system. A symmetric sum can contain asymmetric sources. Individual
symmetries alone cannot establish system symmetry under arbitrary
placement. Never propagate a system choice to individual drivers,
swap drivers or reconstruct acoustic centers.

The [application pipeline](live-spatial.md#calculation-order) aligns
frequency first. With explicit angular phase evidence it interpolates
individual driver magnitudes and phases, applies each electrical transfer,
gain, time offset and polarity and sums complex pressures. With ordinary
imports it sums exact directions and can interpolate complete system
magnitudes for spatial energy. The two paths can disagree at interference
nulls. A partial driver set at a recorded target blocks a system estimate
unless a justified driver bracket supplies every missing contribution.
The system option reflects only complete sums. An independent
[driver policy](live-spatial.md#driver-symmetry) may provide missing
horizontal supports before summation. It never asserts symmetry of
the sum. Preserve measured asymmetry and reserve failed originals.
Evaluate energy last.

### Local processing costs

Intel iMac, macOS 15.5, Python 3.13.3, 958 logarithmically spaced bins
from 20 Hz to 20 kHz with unwrapped phase. Both flags were enabled.
Five warm-ups preceded 51 timed calls. Separate `tracemalloc` runs measured
retained and peak additional allocations in KiB, excluding input creation.
Complex projection rows retain the resulting complex arrays. No solving,
metric calculation, plotting or application overhead is included.

| Operation | Median ms | P95 ms | Retained / peak KiB |
| --- | ---: | ---: | ---: |
| H only, 7 to 13 | 0.165 | 0.285 | 7.9 / 9.7 |
| Both sweeps, 13 to 25 | 0.344 | 0.469 | 14.0 / 16.9 |
| Complete, 70 unchanged | 0.460 | 0.618 | 31.6 / 40.8 |
| Irregular mixed signs, 21 to 35 | 0.375 | 0.482 | 18.3 / 22.0 |
| Irregular, 70 queries | 4.903 | 5.909 | 612.5 / 644.7 |
| Both sweeps, 70 queries | 4.808 | 5.641 | 565.7 / 596.1 |
| Including complex projection | 10.393 | 11.544 | 572.6 / 1228.9 |
| Both sweeps, 142 queries | 8.341 | 9.635 | 1120.8 / 1150.3 |
| Including complex projection | 19.741 | 22.300 | 1121.1 / 2327.2 |

## Practical Spinorama with incomplete angular coverage

Phase 7.2.2-B implements [six restricted definitions](../src/loudspeakerstudio/simulation/partial.py)
based on the approved Phase 7.2.2-A holdout study. They describe a
particular measured or explicitly supported domain. They have no
CTA-2034-A completeness claim. Compare designs on the **same domain**,
with the same symmetry, band, reference and method.

### Direction selection

Use the coherently summed system pressure at each direction. For a sweep,
evaluate the existing 10° targets directly from original brackets. The
desktop interpolates system magnitude with a maximum gap of 15°. The
optional independent plane symmetries can fill missing support. Actual
measurements win. No extrapolation or cross-plane substitution is allowed.
Count the shared axis once. A failed or duplicate target still occupies
its slot when choosing a template and cannot supply valid energy. Reject
incompatible references or frequency grids. Evaluate both index inputs
together on a [permitted common band](live-spatial.md).

Here H and V denote horizontal and vertical, s is either sign, and ranges
use 10° steps inclusive. Test each definition on its own target set.
Extra observations outside that definition cannot repair it. Off-grid
observations can support interpolation but have no independent grid
weight. Use only these templates, never an arbitrary dropout mask.

- **Listening Window (Partial)** uses the exact intersection with the
  nine regular window positions. Accept 0° and H s10…s30 (four), both
  horizontal sides and 0° (seven), or the four plus V s10 on the same
  side (five, the two-plane one-sided study case or its sign reversal).
  A lone axis, a gap or an additional unmatched window position fails.
  Nine valid positions give the regular window instead.
- **Available-Angle DI** requires the original valid
  [AAEA](rear-energy.md) and its matching window. For 0° and H s10…s90,
  signed H through ±90°, or 0° and both planes s10…s90, require exactly
  that weighted sector and the four-, seven- or five-point window
  respectively. With all 37 front targets use the full nine-point window.
  In this last case retain **all** additional supported rear weights in
  AAEA, including a measured 180° if present. Inspect the actual subset
  before comparing. Full Sound Power retires this index in favor of SPDI.
  AAEA itself retains its broader eligibility and normalization.
- **Horizontal Reflections (Partial)** requires 0° and H s10…s90 or
  both complete horizontal sides through ±90°. The front group contains
  0° and 10…30 on the supported side(s), side contains 40…80 and rear
  contains the corresponding 90° boundary or boundaries plus the shared
  180° if present. A failed 180° cannot be treated as absent. With H+
  alone the rear term is just +90°. It conveys no knowledge of radiation
  behind the speaker. Exclude floor and ceiling entirely.
- **Horizontal Reflections DI (Partial)** always uses that horizontal
  front group as its window, even if a separately displayed window
  includes vertical angles. Its denominator is the horizontal result.
- **Early Reflections (Partial Rear)** requires all 25 regular reflection
  positions other than the absent 180° (26 in the full definition).
  Use the bilateral front and side groups above, rear H ±90°, floor
  V −20, −30, −40° and ceiling V +40, +50, +60°. A rejected 180° or
  any other gap fails. Other rear angles do not substitute for 180°.
- **ERDI (Partial Rear)** requires the complete nine-point window and
  the five-group partial rear result. V ±10° are needed for the index
  even though they are outside the reflection groups.

### Energy and precedence

At each frequency let qᵢ = 10^(Lᵢ/10) in a common reference. For a group
or window use Q(g) = Σ qᵢ / n_g. For reflections use Q = Σ Q(g) / G
with G = 3 or 5. Thus each direction has weight 1/(G n_g). A single flat
directional mean would overweight larger groups. The level is
10 log₁₀ Q. Each index is its stated window level minus its averaging
level in dB. The available-angle denominator uses Σ wᵢ qᵢ / Σ wᵢ with
the unchanged supported Table 7 weights. The implementation uses stable
logarithmic sums. Reuse the correction before adding the peak to preserve
small differences under extreme common offsets. Silence is −∞ dB,
one-sided zero ratios give signed infinity and 0/0 is undefined.

Resolve window, reflection and power availability independently. For
reflections prefer regular ER, then five groups missing only 180°, then
the three horizontal groups. Retire the corresponding lower-priority
indices as well. A missing window can still block the selected index.
Regular ER and ERDI can return with 180° before Sound Power returns.
[E90-v1](rear-energy.md) remains an independent, explicitly enabled
estimate on its original eligible front domain. It may coexist with
partial results. No partial result or estimate feeds a regular curve or
PIR. Keep H_hold, H_decay, vertical proxies and estimated PIR outside
production pending further research.

### Evidence and limits

The archive `LoudspeakerStudio-Research-7.2.2-A-20261217` is separate
from the repository. See its REPORT.md, study.py, coverage.csv,
domain.csv, holdout tables and curves.npz. The production replay used
the five original 5° orbit datasets and the archived gate, bands and 121
frequencies from 500 Hz to 16 kHz. Independently reduce each orbit to
10° and 15° in A (H+), B (mirrored H+), C (signed H), D (positive H/V),
Dm (both mirrored), E (signed H/V), F (E plus H ±120°), F180 (E plus
180°) and G (complete orbits). Check availability as well as values.
The archive uses linear energy arithmetic, production uses centered log
reductions. Maximum absolute differences in dB are roundoff.

| Result | Matching curves | Maximum absolute difference |
| --- | ---: | ---: |
| Listening Window (Partial) | 40 | 7.11e-15 |
| Available-Angle DI | 80 | 1.03e-14 |
| Horizontal Reflections (Partial) | 40 | 7.11e-15 |
| Horizontal Reflections DI (Partial) | 40 | 4.45e-15 |
| Early Reflections (Partial Rear) | 30 | 7.11e-15 |
| ERDI (Partial Rear) | 30 | 7.33e-15 |

These 31,460 samples check reproduction of the restricted definitions.
The archive control also checked 250 existing curves within 1.78e-14 dB.
A separate comparison against 3ea7f04 used the same 12 serialized
one- to four-way projects and 60 seeded extreme front/full inputs.
All 756 prior output arrays (177,768 values) matched byte for byte.
[Independent regressions](../tests/test_partial.py) use analytical and
linear-energy references without the external data.

Seven H+ measurements at 15° give four exact and six interpolated grid
directions, covering 13.53% of the prescribed power weight. In the five
systems, 15° versus native 10° on that same sector gave pooled mean
absolute differences of 0.055 dB for the window, 0.039 for horizontal
reflections, 0.047 for AAEA, 0.058 for its index and 0.025 for the
horizontal index. AAEA versus full Sound Power instead differed by
2.067 dB. Identical front data can hide very different rear radiation.
Sparse measurements can miss narrow nulls. Even the ±90° approximation
to the rear group alone missed by up to 33.377 dB in case E. These are
study observations, with analytical evidence only below 500 Hz. They
give no general accuracy bound or confidence probability.

The preliminary visual AAEA match with VituixCAD still needs numerical
exports in [Phase 4.4](simulation-workspace.md#phase-44--deferred-validation).
Vary angular spacing and angular coverage independently and together. Match source data, coverage, sign convention, calibration,
frequency bins, interpolation, mirroring, normalization, weights, room
options and DI reference. Compare raw differences and constant offsets
separately, then repeat with asymmetric controls.

## Approved roadmap

This section records the spatial analysis milestones and their scientific
constraints. The [product roadmap](product-vision.md) governs sequencing.

1. **7.1.1** implements the spatial primitives above.
2. **7.1.2** implements the seven independent Spinorama calculations.
3. **7.1.3-A** implements supported angular interpolation. **7.1.3-B**
   is complete and approved for independent horizontal and vertical
   symmetry. **7.1.3-C.1** investigated incomplete rear coverage.
   **7.1.3-C.2** is complete and approved with a [separate subset average and optional E90](rear-energy.md).
   **7.1.3-D – Result Quality and Provenance** is complete and approved.
   The [quality report](result-quality.md) identifies the actual support
   of each curve.
   Together these phases must support practical 0°, 15°, 30°, 45°, 60°, 75°, 90°
   measurements without demanding a complete standard set for useful
   analysis. Support arbitrary signed regular and irregular sweeps in both
   planes. Default internal resolution is 5°. Evaluate prescribed positions
   with the original 10° procedure and weights. Preserve exact measurements.
   Validate angular interpolation of amplitude and phase, including wrapped
   phase, artificial cancellation and effects on coherent driver summation.
   Reuse this work for sonograms.
4. **7.1.4-A** is complete and approved for [live spatial requests](live-spatial.md).
   **7.1.4-B** persists system assumptions locally across all designs.
   **7.1.4-C** adds [background calculation](live-spatial.md#desktop-analysis)
   and separate Directivity filters. Compare the [angular methods on measured data](live-spatial.md#evidence-required-before-adding-interpolation-controls)
   before considering further controls. The conservative system interpolation
   policy remains the desktop default.
5. **7.2** displays the seven regular results independently, two eligible
   E90 estimates and selectable AAEA in [Spinorama](simulation-workspace.md#spatial-analysis).
   **7.2.1** shows supported AAEA by default, keeps an independent internal
   DI scale and clarifies coverage and display controls. The owner approved
   the combined desktop implementation after native visual inspection.
   **7.2.2-A** evaluated incomplete measurements. **7.2.2-B** adds
   [restricted metrics](#practical-spinorama-with-incomplete-angular-coverage).
   **7.3-A** enables [independent diagram selection](simulation-workspace.md#workspace-layout)
   in all six positions. Performance Optimization A.1 revises
   [index presentation](simulation-workspace.md#spinorama-index-display)
   and AAEA styling without changing the scientific definitions.
   Future [Low Frequency Extension](enclosure.md#signal-path-and-validation)
   must preserve coverage, provenance and E90 limits. A simulated on-axis
   extension alone supplies no angular evidence.
   In the [approved sequence](product-vision.md#approved-sequence),
   **7.3-B** added separate Horizontal Sonogram and Vertical Sonogram
   diagrams. The owner [accepted the presentation](sonograms.md#native-acceptance)
   on Apple Silicon. **7.3.1** adds selectable
   [conventional Group Delay](#delay-validation-in-phase-731).
6. **7.4-B** consolidates the [diagram headers](diagram-headers.md).
   **7.4-C** provides [eight layouts and maximization](diagram-layouts.md).
   **7.4-D** adds splitters and persistence. **7.4-E** adds
   [adaptive rendering](adaptive-sonograms.md). Retain the 7.3-A.1
   [common logarithmic frequency axes](product-requirements.md#frequency-axes-in-phase-73-a1)
   and [independent SPL and frequency synchronization](product-requirements.md#synchronization).
   Carry angular provenance through the diagram phases. Retain the Curves
   selector and sign filters and coordinate [context menu grouping](ui-design-guidelines.md#planned-context-menu-consistency)
   across diagrams and schematic editing starting in 7.3-A.2.
   Coordinate label density across equivalent frequency ranges using
   the narrowest applicable visible plot area.
   Replace redundant success messages with [contextual diagnostics](product-requirements.md#simulation-diagnostics-in-phase-74).

Phase 7.5-B delivered [graphics export and bills of materials](export.md).
See the [product roadmap and backlog](product-vision.md) for scheduling,
including future [schematic annotations and specifications](product-requirements.md#future-inductor-labels-and-component-specifications).

Future symmetry controls must be independent per plane. Measured values
on either side take priority. Never infer vertical symmetry or substitute
one plane for another. Interpolation between samples gives no evidence
for the unmeasured rear hemisphere. Keep the workflow practical for
crossover development with ordinary relative 0° to 90° measurements
in 15° steps. Require no additional measurement procedure, calibration
or enclosure dimensions. Document the assumptions,
frequency dependence and limits for low-frequency radiation, dipoles
and other radiation patterns. Defer advanced diffraction-based estimation
using enclosure geometry to separate research. Never silently assume
silence, forward equivalence or front-to-back mirroring. Never report a
renormalized front-only mean as complete Sound Power.

Expose measured, interpolated, symmetry-derived and otherwise estimated
support to the application, including combinations. Preserve incomplete,
unavailable and invalid outcomes when evidence is insufficient. Prefer
sensible defaults and unobtrusive quality indications over repeated prompts.
Estimates cannot be reported as measured or standards-compliant.

### Delay validation in Phase 7.3.1

See [methods, evidence and limits](group-delay.md).
Derive system Group Delay from the continuous phase of the coherently
summed complex acoustic response. Never average driver delays. Evaluate
individual drivers only where their phase and timing support it. Keep
the current discontinuity-aware wrapped Acoustic Phase display separate.

- Independently validate phase unwrapping and differentiation against
  known delays. Vary frequency spacing, grid density and band edges.
  Check stability near cancellation, undefined phase and gaps. Do not
  bridge unsupported intervals or discard scientifically valid negatives.
- Check measurement time references and propagation delays explicitly.
  Require scientific justification for smoothing, clipping or time
  corrections. Keep the [Phase 4.4 screenshot comparison](simulation-workspace.md#phase-44--deferred-validation)
  open until references, conventions and crossover settings are matched.
- Maintain separate scientific validation of minimum-phase reconstruction
  and excess delay. Their finite-band limitations and availability play
  no role in the conventional diagram. Both analysis features are deferred.

From 7.3-A.1, shared frequency transforms and optional synchronized navigation
must preserve scientific coverage, references, normalization and results.
Only compatible acoustic level axes can share level limits. Delay can
participate in frequency navigation independently.
