# SonicForge product requirements

This partial draft records product goals from the [project guidelines](../AGENTS.md)
and the [architecture guide](architecture.md). It describes intended behavior.

## Product scope

SonicForge is an open-source desktop application for professional loudspeaker
design, simulation and optimization. Target platforms are macOS on Intel and
Apple Silicon, Windows and Linux.

## Projects and external data

- Let users manage, save and reopen projects offline.
- Support importing and exporting measurements and other external files.
- Validate external data and never execute code embedded in project or
  measurement files.
- Keep cloud services optional. Telemetry and analytics require explicit
  approval from the project owner.

## User Driver Library

Users must be able to store and retrieve their loudspeaker driver data
locally and use the library offline.

Only the general requirements for local user libraries are documented here.
The detailed User Driver Library specification is still missing.

## Simulation and scientific accuracy

- Use established electroacoustic models. Document equations, sources,
  assumptions, limitations and any approximations.
- Check numerical stability and physical plausibility. Never present
  placeholder results as valid calculations.
- Use SI units internally unless a documented numerical requirement calls
  for an exception. Convert units explicitly at application boundaries.
- Distinguish peak, peak-to-peak and RMS values. Apply consistent conventions
  for complex numbers, phase and logarithmic quantities.

## User interface

- Provide an English interface that can support additional languages later.
- Keep the interface responsive during simulations and provide interactive
  diagrams with clearly labeled physical quantities and units.
- Support high-DPI displays, light and dark themes, accessible colors and
  controls, and consistent typography, spacing and terminology.
