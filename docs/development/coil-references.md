# Automatic inductor parameters

Phase 8.3.3-B uses the [offline reference set](../../src/loudspeakerstudio/application/coils.py)
dated 2026-12-24, revision `2026-12-24.1`. See [editing](../user-guide/schematic-editor.md#coil-settings),
[project schema 8](project-format.md#schema-8) and [regressions](../../tests/test_coil_references.py).

## Sources and use

Read the **actual selector** in the [Quint store](https://quint-store.com/weichenbauteile/spulen)
before consulting the [Jantzen catalogue](https://jantzen-audio.com/product-category/coils/).
The links below identify each checked wire family. A wire diameter is
not an outer winding diameter. Air Core means round wire, I-Core means
iron core, H-Core means iron core with discs.

| Family | Quint selector by wire diameter in mm | Jantzen catalogue | Specification, page 3 |
| --- | --- | --- | --- |
| Air Core | [0.7](https://quint-store.com/weichenbauteile/spulen/jantzen-luftspulen-o0-7mm), [1.0](https://quint-store.com/weichenbauteile/spulen/jantzen-luftspulen-o1-0mm), [1.4](https://quint-store.com/weichenbauteile/spulen/jantzen-luftspulen-o1-4mm) | [Wire](https://jantzen-audio.com/product-category/air-core-wire-coil/) | [Air Core Wire Coil](https://jantzen-audio.com/wp-content/uploads/Air-Core-Wire-Coil.pdf) |
| I-Core | [0.7](https://quint-store.com/weichenbauteile/spulen/jantzen-i-kern-spulen-o0-7mm), [1.0](https://quint-store.com/weichenbauteile/spulen/jantzen-i-kern-spulen-o1-0mm) | [Iron](https://jantzen-audio.com/product-category/iron-core-wire-coil/) | [Iron Core Coil](https://jantzen-audio.com/wp-content/uploads/Iron-Core-Coil.pdf) |
| H-Core | [0.7](https://quint-store.com/weichenbauteile/spulen/jantzen-h-kern-spulen-o0-7mm), [1.0](https://quint-store.com/weichenbauteile/spulen/jantzen-h-kern-spulen-o1-0mm), [1.4](https://quint-store.com/weichenbauteile/spulen/jantzen-h-kern-spulen-o1-4mm) | [Discs](https://jantzen-audio.com/product-category/iron-core-coil-with-discs/) | [Iron Core Coil with discs](https://jantzen-audio.com/wp-content/uploads/Iron-Core-Coil-with-discs.pdf) |

All three family specifications give ±3% for inductance and DCR separately.
Use the family L default even in a DCR gap. A family default cannot certify
an individual part. For example, some historical list entries specify a
different tolerance. The earlier list for 000-0916 gives 1% at 0.665 mH.
The current article links the general 3% sheet. Retain the wider default.
A known part or measured resistance takes precedence
via manual entry. Preserve DCR tolerance as reference information only.

No open redistribution licence for whole catalogues was established.
The GPL covers our code. It does not grant rights to the source catalogues.
We selected individual numerical facts for two common design values
(1 and 2.2 mH), six wheel steps around the default and two short validation
intervals. Our own field structure contains 23 Quint readings and 15
manufacturer readings. No wholesale import, vendor layout, descriptive
copy, photos, PDFs, or recurring extraction is part of the application.
This restricted selection is a risk-based assessment, not legal clearance.
Review rights and obtain permission before expanding to systematic reuse.
See the German Copyright Act on [collections](https://www.gesetze-im-internet.de/urhg/__4.html),
[database protection](https://www.gesetze-im-internet.de/urhg/__87a.html)
and [substantial or repeated extraction](https://www.gesetze-im-internet.de/urhg/__87b.html).

## Selection and coverage

Compare keys by construction, wire and nominal inductance. Convert decimal
commas before comparison. Check the detailed mH specification against
rounded columns in the complete lists linked by Quint. Treat those lists as
historical cross-checks. The current manufacturer's article table supplies
fallbacks. A matching DCR alone cannot establish article identity.
Quint records therefore carry no manufacturer identifier. For manufacturer
fallbacks, require a verified article. When comparing multiple valid options
use ascending article index for reproducibility, never their mean. The
shipped manufacturer-only keys each have a single verified candidate.

The audit found 232 Quint keys and 1,255 distinct Jantzen articles under
840 keys, including 248 keys with multiple articles. Of 227 shared keys,
44 agreed across all candidates, 61 agreed with some and 122 with none.
Five more keys had only a retailer entry. At 1 mH the H-Core selectors
gave 0.33, 0.17 and 0.10 Ω in increasing wire order. In particular,
the last selector did not show 0.09 Ω. Differences may reflect rounding,
revisions or construction. These are catalogue readings, not measurements.

Count exact nominal hits in the inclusive min–max range of each series.
The current source union covers 116/143 E6, 217/279 E12 and 352/553 E24
targets. Across those same ranges this deliberately small set covers
21/143, 25/279 and 27/553 respectively. On the narrower bundled ranges:

| Family and wire (mm) | Range (mH) | E6 | E12 | E24 |
| --- | --- | --- | --- | --- |
| Air Core 0.7 | 1–2.2 | 2/3 | 2/5 | 2/9 |
| Air Core 1.0 | 0.47–2.2 | 5/5 | 8/9 | 8/17 |
| Air Core 1.4 | 0.6–2.2 | 2/4 | 2/7 | 3/14 |
| I-Core 0.7, 1.0 or 1.4, each | 1–2.2 | 2/3 | 2/5 | 2/9 |
| H-Core 0.7 or 1.0, each | 1–2.2 | 2/3 | 2/5 | 2/9 |
| H-Core 1.4 | 1–5.6 | 2/5 | 3/10 | 4/19 |

## Resolution and model boundaries

Use integer µm, µH and mΩ. Allow one binary64 unit in the last place
when converting a stored SI value back to an exact key. Never quantize
the nominal inductance to a nearby part. Changes to the construction or
inductance resolve both linked fields in one immutable edit. Manual edits
unlink only the changed value. Reconnecting one field leaves the other
untouched. No file or network access occurs during lookup.

On 216 interior Quint points, leave-one-out median / 95th percentile /
worst absolute relative DCR errors were 3.20 / 15.51 / 28.70% for linear
interpolation, 3.18 / 15.96 / 30.50% for log-log and 3.06 / 15.42 / 30.94%
for linear in √L. These errors rule out general interpolation.

Only two local series qualify. Each has one current manufacturer entry
per knot, the same nominal wire and family, constant published dimensions,
nondecreasing resistance and no conflicting retailer value. Reconstruct
each interior point from its two neighbours, excluding the target.
Use 3% as an engineering screening limit for these catalogue comparisons.
It is not a guaranteed prediction error or an additional part tolerance.

| 1.4 mm wire | Dimensions in mm | mH | Held out | Worst linear / log-log / √L |
| --- | --- | --- | ---: | --- |
| Air Core | inner 25, outer 50, height 30 | 0.600–0.670 | 6 | 2.27 / 2.27 / 2.28% |
| H-Core | outer 55, height 46 | 5.10–5.60 | 4 | 2.00 / 2.00 / 2.01% |

Within these intervals use adjacent exact knots and
`R = R0 + (R1 − R0) × (L − L0) / (L1 − L0)`, rounded once to mΩ.
The other methods have no material advantage. This is a local empirical
estimate. Catalogue rounding, small samples, undisclosed winding details
and unmeasured production variation limit confidence. It identifies no
individual product. Never extend coverage across a gap, substitute another
wire or extrapolate. Outside the whitelist an unresolved link requires a
manual value for an active branch.

Pass the stored resistance to the [same linear model](../science/network-solver.md#inductor-series-resistance).
Only the tooltip and internal provenance distinguish estimates. Neither
the schematic nor a purchasing sheet flags them. Use a measured DCR
before ordering when the exact construction matters.
