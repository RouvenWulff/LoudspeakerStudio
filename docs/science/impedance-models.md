# Selecting a loudspeaker impedance model

## Decision for Alpha 7

[Closed Box](closed-box.md) uses positive Re and the resolved free-air
motor. Use a uniquely solvable passive fractional coil if both total
impedance magnitudes Z1k and Z10k pass the checks below. Otherwise use
the stated series Le. Without Le, explicitly identify the resistive
approximation. An entered zero Le explicitly suppresses inductance in
the classical branch. With all four fields the pair has priority when
accepted. Le is never added twice. Retain unused inputs and report the
reason. Missing required motor data can leave classical markers alone.

This is a low-frequency model choice. A mounted driver measurement
already contains a load. An existing FRD or ZMA is never inspected, even
if its description says free air. There is no new importer, parameter
identification or measured Crossover load replacement.

## Evidence from other programs

These are documented interfaces and conventions. No executable or
proprietary implementation was used as a numerical reference. Where a
source does not document the internal phase rule, losses, mutual loads,
cutoff reference, distance or combination of multiple units, leave those
details unknown. Features can differ by version.

| Evidence and location | Relevance to this decision |
| --- | --- |
| [AJHorn 7 §4.1 pp.23–24](https://aj-systems.de/download/AJHorn7Handbuch.pdf#page=24) | Rdc, free resonance including air, Qes, Qms, Vas, Sd, linear travel, power and two total impedance magnitudes. Documents the problem of a variable coil and a simplified Rdc substitution. No verified complex reconstruction from the pair. We keep empty points empty. |
| [WinISD Pro help mirror, driver editor and cone excursion](https://studylib.net/doc/27503817/winisd-0.7---loudspeaker-design-manual) | T/S entries and a semi-inductance parameter. Excursion conventions include peak and RMS under specified drive. This source is a reproduced manual. No assumption of identical damping or drive normalization. |
| [VituixCAD 3 help, Enclosure, Impedance models and Calculate T/S parameters](https://kimmosaunisto.net/Software/VituixCAD/VituixCAD_help_30.html) | Documents an exponential two-point option and extended Le, Leb, Ke and Rss, plus free-air fitting. Provides a common source voltage and source resistance. These options require different evidence. Their internal phase implementation is not inferred here. |
| [Hornresp guide pp.12 and 146](https://petoindominique.fr/pdf/hornresp_manual.pdf#page=12) and [help mirror, response windows](https://pt.scribd.com/document/780513269/Hornresp-Help-File) | Sd, Cms, Mmd, Bl, Rms, voltage and radiation geometry. Describes acoustic impedance, normalized 1 m output and individual one-way diaphragm displacement for identical units. Distinguish Mmd from air-loaded Mms. No horn loading or phase offset is carried over. |
| [LspCAD 5.25 pp.22, 27–28](https://www.ijdata.com/LspCAD_5.25_eng.pdf#page=27) | Separates Mms and Mmd and includes suspension loss. Optional Reb parallel to Leb in series with Le. A single measured inductance cannot identify this circuit. |
| [LEAP 5 Enclosure Shop application example, Voice Coil July 2022 p.3](https://www.scan-speak.dk/datasheet/reviews/38WE-8582T00_VoiceCoil_2022-7.pdf#page=3) | An independent operator used a 1 V free-air data set for TSL and several levels for LTD. Evidence of a workflow only. Detailed proprietary solver and excitation-dependent losses remain unknown. |
| [Klippel electrical impedance](https://www.klippel.de/resources/measurements/transducer-parameters/electrical-impedance/) and [LPM, inductance models](https://docs.klippel.de/db-lab/latest/transducer-parameter-identification/lpm/lpm.html) | Complex terminal identification, LR-2, Leach and Wright alternatives. Blocked impedance and the electromechanical peak have different origins. These measurement tools do not define our closed-box SPL or cutoff reference. |

## Physical comparison

Use s = jω and positive-frequency RMS phasors. Re is the DC resistance.
The blocked coil impedance Ze = Re + ZL includes excess reactance and
loss. Total free-air impedance includes motion. The motional term must
change with the load. See [Dodd, Klippel and Oclee-Brown §2.1.1–3,
p.3 and model comparisons](https://www.klippel.de/fileadmin/klippel/Bilder/Know-How/Literature/Papers/Voice_Coil__Impedance_04.pdf#page=3),
[Leach on lossy inductance](https://aes.org/publications/elibrary-page/?id=11074)
and [Leach §6.17](https://www.leachlegacy.ece.gatech.edu/ece4445/downloads/sp01/vcimp.pdf).
The Wright formulation follows the separate real and imaginary powers
reported by Dodd et al., citing J. R. Wright, *An Empirical Model for
Loudspeaker Motor Impedance*, JAES 38, 1990. The comparison below concerns
small signals around rest, without a displacement-dependent coil.

| Model | Identification, passivity and cost | Bass, upper band and future use |
| --- | --- | --- |
| Re only | Common DC datum. Positive, unique and constant. | Useful when excess impedance is small. Cannot describe coil rise, loss or phase toward 1 kHz or above. Poor general Crossover load. |
| Re + s Le | Common catalogue pair. Unique for the stated Le, nonnegative storage. One multiply per bin. | Useful baseline at low frequencies. A large Le can change damping and delay. Extrapolation can exaggerate reactance above the test band and misses extra resistance. |
| Re with Z1k and Z10k | These are observations, often available only from a graph. Two magnitudes alone admit infinitely many phases. No standalone interpolation is justified. | Modal features, an existing box, coil temperature and a weak rise can dominate. Use only under an explicit model. No independent Crossover phase evidence. |
| Leach | ZL = A (s/ω1)^n. Coefficients are uncommon. Two scalar unknowns, fixed phase nπ/2. Positive real for A > 0 and 0 < n ≤ 1. One bounded root search then vector powers. | Often improves upper bass and the rise toward 1 kHz. A single slope misses changes of mechanism above 1 kHz. No general superiority at resonance. |
| LR-2 | ZL = sLe + sL2 R2/(R2+sL2). Positive elements give a passive rational circuit. Three unknowns need richer data, conditioning degrades outside the bend. Cheap evaluation. | Separates low and high inductance and a saturating loss. Useful for poles or conductive motor structures if independently identified. Crossover accuracy needs complex validation. |
| Wright | ZL = Kr ω^er + j Kx ω^ex. Four uncommon coefficients. Two powers per bin. Fit with complex data over a declared band. Independent powers do not ensure causal broadband continuation. | Can follow curved loss/phase trends and outperform one slope in the fitted range. Low-frequency extrapolation, magnet dependence and out-of-band behavior require new evidence. |

Conductive caps and shorting rings can change both slope and loss.
None of these choices follows from magnet material or a product label.
Very low-inductance motors give little leverage for a magnitude-only fit.
A transfer used in a future crossover must also establish polarity,
timing, bandwidth and loading. There is no present claim of accuracy
above 1 kHz.

## Conditional two-point solution

[Implementation](../../src/loudspeakerstudio/simulation/voice_coil.py).
At ωi = 2π times 1000 or 10000 Hz, take zi from the explicit fields and

~~~text
bi = Re [1 + (ωs/Qes) / (s + ωs/Qms + ωs²/s)]
θ = nπ/2                     pi = Re{bi exp(−jθ)}
di = zi² − |bi|²             xi = √(pi² + di) − pi
g(n) = ln(x2) − ln(x1) − n ln(10)
~~~

This assumes a free-air piston motor at both anchors. Solve |bi + xi exp(jθ)| = zi.
Require zi > |bi|, giving exactly one positive radius for any fixed
angle. For positive projection use di/(√(pi²+di)+pi) to avoid cancellation.
Write ui = −Im{bi exp(−jθ)}/zi. Differentiating gives
d ln(xi)/dθ = ui/√(1−ui²), increasing in ui. Require
Re{b1}/z1 ≥ Re{b2}/z2 and Im{b1}/z1 ≤ Im{b2}/z2 with Im{b1} ≤ 0.
Then u1 ≥ u2 on the whole quadrant, so g decreases at least as fast as
−ln(10). Require g(0) > 0 and g(1) ≤ 0. Solve by bracketing,
A = x1 and ω1 = 2π·1000 rad/s. These are sufficient conditions.
Reject ambiguous, unsupported and nonfinite cases. No extrapolated
phase is an independent observation. This is our derivation, with no
claim to reproduce AJHorn or VituixCAD.

## External evidence and uncertainty

The external research archive contains the scripts, per-band CSVs and
the independent force and pressure check. The following summaries refer
to this study only. No raw third-party curves or user records are part
of the repository.

Six published blue magnitude traces were sampled from Scan-Speak p.1
for [18W/8434G00](https://www.scan-speak.dk/datasheet/pdf/18w-8434g00.pdf),
[22W/8534G00](https://www.scan-speak.dk/datasheet/pdf/22w-8534g00.pdf),
[26W/8534G00](https://www.scan-speak.dk/datasheet/pdf/26w-8534g00.pdf),
[30W/4558T00](https://www.scan-speak.dk/datasheet/pdf/30w-4558t00.pdf),
[18W/8531G00](https://www.scan-speak.dk/datasheet/pdf/18w-8531g00.pdf)
and [15W/8530K00](https://www.scan-speak.dk/datasheet/pdf/15w-8530k00.pdf).
This includes midwoofers and high-excursion bass units. Pixel pitch
at 180 dpi is about 0.73% in frequency and 0.113 dB vertically, about
1.31% in magnitude. Stroke width and missing bins add uncertainty.
One 10 kHz anchor was read at the nearest available 10.146 kHz, using
that frequency in the research fit only. Free-air mounting for impedance
is a hypothesis. The default 320 L, 1 m, 2.83 V SPL setup in
[Technical Note 08 p.2](https://www.scan-speak.dk/datasheet/tech/Scan-Speak_Technote08_Datasheet-explained.pdf#page=2)
does not prove identical mounting for the impedance trace.

Median across six per-driver RMS magnitude errors in Ω on withheld points

| Model | 10–100 Hz | 100–300 Hz | 300–1000 Hz | 1–10 kHz |
| --- | ---: | ---: | ---: | ---: |
| Re | 10.851 | 0.458 | 1.648 | 8.075 |
| Re + Le | 10.880 | 0.581 | 1.228 | 4.233 |
| Two-point Leach | 10.973 | 0.191 | 0.132 | 0.510 |
| LR-2 | 10.916 | 0.425 | 0.202 | 0.552 |
| Wright | 11.038 | 0.208 | 0.107 | 0.146 |

Compare with [Speakerbench unweighted L16RNX data](https://speakerbench.com/doc/sampledata.html),
using the [SEAS H1488-08 p.1](https://www.seas.no/images/stories/prestige/pdfdatasheet/h1488-08_l16rnx_datasheet.pdf)
as an 8 Ω catalogue hypothesis. The precise revision and specimen
conditions are unconfirmed. Complex RMS phase errors in degrees use the
wrapped argument of predicted divided by measured impedance.

| Model | 10–100 Hz | 100–300 Hz | 300–1000 Hz | 1–10 kHz |
| --- | ---: | ---: | ---: | ---: |
| Re | 10.38 | 6.49 | 16.42 | 36.48 |
| Re + Le | 10.29 | 1.76 | 2.70 | 23.60 |
| Two-point Leach | 10.17 | 0.81 | 0.87 | 2.87 |
| LR-2 | 10.28 | 1.49 | 1.98 | 2.38 |
| Wright | 10.18 | 1.18 | 0.92 | 1.03 |

Use alternate retained samples for LR-2 and Wright fitting from 300 Hz,
with relative magnitude residuals for sheets and complex residuals for
the ZMA. Withhold odd samples for scoring and exclude ±3% around both
anchors. Two-point Leach uses only the anchor magnitudes and catalogue
motor. The ZMA magnitudes were locally interpolated on log frequency
at the anchors. No phase was interpolated into a fit. Adjacent samples
are correlated. This tests prediction between samples, not unseen units.

At 300–1000 Hz in that ZMA case, magnitude RMS fell from 0.683 to
0.080 Ω and current-level RMS from 0.936 to 0.106 dB. At fixed mechanical
transfer, the current ratio also gives the change in pressure level.
The resonance peak remained near 39 Hz versus 45 Hz observed. Neither
coil choice fixes different suspension, mounting, temperature, level
or unit variation. Separate 320 L comparisons to digitized low-frequency
SPL gave 0.91–2.05 dB RMS deviations across the six sheets. No physical
test of a new cabinet, topology-controlled shorting-ring comparison or
cross-program run was performed. These results justify a conditional
estimate with explicit limits, not an absolute error guarantee.
