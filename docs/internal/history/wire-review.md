# Phase 7.3-A.2 wire and contact review

## Reproduction

The initial working tree contained the uncommitted axes and presentation
changes on a7eb48c. In **Disconnect on move**, C5 had pins at x = 10 and
14 with a one-step wire to R1 at x = 15. Moving the center from 12 to 13
left a gap on the source side. The right pin shared the R1 node at 15,
but the wire from 14 to 15 survived. Its free end at 14 and third leg at
15 explained the amber ring and branch dot. The wire did not short C5.
The downstream path remained open on the left.

The old full-span insertion test required wire under the entire part.
Generic reconnection joined the new pin to the old node without removing
the exposed tip. With a longer wire it could instead create a tap. Moving
two or three steps could put the body over a conductor and block the
ordinary contact altogether. The [transaction rules](../../development/architecture.md#interactive-wiring-and-editing-transactions)
now distinguish an axial cut from an ordinary tap. The corrected example
has one wire ending at 10 and a direct two-pin contact at 15. See the
[editing guide](../../user-guide/schematic-editor.md#move-along-a-lead) for constraints
and recovery of previously saved spurs. There is no automatic migration.

## Verification

The [model regressions](../../../tests/test_wire_moves.py) cover both travel
directions, all four stored turns, all three passive types, repeated
edits, bends, boundary contacts, branches, crossings, bypasses, save/load
and version isolation. The strict network solver reports an open terminal
on the disconnected circuit. The editing projection excludes the inactive
path and retains an independent driven load. Reconnecting the gap gives
the same input impedance and load transfer as independent series placement.
The analytical comparison uses a 10 µF capacitor, a 1 Ω resistor and five
frequencies from 20 Hz to 20 kHz at the existing network tolerances.

An external two-way example reproduces the visible components and values
with synthetic driver fixtures from the [acoustic tests](../../../tests/test_acoustic.py).
The open version excluded C5, R1, R3 and D1. The D1 message identifies
a downstream consequence. D2 and the driven paths remained available.
The input impedance and summed complex response agreed with a separately
constructed open version at all 958 samples (relative tolerance 3e-12,
absolute tolerance 1e-12). The closed synthetic example triggered the
existing current-balance check at 20 Hz on **both** original builds.
The [subsequent solver correction](../../science/current-balance.md) passed this
closed example and the owner's two-way project.

The [viewport regressions](../../../tests/test_wire_moves_ui.py) cover both
themes, ordinary and high DPI, zoom, hover and click priority, nearby
routes, warning rings, theme switching, cancellation and atomic release.
Idle hover changes only transient drawing state. Full electrical net
highlighting, routing and undo history are outside this work.

## Performance

Local Apple Silicon measurements use Qt Offscreen at 1×. Three runs per
build alternated order between pairs. Each operation had six warmups.
Hover samples alternate entering and leaving the object. Selection samples
alternate selecting and clearing. Both include event processing and paint
on a 1190 × 510 canvas. The dense drawing adds 35 passives and 30 wires.
Move samples measure construction of an immutable edit. Four successive
moves use the preceding result each time. Creation and deletion alternate
on a standalone wire. The last row includes session adoption, conventional
electrical results and event processing in a 1440 × 900 workspace with a
parallel load. Resetting the input is outside that interval. These timings
do not establish native latency or spatial worker completion.

| Operation | Samples per build | Before median / P95 (ms) | After median / P95 (ms) |
| --- | ---: | ---: | ---: |
| Component | 192 | 6.999 / 7.186 | 0.164 / 0.184 |
| Wire | 192 | 6.967 / 7.034 | 0.100 / 0.111 |
| Junction | 192 | 6.982 / 7.088 | 0.096 / 0.112 |
| Select component | 120 | 7.065 / 7.224 | 7.081 / 7.221 |
| Select wire | 120 | 7.059 / 7.426 | 7.083 / 7.284 |
| Dense component | 192 | 10.227 / 10.928 | 0.278 / 0.302 |
| Dense wire | 192 | 10.208 / 10.941 | 0.219 / 0.239 |
| Dense junction | 192 | 10.263 / 10.981 | 0.213 / 0.229 |
| Dense select component | 120 | 10.473 / 10.901 | 10.471 / 10.682 |
| Dense select wire | 120 | 10.445 / 11.152 | 10.418 / 10.637 |
| Move | 480 | 0.458 / 0.493 | 0.476 / 0.510 |
| Move onto wire | 480 | 0.572 / 0.600 | 0.570 / 0.603 |
| Four successive moves | 240 | 1.586 / 1.648 | 2.044 / 2.107 |
| Create or delete | 360 | 0.215 / 0.237 | 0.214 / 0.237 |
| Move to result | 96 | 14.414 / 14.860 | 14.479 / 14.750 |

The earlier view repainted the whole viewport on idle motion even when
no route feedback was available. Local updates now bound paint work to
the changed items and rings. Profiling repeated moves showed redundant
node partitioning when a shortened route still existed. Substituting
the verified released tip directly reduced an initial four-move median
of 2.381 ms to 2.044 ms. The remaining difference from the original
build is about 0.11 ms per move. The original build left stale geometry
and did not perform equivalent validation. The measured median through
the workspace result changed by less than 0.1 ms.
