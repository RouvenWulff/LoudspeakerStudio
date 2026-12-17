# Integrated rear energy and available-angle averages

Phase 7.1.3-C.1 investigated missing rear coverage. Phase 7.1.3-C.2
implements the selected E90-v1 engineering approximation and an independent
subset average in [energy.py](../src/loudspeakerstudio/simulation/energy.py).
[CTA-2034-A](spinorama.md#spinorama-sources-and-scope) remains the reference
for the regular calculations. Neither supplementary method is part of that
standard. E90 estimates a single integrated contribution per frequency.
No rear angles, phases or complex driver responses can be recovered from it.

## Inputs and result contract

Use one compatible system dataset after [coherent summation](acoustic-summation.md).
Apply the electrical transfer, polarity and delay before summing pressures.
Estimating separate driver energies would lose interference. The caller
must supply the whole inventory, including off-grid measurements, and
identify failed acquisitions. Preserve upstream error details.

```python
from loudspeakerstudio.simulation.angular import Symmetry
from loudspeakerstudio.simulation.energy import RearEstimation, analyze_sweep

result = analyze_sweep(
    originals,  # system Observation objects with one shared forward axis
    max_gap_deg=15,
    symmetry=Symmetry(horizontal=True, vertical=True),
    estimation=RearEstimation.E90_V1,
    unavailable=failed_directions,
)
```

All three assumptions default to off. This example explicitly selects all
three. Use E90 only for a suitable conventional, predominantly front-radiating
enclosure loudspeaker. No driver count, measurement pattern, file name,
enclosure, frequency, attenuation threshold or symmetry choice activates
the model. It needs no extra calibration, coefficient or geometry.

- `analyze_sweep` uses the existing [angular rules](spinorama.md#angular-interpolation-713-a)
  for all 70 targets and retains original and failed directions between
  grid points. Measured values take priority. Duplicate original keys
  raise before interpolation. Energy needs magnitude only.
- For prepared inputs call `analyze_energy` with each physical observation
  once. Keep `AngularResult` objects intact when available, including
  unsuccessful queries. Do not prefilter rear angles or failures.
- `EnergyAnalysis.regular` delegates to `spinorama()`. The three separate
  curves are `available_angle`, `estimated_sound_power` and `estimated_spdi`.
  Inspect each curve's `reason`, read-only levels, frequency grid,
  pressure reference and links to contributing averages or input curves.
  `estimation` records the selected policy, version and assumption even
  when inapplicable. Use the actual curve status to establish availability.
- `required_front`, `missing_front`, `off_grid`, `invalid` and
  `regular.duplicate_keys` distinguish coverage from failed checks.
  `observations` retains source objects, angular methods, intervals,
  diagnostics and symmetry sources. Follow interpolation supports and
  `reflected_from` to distinguish original, mirrored and combined inputs
  by plane. `supported` and its normalized `supported_weight` describe
  the jointly validated average. `unsupported_weight` is its complement.
  No valid subset means zero accepted weight, even if observations exist.

## Definition and eligibility

At each frequency let qᵢ = 10^(Lᵢ/10) on a common pressure reference.
Normalize the existing 70 physical `SOUND_POWER_WEIGHTS` by their sum,
αᵢ = wᵢ / Σⱼ wⱼ. Regular Sound Power uses Q = Σᵢ αᵢ qᵢ.
Each energy level below is 10 log₁₀ of its corresponding energy.

For **Available-Angle Energy Average** (AAEA) take A to be all supported
10° grid positions, W = Σᵢ∈A αᵢ and Q_AAEA = Σᵢ∈A αᵢ qᵢ / W.
This works for one direction, one plane or any compatible nonempty subset,
independently of E90. Off-grid observations have no cell of their own.
Outside-coverage and excessive-gap queries supply no value. Failed
observations, conflicting keys, incompatible references, inconsistent
system evidence or unequal frequency grids invalidate the supplemental
average as a whole. Never silently narrow the subset to repair a conflict.
With complete coverage it shares the regular average. Compare AAEA curves
only with matching support. Changes in coverage can change the curve
without any physical change.

For **E90** require all 37 front positions B, the common 0° and both signs
of 10°, 20°, …, 90° in both planes. The four 90° positions belong to B.
Two positive 15° sweeps give 13 original directions. With a 15° gap limit
the grid has 19 supported positions without reflection, 28 with one plane
reflected and 37 with both. Actual signed sweeps need no symmetry.
By independent summation of the published weights the front total is
0.537445290 and the full total is 0.996373088. The code derives both from
the existing table and physical keys.

```text
M = Σᵢ∈B αᵢ ≈ 0.5394016523              U = 1 − M ≈ 0.4605983477
F = (Σᵢ∈B αᵢ qᵢ) / M
S = (q_H+90 + q_H−90 + q_V+90 + q_V−90) / 4
R_est = S min(1, S / F)                  for F > 0
Q_est = M F + U R_est
Estimated Sound Power = 10 log₁₀(Q_est)
Estimated SPDI = Listening Window level − Estimated Sound Power
```

S drives the rear assumption. Its four cells contribute only once to M F.
For S/F at 0, −1, −3, −6 and −10 dB the model gives R_est/F at
0, −2, −6, −12 and −20 dB. For S > F it sets R_est = S.
The coefficient U never grows to compensate for missing front coverage.

| Valid input | Regular curves | E90 when requested |
| --- | --- | --- |
| All 70 positions, measured or supported | All seven unchanged | Suppressed |
| All 37 front positions alone | On Axis and Listening Window | Estimated Sound Power and, with valid window, Estimated SPDI |
| Front plus 180° only | Also Early Reflections and ERDI | Blocked by partial rear coverage |
| Any other incomplete set | Each independently where supported | Blocked by rear evidence or a front gap |

Any partial rear support, even off-grid or in interpolation supports,
precludes estimating the entire rear. Keep these observations. Missing
180° cannot be inferred from integrated energy. Regular SPDI needs regular
Sound Power, ERDI needs Early Reflections and the window, and PIR requires
the regular window, reflections and power. No regular curve takes AAEA
or an estimate as a substitute.

## Numerical checks

Use the existing weighted logarithmic mean, with temporary levels centered
on the common peak per frequency. With δ = ln(10) (L_S − L_F) / 10,
ln(R_est/F) = δ + min(0, δ). Therefore the correction to L_F in dB is

```text
c = (10 / ln(10)) log1p(U expm1(δ + min(0, δ))).
```

The positive ratio S/F is bounded by the reciprocal of the front weight
share of the four side cells. The negative tail can safely approach zero.
Basing the index on the stable window-to-front difference minus c preserves
small contrasts even when adding c to a large absolute level loses precision.
A finite index outside float64 range leaves only that index unavailable.
Opposite extreme finite levels may have a difference of −∞ relative to the
peak with negligible energetic contribution. No clipping or floor is applied.

Silent sides with nonzero front give R_est = 0. All-silent front bins give
zero modeled energy (−∞ dB) without a division, and NaN for the undefined
zero-over-zero index. This convention says nothing about actual missing
sources. Nonzero sides with a silent front are inconsistent. NaN and +∞
input levels are rejected.

[Reference tests](../tests/test_energy.py) use independently summed weights,
constrained constant-energy fixtures, unequal sides, absolute and relative
references, linear pressure interpolation, known nulls and float64 extremes.
They also verify input immutability, provenance, coverage failures and
unchanged regular arrays for complete asymmetric, isotropic and dipole fields.
A fixed unit-energy front with rear energy 1 or 10 gives the same E90
result but regular energies 1 and M + 10 U. A dipole with zero sides has
two equal lobes. With an exact front E90 loses half the energy (−3.0103 dB).

## C.1 experiment and C.2 reproduction

The local C.1 research archive preserves 3,059 frequency-dependent error
curves, the study scripts, a graphical report, processed spectra, source ZIP
and 1,296 crossover evaluations. The C.2 supplement contains the audit,
independent comparisons, corrected table and benchmark. Both have SHA-256
manifests. Source data, local paths and large exports stay outside Git.
The source ZIP has SHA-256
`2a64cab7180f3408d0ddb8cf7a236f9e309b7b5907e6fd80901f6918ac3996c2`.

### Measurement protocol and credits

Use the 25 March 2024 [Princeton 3D3A Loudspeaker Directivity Survey](https://3d3a.princeton.edu/loudspeaker-directivity-ongoing-experimental-survey)
by L. Mosakowski, T. Matchen, J. Tylka, R. Sridhar, T. Jin and G. Colombi
under E. Choueiri, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
See the [database manual, sections 1–2](https://3d3a.princeton.edu/sites/g/files/toruqf931/files/documents/3D3A_Directivity_Database.pdf)
and [Tylka et al., AES e-Brief 230, sections 2–3.2](https://3d3a.princeton.edu/sites/g/files/toruqf931/files/documents/Tylka_AES139_3D3ADirectivity.pdf).
The following gating, smoothing, subsampling, modeling and error analysis
are study choices. Results are relative comparisons.

1. For each of the five cases below use both 5° orbits, 0° through 355°.
   Check 72 distinct nonempty finite impulse responses per plane, 16,384
   samples each at 96 kHz. Keep H for both shared axes. Use recorded
   order for V and check reversal separately.
2. Apply a half-cosine rise over 0.5 ms ending at zero-based sample 4096,
   3 ms unity gain and a 0.5 ms half-cosine fall, zero elsewhere.
   Square the magnitude of the 16,384-point FFT. At f = 500 × 2^(i/24)
   Hz, i = 0…120, average power over positive bins between f / 2^(1/48)
   and f × 2^(1/48), inclusive. Take the square root for pressure magnitude.
3. Reference the complete 70-position 10° calculation. Withhold rear and
   negative directions, retain the two positive 15° sweeps, explicitly
   mirror both and interpolate pressure magnitude linearly with a maximum
   15° gap. Compare the estimate to the full reference at each frequency.
   Compute SPDI using each dataset's own window. Report the arithmetic
   mean of absolute differences in dB across the 121 frequencies.
4. To reproduce independently at ordinary levels, square the interpolated
   pressures, take the normalized weighted front sum and the simple mean
   of the four side powers, then evaluate the linear equations above.
   Compute the window as the mean of nine powers. Take logarithms last.

| System | Estimated Sound Power MAE (dB) | Estimated SPDI MAE (dB) |
| --- | ---: | ---: |
| Ascend Acoustics CBM-170 SE | 0.217 | 0.225 |
| Polk Audio 5JR | 0.483 | 0.681 |
| Dynaudio Xeo 3 | 0.412 | 0.395 |
| KingSound KS 3001 | 2.770 | 2.503 |
| Gradient Helsinki 1.5 | 1.129 | 1.085 |

Mean Sound Power MAE was 0.371 dB for the first three and 1.002 dB
for all five. For the first three, replacing the missing rear with the
actual withheld rear while keeping the approximate front still gave
0.324 dB. Using both measured signs at 15° with E90 gave 0.169 dB.
Reversing the vertical convention before selecting one side gave 0.460 dB.
These comparisons include front sampling and assumed symmetry. They do
not establish which vertical sign is physically correct for each file.

Other C.1 comparisons on the first three included the front average alone
(2.370 dB difference), constant rear energy S (0.764), S/4 (0.400),
and the E variant using the weighted 70°–90° sector (0.603).
An angle-dependent decay candidate gave 0.372 dB but added unverified
directional assumptions. Linear and quadratic fits of magnitude against
cosine of angle gave 1.017 and 2.218 dB. Only E90 was selected for
estimation. No model parameters were fitted to improve these five cases.

C.2 reproduced all ten processed measurement matrices from the source
impulses and compared the production path with direct linear arithmetic
for five real, eight synthetic and 144 crossover datasets. Maximum absolute
differences were below 9.11 × 10⁻¹⁵ dB for AAEA, 7.11 × 10⁻¹⁵ dB for
Estimated Sound Power and 8.00 × 10⁻¹⁵ dB for Estimated SPDI. The 2 × 10⁻¹² dB absolute check allows accumulated binary64
rounding in summation, interpolation and logarithms. For C.1 error
spectra rounded to eight decimals the check allows 5.1 × 10⁻⁹ dB.
These are computational checks. Model errors are much larger.

### Synthetic fields and crossover changes

Use the same grid and withholding procedure. For angle θ set u = cos θ,
v = sin θ, b(x) = exp(−x(1−u)), p = ((1−u)/2)^8, a = f²/(f²+600²)
and D = exp(−j 2π f × 0.0004). Treat the cardinal zeros as exact.
Take magnitudes after summing pressure terms. These are synthetic stress
cases with chosen parameters, without a claim to model specific cabinets.

| Pressure field in both planes unless specified | SP MAE (dB) |
| --- | ---: |
| Unit isotropic | 0.000 |
| Dipole u | 3.056 |
| Smooth G = b((f/2300)^1.2) | 0.041 |
| Box B = b(0.72 a + ln(1+(f/3800)²)) (1 + 0.25 a exp(−j 2π f (1−u) × 0.0004)) | 0.195 |
| Strong rear source G + 3 p D | 6.518 |
| Multiple lobes 0.25 + 0.75 cos(2π f × 0.00018 v) | 1.703 |
| Asymmetric H = B(1+0.45 v a), V = B(1−0.8 v a) | 0.829 |
| Two-way baseline below | 0.060 |

For the synthetic crossover use [Linkwitz-Riley filter responses](https://www.linkwitzlab.com/crossovers.htm)
and a chosen 0.16 m vertical separation. With f and fc in Hz, t in seconds,
gain g in dB, y = 0 in H and v in V, use

```text
s = j f / fc
LR2    L = 1/(1+s)²                 H = −s² L
LR4    L = 1/(1+√2 s+s²)²           H = s⁴ L
P = L b((f/1800)^1.5) + 10^(g/20) H [
    b(0.45+(f/7700)^1.5) exp(j 2π f (0.16 y / 343 − t)) + r p ]
```

For each rear pressure factor r = 0 or 1.5 combine fc = 1500/2000/2500,
g = −2/0/+2, LR2/LR4 and delay 0/50/100/150 µs. Each of the 144
configurations has nine evaluations including the reference. For r = 0
compare changes to 2000 Hz, 0 dB, LR4, 0 µs across 1–4 kHz inclusive.
The last column averages the absolute difference of the two change curves
point by point. All three columns are in dB.

| Change | Mean Δ reference | Mean Δ E90 | Change MAE |
| --- | ---: | ---: | ---: |
| 1500 Hz | +0.282 | +0.276 | 0.042 |
| 2500 Hz | −0.278 | −0.318 | 0.054 |
| +2 dB | +1.096 | +1.101 | 0.011 |
| −2 dB | −1.028 | −1.037 | 0.013 |
| LR2 | −0.580 | −0.612 | 0.044 |
| 100 µs | −0.499 | −0.664 | 0.254 |

**Correction to C.1.** The original crossover export assigned method
names by position in reverse order for E and E90. The named spectral
exports and five loudspeaker results are unaffected. Recomputing both
methods independently and matching by name verifies all six statistics
in all 1,296 corrected rows. Preserve the originals and use the separately
corrected table for crossover analysis.

For each r, compare the sign of the change in population standard deviation
of Sound Power levels across the 49 in-band frequencies for all unordered
pairs differing in just one parameter. E90 agreed in **281/288** cases
for r = 0 and **228/288** for r = 1.5. The old 280 and 233 counts belong
to E. These dependent comparisons yield no real-world success probability.

- With r = 0, LR2, 1500 Hz and +2 dB, changing 100 µs to zero appeared
  to reduce deviation by 0.075 dB while it increased by 0.095 dB.
- With r = 1.5, LR4, 2000 Hz and zero delay, moving from −2 to +2 dB
  appeared to reduce it by 0.554 dB while it increased by 0.386 dB.

## Processing cost

Intel macOS 15.5, Python 3.13.3 and NumPy 2.5.5. Use the smooth field
above with 958 log-spaced frequencies from 20 Hz to 20 kHz and positive
15° sweeps with both reflections. After five warm-ups, time 51 calls per
row with a monotonic high-resolution clock. Measure one additional call
with `tracemalloc` after garbage collection, retaining its output and
excluding pre-existing inputs. Values measure traced allocations.
Total process memory was outside the measurement. The rows overlap
and must not be summed.

| Scope | Median ms | P95 ms | Retained / peak KiB |
| --- | ---: | ---: | ---: |
| Weighted front mean on prepared levels | 1.517 | 1.967 | 8.0 / 636.4 |
| Four sides including selection | 0.162 | 0.207 | 8.0 / 138.5 |
| Integrated E90 correction from means | 0.041 | 0.064 | 8.3 / 40.1 |
| Correction and power level from means | 0.045 | 0.054 | 8.3 / 40.2 |
| AAEA with validation | 2.162 | 2.966 | 19.9 / 928.0 |
| Both estimates from validated AAEA and window | 4.099 | 5.026 | 16.6 / 954.0 |
| Regular curves alone on supported responses | 2.449 | 3.228 | 58.3 / 359.8 |
| Prepared queries, regular, AAEA, diagnostics, E90 off | 5.009 | 5.756 | 76.2 / 988.4 |
| Same with both estimates | 9.855 | 12.961 | 91.5 / 1033.2 |
| From originals including symmetry and interpolation | 13.512 | 15.763 | 473.3 / 1415.8 |

The last three include provenance and reading both weight fractions.
Enabling E90 added about 4.85 ms between the two prepared-query medians,
15.2 KiB retained and 44.8 KiB peak. Results link existing observations.
Temporary centered arrays retain small contrasts even at extreme levels.
The C.1 isolated linear estimate (~0.016 ms) excluded these numerical
and diagnostic costs. The full scientific path merits later interactive
testing with electrical solving, coherent summation and drawing included.

## Limits and further validation

Side cancellation can hide a strong rear lobe. Dipoles, open baffles,
electrostatic panels, rear drivers or significant port output, cardioids,
strong asymmetry and multiple lobes can all violate the assumption.
The five cases establish no accuracy guarantee, especially below 500 Hz
or beyond 16 kHz. Evaluate additional conventional loudspeakers and real
crossover changes against complete angular data. The owner plans practical
VituixCAD comparisons under the open Phase 4.4 validation. Compare absolute
and relative levels, shape, local crossover deviations, identical component
changes, angular coverage and calculation assumptions alongside independent
references. Agreement with a single tool cannot establish correctness.

Separate research is required for a directional 180° estimate, partial
rear coverage and much later diffraction-informed models. The
[quality report](result-quality.md) distinguishes integrated rear weight
from supported individual directions. The [live spatial request](live-spatial.md)
applies this contract to crossover results. Persistent
[spatial settings](product-requirements.md#spatial-settings-and-directivity-in-phase-714),
Spinorama diagrams, sonograms and configurable workspace remain future work.
