# Bass Reflex small-signal model

See [initial tuning and the optional series element](enclosure-alignment.md)
for the filtered extension and its separate validation.

[Operating guide](../user-guide/enclosure.md#tune-a-bass-reflex-enclosure) ·
[Coupled load](../../src/loudspeakerstudio/simulation/bass_reflex.py) ·
[Independent tests](../../tests/test_bass_reflex.py)

## Scope and evidence

[Thiele, Loudspeakers in Vented Boxes, Part I](https://aes.org/publications/elibrary-page/?id=2173)
describes the filter interpretation. [Small, Vented-Box Loudspeaker Systems,
Part I, Fig. 1, Eqs. 16–19 and pp. 319–320](https://pearl-hifi.com/06_Lit_Archive/14_Books_Tech_Papers/Small_Richard/Vented-Box-Loudspeaker-Systems-Part-I.pdf#page=4)
distinguishes the three losses relative to a blocked-driver resonator.
We derive the response below with the same [driver, signs, pressure and
timing reference](closed-box.md) as Closed Box. No alignment table, fitted
manufacturer correction, measured FRD or measured ZMA enters the solve.

Use SI, exp(+jωt), s = jω, ρ = 1.204 kg/m³, c = 343.2 m/s, K = ρc².
Use one common uniform pressure p behind N identical pistons, N = S P
with S units per series string and P parallel strings. Positive p denotes
compression. Both v and the vent volume flow Up are positive **out** of
the enclosure. U is the complex RMS voltage across the array after
[common series elements](enclosure-alignment.md#source-resistance).
The upstream input defaults to 2.83 V RMS. With A = Sd,
B = Bl and i the individual coil current, the equations are

~~~text
U/S = Ze i + B v                       I = P i
B i + A p = (Rms + s Mms + 1/(s Cms)) v
Ud = N A v                             Ud + Up + Ua + Ul = 0
p = (Rp + s Mp) Up                     Ul = Gl p
p = (Ra + 1/(s Cb)) Ua
~~~

Ze contains Re and exactly one [blocked coil model](impedance-models.md).
Keep the air-loaded Mms. The input impedance U/I includes one motional
term. The electrodynamic motor is reciprocal. The common pressure term
returns the acoustic force to **each** piston. All results share this load.

## Air and losses

Take the resolved net air V, geometric Fb, total free area At = m Ap
and effective length from the [single geometry calculation](enclosure-tuning.md#straight-ports).
Here m is the number of identical openings and Ap is the bore of one.
For a rectangle use width times height for flow and mass. The equal-area
radius applies only to the standard end estimates. Manual correction
already covers both ends. Physical length and walls enter the dimensional
volume balance once. Direct net volume bypasses all deductions.

~~~text
Cb = V/K                       Mp = ρ Leff / At
ωb = 2π Fb = 1/√(Mp Cb)        Gl = ωb Cb / Ql
Ra = 1/(ωb Cb Qa)              Rp = ωb Mp / Qp
~~~

Parallel identical ducts divide both the mass and the equivalent series
resistance by m compared with one branch at the same normalization.
The low-frequency reactive mouth loading is in Leff. No further radiation
mass is added. No explicit frequency-dependent radiation resistance or
mutual loading is solved. Compare [MIT 6.551J lectures 15–16](https://ocw.mit.edu/courses/6-551j-acoustics-of-speech-and-hearing-fall-2004/151f51f2eb85d88e6b68ad173dc5e932_lec_15_16.pdf),
[Norris and Sheng on flanged pipes](https://doi.org/10.1016/0022-460X(89)90756-6)
and [Jaouen and Chevillotte on compact openings and slots](https://arxiv.org/abs/1804.09391).

Each Q is a separate energy-to-loss ratio at the **ideal geometric** ωb.
This convention keeps the selected Q fixed under tuning edits and
recalculates the dimensional coefficient. Gl is a nonradiating shunt.
Ra is in series with the compliance. Its branch conductance is
ω² Ra Cb² / (1 + (ω Ra Cb)²). Rp acts on port flow. Empty Q means zero
dissipation in that path. Zero or negative Q is invalid. All empty gives
an ideal box and port, retaining the actual electrical and mechanical
losses. Do not model all three by adding reciprocal Qs at every frequency.

The initial Ql = 7 with Qa and Qp empty represents **one equivalent
estimated loss**. [Leach, vented design p. 1](https://leachlegacy.ece.gatech.edu/ece4445/downloads/ventedbox.pdf)
uses it as a starting point, particularly for medium boxes of about
57–85 L. Small reports leakage Q around 5–20, unobstructed vent Q around
50–100 and lined absorption Q around 30–80 in his examples. These are
context, not measured properties of this design. Reconsider Ql before
adding separately identified losses. Real losses depend on frequency,
volume, construction and level. The model omits any radiation from leaks.
This choice matters below tuning. A gap acting as another radiator would
require its own mass and complex pressure output.

## Elimination and numerical evaluation

Let ωs = 2π Fs, dm = ωs/Qms, de = ωs/Qes, a = Ze/Re − 1 and
k = ωs² N Vas/V. Define the following polynomials.

~~~text
b = 1 + s Ra Cb                r = s + Rp/Mp
y = s + Gl b/Cb                E = r y
D = E + ωb² b                  H = (s² + dm s + ωs²) D + k s r b
G = (1 + a) H + de s D         Zin = Re (S/P) G/H
J = P ωs √(Vas/K) √(de/Re)     F = J U s/G
Ud = F D                       Up = −F ωb² b
Ut = Ud + Up = F E
~~~

Continuity gives Up/Ud = −ωb² b/D. Substitution of p into the mechanical
equation adds k s r b to the free driver polynomial times D. Multiplying
through before division avoids a singularity at the ideal motion null.
The total uses the factored complex sum E to retain small differences.
This is the same pressure node that a future passive device would load.

For each of Ud, Up and Ut use p_obs = ρ s Uflow/(2π · 1 m), at one
compact coincident half-space observation point. Compute SPL only after
forming the corresponding complex pressure, relative to 20 µPa RMS.
An exact pressure null has undefined phase and no finite dB value.
The driver displacement is Ud/(N A s). Plot √2 times its magnitude per
cone. With no identifiable Sd, withhold cone travel. The total volume
flow and port speed remain identifiable through Vas and Fs.

The system group delay is −d arg(p_total/U)/dω. Use a dot for d/d ln ω.
Since p_total/U is proportional to s² E/G, evaluate Im(Ġ/G − Ė/E)/ω
on the continuous phase branch, with ȧ = n a for coil exponent n.
No propagation term or phase difference of wrapped samples is added.

For ideal ports and air E = s². The finite low-frequency determinant
gives fourth-order roll-off (about 24.08 dB/octave). A single finite Rp
or Gl introduces a third-order limit. With both, the two observed
radiators can give second order. The missing leak flow is dissipative.
At Fb with all three losses disabled D vanishes, Up remains finite.
Closing the port means zero duct admittance at fixed net V. Without
air losses the remaining load reduces to the sealed spring.

The real power identity with RMS phasors is

~~~text
Re{U conj(I)} = N (Re{Ze} |i|² + Rms |v|²)
                + Gl |p|² + Ra |Ua|² + Rp |Up|²
~~~

The ideal pressure observer is one-way. Adding its predicted power as a
second radiation load would break this identity.

## Levels, markers and port velocity

F3, F6 and F10 use the first rising crossing from the low side through
1 kHz of |s² E/G| = 10^(−loss/20), relative to the same ideal mass
reference ρ J/(2π · 1 m). This convention can select an early lobe on
a rippled response. It never uses the visible maximum. Refine sign changes
of analytic log-frequency slopes with Brent's method, using the derivative
of squared travel at a null. Add resolved extrema, Fb and crossings to the
1025-point logarithmic grid. The search includes 257 low-side samples
below 10 Hz for cutoffs. The finite mesh can miss nearly coincident roots.
Extrema for speed, travel and global Zmin include 10 and 1000 Hz. Show
a resonance triplet only for two resolved interior impedance maxima with
one intervening minimum. Report a unique interior travel dip separately.
The maximum port SPL frequency can differ from peak speed because the
pressure transfer includes s. None of these markers defines geometric Fb.

Plot the one-way peak of the section-averaged axial speed,
√2 |Up/m|/Ap = √2 |Up|/At, in m/s. The editable 17 m/s default is a
rounded engineering screen near Mach 0.05 (17.16 m/s here). It is no
universal limit. Compare the [discussion of the 17 m/s convention](https://ohmicaudio.com/encyclopedia/enclosures/port-airflow-compression/),
[Vanderkooy, AES 4748](https://aes.org/publications/elibrary-page/?id=8432),
[Bezzola et al., AES 10311](https://aes.org/publications/elibrary-page/?id=20683)
and [Yamaha's aeroacoustics research](https://www.yamaha.com/en/tech-design/research/technologies/bassreflex/).
Diameter, shape, rounding at both mouths, frequency, air displacement,
local separation, compression and excitation spectrum all matter.
A linear prediction below the guide cannot certify silence.

## Limits and external comparisons

The 10–1000 Hz display is not a validity guarantee. Require small kL and
compact port, piston and spacing dimensions relative to wavelength.
Long ducts support longitudinal waves. Narrow slots, adjacent walls,
unusual flares, shared walls and tight spacing can alter loading. The
[KEF LS50 paper, Appendix 2 Fig. 29](https://assets.kef.com/documents/ls50/20-KEF-LS50-Collection-WhitePapers.pdf#page=9)
varies placement and filling. [KEF R Series](https://assets.kef.com/uploads/cm/r2018_whitepaper_en.pdf#page=9)
also discusses unwanted duct output. These do not identify a general
position correction. No rear-port phase flip, explicit differential
path, room gain, cabinet modes, pipe resonances or diffraction is assumed.

[VituixCAD help, Enclosure](https://kimmosaunisto.net/Software/VituixCAD/VituixCAD_help_30.html)
exposes Qa, Ql and Qp. Names alone do not establish equal normalization.
[AJHorn 7 pp. 23–26](https://aj-systems.de/download/AJHorn7Handbuch.pdf#page=24)
accepts two impedance magnitudes and describes chamber and duct damping
with β coefficients and channel dimensions. There is no established
one-to-one conversion to these Qs. Match voltage, space, distance, net
volume, acoustic mass and driver basis. Record the actual end and loss
conventions. Compare ideal cases first, then vary one loss at a time.
Do not infer identical high-frequency behavior from matching Fb.

The independent dimensional solve uses complex current, velocity,
pressure and flow. Tests use relative 2×10⁻¹⁰ and absolute 2×10⁻¹²
for those quantities, 2 ns absolute for a central phase derivative
and relative 10⁻¹⁰ for real power. A separate local comparison over
181 networks and 17,787 samples gave worst absolute differences of
6.28×10⁻¹⁵ Pa, 4.04×10⁻¹² Ω, 4.34×10⁻¹⁸ m peak and 1.34 ns.
That verifies reduction of the circuit. It does not validate a physical
cabinet. Joint review of sealed and vented cases remains open, including
the earlier [roughly 11 Ω low-band RMS discrepancy](impedance-models.md#external-evidence-and-uncertainty),
resonance shifts, catalogue inconsistencies, physical measurements and
the maintainer's AJHorn comparison.
