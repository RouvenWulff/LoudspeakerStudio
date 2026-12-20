[LoudspeakerStudio](https://github.com/{repo}) is an open-source desktop application for measurement-based loudspeaker simulation and passive crossover design.

## What changed in Alpha 3

- Adjusting crossover components can now reuse previously solved values when the full circuit and scientific inputs match. Rapid wheel bursts keep every value step while sharing redraws.
- Directional plots and sonograms can show intermediate frames during continuous adjustments. Spinorama gives priority to the visible directional plots. Large angular sweeps and high-resolution maps can still lag behind the schematic.
- Switching to Drivers withdraws Crossover plot requests. Returning to a layout or revealing a plot uses the current project and crossover version. Numerical inspection pauses while a directional frame is being replaced.
- **Mirror Horizontal Measurements** now uses the shared dropdown style. A compact note explains automatic mirroring. Original measurements, explicit driver choices and legacy project behavior are preserved.

## Getting started

1. [Download the portable Windows x64 ZIP](https://github.com/{repo}/releases/download/{tag}/{windows}) and compare its SHA-256 with the adjacent checksum.
2. Extract the entire folder to a new location. Launch **LoudspeakerStudio.exe** in the top-level folder. Keep the app subfolder intact.
3. The application is unsigned. Windows may display a SmartScreen warning. The launcher checks the Microsoft Visual C++ x64 runtime and offers the official Microsoft download if required. See [the installation guide in German](https://github.com/{repo}/releases/download/{tag}/README-DE.md).

This is experimental software. Keep separate backups of projects and measurements and verify design decisions independently. Report reproducible problems through [GitHub Issues](https://github.com/{repo}/issues). Remove private information from reports.

## Corresponding source

[Download the complete corresponding source ZIP](https://github.com/{repo}/releases/download/{tag}/{source}) for [this revision](https://github.com/{repo}/tree/{revision}). It includes application sources, build scripts, dependency sources, notices and provenance. GitHub’s automatic archives contain only the repository snapshot.
