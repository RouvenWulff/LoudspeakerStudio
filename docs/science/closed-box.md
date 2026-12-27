# Closed Box small-signal model

See [initial tuning and the optional series element](enclosure-alignment.md)
for the filtered extension and its separate validation.

Phase 8.3.1 uses explicit driver fields only. See the [operating guide](../user-guide/enclosure.md#closed-box-simulation)
and [electrical model comparison](impedance-models.md). The optional
catalogue origin applies to the record. The current schema does not record
individual instrument uncertainty, trailing zeros or per-field provenance.
Inputs can be typed, copied or previously adopted in Quick Entry. Do not
infer a measurement from a model name. Resolution never writes back.

## Comparing enclosure simulations

The common project voltage acts before each variant's series network.
Equal applied RMS voltage can yield different currents and input powers.
Solve each array and its coupled air load separately. Preserve the complex
sum of sources within one system. An overlay compares independent systems.
Each visible simulation uses the current input. Crossover and LFE retain
their own signal and normalization rules.

The 8.6-A regression compared 13 identical legacy inputs at 2.83 V across
sealed, vented and twin-radiator designs, multiple driver data sets and
wiring configurations. Frequency, complex pressure, impedance and SPL
matched element for element across 52 arrays (53,812 values).
Extending the same comparison to all numerical spectrum fields, including
peak excursion, group delay and complex contributions where present, gave
197,891 equal values in 356 arrays and scalar entries. This checks
implementation continuity. It supplies no additional experimental evidence.

## Coordinates and precision

Use SI, exp(+jωt), s = j2πf, ρ = 1.204 kg/m³, c = 343.2 m/s and
K = ρc² as in [enclosure tuning](enclosure-tuning.md). M = Mms includes
the specified air load. C = Cms, R = Rms, B = positive Bl and A = Sd.
With ωs = 2πFs the low-frequency resistive damping identities are

~~~text
ωs² M C = 1           Vas = K A² C
Qms = ωs M / R        Qes = Re ωs M / B²
1/Qts = 1/Qms + 1/Qes
~~~

See [TI SLAA857 p.5 Eqs.18–22](https://www.ti.com/lit/an/slaa857/slaa857.pdf#page=5)
for the mechanical and electrical identities. We derive the forced
response separately below. Pressure times A gives force, CA gives
displacement per pressure and CA² gives volume change per pressure.
Equating this to Vas/K gives the volume identity.

[Parameter resolution](../../src/loudspeakerstudio/simulation/driver_parameters.py)
uses logarithms of positive SI values. Independent rows in order Fs,
Qms, Qes, Vas, Re, Sd, Mms, Cms, Rms, Bl define a reproducible basis.
For example M = K A²/(Vas ωs²) and B = √(Re ωs M/Qes).
This gives a linear system in six log coordinates. Only identifiable
rows are evaluated. The projection residual check on fixed half-integer
exponents distinguishes exact dependencies from floating-point noise.
It is independent of entered quantities. No least-squares compromise
between contradictory measurements is made. If only one individual Q
is known, reciprocal subtraction must give a positive finite result.
If their ratio r alone is identifiable, Qms = Qts (1+r) for r = Qms/Qes.
Near equal total and individual Qs amplify rounding. Inspect the inferred
loss rather than relying on its displayed precision.

Use half the last retained decimal place in the entry unit for each
rounding interval. This is a rounding hypothesis, not a measured error bar.
For a redundant monomial, propagate extrema using the sign of each log
coefficient. Compare Qts with the harmonic combination of the individual
lower and upper bounds. The small ulp guard covers arithmetic noise only.
Thus Qms 4, Qes 0.5 and Qts 0.44 are plausible, while 0.8 is incompatible
and suppresses the response. A redundant Mms, Cms, Rms or Bl outside its
propagated interval is flagged. Results are conditional on the independent
basis, never a certification that every field is consistent. Intervals
test each constraint separately and ignore correlations. See also the
distinct [one-pass suggestions](quick-entry.md). Preserve explicit zero
Le and travel limits. Ratings, nominal impedance and thermal limits do
not determine the motor. Fs, Vas and Qts can give Fc and Qtc alone.

## Independent ports and sign convention

The reciprocal motor follows the [MIT electrodynamic transducer circuit,
lecture 11 §5](https://ocw.mit.edu/courses/6-551j-acoustics-of-speech-and-hearing-fall-2004/6f129e5077cd757d6833fadc2c3d8d65_lec_11_2004.pdf).
Consider N = S P identical in-phase pistons with S units per series
branch and P branches in parallel. U is the RMS voltage across the array,
i is one coil's RMS current and v is outward RMS diaphragm velocity.
The enclosure is rigid, uniform, sealed and adiabatic. Its net air volume
V comes once from the ordinary volume resolver. With rear pressure positive
in compression, expansion produces p_box = −K N A v/(s V).

~~~text
U/S = Ze i + B v                   I_total = P i
B i = (R + s M + 1/(s C)) v − A p_box
Zm = R + s M + (1/C + K N A²/V)/s
Zin = (S/P) (Ze + B²/Zm)           v = B i/Zm
x = v/s                             q = N A v
~~~

N multiplies the stiffness seen by one diaphragm once. It also enters
total volume velocity q. Adding a separate free-air motional peak or
adding radiation mass to Mms here would double count. No extra enclosure
damping, leakage, absorption, source impedance or frequency-dependent
radiation reaction is fitted. The model conserves mean real input power
as N (Re{Ze}|i|² + R|v|²). The pressure observation below is one way.
Do not count it as another dissipative port in that identity.

Use compact, coherent half-space radiation at r = 1 m. For the spherical
source see [MIT lecture 3 p.4 Eqs.3.22–24](https://ocw.mit.edu/courses/6-551j-acoustics-of-speech-and-hearing-fall-2004/7056ab51d5cb75810bf976ee38ac8f30_lec_3_2004.pdf).
The ideal rigid plane doubles the free-space pressure. Remove exp(−sr/c)
from the timing reference. The transfer retains the driver's phase.

~~~text
p = ρ s q / (2π r)             SPL = 20 log10(|p| / 20 µPa)
X_peak = √2 |x|                U_default = 2.83 V RMS
~~~

Xmax and Xmech are independent one-way peak references. Compare actual
stroke per cone. Large excursions invalidate small-signal predictions.
No directivity, diffraction, room gain, breakup, compression or thermal
prediction is included. Check the piston, compact spacing and uniform
pressure assumptions even within 10–1000 Hz.

## Transfer, timing and markers

[Implementation](../../src/loudspeakerstudio/simulation/closed_box.py)
uses dm = ωs/Qms, de = ωs/Qes and a = Ze/Re − 1. Eliminating current gives

~~~text
ωc² = ωs² (1 + N Vas/V)        Fc = ωc / (2π)
Qtc = ωc / (dm + de)
b = 1 + dm/s + (ωc/s)²        G = (1+a)b + de/s
p/U = H0 / G
H0 = ρ P ωs √(Vas/K) √(de/Re) / (2π r)
~~~

The identity A/√M = ωs √(Vas/K) allows absolute pressure, electrical
impedance, flow and delay without Sd. Withhold displacement and piston
velocity if area cannot be resolved. Fc and Qtc describe the classical
alignment even with a nonzero coil term. The impedance maximum can shift.
Compare [Small, JAES 20, pp.798–808, abstract](https://aes.org/publications/elibrary/elibrary-page/?id=2022)
and [Leach, closed-box design, steps 1–4](https://leachlegacy.ece.gatech.edu/ece4445/downloads/closedbox.pdf).
[Thiele, JAES 19, pp.382–392](https://aes.org/publications/elibrary-page/?id=2173)
provides the broader filter alignment background.

For each D in 3, 6, 10 use the first rising crossing |G| = 10^(D/20)
through 1 kHz from the low side. H0 is the ideal mass-controlled level
with no coil reactance. A flat physical plateau need not exist.
Half power is −10 log10(2) dB. For a = 0, with y = (Fc/f)²,
|G|² = 1 + (Qtc⁻² − 2)y + y², including peaked alignments.
A missing crossing is shown as a dash.

Differentiating continuous phase gives delay = Im((dG/dω)/G).
This is the derivative of the unwrapped branch without differencing
wrapped angles. With a proportional to s^n use ω da/dω = n a.
No propagation delay is added. A separate logarithmic search with 513
nodes, Fc and band boundaries brackets sign changes of logarithmic
slopes. Refine them and level crossings by Brent's method. Differentiate
s²G directly for travel to avoid low-frequency cancellation. Add the
resolved markers to 1025 logarithmic display samples. Zmin and Zmax
include 10 and 1000 Hz. The finite bracket scan does not guarantee
resolution of arbitrarily close extrema. Reject nonfinite arithmetic.

## Checks and boundaries

[Analytical tests](../../tests/test_closed_box.py) cover 188 identifiable
six-field bases, second-order response and delay, power, parallel and
series arrays, a synthesized loss law and rejected inputs. With Fs 30 Hz,
Qts 0.4, Vas 50 L and V 25 L, Fc is 51.9615242271 Hz and Qtc is
0.6928203230. At Qtc = 1/√2, half power is exactly at Fc and the
−3 dB crossing is 52.0232514470 Hz for this Fc.
[Workspace regressions](../../tests/test_closed_workspace.py) exercise
measurement independence, reuse, history and storage.

Keep the motor model separate from load and output. Later vent or
radiator ports must solve the shared pressure and add radiated flows
as complex quantities. Distributed lines may need transfer matrices.
[Low Frequency Extension](low-frequency-extension.md) consumes the
terminal response outside the enclosure solver.

## Target Qtc

[Leach, Closed-Box Design with a Given Driver, p. 1](https://leachlegacy.ece.gatech.edu/ece4445/downloads/closedbox.pdf)
requires Qtc > Qts. With zero added source resistance and an ideal
air spring the driver damping coefficient dm + de stays fixed. The
stiffness ratio gives Qtc/Qts = Fc/Fs = √(1 + N Vas/Vb). Solve for
the common positive air volume using the factored difference of squares.

~~~text
Vb = N Vas / ((Qtc/Qts)² − 1)
   = N Vas Qts² / [(Qtc − Qts)(Qtc + Qts)]
~~~

For a common source resistance substitute the
[loaded Qts](enclosure-alignment.md#source-resistance) throughout the
inversion and the reported classical Qtc. Connection topology then affects
damping. The numerical examples below retain zero added resistance.

Use the [same resolved driver](../../src/loudspeakerstudio/application/box_alignment.py)
as the pressure model. At fixed effective Qts, volume scales with N. No Sd, Fs
or drive level is needed merely to identify Vb. Fs establishes Fc.
Multiple motors still require a valid connection for the driven response.
A nonzero blocked coil term may change the observed curve at that volume.

For the normalized second-order denominator x² + x/Q + 1, equal roots
give Q = 1/2. Normalizing the second-order Bessel polynomial x² + 3x + 3
to unit natural frequency gives Q = 1/√3. A zero quadratic term in
the squared inverse response above gives the Butterworth Q = 1/√2.
Preset rounding to three decimals is for display only. For Fs 30 Hz,
Qts 0.4, Vas 50 L and one driver, the exact volumes in litres are 800/9,
600/13 and 400/17. Butterworth gives Fc = 53.033008589 Hz. Tests compare
these ratios independently, including doubling N. The largest one-driver
absolute volume difference was below 5×10⁻¹⁴ L.

The solver rejects nonpositive, nonfinite or unrepresentable targets and
limits automatic volumes to the cabinet quantity range 10⁻¹⁵–10⁶ m³.
Near Qts, small input differences can dominate. A finite solution does
not certify a practical enclosure. In dimensional mode use the ordinary
[inverse and forward check](enclosure-tuning.md#linked-cabinet-dimension).
Unreachable requests stay pending. Do not plot previous values as a
solution. [Vented systems](bass-reflex.md) have a different transfer.
