<p align="center">
  <img src="assets/logo.png" alt="LoudspeakerStudio Logo" width="800">
</p>

# LoudspeakerStudio

### Loudspeaker Engineering Software

LoudspeakerStudio is a cross-platform desktop application for
loudspeaker design, simulation and optimization.

## About the Project

LoudspeakerStudio is a personal passion project, developed primarily
for my own use and driven by my interest in loudspeaker
engineering, acoustics and technology.

In the interest of full transparency, LoudspeakerStudio is a vibe
coding project. With no formal software development background,
I am building this application using AI-assisted development,
primarily with OpenAI Codex.

The project is also an exploration of what can be achieved
by combining domain knowledge, curiosity and modern AI
development tools.

## Target Platforms

- macOS
- Windows
- Linux

## Windows x64 and macOS pre-release

Before upgrading, back up your projects and export your Driver Library.
Alpha 11 preserves unrelated local values when editing linked library
drivers. It cannot recover values already overwritten in an older version.

Choose a [native macOS disk image](docs/macos.md), Windows installer or portable ZIP on the [Alpha 12 release page](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.12).
Both Windows packages are unsigned. The Mac apps are ad-hoc signed. Read the [setup guide](docs/windows-alpha-de.md)
and [project compatibility notes](docs/user-guide/driver-library.md).
Use **Help → Check for Updates…** to check GitHub manually.

## What you can do

- Search, compare and exchange drivers in a personal [Driver Library](docs/user-guide/driver-library.md).
  Keep measurements, photographs, dimensions and datasheets together.

- Import acoustic response and impedance measurements with phase.
  Keep drivers, measurements and crossover versions in a single `.lss` project.
- Compare named [enclosure simulations](docs/user-guide/enclosure.md),
  construct chambers, place drivers and ports, check bracing and inspect
  cavity and duct resonances. Simulate Closed Box and Bass Reflex with optional series
  resistance and capacitance. Simulate
  [Passive Radiator](docs/user-guide/enclosure.md#tune-passive-radiators)
  systems with a shared trim mass per unit. The model has been validated
  mathematically. Physical validation remains pending.
  Optionally [extend measured bass](docs/user-guide/simulation-workspace.md#low-frequency-extension)
  in Crossover while retaining measured impedance. Use Save As for older versions.
- Set [coil properties](docs/user-guide/schematic-editor.md#coil-settings)
  and replace estimated resistance with measured DCR when available.
- Align terminals with [Smart-Guides](docs/user-guide/schematic-editor.md#smart-guides).
  Preview every intermediate contact before completing a wire.
- Wire resistors, inductors and capacitors in a schematic and adjust their
  values while watching the response. Inspect impedance, acoustic phase,
  conventional group delay and the contribution of each driver.
- Examine horizontal and vertical directivity, sonograms and Spinorama
  results. Available curves depend on angular coverage. The application
  distinguishes measured, partial and estimated results.
- Compare versions or set a temporary reference before an edit. Arrange up
  to six plots and inspect related curves at a common frequency.
- Export diagrams and schematics as PNG or PDF and generate a bill of materials.

## Feedback and contributions

[Report an issue or suggest an improvement](https://github.com/RouvenWulff/LoudspeakerStudio/issues/new/choose).
Include the application version and a small example when possible. Remove
private information and share only data you have permission to distribute.
See [Contributing](CONTRIBUTING.md) for reporting and development guidance.
This is a personal project with no guaranteed update or support schedule.

## License

LoudspeakerStudio is distributed under the [GNU General Public License v3.0](LICENSE).
The **LoudspeakerStudio-Sources** ZIP on the [Alpha 12 release page](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.12)
includes dependency sources, build instructions and license notices.
