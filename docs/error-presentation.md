# Simulation error presentation in Phase 7.3-A.3

## What changed

The [C5 investigation](current-balance.md) exposed two separate issues.
The corrected solver accepts the real project. A different circuit can
still legitimately fail. A regression fixture connects a 2⁶⁰ Ω branch
across the source so that the returned currents cannot pass the original
balance check at 20 Hz. This exercises the complete failure path.

The old view inferred the level unit and link group from the currently
available samples. Losing all samples could replace relative levels with
an absolute label, join the empty group and propagate its default limits.
Phase auto-fit also ran on an empty set. Hiding Curves changed the width
available for the title. Downstream views reported missing derived results
even when the common electrical failure was already known.

- A plot keeps its established unit and level group separately from its
  samples. Invalidate this information on changes to session, project,
  active version, driver assignments, recordings or declared references.
  Neutral dB carries no calibration claim. A new valid result determines
  its own compatibility. Empty simulated phase data cannot trigger a fit.
- Keep the controls in place, reserve space for level units and disable
  unavailable actions. Keep the existing DI translation and separate DI
  limits. Withdrawing levels while DI is visible must not refit the hidden
  level interval. Axis edits during a failure follow normal linking and
  persistence rules.
- Use the electrical reason in each affected view. Keep advice local to
  the schematic. Include a reported frequency and identify a node only
  when the diagnostic singles it out. A solver block containing several
  nodes cannot identify the cause at a particular pin.
- Withdraw confirmed failures immediately. Clear inspection, delayed
  identification, highlights and obsolete menu entries. Continue to
  accept only the current background request. A compatible pending picture
  remains uninspectable. Preserve partial results, independent reduced
  sweeps and the existing permission checks. Avoid repeating a failed
  common electrical solve for each angle on the same grid.

See [workspace behavior](simulation-workspace.md#interrupted-results)
and [schematic diagnostics](schematic-editor.md#feedback-and-counts).

## Schematic rendering

Symbols, captions, wires and idle contact rings already used the approved
accent. A separate drafting color still supplied the active tools and
foreground painter. The two tokens agreed in Dark and differed in Light.
The view uses NoDrag. The editor draws its own normalized selection
rectangle in the foreground. There is no Qt rubber band to style.

Tools and temporary strokes now share `Theme.symbol_accent` with the
stored items. Direction, containment, Shift, Escape, hit testing, snapping,
line widths, amber cores and rejection warnings retain their behavior.
No curve palette or project data changed.

The external gallery compares Qt viewport grabs from the saved starting
tree and the current UI. In Light the routing image changed from 505
solid pixels of the old drafting color to 505 of `#0055D4`. Its empty
selection interior changed from `#E1EEF1` to `#E1EBFA` over white.
Dark routing retained 2,225 solid `#65CCE3` pixels and the additive
selection retained `#1F2F37` over `#151A20`. Counts describe these
captures only. Tests check the alpha 30/255 blend, antialiased edge,
contacts and live route at 0.5×, 1× and 2× schematic zoom.

## Validation scope

The private C5 copy passed all 93 configurations again. The initial,
inserted and restored states kept 55–105 dB relative levels, seven
horizontal curves and a quiet diagnostic line. The gallery uses only
synthetic projects. It includes a real rejected solve, partial Spinorama,
independent SPL plots and the smallest window at double scale.
The owner's native acceptance covers C5 insertion and subsequent
capacitance changes. The owner subsequently completed native acceptance
of the entire UI package on the Apple Silicon MacBook Air.

Two full runs reached the initial hover assertion with the identification
already visible. Both theme variants passed three isolated runs. In a
traced full run the nominal 170 ms wait returned after 526 ms in Light
and 171 ms in Dark. No long cyclic collection overlapped those waits.
The exact cause of the earlier overruns remains unknown. The offscreen
test now drains deferred widget deletion and runs the event loop before
capturing the initial cache keys. The 170 ms check, 550 ms single-shot
timer, second pointer event, call counts and cache assertions are unchanged.

## Paired performance checks

Apple Silicon, Qt Offscreen, 1×. Both versions use the accepted solver.
Two rounds in opposite order used fresh processes and six warmups per
operation. The delay includes event processing and, for the last three
rows, waiting for the latest background result. Each transition is one
step, alternating rejection and recovery. The synthetic two-way fixture
has seven horizontal angles. These measurements do not measure display
refresh or native input latency.

| Operation | Samples per build | Before median / P95 (ms) | After median / P95 (ms) |
|---|---:|---:|---:|
| Component hover | 240 | 0.181 / 0.212 | 0.182 / 0.208 |
| Wire hover | 240 | 0.120 / 0.135 | 0.120 / 0.144 |
| Junction hover | 240 | 0.113 / 0.123 | 0.111 / 0.126 |
| Routing | 200 | 5.774 / 5.868 | 5.829 / 6.209 |
| Selection rectangle | 200 | 6.096 / 6.378 | 6.124 / 6.331 |
| Six wheel steps | 24 | 132.132 / 137.220 | 136.505 / 171.208 |
| One step and diagram update | 48 | 54.912 / 60.426 | 55.226 / 58.338 |
| Failure or recovery | 48 | 94.722 / 115.983 | 51.089 / 77.227 |

Hover medians changed by at most 0.002 ms. Routing and marquee medians
changed by less than 0.06 ms. The failure path avoids redundant angular
attempts. The transition median fell by about 46% for this fixture.

The initial wheel series included several slow bursts, up to 242 ms
after the change. Two further rounds in reverse build order isolated
the six-step operation with 48 bursts per build. Median / P95 / maximum
was 131.633 / 139.684 / 161.463 ms before and 130.768 / 132.681 /
201.534 ms after. Cyclic collection took at most 0.348 ms per burst
in this follow-up. The median and P95 slowdown did not repeat. Individual
long waits remain possible and their cause is unconfirmed. Recheck
sustained wheel edits and memory use in the planned native study.
