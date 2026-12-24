# Empirical coil resistance · DCR-2

Use this offline estimate for preliminary small-signal design. For a known
part enter its measured or specified DC resistance. The [editor](../user-guide/schematic-editor.md#coil-settings)
evaluates the [model](../../src/loudspeakerstudio/simulation/coil_resistance.py)
only on creation, linked edits and explicit relinking. The
[solver](network-solver.md#inductor-series-resistance) consumes the stored ohms.

## Physical constraints

For circular copper wire of bare diameter d and length ℓ, R = ρℓ/(πd²/4).
Temperature, terminals, packing fraction, wire insulation and winding
dimensions matter. Published family dimensions alone do not determine R.
For an air winding, [Wheeler's multilayer approximation](https://www.pe2bz.philpem.me.uk/Power/-%20-%20Power-Design%20-%20-/HighVoltage/wheeler.htm)
gives L in µH approximately 0.8 r²N²/(6r + 9l + 10t) for mean radius r,
axial length l and radial depth t in inches, N turns. Use the scaling
only. Similar shapes of size s give L proportional to sN². At fixed fill,
N scales as (s/d)² and ℓ as sN. Eliminating s gives R proportional to
L^0.6 d^−1.6. For fixed wire length the diameter exponent would be −2.
Only the 0.71 mm air observations were normalized by (0.71/0.70)^1.6.
For 27 common development nominal values the median absolute log difference
times 100 was 6.45 without correction, 5.90 with this scaling and 5.82 at
fixed length. This small difference cannot identify the actual geometry.
No comparable 1.41 mm series was verified.

For a fixed core at low excitation, L = A_L N². A_L depends on effective
permeability, gap, magnetic path and area. Constant mean turn length suggests
R proportional to √L. Linear growth of mean turn length with turn count
adds a term proportional to L. See [magnetics notes](https://web.eecs.utk.edu/~dcostine/ECE482/materials/magnetics/Inductor.pdf).
Each construction and gauge has its own fit. Permeability changes, core
loss, saturation and AC winding resistance are outside this model.

## Calibration

Let x be inductance in H multiplied by 1000. R in Ω is a x^b + c + d x.
Use the full precision coefficients in the implementation. All terms are
nonnegative, a and b are positive. Each curve is continuous and strictly
increasing on its inclusive reference interval. Coefficients and bounds
are unchanged from DCR-1. The series counts below describe that interval.

Within these intervals DCR-2, like DCR-1, rounds the final estimate once to 0.01 Ω with decimal half-up
rounding (0.125 Ω becomes 0.13 Ω). The resulting nondecreasing steps
are intentional. This is the only value used for simulation, display,
storage and export. The rounding contribution is at most 0.005 Ω.
Manual entries and previously stored values bypass this step.

| Type / mm | mH | a | b | c | d | E6 / E12 / E24 |
| --- | --- | --- | --- | --- | --- | --- |
| Air 0.7 | 0.022–35 | 0.9148714952 | 0.6 | 0 | 0 | 20 / 39 / 77 |
| Air 1.0 | 0.016–34 | 0.4941852144 | 0.59997142 | 0.01121840648 | 0 | 20 / 40 / 80 |
| Air 1.4 | 0.025–22 | 0.2993941544 | 0.6 | 0 | 0 | 18 / 36 / 71 |
| I 0.7 | 0.14–27 | 0.4024672388 | 0.5755956264 | 0 | 0 | 14 / 28 / 55 |
| I 1.0 | 0.14–15 | 0.2429039115 | 0.5647752013 | 0 | 0 | 13 / 25 / 49 |
| I 1.4 | 0.3–4.1 | 0.1399251217 | 0.5 | 0 | 0 | 7 / 14 / 28 |
| H 0.7 | 0.7–39 | 0.3162195334 | 0.5713302748 | 0 | 0 | 10 / 21 / 42 |
| H 1.0 | 0.33–35 | 0.1695821508 | 0.5812176403 | 0 | 0 | 13 / 25 / 49 |
| H 1.4 | 0.22–25 | 0.09277582169 | 0.5 | 0 | 0.009044958811 | 13 / 25 / 50 |

The observed L positions determine support. Split at adjacent ratios
above two and use the largest connected group by nominal count. This
one-octave rule limits bridging sparse gaps. It gives no accuracy
guarantee at the ends. Five isolated observations remained in the study,
including the fit when assigned to training. Exterior errors reached
37% and the data did not support extending the domains to 0.01–100 mH.

[Source families and historical references](../development/coil-references.md)
identify the constructions. Deduplicate by manufacturer and article.
1,255 Jantzen articles plus 81 comparable Mundorf air coils yielded
1,336 observations. Mundorf VS sheet cores and H ferrite constructions
were excluded from fitting. On 50 in-range alternative cores, median
errors by series reached 25–44%. The six core fits describe one
manufacturer's powder-core constructions. Cross-manufacturer accuracy
for those fits is unknown. Quint resells Jantzen and provided 23 retail
checks only. Intertechnik served as a plausibility check only. No
catalogue, external data file or online service is needed to evaluate R.

Within each series reserve every fifth distinct sorted L from the third,
excluding the last, across all makers and geometries. Use the remaining
1,066 articles for selection and fitting. Collapse variants to a median
per maker and L. In regression give makers equal total weight and each
of their nominal values equal initial weight. Robust log fits use a
Huber transition at 0.10. Nonnegative hybrid fits use relative residuals
with the same threshold.

Compare nearest nominal arithmetic mean, median and robust log center,
linear and log-log interpolation, power, power plus offset, continuous
two-slope log fit, isotonic log PCHIP, fixed power and two-term hybrid.
Use nearest endpoint for interpolation beyond a fold's support.
Average two five-fold errors, interleaved by L and contiguous blocks,
each 100 times the article mean absolute log ratio. Start with the better
of free and fixed exponent. Require a relative improvement above 5% for
a hybrid, then offset or broken power with positive slopes. Keep
interpolators as baselines. Local log regression and a three-segment
challenge did not justify changing the locked selection. No refit on
the held-out observations.

## Extrapolation beyond the reference intervals

DCR-2 separates numerical availability from calibration. The ranges above
remain the only reference intervals. Outside them use the same increasing
power laws, with two exceptions derived from the existing winding model.
No new catalogue observations or fitted coefficients enter the calculation.

* **Air Core 1.0 mm below 0.016 mH.** At 0.001 mH the additive intercept
  would give 0.01905 Ω, above the 0.7 mm estimate of 0.01450 Ω. Use
  R(x₀)(x/x₀)^b below x₀ = 0.016 mH. This preserves the fitted value at
  the join and scales the whole winding towards zero. The slope changes
  at this join. Terminal resistance is unknown.
* **H-Core 1.4 mm above 25 mH.** Direct continuation of the linear term
  gives 11.98 Ω at 1000 mH, above 9.40 Ω for 1.0 mm. With turns proportional
  to u = √x, continue the tangent of a u + d u² at u₀ = √25, giving
  R(25) + (a + 2 d u₀)(u − u₀). This assumes constant marginal wire length
  per additional turn beyond the reference. It preserves value and slope,
  remains increasing and gives 5.57 Ω at 1000 mH. These comparisons
  motivate the extrapolation choices. They cannot establish accuracy
  for a real winding or a different core.

Round half up as before. If a positive estimate would round to zero,
use 0.01 Ω, the smallest positive automatic value. Its absolute rounding
error can approach 0.01 Ω and its relative error can be large. This is a
resolution policy, not a physical minimum. Manual zero stays zero.
When float spacing already exceeds a cent, retain the representable value.
At the upper float64 limit evaluate the power in henries with the unit
factor outside it to avoid overflow. Beyond realistic passive components
this checks arithmetic only. Existing tolerance endpoint and solver
limits continue to apply.

### DCR-2 examples

Inductance in mH across the columns, resistance in Ω. Plain values lie
inside the reference interval. *Italic values are extrapolations*.

| Type / mm | 0.01 | 0.1 | 0.47 | 1 | 2.2 | 4.7 | 10 | 22 | 47 | 100 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Air Core 0.7 | *0.06* | 0.23 | 0.58 | 0.91 | 1.47 | 2.32 | 3.64 | 5.85 | *9.22* | *14.50* |
| Air Core 1.0 | *0.04* | 0.14 | 0.33 | 0.51 | 0.80 | 1.26 | 1.98 | 3.17 | *4.99* | *7.84* |
| Air Core 1.4 | *0.02* | 0.08 | 0.19 | 0.30 | 0.48 | 0.76 | 1.19 | 1.91 | *3.02* | *4.75* |
| I-Core 0.7 | *0.03* | *0.11* | 0.26 | 0.40 | 0.63 | 0.98 | 1.51 | 2.38 | *3.69* | *5.70* |
| I-Core 1.0 | *0.02* | *0.07* | 0.16 | 0.24 | 0.38 | 0.58 | 0.89 | *1.39* | *2.14* | *3.27* |
| I-Core 1.4 | *0.01* | *0.04* | 0.10 | 0.14 | 0.21 | *0.30* | *0.44* | *0.66* | *0.96* | *1.40* |
| H-Core 0.7 | *0.02* | *0.08* | *0.21* | 0.32 | 0.50 | 0.77 | 1.18 | 1.85 | *2.85* | *4.39* |
| H-Core 1.0 | *0.01* | *0.04* | 0.11 | 0.17 | 0.27 | 0.42 | 0.65 | 1.02 | *1.59* | *2.46* |
| H-Core 1.4 | *0.01* | *0.03* | 0.07 | 0.10 | 0.16 | 0.24 | 0.38 | 0.63 | *1.03* | *1.61* |

A direct comparison with DCR-1 at 4,097 points per reference interval
gave 36,873 identical rounded estimates. The automated checks include
both adjacent floating-point values at the joins, 4,097 logarithmic
points from 0.001 to 1000 mH, all positive representable preferred steps
in E6, E12 and E24, and the positive float64 endpoints. All nine rounded
curves were finite, positive and nondecreasing. These numerical checks
do not expand the calibrated intervals. The error tables below apply
only to the original study.

## Validation

The calibration statistics and original circuit comparisons below
describe the continuous fit before final rounding. The original catalogue
extracts were removed after analysis. Errors are per held-out article. L counts are independent nominal
groups within a series. Repeated geometries or common manufacturers
can still correlate errors. Absolute relative errors use the reference
DCR in the denominator. Bias is the signed mean of estimate minus
reference. Percentiles use linear interpolation.

| Type / mm | L / parts | MAE Ω | RMS Ω | Median % | P90 % | P95 % | Max % | Max Ω | Bias Ω | Bias % |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Air 0.7 | 26 / 46 | 0.0900 | 0.1867 | 5.02 | 15.64 | 19.61 | 28.19 | 0.7724 | -0.0568 | -3.82 |
| Air 1.0 | 32 / 63 | 0.0264 | 0.0461 | 3.09 | 8.61 | 9.47 | 26.30 | 0.2799 | -0.0132 | -2.47 |
| Air 1.4 | 26 / 42 | 0.0158 | 0.0212 | 4.01 | 7.00 | 7.74 | 18.16 | 0.0618 | -0.0046 | -1.26 |
| I 0.7 | 15 / 19 | 0.0628 | 0.0819 | 8.22 | 15.35 | 15.62 | 15.87 | 0.1587 | -0.0128 | -2.19 |
| I 1.0 | 18 / 28 | 0.0367 | 0.0550 | 8.58 | 21.74 | 25.05 | 25.51 | 0.1828 | 0.0060 | 3.69 |
| I 1.4 | 6 / 7 | 0.0110 | 0.0120 | 5.35 | 10.07 | 10.25 | 10.43 | 0.0177 | 0.0022 | 1.84 |
| H 0.7 | 11 / 12 | 0.0584 | 0.0913 | 3.63 | 11.91 | 12.28 | 12.51 | 0.2686 | 0.0427 | 3.06 |
| H 1.0 | 18 / 36 | 0.0362 | 0.0523 | 4.32 | 14.37 | 18.55 | 23.03 | 0.1612 | -0.0122 | -1.60 |
| H 1.4 | 15 / 17 | 0.0133 | 0.0183 | 4.61 | 11.36 | 11.80 | 12.86 | 0.0464 | 0.0020 | 1.07 |

Five medians were below 5%. Absolute errors matter especially at low R.
At the same manufacturer and nominal, the largest variant spread was
83% relative to the smallest R. These are differences between catalogue
designs, not measured manufacturing scatter. Neither uncertainty is
the editable 3% inductance default. A tenfold perturbation of one central
training group moved frozen-family predictions by at most 0.60%.
Withholding each air manufacturer in turn within training support gave
median errors of 3.5–7.7%. Geometry holdouts, blocked folds and individual
retailer checks are sensitivity checks, separate from the locked test.

In the original DCR-1 study on 0.01–100 mH, E6/E12/E24 coverage went from
21/25/27 to 128/253/501 out of 225/441/873 combinations. All in-range
values including free entries are supported. [Regression tests](../../tests/test_coil_references.py)
check boundaries, preferred series, network results and project snapshots.
Independent 42-digit evaluation on a 4,097-point logarithmic sweep per
series agreed within 5 × 10^−16 relative error inside support before
rounding. A separate 42-digit comparison of the final rounded outputs
matched at all 36,873 in-range points across the nine curves.

## Circuit relevance

For series R before a resistive load Z at low frequency the level change
is 20 log10((Z + R_reference)/(Z + R_estimate)). Across series the 95th
percentile at 2 Ω reached 0.61 dB. A separate 1 mm air-wire case compared
published L100 resistances, estimates and ideal coils in eight analytical
circuits including resonant traps and a coherent three-way sum. Maximum
model deviation reached 0.237 dB including stopbands. Two existing
two-way reference projects with flat acoustic data and 4 or 8 Ω loads
gave maxima of 0.062 and 0.065 dB versus 2.244 and 2.187 dB for zero DCR.
First equal-level branch crossings shifted by less than 0.7 Hz with
the continuous fit. Repeating both project simulations with the final
rounded DCR-1 values gave 0.052 and 0.055 dB maxima and crossing shifts
of −0.299 and −0.294 Hz, respectively. These examples test sensitivity
under fixed input voltage.
They cannot certify a particular driver, installation or winding.
Measure critical series parts, high-Q networks and unfamiliar cores.
