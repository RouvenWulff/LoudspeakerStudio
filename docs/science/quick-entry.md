# Quick Entry parameter checks

Use the linear small-signal identities in [Texas Instruments SLAA857,
page 5, equations 18–22](https://www.ti.com/lit/an/slaa857/slaa857.pdf#page=5).
Require one consistent free-air measurement convention. Mms includes
the stated air load. Cms is suspension compliance, Rms is mechanical
resistance, Re is DC coil resistance and Bl is the magnitude of the force
factor. Use the simple resistive electrical damping convention at resonance.
An inductive or frequency-dependent loss model is outside these suggestions.

With ωs = 2πFs and B = √(Mms/Cms), the identities are

- ωs² Mms Cms = 1
- B = ωs Mms = 1/(ωs Cms) = Qms Rms
- Qes = Re B / Bl²
- 1/Qts = 1/Qms + 1/Qes

Solve the first identity for any missing term. Use the second for
Qms or Rms and the equivalent mass/compliance forms when Qms and
Rms are both known. With an independently supplied mechanical scale
use the third identity to suggest Qes, Re or positive Bl. Solve the last
identity for any single missing Q. Reject a nonpositive denominator.
Passive radiators use only the mechanical identities.

Read only the original inputs in each formula. Never substitute another
suggestion as input. Compare alternative results and entered values with
relative tolerance 10⁻¹² solely for numerical agreement.
For three explicit Qs also accept a total that rounds to the entered Qts
at its last retained display digit. This covers P-19 without altering
strict adoption checks for inferred parameters. Disagreement
may reflect datasheet rounding or different test conditions. Flag it,
preserve all entered values and disable adoption. Reject nonfinite or
nonpositive estimates. Work in SI using decimal intermediates at 50
digits and binary64 2π. Convert g, mm/N and mH by 10⁻³, cm² by 10⁻⁴
and litres by 10⁻³. The displayed preview is shortened. Explicit adoption
stores the full converted value and a snapshot of its origin in Notes.
Later edits never recompute the saved record.

For example, 40 g and 2.5 mm/N give ωs = 100 rad/s and B = 4 kg/s.
At Rms = 1 kg/s, Re = 4 Ω and Bl = 8 Tm the corresponding Qms and
Qes are 4 and 0.25. Entering both gives Qts = 4/17. These are analytical
test inputs. Physical validation of a manufacturer record is separate.

## Balanced nominal wiring

For N identical active drivers enumerate every positive divisor S of N.
Each of the P = N/S parallel branches contains S drivers in series.
For nominal impedance Z per driver, series addition gives S Z per branch.
The total admittance is P/(S Z), giving a nominal load of Z S/P.
Equal branch voltages and identical series strings give each ideal
driver the same excitation. Pure parallel uses S = 1 and pure series P = 1.
For six 8 Ω units, S = 1, 2, 3 or 6 gives 4/3, 16/3, 12 or 48 Ω.
Only the displayed label is rounded.

Exclude passive radiators. Do not combine mixed models or substitute Re
for an unknown rating. This calculation supplies no frequency-dependent
complex impedance or connection to Crossover.

Quick Entry leaves conversion of Vas, Sd and compliance through air
properties to the separate [sealed solver](closed-box.md).
Do not infer excursion limits, power, nominal impedance, inductance,
displacement or enclosure response. No solver uses suggestions implicitly.
