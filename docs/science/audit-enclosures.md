# Boundary cases in enclosure calculations

## Travel and port sizing

[Screening](enclosure-alignment.md#port-screen) compares the one-way
peak displacement above Fb with Xmax. In a linear system the peak scales
with the absolute drive voltage. For nonzero motion, a limit of zero thus
excludes every positive drive. The automatic bore recommendation is
unavailable even if rated power is known. A missing limit leaves the
thermal or reference-only estimate available. A manually chosen geometry
remains useful for evaluating the nominal small-signal response.

## From physical ports to nominal tuning

[Helmholtz tuning](enclosure-tuning.md) assumes free communication with
the chamber. For equal, straight ducts of individual outer area A, the
volume occupied inside the chamber is A times the sum of L − tᵢ. Hence
the mean mounting thickness suffices for volume **only** when the common
length L reaches every inner face. The admissible lower bound is the
maximum thickness, including equality. A flush bore may still be a poor
approximation to two isolated terminations.

Write x = L + δ, Q = NA, and V = B − Qx as in the
[inverse solution](enclosure-tuning.md#displacement-and-inverse-solution).
The product Vx has derivative V − Qx. At the lower bound the solver
accepts the exact boundary when V > Qx and its forward frequency rounds
to precisely the selected binary64 target. This retains the branch where
tuning decreases with length. Direct net volume has constant V and no
quadratic branch. No negative penetration is tolerated for a physical
balance. Fabrication mode still evaluates real integer millimetres.

The volume ledger is separate from mounting clearance. Physical evaluation
checks saved openings individually, even in net volume mode. The actual
mounting panel sets each penetration. Touching outside rims alone do
not obstruct a free bore. A conflict at an opening, along a
duct or at its exit prevents using that installation for response,
linked low-frequency extension and cavity evaluation. Duct walls matter
for the body, while a flush brace must leave the bore open. Positive
overlap with a solid matters even if it covers only part of the mouth.
For perpendicular round ducts, intersect each disk with the axial interval
of the other duct and compare their projected chords on the remaining
axis. A pair of overlapping driver and duct envelopes alone cannot prove
that a basket fills the envelope. Proposed locations and incomplete
installation data are provisional. Unplaced designs can still be evaluated
as nominal designs. Neither a positive gap nor a successful fit proves
a particular radiation impedance. No empirical proximity correction is
applied. Ports with unlike dimensions still require a common geometry
for a shared response.

## Repeated eigenfrequencies

For [rigid rectangular modes](internal-modes.md), the squared spatial
frequency is Σ nᵢ²/Lᵢ². Each stored decimal length is rational. Clearing
the denominators once gives integer keys for this sum. Equal keys
identify one eigenspace while every order retains its own shape. For each
key, compute the squared frequency including the decimal speed of sound
as an integer ratio. Take its binary64 square root and compare the
result with the inclusive frequency ceiling. The enumeration margin
only bounds the integer search. It does not decide equality. Rounding
the ratio before the square root can move the reported frequency by
one binary64 step relative to a single high-precision rounding.
Even identical binary64 frequencies cannot merge distinct keys.

At a corner each axial order contributes 2 to the point-pair projection.
For 150 × 450 × 237 mm and c = 343.2 m/s, orders (1,0,0) and (0,3,0)
both give 1144 Hz. Their corner weight is 4. Moving the receiver to the
opposite end of the first axis gives zero. These are geometric projections,
not radiated levels. See Kuttruff, *Room Acoustics*, 6th ed., chapter 3.

## Passive radiators

Use [uniform chamber pressure](enclosure-tuning.md#passive-radiators)
and masses including the individual added load. In mass-normalized
coordinates the squared angular frequencies are eigenvalues of

```text
D + u uᵀ,  Dᵢᵢ = 1/(Mᵢ Cᵢ),  uᵢ = Sᵢ √(ρc²/(V Mᵢ)).
```

In a repeated diagonal block only the component parallel to u changes
the total volume. Orthogonal combinations remain mechanical modes with
zero pressure. Replace that block by one coordinate with squared coupling
Σ uᵢ². Determine equality from the exact decimal mass sum and compliance
product, including any added mass. A near match remains distinct however
weak its coupling. This inspection of historical unequal arrays does not
enable a new response model.

For identical units with total stiffness k and original mass M, the
largest feasible target is √(k/M)/(2π). Preserve the exact zero-mass
boundary on switching from fixed loading, including after a volume edit.
Reject larger targets. A stale target must not replace the forward
solution at zero or at the minimum positive input of 10⁻¹⁵ kg.
Positive inferred loads below that input range cannot be stored.

## Ideal inductive endpoint

The [Leach model](https://leachlegacy.ece.gatech.edu/papers/vcinduc.pdf)
adds A (j f/1000)ⁿ to the free-air base b. The two measured magnitudes
alone do not establish this phase law. Under the existing uniqueness
conditions, n = 1 implies a purely imaginary increment. At 10 kHz it
gives

```text
A = (√((z − Re b)(z + Re b)) − Im b) / 10
Le = A / (2π · 1000)
```

Both factors are positive when z > |b|. In the admitted region Im b ≤ 0,
so the final subtraction adds magnitudes. The higher anchor provides ten
times the reactance. Require the candidate to reproduce **both** anchor
magnitudes within four binary64 spacings each, a local numerical guard
for the arithmetic and magnitude evaluation. Also require each magnitude
to exceed its own free-air base by more than this guard. This excludes
an unresolved increment at zero. The guard does not describe physical
measurement uncertainty. A near-ideal exponent can be indistinguishable
at this precision. The note identifies this limit. Otherwise retain
the interior fit or the explicit Le or resistance-only fallback.
Never add a second inductance to a successful fit.

## Independent tests

[Boundary regressions](../../tests/test_enclosure_limits.py) include
an independent generalized mechanical eigensystem and direct impedance
synthesis. [Installation tests](../../tests/test_port_clearance.py)
cover clearance, volume and the linked terminal cache.
[Passive-response tests](../../tests/test_passive.py) solve separate
current, velocity and pressure equations including the two passive units.
With s = j2πf, group delay is minus the phase derivative with respect to
angular frequency. The test takes the argument of the ratio of total
complex pressures at f(1 ± h) and divides by −4πfh at h = 10⁻⁵ and 10⁻⁶.
It checks convergence and excludes pressure zeros. These are analytical
and numerical checks of the models. They do not constitute measurements.
