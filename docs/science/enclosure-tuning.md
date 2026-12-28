# Enclosure tuning

The geometry stage estimates small-signal tuning only. The
[Bass Reflex response](bass-reflex.md) consumes the resolved values and
introduces losses separately. The [passive radiator response](passive-radiator.md)
uses the same volume and a separate mechanical branch. Assume a rigid enclosure,
uniform pressure, linear restoring forces, negligible loss and wavelengths
long compared with the relevant dimensions. Hold active diaphragms fixed.
No SPL, impedance, damping, response peak, system cutoff, excursion or
operating limit follows from these numbers alone.

Use SI throughout. Millimetres, grams and litres scale by 10⁻³ to m, kg
and m³. Square centimetres scale by 10⁻⁴ to m². Frequency is in Hz and
angular frequency is ω = 2πf. For air at 20 °C and standard pressure use
c = 343.2 m/s and ρ = 1.204 kg/m³ from the [University of Michigan acoustics
text, chapter 1, air properties table](https://public.websites.umich.edu/~mejn/tsom/chapters/chapter1.pdf).
Do not adjust these values to match a rounded datasheet.

## Straight ports

The following low-frequency length and correction apply to Helmholtz
tuning only. The [longitudinal duct reference](internal-modes.md#longitudinal-duct-frequencies)
uses the physical length and a separate termination model.

The acoustic compliance of the net cavity is C = V/(ρc²). One port of
open area S and effective length x has inertance ρx/S. N identical,
independent necks in parallel give M = ρx/(NS). Setting the reactive
terms equal gives

```text
Fb = 1/(2π√(MC)) = c/(2π) √(NS/(Vx))
x = L + δ
K = NS (c/(2π Fb))² = Vx
```

See [MIT 6.551J lectures 15–16](https://ocw.mit.edu/courses/6-551j-acoustics-of-speech-and-hearing-fall-2004/151f51f2eb85d88e6b68ad173dc5e932_lec_15_16.pdf)
for the acoustic circuit and [Tunable Helmholtz Resonators Using Multiple
Necks](https://www.mdpi.com/2072-666X/14/10/1932) for multiple necks.
Ignore mutual radiation and interactions between openings.

### Openings

For a circular bore, S = πr² with internal radius r. Use the low-frequency
limit for a thin-walled free termination (0.6133r) or an ideal infinite
flange (0.8216r) **per opening**. See [Southampton, section 1.3.3](https://eprints.soton.ac.uk/198723/1/P2673.pdf)
and [Norris and Sheng on the infinite flange](https://doi.org/10.1016/0022-460X(89)90756-6).
Sum the two ends of one duct. Two free ends give δ = 1.2266r, a flange
and a free end give 1.4349r, and two flanges give 1.6432r. The mixed
case is the default for a flush exterior and clear interior. Manual input
replaces this entire sum for each identical port. Never multiply δ by N.
The end choice specifies acoustic loading independently of wall thickness.

For a rectangle use the actual S = wh and an equal-area radius √(S/π)
only for the standard end estimates. This is an engineering approximation,
especially for the unflanged end. [Jaouen and Chevillotte](https://arxiv.org/abs/1804.09391)
discuss similarities among compact opening shapes and the exception for
slit-like geometries. Their study does not validate this substitution for
arbitrary rectangular ports. Always display the aspect ratio and warn
about slots. No universal aspect-ratio cutoff is established here. For a
slender opening obtain an independently justified total correction before
relying on a prediction. A manual correction cannot capture all slot losses.

### Displacement and inverse solution

Assume a straight, constant section normal to a flush front panel of
thickness t, including any front override. L runs from the exterior face
to the interior mouth. Under this mounting L ≥ t. With wall thickness u
the outer footprint A for all ports is Nπ(r+u)² or N(w+2u)(h+2u).
The assembly occupies A(L−t) inside the chamber. This includes air inside
the duct and its walls. The panel was already excluded from gross volume.
Acoustic corrections have no physical displacement.

For N equal ducts through different mounting panels, each duct of
outer area A/N occupies (A/N)(L − tᵢ). The sum uses the mean thickness,
but every duct must reach its own inner face. Check L ≥ max(tᵢ) before
accepting the balance. Equality is a flush bore. Its end correction is
still an approximation. Unlike ducts can have individual displacements,
but a common response still requires matching ducts.

A nominal volume calculation alone does not establish a clear path.
The [installation check](../../src/loudspeakerstudio/application/rooms.py)
checks saved openings individually. A known collision along a duct
or across its outlet blocks the installed response, linked terminal
response and cavity reference. At a flush brace, any positive overlap
of the open bore with solid stock obstructs the exit. A recess or hole
must leave the bore clear. For perpendicular circular ducts, clip each
cross section to the axial interval of the other duct and intersect the
remaining chords on their common transverse axis. See the
[installation regressions](../../tests/test_port_clearance.py).

Suggested drawing positions are provisional. A basket need not fill its
bounding box. Unknown mounting data and uncertain envelope overlap
leave nominal tuning available if the acoustic inputs suffice. Pairwise
collision checks are limited to 512 parts. A positive gap does not prove
a particular radiation impedance. No proximity correction is applied.

In Net Volume use the entered V unchanged. Direct inversion gives
L = K/V − δ. The mounting estimate is informational and may be absent
without dimensions. In Dimensions let V₀ be the positive gross internal
volume less known active driver, radiator and extra displacements.
Apply overrides per instance before summing. Omitted displacements
contribute zero to the balance only. The result can overestimate the
available air volume. When the port displacement is unknown, display V₀
and withhold Fb until the required geometry and end correction are known.
When only the correction is missing, deduct the known physical port.
Fixed length gives
V = V₀ − A(L−t). With a target frequency solve simultaneously

```text
B = V₀ + A(t + δ)
V = B − Ax
Ax² − Bx + K = 0
D = B² − 4AK
x = 2K/(B + √D)
L = x − δ
```

Use the shorter root. It joins the fixed-volume limit K/V₀ continuously
as A tends to zero and lies on the branch where increasing length lowers
Fb. The other root consumes at least half the extrapolated B in Ax, with
displacement dominating the tuning trend. It is not a unique conventional
inverse. Reject switching a long-branch design to target if it would change
the design. At D = 0 both roots coincide and tuning is ill-conditioned.
Negative D, nonpositive length, failed panel penetration in Dimensions or
nonpositive V block the result. A closed-form solution avoids iteration.
Use 50-digit decimal arithmetic with the binary64 π constant and verify
the inverse frequency to relative 10⁻¹². Mode adoption keeps prior inputs
equal within relative 10⁻¹³ and checks length continuity at 10⁻⁹.

Check clear depth and a necessary front footprint condition where available.
These warnings cannot establish clearance, port packing or location.
Flag short ducts (L smaller than the minor bore dimension) and a phase
span of at least one radian over the largest bore dimension or effective
length as screening hints only. These are engineering flags, not validated
accuracy boundaries. Do not model flares, folds, shared walls, corners,
finite baffles, nearby boundaries, standing waves or leakage.

### Fabrication length

For a new target compute the continuous solution first. Compare positive
integer millimetres immediately below and above it. For each one solve
the fixed-length forward problem including its own displacement when
the cabinet sets the volume. Reject invalid candidates and known
dimensional collisions. Minimize absolute frequency error, preferring
the shorter length on an exact tie. Retain the requested frequency.
Use the realized net volume, length and Fb everywhere downstream.
The continuous residual check above applies to legacy continuous targets.
Physical inputs already stored as fractions remain unchanged. See
[automatic screening](enclosure-alignment.md#port-screen).

### Linked cabinet dimension

For requested net air volume V, add the known installed displacements
and the entire active port displacement to obtain required gross volume.
For target tuning evaluate the direct port equation above at V first.
Divide gross volume by the product of the other two fixed clear dimensions.
Add the two panel allowances for the chosen axis and, for height, the bottom
recess. Missing optional displacements follow the normal balance policy.
Missing required port geometry prevents a fit.

Run the ordinary dimensional balance on the stored candidate. Reject
invalid geometry, failed tuning, rear-wall or footprint violations and a
relative volume discrepancy above 1e-12. This also rejects a solution on
the wrong coupled root. This consistency check cannot certify placement or
clearance between individual components. Direct volume remains independent
until explicit transfer.

### Geometric cabinet proposals

The V6.5 product study defines the visual comparison and the illustrative
placement assumptions. The approved refinement uses these dimensionless
starting proportions for **clear** H, W and D. They are interface presets
chosen to give visibly different proportions. They imply no acoustic
optimization, required ratio or construction standard.

| Preset | H | W | D |
| --- | ---: | ---: | ---: |
| Compact | 1.20 | 0.85 | 1.04 |
| Floorstanding | 2.70 | 0.59 | 0.63 |
| Low Profile | 0.60 | 1.65 | 1.01 |

1. Use the same required gross volume as the linked dimension fit.
   Add known active displacements to the prescribed air volume, including
   the straight port evaluated at that target. Missing optional displacement
   contributes zero. Keep the existing front panel penetration, end
   correction and branch checks.
2. Assume one vertical stack of active drivers on the front and a
   separate stack of radiators on the rear. Low Profile uses horizontal
   rows. For known outside diameters reserve 8 mm around and between
   openings in the clear face. Place the front ports in a row below the
   active drivers including the duct walls. Require one internal opening
   width behind the duct. Check available depth for each known mounting
   depth measured from its outer panel. These are illustrative layout
   bounds from the study. They do not prove a collision-free assembly.
   No dimensions are inferred from acoustic data. Unspecified hardware
   leaves the check incomplete. Check opposing components, wiring, joints,
   cutouts, bracing and manufacturer clearances separately.
3. Scale free dimensions by the common factor whose power equals the
   remaining volume divided by the product of free ratios. The exponent
   is the number of free axes. If a minimum binds, fix the most restrictive
   axis at its bound and repeat on the remaining axes. Add the actual
   panel allowances and bottom recess to obtain the outside solution.
4. Evaluate the at most eight adjacent integer-millimetre combinations
   that respect the bounds. Prefer the closest gross volume. Recompute
   the actual balance and tuning with the normal forward calculation.
   Block invalid fits and relative net deviations above **0.5%**. This
   construction preview limit allows half a millimetre on a 100 mm
   clear axis with the other axes fixed. The final check covers all
   axes and coupled port effects together. It changes no solver tolerance.
   Show the actual deviation even within this limit.
5. The comparison never writes geometry. Adoption rechecks the proposal,
   switches to Dimensions and keeps the original direct volume, enclosure
   and instance IDs, electrical connection, overrides and tuning inputs.

Independent regression references use integer millimetre volumes for
5, 10, 20, 35, 50, 80 and 120 L. A separate frequency bisection verifies
target-tuned circular and rectangular ducts. See
[proposal tests](../../tests/test_cabinet_proposals.py).

## Passive radiators

Use project moving mass Mms including its stated air load, suspension
compliance Cms, and effective area Sd. Use one model and the same additional
mass m ≥ 0 per unit. No second air mass is added. The first unit starts unloaded.
A cleared mass is unknown. The source parameters and limits remain intact.
The response resolves missing parameters and checks travel separately.
See [Klippel application note 57](https://pearl-hifi.com/06_Lit_Archive/15_Mfrs_Publications/24_Klippel/Application_Notes/AN_57_Passive_Radiator_Measurement.pdf)
for the diaphragm and pressure model and [SB Acoustics on added mass](https://sbacoustics.com/wp-content/uploads/2018/05/Adding-mass-to-passive-radiator.pdf)
for mass loading. The following lossless reduction follows from force balance.

For displacements yᵢ with consistent outward sign the enclosed air generates
pressure −ρc² Σ(Sⱼyⱼ)/V. Multiplying by area gives each restoring force.
For N identical, equally loaded diaphragms in the common pressure mode

```text
k = 1/Cms + Nρc² Sd²/V
Fb = √(k/(Mms + m))/(2π)
m = k/(2π Fb)² − Mms
```

Fb is the natural frequency of the loaded radiator and cavity with active
diaphragms blocked. Free-air resonance excludes the chamber stiffness.
The inverse gives **added mass per radiator**. Reject negative mass. At
the exact unloaded frequency preserve zero. Never silently force unequal
loads to match. Require one project driver UUID and one stored trim.
Keep different historical assignments unchanged until explicit repair.
The legacy calculation below supports regression checks only.

Let Mᵢ = Mmsᵢ + mᵢ. In mass-normalized coordinates the squared angular
frequencies are eigenvalues of

```text
diag(1/(Mᵢ Cmsᵢ)) + q qᵀ,   qᵢ = √(ρc²/V) Sdᵢ/√Mᵢ
```

Group equal free squared frequencies using the sum of qᵢ² in each group.
Orthogonal motions within a group change no net air volume. Report the
remaining pressure-coupled modes, without inventing a unique Fb when
several exist. Reject nonfinite or unresolved eigenvalues (smallest
at or below matrix size times binary64 epsilon times the largest).
Losses and excitation can alter measured peaks. The model establishes no
safe trim weight, suspension limit or mounting strength.

## Independent checks

A 500 × 250 × 280 mm clear box gives 35 L before port displacement.
Use a 19 mm panel and 2 mm duct walls. The tests evaluate an acoustic
mass/compliance circuit and independently bisect its physical length
over 20–1,000 mm for a 38 Hz target.

| Configuration | Physical length | Net volume |
| --- | ---: | ---: |
| One 60 mm bore, mixed ends | 125.517003 mm | 34.657336 L |
| Two 45 × 40 mm bores, mixed ends | 182.544654 mm | 34.294795 L |

At a fixed 160 mm length the circular port occupies 0.453596 L and gives
34.678786 Hz. With an explicit 35 L net input it gives 34.453337 Hz.
For 150 cm², 40 g original mass, 20 g added per unit and 1 mm/N at 35 L,
the independent parallel-compliance calculation gives 28.408641 Hz for
one radiator and 34.524342 Hz for two. Unequal loads are checked against
the two-degree-of-freedom characteristic determinant. These checks cover
the equations and conversions. Rounded manufacturer inputs can disagree
with each other. Do not infer missing values or claim measured accuracy
without physical validation.
