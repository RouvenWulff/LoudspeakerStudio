# Enclosure V3 interaction study

This study illustrates the agreed layout and interactions for the
future optional [Enclosure workspace](../../internal/enclosure.md). Open the
[self-contained HTML](LoudspeakerStudio-Enclosure-v3.html) locally in a
browser. Reload to restore the examples. The study is documentation only.
It has no connection to the desktop application or project files.

The public copy substitutes twelve fictional drivers and parameters and
a generic project name. The driver pictures are drawn locally on a canvas.
The original supplied archive stays outside the repository. No third-party
fonts, libraries, photographs or network services are required.

## Walk through the concept

1. **Design** pairs numeric input and direct manipulation with a dimensioned
   drawing and volume balance. Move a driver and a port, drag the port end
   in section and compare round and slot ports. Change Bottom recess from
   30 to 45 mm. In Construction Plan check **Bottom inset from underside**
   for 45 mm. Inspect the front, section, lid, base detail and panel schedule
   in the print preview.
2. **Simulation** allows diagram selection, enlargement and comparison.
   Try sealed, bass reflex, passive radiator and both bandpass examples.
3. **Resonances** includes the earlier Modes & IHA concept. Select a mode,
   compare with and without the internal Helmholtz absorber and position
   its opening in lid view. Moving the floor differs from changing the
   clear height below the lid. In the bandpass example the partition
   rests on that lid.
4. **Driver Library** demonstrates selection, editing, search, comparison
   and demo JSON exchange. Production starts empty and must copy data
   into independent projects. The main navigation is illustrative. The
   agreed order is **Drivers | Enclosure | Crossover**.

## Limits

The common cabinet thickness, separate lid thickness and fixed butt joints
illustrate only part of the planned construction tools. Clearance checks
are incomplete. The volume model simplifies port displacement and omits
additional IHA neck displacement. Do not cut panels from these drawings.
Use [the requirements](../../internal/enclosure.md) for variants, per-panel
thickness, joints, materials, 3D interaction and manufacturing checks.

The linear half-space example uses assumed losses, nominal impedance for
power and an excursion-only level limit. Wall corrections are illustrative.
The mode display samples an empty rectangular box. Neither the coupled
resonator display nor its apparent damping validates an IHA design or
implements a verified Timmermanns method. Preserve the independent
analytical, numerical and experimental checks in the specification.
Never use the example numbers or plots as production reference results.
