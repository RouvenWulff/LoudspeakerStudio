# Automatic inductor parameters

[DCR-2](../science/coil-resistance.md) extends the DCR-1 fits outside
the original reference ranges. Keep DCR-1 snapshots unchanged on load.
Only the tooltip distinguishes extrapolation. The previous
38 reference values and two interpolation intervals are retired.
See [editing](../user-guide/schematic-editor.md#coil-settings),
[project schema 8](project-format.md#schema-8) and
[regressions](../../tests/test_coil_references.py).

## Sources and use

These links document the Jantzen construction classes and the historical
Quint merchant checks. Treat the two as one manufacturer. Air Core means
round wire, I-Core means iron powder and H-Core adds discs.

| Family | Quint selector by wire diameter in mm | Jantzen catalogue | Specification, page 3 |
| --- | --- | --- | --- |
| Air Core | [0.7](https://quint-store.com/weichenbauteile/spulen/jantzen-luftspulen-o0-7mm), [1.0](https://quint-store.com/weichenbauteile/spulen/jantzen-luftspulen-o1-0mm), [1.4](https://quint-store.com/weichenbauteile/spulen/jantzen-luftspulen-o1-4mm) | [Wire](https://jantzen-audio.com/product-category/air-core-wire-coil/) | [Air Core Wire Coil](https://jantzen-audio.com/wp-content/uploads/Air-Core-Wire-Coil.pdf) |
| I-Core | [0.7](https://quint-store.com/weichenbauteile/spulen/jantzen-i-kern-spulen-o0-7mm), [1.0](https://quint-store.com/weichenbauteile/spulen/jantzen-i-kern-spulen-o1-0mm) | [Iron](https://jantzen-audio.com/product-category/iron-core-wire-coil/) | [Iron Core Coil](https://jantzen-audio.com/wp-content/uploads/Iron-Core-Coil.pdf) |
| H-Core | [0.7](https://quint-store.com/weichenbauteile/spulen/jantzen-h-kern-spulen-o0-7mm), [1.0](https://quint-store.com/weichenbauteile/spulen/jantzen-h-kern-spulen-o1-0mm), [1.4](https://quint-store.com/weichenbauteile/spulen/jantzen-h-kern-spulen-o1-4mm) | [Discs](https://jantzen-audio.com/product-category/iron-core-coil-with-discs/) | [Iron Core Coil with discs](https://jantzen-audio.com/wp-content/uploads/Iron-Core-Coil-with-discs.pdf) |

The second air series uses Mundorf round copper wire
[L71](https://www.mundorf.com/produkte/l71-12),
[L100](https://www.mundorf.com/produkte/l100-0-10) and
[L140](https://www.mundorf.com/produkte/l140-0-10).
Check [construction](https://www.mundorf.com/technologien) before comparing
cores. [VS](https://www.mundorf.com/produkte/vs140-5-6) and
[H](https://www.mundorf.com/en/products/h100-1-0) were sensitivity checks only.
[Intertechnik](https://www.intertechnik.de/impressum/581489,de) did not
contribute to calibration.

Use independently derived equations, coefficients and aggregate results
only. Public access does not grant redistribution rights. Before repeating
an analysis, review current terms, access conditions, machine-readable
reservations and applicable database rights. See [German TDM law](https://www.gesetze-im-internet.de/urhg/__44b.html)
and [Directive 2019/790, Article 4](https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX%3A32019L0790).
Remove temporary analysis copies when no longer needed. Keep vendor
catalogues, extracts, assets and local analysis files out of the repository.

## Snapshot compatibility

Revision `2026-12-24.1` used selected values from Quint and Jantzen plus
local interpolation in two 1.4 mm windows, Air Core 0.600–0.670 mH and
H-Core 5.10–5.60 mH. Keep their original source labels and resistance
when loading or duplicating a project. No historical lookup is needed.
A deliberate change of L, family or wire recalculates linked fields
together. Clearing a numeric DCR arms automatic relinking on that next
edit. Legacy null values remain unspecified. Relinking a single field
leaves the other untouched. The
editable 3% default concerns inductance alone.
