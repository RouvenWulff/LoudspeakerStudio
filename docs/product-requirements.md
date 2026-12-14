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

The User Driver Library is planned but has not yet been implemented.

### General principles

Users must be able to create and maintain a personal library to store and
retrieve their loudspeaker driver data locally. The library must start empty,
and its use must be optional. All library functions must work offline.

### Library management

Users should be able to perform the following tasks.

- Create, edit, duplicate and delete driver entries.
- Search and filter entries.
- Enter Thiele-Small parameters manually.
- Associate their own frequency response and impedance measurements with
  driver entries.
- Reuse driver entries across multiple projects.
- Import and export their personal driver library.

### Project integration

Users must be able to create drivers for a specific project without adding
them to their personal library.

When a user selects a library entry for a project, SonicForge must copy the
driver data into the project. Projects must not depend on permanent references
to external library entries. Editing or deleting a library entry must never
silently change existing projects.

Projects must remain portable, self-contained and reproducible. The future
project format should support embedding the measurement data needed to
reproduce simulations.

### Explicit exclusions

- SonicForge must not ship with any predefined driver database, including
  manufacturer databases.
- SonicForge must not provide a centrally maintained online driver database,
  automatically scrape manufacturer websites or require cloud services.
- The SonicForge project assumes no responsibility for maintaining
  manufacturers' driver specifications.

### Architecture

The User Driver Library belongs to the `persistence` layer. Driver domain
models in `models` must remain independent of the persistence implementation,
the graphical user interface and simulation algorithms.

The exact database schema, storage format and user interface will be defined
later.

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
