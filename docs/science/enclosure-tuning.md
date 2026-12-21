# Enclosure tuning

Phase 8.2.4 estimates small-signal tuning only. Assume a rigid enclosure,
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

## Passive radiators

Use project moving mass Mms including its stated air load, suspension
compliance Cms, and effective area Sd. Each instance has additional
mass m ≥ 0. No second air mass is added. A new instance starts unloaded.
A cleared mass is unknown. The source parameters and limits remain intact.
Free-air Fs, Rms, Qms, Xmax, Xmech and Vas are descriptive here.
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
loads to match. Require matching manufacturer, model, mechanical data and
stored loading for the common inverse. Differing parameter records are
handled conservatively, even if they have similar names.

For different radiators or independent loads retain the fixed inputs.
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
