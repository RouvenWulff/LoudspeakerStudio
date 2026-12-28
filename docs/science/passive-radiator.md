# Passive radiator small-signal model

[Operation](../user-guide/enclosure.md#tune-passive-radiators) ·
[Solver](../../src/loudspeakerstudio/simulation/passive.py) ·
[Independent reference](../../tests/test_passive.py)

## Scope and evidence

Richard H. Small's AES abstracts for [analysis](https://aes2.org/publications/elibrary-page/?id=2739)
and [synthesis](https://aes.org/publications/elibrary-page/?id=2731) (1974)
motivate a vented-system comparison and a separate check of available
swept volume. Small's preference for a compliant, low-loss diaphragm with
at least twice the driver's linear displacement volume is a design guide.
It cannot establish a particular suspension's safe operating range.
The equations below follow directly from the stated circuit, including
the pressure force in [KLIPPEL AN 57](https://pearl-hifi.com/06_Lit_Archive/15_Mfrs_Publications/24_Klippel/Application_Notes/AN_57_Passive_Radiator_Measurement.pdf)
and the [SB Acoustics mass-loading rule](https://sbacoustics.com/wp-content/uploads/2018/05/Adding-mass-to-passive-radiator.pdf).
No proprietary alignment or program-specific correction is assumed.

The [VituixCAD change history](https://kimmosaunisto.net/Software/VituixCAD/changelog.html)
mentions both adding mass and editing Mms. Here, original Mms already
includes the stated air load. Store trim separately. When comparing tools,
match air constants, loss paths, drive, nominal distance and **loaded**
mass once. No separate radiation inertia or damping is appended to T/S
parameters. Do not mix ordinary and advanced parameters. For example,
the [26W](https://www.scan-speak.dk/datasheet/adv/26w-0-00-00.pdf)
and [30W](https://www.scan-speak.dk/datasheet/adv/30w-0-00-00.pdf)
advanced descriptions include an additional admittance term.

## Parameters and tuning

Use SI throughout, RMS phasors with exp(+jωt), s = j2πf, f in Hz.
ρ = 1.204 kg/m³, c = 343.2 m/s, K = ρc². The effective net air
volume V (m³) gives acoustic compliance Cb = V/K (m³/Pa). Pistons
move outward at positive velocity. A positive interior pressure p (Pa)
pushes them outward. Use the existing [driver resolver](quick-entry.md)
and [coil selection](impedance-models.md) for identical active units.

One project radiator model per volume, L identical units with the same
nonnegative added mass m **per unit**. Each has area Ar (m²), suspension
Cr (m/N), resistance Rr (kg/s) and mass Mr = Mms + m (kg). Retain the
mechanical subset only. The parameter resolver uses the identities

```text
Vas = K Ar² Cr                   Fs = 1/(2π √(Mms Cr))
Rr = √(Mms/Cr)/Qms               f0 = 1/(2π √(Mr Cr))
Qloaded = √(Mr/Cr)/Rr            Zr = Rr + s Mr + 1/(s Cr)
```

Prefer supplied Mms, Cr, Ar and Rr. When Mms and Fs determine missing
Cr, a redundant Vas cannot override that pair. Derive only identifiable
parameters. Report discrepancies with rounded redundant data. Keep
the original project record. If Rr cannot be determined, expose an
explicit **lossless reference** with Rr = 0 and no finite Q estimate.
Missing mass, compliance, area or added mass blocks the response.
Blank travel limits remain unknown. Xmax denotes the supplied one-way
linear limit and Xmech the supplied one-way mechanical limit, both in m.

For the [ideal tuning calculation](enclosure-tuning.md#passive-radiators),
block the active cones. Each passive piston sees the common pressure from
all L displacements. Only the symmetric mode is forced. The other L − 1
independent combinations have zero summed volume flow and no common
pressure drive under these assumptions.

```text
k = 1/Cr + L Ar²/Cb             Fb = √(k/Mr)/(2π)
m = k/(2π Fb)² − Mms
```

Reject a negative trim. Increasing L scales cavity stiffness, while each
suspension and each mass remain per unit. Fb excludes dissipation and
motor motion. It differs from unloaded Fs, loaded free f0, coupled poles,
the measured impedance minimum and the active excursion minimum. Keep
legacy unequal configurations available for repair without averaging or
predicting a new response.

## Coupled solution

Let S be the series length, P the parallel string count, N = SP. U is
the source voltage (V RMS), i the current per coil (A), I = P i. The
common series impedance Zf includes Rs and, when enabled, ESR + 1/(s C)
for C in F. A, M, Cm, Rm and B denote the area, mass, compliance, damping
and force factor (N/A) of **one** active driver. v and w are per-unit
active and passive velocities in m/s. All electrical impedances are in Ω.

```text
Zc = Re + a (s/(2π 1000))^b     Zm = Rm + s M + 1/(s Cm)
ωb = 2π Fb                      Gl = ωb Cb/Ql
Ra = 1/(ωb Cb Qa)               Ya = Gl + s Cb/(1 + s Ra Cb)

U = S (Zc i + B v) + Zf I
Zm v = B i + A p                Zr w = Ar p
Ya p + N A v + L Ar w = 0
```

Gl (m³/(Pa s)) is leakage conductance. Ra (Pa s/m³) is a series
absorption resistance in the compliance branch. Both are non-radiating
lumped loss paths referred to ideal Fb, following the topology used for
[Bass Reflex](bass-reflex.md). An omitted path contributes zero loss.
This convention supplies no measured box Q. No port friction or default
vented Ql is imported. Mechanical loss resides in Rr.

Eliminate the common pressure while multiplying through by Zr, avoiding
division at a lossless free resonance. The feedback term includes the
motional impedance.

```text
Ze = Zc + (P/S) Zf              Y = Ya Zr + L Ar²
H = Zm Y + N A² Zr              D = Ze H + B² Y
g = B U/(S D)                   I = (P/S) U H/D
v = Y g                         p = −N A Zr g
w = −N A Ar g                   Zin = U/I
```

Reject unresolved cancellation in D (128 binary64 epsilons relative
to the sum of magnitudes of its two terms) and nonfinite solutions.
For r = 1 m and a common half-space origin, omit propagation delay.

```text
pd = ρ s N A v/(2πr)            pr = ρ s L Ar w/(2πr)
pt = pd + pr = −ρ s Ya p/(2πr)
SPL = 20 log10(|pt| / 20 µPa)   Xpeak = √2 |velocity/s|
τ = −d arg(pt/U)/dω = Re(D′/D − Ya′/Ya − Zr′/Zr)
```

Primes are analytic derivatives with respect to s. The real part of
1/s vanishes on the positive imaginary axis. Compute the stable total
from p and check it against the complex sum (absolute 10⁻¹² Pa plus
relative 10⁻⁸). The chart shows summed radiation but individual peak
travel. No factor of L belongs on the excursion axis.

## Zeros, markers and limits

At lossless f0, Zr vanishes, p and pt vanish, and the two finite radiated
pressures cancel. SPL, phase and group delay are undefined at that sample.
Positive Rr moves the zeros of Mr s² + Rr s + 1/Cr away from the imaginary
axis. A finite dip can have negative local group delay. With a sealed
lossless cavity, finite suspension stiffness and no series capacitor,
the asymptotic low-frequency pressure varies as s². Removing the spring
first produces the inertive vent limit and changes that asymptote.
Leakage and a series filter also change the low-frequency behavior.

Use the 1,025 logarithmic samples from 10 Hz to 1 kHz plus in-band f0
and Fb. For F3/F6/F10 bracket the **last rising** crossing above f0 of
|pt| = ρ A B P U/(2πr M Re) × 10^(−loss/20), referenced to ideal
mass control as for the other enclosures. Refine by Brent's method on
pressure magnitude and insert the roots. No bracket means no marker.
This avoids assigning the low isolated lobe to the main passband.
An unusually high f0 can leave no eligible marker. Extrema in the
tooltips and limit checks are sampled. Very sharp peaks, grazing roots
and closely spaced crossings may be missed. Peaks are observable
features of the driven system, not a pole extraction.

## Balanced proposal

This is a numerical starting point for the available volume and actual
drive, including filter and losses. It requires known mechanical damping.
Use 33 logarithmically spaced candidates from max(10, min(0.45 Fs, Fmax))
to min(1000, Fmax) Hz, where Fs is the active resonance and Fmax the
zero-trim Fb. For each nonnegative trim evaluate every second grid point
plus in-band Fb and f0. Over 0.55–4 Fs clipped to the sampled band, minimize
mean squared dB distance from −10 log10(1 + (Fs/f)⁸) relative to mass
control. This fourth-order shape gives a nominal −3.01 dB knee at Fs.
Add the squared positive maximum boost in dB and squared positive dB
excesses 20 log10(peak/limit) over each available linear and mechanical
limit across the whole sampled band. Empty ranges and zero limits have no
proposal. These search bounds and weights are design choices. No exact
Butterworth response, global optimum, safe mass attachment or safe travel
is guaranteed. Neither volume nor entered values change without an edit.

## Verification and open questions

The independent dense complex matrix retains i, v, p and **one velocity
per physical radiator**. It compares all state variables, input impedance,
radiated pressures and excursions, and differentiates the complex pressure
ratio numerically for delay. With RMS phasors the power check is

```text
Re(U conj(I)) = N (Re(Zc)|i|² + Rm|v|²) + Re(Zf)|I|²
              + L Rr|w|² + Re(Ya)|p|²
```

Tests include symmetric wiring, small and large boxes, voltage scaling,
a fractional coil, a series filter, mechanical nulls, the high-mass
closed-box limit and the compliant inertive vent limit. Matrix tolerances
are 3×10⁻¹⁰ relative and 2×10⁻¹¹ absolute in SI. Delay uses 10⁻⁶ relative
and 10⁻⁸ s absolute. These are mathematical checks. Catalogue comparisons
check parameter conventions. Neither measures acoustic performance.

For two damped radiators and a Leach coil with exponent 0.61, the
[independent matrix test](../../tests/test_passive.py) compares five
distinct samples near 20, 40, 100, 500 and 1000 Hz. At nonzero total
pressure P and positive frequency f, use the phase of a local ratio
to avoid subtracting wrapped phase angles directly.

```text
delay ≈ −arg(P(f(1+h)) / P(f(1−h))) / (4πfh)
```

Relative steps 10⁻⁵ and 10⁻⁶ must agree within 10⁻⁸ s. The analytic
delay must match the finer estimate within 10⁻⁹ s. This checks the
frequency dependence of the coil independently of its analytic
derivative. It does not define delay at pressure zeros.

Open work includes controlled measurements of sealed leakage, suspension
creep and nonlinearity, actual mounting and trim limits, unequal tolerance
effects, separation and mutual radiation, internal modes and near-field
summation. This uniform-pressure model assumes a rigid box and small
signals. It excludes thermal compression, room gain and baffle diffraction.
