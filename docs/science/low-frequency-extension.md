# Low Frequency Extension

## Physical signal path

For a physically meaningful splice use a gated on-axis recording of
the corresponding driver in the same cabinet. A project ID match is
neither required nor proof of compatibility. The chosen design supplies
its own driver parameters, quantity, wiring and acoustic sources. The
crossover symbol supplies the original recording and measured load.
The user identifies a reliable overlap. The procedure estimates a replacement
for unreliable bass, without modifying samples or the impedance load.

For each eligible symbol solve the existing [closed box](closed-box.md),
[bass reflex](bass-reflex.md) or [passive radiator](passive-radiator.md)
model at 1 V RMS at the driver or array terminals. Use its total complex pressure
per volt, including the coherent vent or radiator contribution. Omit the
Enclosure drive level, common series resistance, capacitor and ESR in this
calculation only. The driver motor and voice coil remain part of the acoustic
model. Use a valid array's entire coherent output once. Missing wiring,
incompatible drivers within a chamber or incomplete simulation inputs
still invalidate that prediction. Independent versions can reuse the
same design. Simultaneous claims on one chamber in one effective circuit
fall back to the original measured paths. Splitting a common vent or
radiator between independently filtered symbols has no defined model.

The [splice](../../src/loudspeakerstudio/simulation/extension.py) precedes
the existing acoustic path filter. Retain the recording's level and voltage
convention. Apply driver settings, polarity, time offset and the solved
crossover voltage transfer once per path, then sum complex pressures.
The network always sees measured complex impedance. Changes in simulated
volume or tuning cannot predict corresponding changes to electrical loading.
Keep the separate measurement-only calculation for all directional products,
including their 0° reference, directivity indices and Spinorama.

## Alignment and transition

Let a and b denote start and end in Hz, with 20 ≤ a < b ≤ 1000.
Use original measurement frequencies in [a,b] and insert both endpoints.
Interpolate dB on log frequency and continuous phase in linear frequency
so that a delay remains a straight line. Use the existing phase convention
for measured data. Ordinary imports assume wrapped phase and shared timing.
Wrapped data use shortest-arc interpolation.
Unwrap the model phase on its own dense grid before interpolation.

* Require at least three original samples in the interval, coverage of both
  endpoints and measured coverage through the upper calculation limit.
  Use the existing electrical grid, including any confirmed range reduction.
* Give each interval weight ln(f₂/f₁) / ln(b/a), split equally between
  its endpoints. This trapezoidal rule prevents dense parts of the
  recording dominating the fit. Clipped edge cells vary with both controls.
* Add the weighted mean of measured minus model dB to the model. This
  positive gain aligns units and levels without claiming absolute calibration.
* Let Δ be measured minus model phase in degrees, unwrapping the difference
  for wrapped input. Estimate its slope s = cov(f, Δ) / var(f) with the
  same weights. Add s f to the model phase, equivalent to delay −s/360
  seconds under the negative propagation phase convention. Apply no free
  constant phase rotation. Preserve the measured time origin above b.
* Require known phase, finite values and unambiguous interpolation. Reject
  a residual phase difference of 90° or more modulo a turn at the fit
  points or inside the fade on the output grid. This conservative guard
  keeps both phasors in the same half-plane relative to each other. It
  does not establish that the chosen overlap or polarity is correct.
  An invalid link or fit leaves that path on its original measurement
  with a diagnostic. Ordinary coverage and summation checks still apply.

Below a use the aligned model. At and above b use the original measurement
path. Between them let t = ln(f/a) / ln(b/a) and w = (1 − cos(πt)) / 2.
Add w times the remaining dB difference and w times the shortest signed
phase difference to the aligned model. The weight has zero slope at both
ends. Polar interpolation avoids artificial cancellation between estimates
of the same source. Genuine interference between different sources remains.
Continuity is in complex pressure, so phase display can wrap by 360°.

## Comparing the two default bands

The new 200–250 Hz interval spans log₂(250/200) ≈ 0.322 octaves. The
previous 200–350 Hz interval spans about 0.807 octaves. The new path
therefore retains the original recording from 250 Hz. The same chosen
interval controls both the fit and the fade. No additional data outside
the chosen band enter the fit except for interpolation of the exact
endpoints. Never silently widen a sparse or rejected interval.

With the same recording for each pair, the [synthetic cases](../../tests/test_extension.py)
cover all three enclosure principles and both widths. Linear spacings of
1, 10 and 25 Hz supplied 51, 6 and 3 measured points in the narrow band,
versus 151, 16 and 7 in the wider one. Level offsets were +93, −7 and
+25 dB and delays were +2.4, −0.83 and +1.8 ms respectively. The aligned
complex model samples below the transition matched the prescribed gain
and delay within relative tolerance 10⁻¹² and absolute tolerance 10⁻¹⁴.
The magnitude inside each fade stayed within 0.1 dB of the reference.
At 50 Hz spacing beginning at 200 Hz, only two samples lie in the new
interval. The fit is rejected. Explicitly choosing 350 Hz gives four
samples and succeeds in this example.

