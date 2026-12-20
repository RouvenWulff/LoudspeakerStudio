[LoudspeakerStudio](https://github.com/{repo}) is an open-source desktop application for measurement-based loudspeaker simulation and passive crossover design.

## What changed in Alpha 4

- Spinorama, directional plots and sonograms show a compact **Updating…** label only when a result is still pending 500 ms after the last edit. Editing again hides the label immediately.
- Compatible curves and images can stay visible during adjustment. Numerical inspection and export of retained results remain unavailable until current data arrive. Errors and missing data are reported immediately.
- This change affects the progress display only. Large angular sweeps and high-resolution maps can still take time to catch up with the schematic.

## Getting started

1. [Download the portable Windows x64 ZIP](https://github.com/{repo}/releases/download/{tag}/{windows}) and compare its SHA-256 with the adjacent checksum.
2. Extract the entire folder to a new location. Launch **LoudspeakerStudio.exe** in the top-level folder. Keep the app subfolder intact.
3. The application is unsigned. Windows may display a SmartScreen warning. The launcher checks the Microsoft Visual C++ x64 runtime and offers the official Microsoft download if required. See [the installation guide in German](https://github.com/{repo}/releases/download/{tag}/README-DE.md).

This is experimental software. Keep separate backups of projects and measurements and verify design decisions independently. Report reproducible problems through [GitHub Issues](https://github.com/{repo}/issues). Remove private information from reports.

## Corresponding source

[Download the complete corresponding source ZIP](https://github.com/{repo}/releases/download/{tag}/{source}) for [this revision](https://github.com/{repo}/tree/{revision}). It includes application sources, build scripts, dependency sources, notices and provenance. GitHub’s automatic archives contain only the repository snapshot.
