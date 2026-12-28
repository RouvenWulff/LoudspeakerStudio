# Passive starting points and series filters

See the [workflow](../user-guide/enclosure.md#choose-an-enclosure),
[implementation](../../src/loudspeakerstudio/simulation/alignments.py)
and [physical controls](../../tests/test_enclosure_alignment.py).
All criteria concern linear small-signal bass. The recommendation has
no room, placement, size budget, SPL target or program spectrum.

## Choosing a starting point

EBP = Fs/Qes in Hz measures the electrical damping rate divided by 2π.
[Purdue's parameter notes, slide 17](https://engineering.purdue.edu/ece103/LectureNotes/SRS_Loudspeaker_Parameters.pdf#page=17)
give 50 and 100 as approximate sealed and vented indicators. A change
of Fs alone can move a driver across these values. They contain no
Vas, Qms, box loss, displacement, maximum stroke or duct information.
Use the following explicit **product heuristics**. They are reviewable
design preferences, not acoustical laws or a ranking of driver quality.

- Use the common [parameter resolution](closed-box.md). Wait for Fs,
  Qms, Qes, Re, Vas and Qts, including derivable values. Conflicting
  Qts precludes a recommendation. Other redundant conflicts are flagged
  without vetoing a fit based on the resolved primary values. Keep the
  existing rounding interval checks. No passive radiator
  recommendation is made without a radiator model.
- Test the sealed Qtc = 1/√2 target. Require a finite positive volume
  no larger than 3 N Vas for a sealed suggestion. This excludes the
  divergence as Qts approaches target. It does not cap manual designs.
- Test the vented fit below at the initial losses and N drivers.
  Require a fitted corner below classical sealed Fc = Fs/(√2 Qts),
  RMS shape error and positive peak at most 1 dB each. Use effective
  Qts in both acoustic checks, retaining the original driver EBP.
  A short or invalid particular duct cannot veto the acoustic fit.
- Recommend the qualifying closed system at EBP ≤ 50 or, below 100,
  when the vented screen fails. Recommend vented alone at EBP ≥ 100
  when it qualifies. Between those landmarks mark
  both if both qualify. Otherwise mark neither.
  For both or neither the initial principle is Closed Box.
- Only a new undecided design may follow this choice. It can wait for
  missing inputs. Choosing even the current principle ends that wait.
  A later change of driver data updates advice and active targets only.
  No EBP or preference flag enters the pressure equations.

## Fourth-order reference

[Thiele, Part I](https://aes.org/publications/elibrary-page/?id=2173)
and [Small, Part I, equations 20–24, Fig. 5 and Appendix 1](https://www.renatogiussani.it/pdf/Vented-Box-Loudspeaker-Systems-Part-1-Small-Signal-Analysis.pdf#page=9)
describe the classical alignment problem. QB3 relaxes one squared-response
condition to approximate a third-order Butterworth knee in a fourth-order
system. A C4 design accepts ripple. SC4 and Bullock's SBB4 (Sub-Boombox)
offer different trade-offs. See the [comparison of families and tables](https://audioxpress.com/article/focus-computation-of-bass-reflex-alignments)
and [quasi-alignment discussion](https://audioxpress.com/article/voice-coil-focus-quasi-alignment-families).
The [Small–Margolis curve fits](https://sites.google.com/site/diyloudspeakerdesign/home/box-design/cookbook-box-design/vented-boxes)
are chart approximations. They do not model this particular set of
independent loss branches and coil. No empirical fit constants from
those tables and no automatic choice of a named family are used here.

To see the constraint, use x = s/ωs, d = 1/Qts, α = N Vas/Vb,
Fb = Fs, pure Re and leakage only, l = 1/Ql. From the
[vented determinant](bass-reflex.md#elimination-and-numerical-evaluation)

~~~text
D(x) = (x² + d x + 1)(x² + l x + 1) + α x²
     = x⁴ + (d+l)x³ + (2+d l+α)x² + (d+l)x + 1
H(x) = x³(x+l)/D(x)
~~~

The normalized Butterworth polynomial requires d+l = √(4+2√2)
and α = √2 − d l. For l = 0 this gives Qts ≈ 0.38268343,
Vb = N Vas/√2 and a true B4 magnitude. For l = 1/7 the poles
can still match at the corresponding Qts and α. The numerator differs
because leakage flow is not radiated. With u = f/Fs the squared
magnitude becomes u⁸(1 + l²/u²)/(1+u⁸). Both cases are tested.
A lossless port and cavity with pure Re and the matching Qts (absolute
roundoff allowance 10⁻¹⁴) use the analytical solution. All other
accepted settings are approximations, including that lossy case.

## Bounded vent search

**Maximally Flat** names the design goal. It approximates the B4 shape
without enforcing exact B4 coefficients. The predicted response always
uses the actual motor. The same [air branches](bass-reflex.md#air-and-losses)
provide cone and port numerators. Set ωs to unity in the normalized
evaluation and evaluate the blocked coil at the physical frequencies.
At each of 49 logarithmic samples from 0.55 Fs to 4 Fs compute the
coherent level L in dB relative to the ideal mass reference. Compare
against T = −10 log10(1 + (Fcandidate/f)⁸). Fcandidate is a free
template corner, distinct from both Fb and the reported F3.
The dimensionless design coordinates are

~~~text
v = Vb/(N Vas)      h = Fb/Fs      k = Fcandidate/Fs
0.08 ≤ v ≤ 3        0.45 ≤ h ≤ 2   0.5 ≤ k ≤ 2.5
J = mean((L−T)²) + sum(max(0,L)²) + 0.04 log2(v k)
~~~

The interval includes the knee and lower passband, avoiding a fit to
the entire inductive roll-off. The first term matches the shape. The
second gives each positive overshoot extra weight without a derivative
jump when two peaks exchange order. The last term charges 0.04 dB²
per octave of size or template corner, equivalent to a 0.2 dB RMS
difference from perfect agreement. This limits gains from a large box
or artificially high cutoff. These sampling choices, weights and bounds
are engineering policy. They do not imply an optimum for every listener.

For 10–250 Hz Fs and 0.15–0.70 Qts start with 7³ evenly spaced log2
candidates, then bounded L-BFGS-B with a central gradient step of 10⁻⁵
octaves, 40 iterations and a 60-evaluation budget. Reject failure,
boundary solutions, RMS shape error above 2 dB or a positive peak above
2 dB. The screen for a recommendation is deliberately tighter. The
method supplies a local candidate. It cannot certify a global optimum
or detect every narrow resonance. An independent dimensional evaluation
tested 124 neighbors per catalogue case at factors 0.96, 0.99, 1, 1.01
and 1.04 on all three coordinates. None improved the objective in ten
cases. No manufacturer's measurements were fitted.

A common symmetric array scales volume by N. Keep the existing
[port solver](enclosure-tuning.md#straight-ports) as sole owner of
length, clearance, displacement and end corrections. Direct net volume
incurs no second deduction. Dimensions uses the existing one-axis inverse
and forward balance check.

## Port screen

[Implementation](../../src/loudspeakerstudio/simulation/port_design.py)
and [regressions](../../tests/test_bidirectional.py). Screen straight,
constant-area tubes for the unfiltered flat reference. Start with one
flanged end and 2 mm walls. The selected bore is an **inside diameter**.
The preferred 30, 35, 40, 50, 60, 70, 80, 100, 120 and 150 mm series
includes design sizes. Add the straight 32 mm BR30/63 (outside 42,
cutout 34.5 mm in the [supplier table](https://www.lautsprechershop.de/hifi/rohre.htm))
and 66 and 99 mm from Monacor's
[MBR-70](https://www.monacor.de/media/FLE/MBR-70%40G0120930AT-DE.pdf#page=1)
and [MBR-100](https://www.monacor.de/produkte/mbr-100/?r=pdf#page=1).
The model number alone cannot determine area. The supplier table gives
70 to 61 mm and a 97 mm mounting hole for the tapered HP70. Check the
[Intertechnik HP70/160](https://www.intertechnik.de/shop/accessories/bass-reflex-tubes/583193%2Cen%2C10269%2C1159249)
and [flared kits](https://www.parts-express.com/site/print_request/salesflyer22C.pdf#page=21)
against drawings before use. No equivalent bore or flare correction
is assumed for these products.

Small's [vent sizing procedure discussed by True Audio](https://www.trueaudio.com/st_ventq.htm)
relates displacement, tuning and allowable flow speed. Instead of
inferring a maximum SPL from nominal watts, evaluate the actual coupled
linear model per volt RMS for the selected wiring, losses, source and
[realized length](enclosure-tuning.md#fabrication-length). Sample 1,025
log-spaced points from 10 Hz to 1 kHz plus actual Fb. Estimate drive
from points at or above Fb, where the port supports the cone at the
low end. Deep sub-tuning unloading would otherwise set an arbitrary
limit depending on the bottom of the grid. This design band is a
product choice. Check sub-tuning stroke separately for the actual signal.

An explicit Xmax of zero rules out a load-based port recommendation,
including with rated power or missing Sd. In a linear system nonzero
excursion scales with drive, so no positive voltage can satisfy this
bound. Check the travel entry or select a manual bore for a nominal
response. An empty Xmax leaves the thermal or reference estimate
available.

- With Xmax and Sd divide Xmax by the maximum per-volt peak excursion
  of one piston (total cone displacement volume times √2 divided by
  N Sd). With rated watts W per driver also compute the square root
  of N W divided by the largest real array input power at 1 V,
  Re(Zin − Rs)/|Zin|². Use the lesser available RMS voltage. Report
  limited data or just 2.83 V as a reference if neither bound exists.
- At that drive compare peak speed (√2 times RMS vent volume flow
  divided by total bore area) over the **entire** grid, including below
  tuning, with the adjustable guide. The display voltage is independent.
  The grid can miss narrow maxima. This is neither a thermal rating nor
  a guarantee against compression, turbulence or audible noise.
- Reject invalid solutions and known collisions. For known dimensions
  solve the linked axis with displacement, check depth and allow two
  tubes side by side or stacked. Count each geometry warning once,
  including short tubes with independent end corrections (L/D < 1)
  and the lumped wavelength warning. Count one risk each for speed
  above the guide and rear gap below one bore. Without dimensions
  flag L³ > Vb as a relative size caution only. Always request a depth
  check in this case. No cabinet aspect ratio is assumed.
- Stop after single tubes if any has zero risks. Otherwise add two
  identical tubes. Rank lexicographically by risk count, max(1, speed
  / guide), total area, absolute Fb error and tube count. This avoids
  trading away a known warning for a marginal tuning improvement.
  A flagged compromise still requires review. If none fit, revise
  geometry manually. These preferences are engineering policy.

## Source resistance

For S drivers per string and P parallel strings, R0 = Re S/P. Each
branch carries I/P. Dividing the common drop I Rs between S identical
drivers gives an equivalent resistance Rs P/S per coil. Thus the
classical electrical damping scales by R0/(R0 + Rs) and

~~~text
Qes_eff = Qes (1 + Rs/R0)
1/Qts_eff = 1/Qms + 1/Qes_eff
Qtc = Qts_eff sqrt(1 + N Vas/Vb)
~~~

Use this damping for the sealed inversion and the vented fit. In that
fit alone scale electrical damping and normalize the coil term to
Re + Rs P/S, comparing shape relative to the loaded resistive plateau.
At zero Rs retain the previously resolved Qts. Prediction uses the
original motor and the common series element once. Neither original
TSP nor geometric Fb depends on Rs. The automatic base fit excludes
the capacitor and ESR. New designs start with 0.5 Ω. Older files
without the field use zero. This model cannot represent a full network.

## Common series capacitor

Use the same exp(+jωt) RMS convention as [Closed Box](closed-box.md).
With the full complex unfiltered array impedance Zb and s = j2πf,

~~~text
Zc = ESR + 1/(s C)          Zin = Zb + Rs + Zc
I = Uin/Zin                 Uarray = I Zb
Hc = Zb/Zin                 P_ESR = |I|² ESR      P_Rs = |I|² Rs
~~~

Set Zc = 0 when disabled, retaining Rs. Convert µF to farads with 10⁻⁶.
For S drivers per string and P parallel strings, R0 = Re S/P. In either coupled determinant replace the normalized
blocked coil 1+a by 1+a+r+k/s, with r = (Rs+ESR)/R0 and k = 1/(C R0).
Its log-frequency derivative is n a − k/s for a power-law coil term a
of exponent n. This is equivalent to multiplying all complex unfiltered
flows and pressures by Hc, including both acoustic contributions before
summation. It avoids subtracting nearly equal voltages at low frequency.
The input impedance, actual currents, peak excursions, port speed,
delay and extrema all follow this loaded determinant. No unity clamp
applies to |Hc|. Fb, classical Fc and Qtc remain properties of the
base box. F3/F6/F10 retain the original unfiltered ideal mass reference.
With Rs or ESR the high-frequency resistive plateau may itself be lower.

For Re = 6 Ω, Qes = 0.4, Qms = 4 and Rs = 0.5 Ω the result is
Qes_eff = 0.4333333333 and Qts_eff ≈ 0.3909774436. An 8 Ω resistor
at 2.83 V RMS through 0.5 Ω receives 2.663529 V RMS. The independent
loaded checks cover both boxes with and without a capacitor, six
source resistances and five symmetric wirings.

Earlier checks below use Rs = 0. A pure 8 Ω resistance and 1000 µF at zero ESR give 19.894367886 Hz at
half power. A separate simultaneous solve for array voltage, current,
velocity, pressure and flow checks both boxes and six wirings. The real
power balance adds the common ESR term once. An external 842-system
linear solve over 81,535 points found maximum deviations below
3.11 × 10⁻¹² Ω and 5.58 × 10⁻¹⁴ Pa. A fourth-order phase difference
gave a worst delay difference of 0.110 ns. With the filter disabled,
1,080 comparisons against the previous source agreed bit for bit.

These are equation checks. The [open measurement questions](impedance-models.md#external-evidence-and-uncertainty)
and manual AJHorn comparison remain. ESR is constant, the capacitor is
ideal apart from ESR and driver motion is linear. Exclude heating, bias,
tolerance and voltage-dependent distortion. [Low Frequency Extension](low-frequency-extension.md)
omits these components at the terminal interface. Model them in Crossover.