Shorter spans increase sensitivity to phase error. For independent
equal-variance phase errors at measured fit points, let tᵢ = fᵢ − mean(f)
using the weights above. Each slope coefficient is wᵢ tᵢ / Σ(wⱼ tⱼ²).
The Euclidean norm of those coefficients divided by 360 gives delay
standard deviation per degree of phase standard deviation. At 10 Hz
spacing with both endpoints sampled this gives 70.4 µs for 200–250 Hz
and 15.8 µs for 200–350 Hz. This sensitivity example assumes unaltered
phase unwrapping. It does not estimate a particular recording's noise.

One 720-point recording supplied 21 versus 53 actual fit samples.
The table reports narrow minus wide alignment on that same recording,
using controlled cabinet inputs in memory. Positive delay means a later
arrival. The gain and delay differences are derived from the ratio of
the two complex outputs below 200 Hz.

| Principle | Gain difference (dB) | Delay difference (ms) |
| --- | ---: | ---: |
| Closed Box | +0.064 | +0.128 |
| Bass Reflex | +0.009 | +0.126 |
| Passive Radiator | +0.037 | +0.128 |

Both fits passed. The difference is sensitivity to the overlap and
model choice, not a measured error against ground truth. These checks
support keeping the existing estimator for suitable overlap. A wider
automatic fit could admit reflections or cabinet effects outside it.

## Evidence and limits

[Regression cases](../../tests/test_extension.py) attenuate the known bass
by 20 dB and impose a 93 dB offset and 0.8 ms delay on another frequency
grid. With an 8 Ω measured load behind 2 Ω, the expected voltage factor is
0.8 even with series components enabled in Enclosure. For all three
principles the reconstructed complex response through each fade agreed with
independent real/imaginary interpolation of the same kernel within 0.1%
relative tolerance. Peak relative complex differences were below 0.00071%
for Closed Box, 0.0048% for Bass Reflex and 0.036% for Passive Radiator
with either band. The largest magnitude and phase differences were
0.00214 dB and 0.0204° respectively. Both boundary probes at ±1 µHz stayed within 0.00001 dB
and 0.00001° of their respective endpoints. A two-driver sum retained an
additional 1.2 ms offset. An independent flat reference with a measured
8 dB tilt, 2.6 or 2 ms delay and 30° excess phase on an irregular grid reproduced
the analytic quarter-band weights across a phase wrap within 10⁻¹¹ dB
and 10⁻¹⁰°. Above the fade the original result, and throughout
the grid the input impedance and measured directional paths, matched exactly.

After opening up design choice, the original one-driver cases for all
three principles gave byte-identical combined pressures and electrical
input impedances. A different two-driver parallel design with its own
parameters changed the bass, preserving the symbol's measured load and
upper response.

A private measurement project supplied 720-point recordings and measured
impedance for a separate in-memory check. Using test enclosures and driver
parameters verified isolation at 0°, 15° and 30° and above the fade. This
checks integration only. Neither this exercise nor synthetic recovery
validates a physical cabinet. Reflections, baffle effects, near-field data,
sparse wrapped phase, phase curvature or a poor measurement window can bias
gain and delay. A smooth splice does not prove causality or recover missing
timing information. No automatic gate detection, diffraction correction,
off-axis prediction or impedance extrapolation is attempted.

## Comparing alternative system sums

For selected path k and either alternative X, calculate
`P_X = sum(P_j for j != k) + H_k X_k` in complex pressure before conversion
to decibels or any display processing. Keep the same compensated summation
order to avoid subtracting nearly equal signals. Here H includes the actual
terminal transfer and the existing polarity, level, time and reference
conventions. The measured alternative uses the original recording. The
model alternative reuses the fitted gain and time shift from the splice.
Neither refits nor solves the circuit again. Unsupported distance corrections
still prevent coherent summation. No new propagation assumption is made.

Limit the measured trace to [start/2, end] and the simulated one to
[start, 2 × end], intersected with available samples. Clip the displayed
polylines in log frequency, using the plotted sum at the common endpoint.
The original measurement below a reliable window is diagnostic only.
Selection changes visibility without changing calculated results.

Independent full-circuit tests for all three principles use a known
level and delay, a series resistor and separately generated alternatives.
The two-way case adds reversed polarity, a second pressure contribution
and non-grid boundaries. Compare the interior samples within 0.002 dB
on these synthetic fixtures. This is a numerical regression tolerance,
not an estimate of accuracy in a physical cabinet.

## Finite baffle and measurement distance

An active link identifies its half-space assumption. Matching a level
and delay across a band cannot recover a frequency-dependent exterior
transfer. For a fixed volume velocity and distance, the compact full-space
monopole has half the pressure of its half-space counterpart in the
far-field limit. The limiting difference is 20 log10(1/2), about −6.02 dB.
It is not a constant correction for a real cabinet.

The measured trace can already include the cabinet, time window or an
exporter's compensation. Applying another edge term could count the same
effect twice. The synthetic comparisons favor an experimental edge term
in some far-field cases and show greater errors at short distance and
for the ideal half-space control. No such term is applied. Measure the
same mounted driver with known timing, level, geometry and distance
before interpreting the splice as a physical prediction. Include the
complex sum with a second calibrated source in any future validation.
