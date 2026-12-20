<p align="center">
  <img src="assets/logo.png" alt="LoudspeakerStudio Logo" width="700">
</p>

# LoudspeakerStudio

[![License GPL v3](https://img.shields.io/badge/license-GPL--3.0-blue)](LICENSE)
[![CI](https://github.com/RouvenWulff/LoudspeakerStudio/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/RouvenWulff/LoudspeakerStudio/actions/workflows/ci.yml)
[![Pre-release 0.1.0 Alpha 4](https://img.shields.io/badge/pre--release-0.1.0%20Alpha%204-orange)](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.4)

LoudspeakerStudio is an open-source desktop application for designing passive
loudspeaker crossovers with measured driver data. Draw the circuit, change
component values and inspect how the electrical load and the acoustic sum
change together. Project work runs offline.

## Download for Windows x64

**[Download LoudspeakerStudio 0.1.0 Alpha 4 (portable ZIP)](https://github.com/RouvenWulff/LoudspeakerStudio/releases/download/v0.1.0-alpha.4/LoudspeakerStudio-0.1.0-alpha.4-Windows-x64.zip)**

[All releases and checksums](https://github.com/RouvenWulff/LoudspeakerStudio/releases) ·
[German installation guide](https://github.com/RouvenWulff/LoudspeakerStudio/releases/download/v0.1.0-alpha.4/README-DE.md) ·
[Changelog](CHANGELOG.md)

This is an **experimental pre-release**. Work with project copies and keep
separate backups of your measurements. Check important results independently
before ordering components or building a loudspeaker.

The unsigned Windows package includes Python. Use Windows 11 x64 with the
Microsoft Visual C++ v14 x64 runtime 14.51.36247 or newer. Windows 10 x64
from version 1809 is a target that still needs native verification.

Development also targets macOS and Linux. Automated checks cover Intel and
Apple Silicon Macs and Windows. Linux CI is currently paused. Windows x64
is the only platform with a packaged download.

## What you can do

- Import acoustic response and impedance measurements with phase.
  Keep drivers, measurements and crossover versions in a single `.lss` project.
- Wire resistors, inductors and capacitors in a schematic and adjust their
  values while watching the response. Inspect impedance, acoustic phase,
  conventional group delay and the contribution of each driver.
- Examine horizontal and vertical directivity, sonograms and Spinorama
  results. Available curves depend on angular coverage. The application
  distinguishes measured, partial and estimated results.
- Compare versions or set a temporary reference before an edit. Arrange up
  to six plots and inspect related curves at a common frequency.
- Export diagrams and schematics as PNG or PDF and generate a bill of materials.

## Getting started

1. Compare the ZIP with its [SHA-256 checksum](https://github.com/RouvenWulff/LoudspeakerStudio/releases/download/v0.1.0-alpha.4/LoudspeakerStudio-0.1.0-alpha.4-Windows-x64.zip.sha256).
   Extract the entire archive and run the outer `LoudspeakerStudio.exe`.
   Keep the `app` folder intact.
2. In **Drivers**, add a driver and import its acoustic and impedance files.
   Repeat for each driver. For a meaningful sum, check that the measurements
   share compatible level and timing references.
3. In **Crossover**, place the drivers and passive components, connect the
   network to the source and ground, and inspect the response.
4. Save the project. Duplicate the crossover version to try a different
   network while keeping the original for comparison.

## Documentation

Start with the **[documentation index](docs/README.md)** or go directly to
the [operating guide](docs/user-guide/getting-started.md),
[scientific references](docs/README.md#understand-the-results) or
[development setup](docs/development/setup.md).

## About the project

I started LoudspeakerStudio for my own loudspeaker projects, out of a
long-standing interest in acoustics, engineering and technology. I have no
formal software development background. I use AI-assisted development,
primarily OpenAI Codex, in a process often called *vibe coding*.

The project is also a way to explore what I can build by combining domain
knowledge, curiosity and these tools. Independent measurements, analytical
checks and reproducible feedback are particularly valuable.

## Feedback and contributions

[Report an issue or suggest an improvement](https://github.com/RouvenWulff/LoudspeakerStudio/issues/new/choose).
Include the application version and a small example when possible. Remove
private information and share only data you have permission to distribute.
See [Contributing](CONTRIBUTING.md) for reporting and development guidance.
This is a personal project with no guaranteed update or support schedule.

## License

LoudspeakerStudio is distributed under the [GNU General Public License v3.0](LICENSE).
The [Alpha 4 corresponding source archive](https://github.com/RouvenWulff/LoudspeakerStudio/releases/download/v0.1.0-alpha.4/LoudspeakerStudio-Sources-29eeae804047.zip)
includes dependency sources, build instructions and license notices.
