# Component tolerances

Start in **Crossover** with a valid summed frequency response. Select a
resistor, inductor or capacitor in the schematic and set **Tolerance**
in **Component Properties**. The editor shows the resulting value range.
For example, 1.8 µF at ±10% spans 1.62 to 1.98 µF. DCR and ESR stay
fixed, even for an automatically linked coil.

**Not specified** means the limits are unknown. An explicit **0%** fixes
the value. Neither setting varies the component in the joint analysis.
Only electrically participating parts with positive tolerances vary
together. Disconnected and bypassed components do not participate.

## Compare responses in SPL

Open **Curves** in the SPL header. The three options under
**Component Tolerances** start off. Enable any combination. The solid
nominal sum remains visible while an overlay needs it. Your ordinary
sum visibility returns when you turn the overlays off.

| Option | What to look for |
| --- | --- |
| Selected Component | Two dashed traces labeled with the actual lower and upper component values |
| Monte Carlo | Stronger gray shading with short dashes for the selected statistical range |
| Estimated Worst Case | Lighter shading with long dashes for the largest and smallest levels found |

The selected-part comparison changes only that component. A higher
capacitance can lower SPL. Follow the value labels when the lines cross.
Select another symbol or change its value or tolerance to update the
comparison. Trial values never overwrite design values.

## Monte Carlo

Enable **Monte Carlo**, then reopen **Curves** and choose the submenu
showing the sample count. Choose 100, 500, 1,000, 5,000 or 10,000 trials.
The default uses 1,000 trials, **Uniform** and **95%**.

Each independent trial draws one value per component over the entire
sweep. **Uniform** gives equal probability density across the interval.
**Truncated normal** starts with each limit three standard deviations
from nominal and redraws values outside the interval. A supplier's
tolerance alone does not establish either distribution.

| Display | Meaning at each frequency |
| --- | --- |
| 50% | 25th to 75th sample percentile |
| 95% | 2.5th to 97.5th sample percentile |
| Sample Min/Max | Lowest and highest observed sample levels |
| Individual curves | First 24 sampled responses with reduced opacity |

These ranges describe each frequency separately. A complete curve can
leave a central band. Use **New sample** to change the random seed. Its
tooltip shows the current seed. Keeping it avoids random jumps while
adjusting a nominal value. Display changes reuse a completed sample.

## Estimated Worst Case

Each frequency has its own search over the allowed continuous component
intervals. The search starts from combinations of boundaries, interior
points and available sample extremes. It varies one coordinate at a time
with the others at their current joint values. It includes valid Monte
Carlo observations in the search. Later trials can expand the estimate
at individual frequencies without repeating the search. This means
the order in which you run the analyses can affect the estimate.

The result is an **estimate**. It can miss a narrower resonance, a deeper
cancellation or a better combination of simultaneous changes. Each point
has a feasible set of component values. Following one boundary through
the frequency range can require different circuits at different points.
A single physical crossover need not reproduce the entire boundary.

For example, an unloaded divider with two 10 Ω resistors gives −6.021 dB
across the second resistor. Both at 9 Ω or both at 11 Ω give the same
result. A 9 Ω series resistor and an 11 Ω output resistor give −5.193 dB.
Reversing them gives −6.936 dB. Resonant circuits can also have extrema
between the limits.

## Find the most influential components

Choose **Tolerance Analysis** from any diagram title. For a useful
comparison select the **1 × 2** layout with SPL above Tolerance Analysis.

Each curve estimates the largest absolute deviation in dB from the
nominal sum when **only that component** varies within its specified
tolerance. Both endpoints and possible interior extrema are examined.
The result measures the effect of this tolerance, without normalization
by the tolerance percentage.

The legend lists the visible components in descending order of estimated
peak change. Each row gives the designation, tolerance, peak in dB and
frequency in kHz. Click a row or a curve to select its symbol and open
**Component Properties**. Edit the tolerance there. Selecting a visible component
emphasizes its curve and legend row and shades the area down to zero.
Other curves keep their colors at reduced opacity. Click the selected
row or curve again, or click empty plot space, to clear the highlight
while keeping the symbol selected. Click a symbol in the schematic to
highlight its visible curve again. Hiding the selected trace restores
equal emphasis.

The dot marks the greatest calculated deviation on the entire sampled
grid. Zooming past that point hides it. In tight spaces the dot can
remain visible without a label. Hovering over a curve briefly emphasizes
its line. The legend, fill and peak stay with the selection. Moving over
the legend leaves the selection unchanged. PNG and PDF exports use the
permanent selection and its visible peak.

Drag the legend to reposition it. A compact
count opens the list when there is too little space. Use **Curves** to
choose from all participating components.

The vertical range starts at zero and adapts until adjusted manually.
Reset to restore automatic scaling. Frequency navigation and the cursor
follow the usual [diagram controls](simulation-workspace.md#shared-navigation).
Undefined logarithmic differences at pressure nulls produce gaps. Peaks
then cover finite frequencies only. Roundoff can dominate deep nulls.

## Updates, storage and export

The nominal result takes priority. A progress indicator and the
**Preview** legend identify work in progress. The preview uses 24 trials.
You can switch analyses on and off independently. Compatible calculations
finish first and completed results remain available for the current model.
Turning a calculation off stops its unfinished work. Changing the sample
count, distribution or seed replaces the sample without restarting an
existing worst-case search.
[Export Graphics](export.md) waits for final results before preparing
PNG or PDF output.

Component tolerances travel with the project. Local settings remember the
experiment and seed separately for each project and crossover version.
The sample matrix stays out of project files. Previously saved Sensitivity
Analysis diagrams open as Tolerance Analysis. A previous Limit combinations
selection does not automatically enable a continuous search.

See the [calculation method](../development/component-tolerances.md) for
limits, numerical assumptions and reproducibility.
