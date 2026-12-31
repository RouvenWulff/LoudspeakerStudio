# Component tolerances and sensitivity

Start in **Crossover** with a valid summed frequency response. Select a
resistor, inductor or capacitor and set **Tolerance** in **Properties**.
The row below it shows the two component limits in the editor's unit.
For example, 0.33 mH at ±5% spans 0.3135 to 0.3465 mH. The stored DCR or
ESR stays fixed, even for an automatically linked coil. No preferred
value series sets a tolerance.

**Not specified** means the limits are unknown. An explicit **0%** fixes
the value. Only connected, participating components with a positive
tolerance vary together. Open, disconnected and bypassed parts are
excluded from the calculation.

## Compare one part

In the SPL header, open **Tolerances**, choose **Scope → Selected
component** and enable **Show tolerances**. Select a part in the drawing
or table. The original solid sum is the nominal response. The two
dashed traces identify the lower and higher **component values**.
A higher inductance can give a lower SPL. Check the legend where the
lines cross. Turn off **Shade between endpoints** for lines alone.

Use the wheel to change a selected value as usual. The project keeps the
new nominal edit. Simulated deviations never become edits.

## Vary all components

Choose **Scope → All components**. The tolerance controls work
independently of **Curves**. The solid sum stays visible as the reference.

- **Limit combinations** tests every choice of low or high endpoint for
  every participating part, plus the nominal circuit. Nine parts give
  512 combinations plus nominal. A resonance inside the interval can
  exceed both endpoints. Above 4,096 combinations, choose **Monte Carlo**.
- **Monte Carlo** starts with 1,000 independent trials and a central 95%
  band. Each trial uses one value per component over the entire sweep.
  **Uniform** assigns equal probability density across the interval.
  **Truncated normal** starts with the limit three standard deviations
  from the nominal value and redraws values outside the interval.
  A supplier's tolerance alone does not establish either distribution.

| Display | Meaning at each frequency |
| --- | --- |
| 50% | 25th to 75th sample percentile |
| 95% | 2.5th to 97.5th sample percentile |
| Min/Max | Lowest and highest observed levels |
| Individual curves | First 24 sampled responses with reduced opacity |

These ranges describe each frequency separately. A complete curve can
leave a central band. None of the ranges guarantees a worst case.
Use **New sample** to change the seed shown in the menu. Keeping the seed
avoids random jumps while adjusting values. The local profile remembers
the controls and seed for each project and crossover version. A fresh
profile or new version starts with overlays off. Component tolerances
travel in the project file. The local display settings and sampled curves
do not travel with it.

## Find the most influential components

Choose **Sensitivity** below the drawing or select **Sensitivity Analysis**
from any diagram title. For a side-by-side investigation of the same
circuit, use **1 × 2** with SPL above Sensitivity Analysis.

Each curve estimates the largest absolute deviation in dB from the
nominal sum while **only that component** varies within its specified
tolerance. Both endpoints and possible interior peaks are examined.
This measures the effect of the chosen tolerance. The values are not
normalized derivatives.

The table ranks the highest estimated changes over the calculation grid.
Bars use the largest finite peak as their common scale. A dash means no
finite result is available for that row. Click a row to select its symbol
and emphasize the curve, or select the symbol first. Click a tolerance
to change it. Finish the edit to let the table reorder. For example,
change ±5% to ±1% and compare the peak and the new statistical band.

Use **Curves** to choose components. The initial selection favors the
eight highest peaks and includes the selected component. The vertical
range starts at zero and adapts until adjusted manually. Reset to restore
automatic scaling. The horizontal axis and cursor follow the usual
[diagram controls](simulation-workspace.md#shared-navigation).

At a pressure null the logarithmic difference may be undefined. Gaps and
warnings identify such cases. Peaks then cover finite frequencies only.
Near a deep cancellation, roundoff can dominate the estimate.

## Updating and exporting

The nominal calculation takes priority. After rapid changes, the
analysis restarts for the latest edit. A progress indicator and the
**Preview** legend distinguish a preliminary 24-trial band from the full
calculation. Wait for the final results before using
[Export Graphics](export.md). PNG and PDF exports wait for the calculation
and use the selected curves, limits and shading.

See the [calculation method](../development/component-tolerances.md) for
limits, numerical assumptions and reproducibility.
