# LoudspeakerStudio documentation

[Download Alpha 11](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.11) ·
[What's changed](../CHANGELOG.md) · [Project overview](../README.md)

## Development checks

[Project and measurement acceptance](internal/acceptance-e1-e2.md) ·
[Measurement evidence](science/audit-measurements.md) ·
[Enclosure boundaries](science/audit-enclosures.md)

## Design a crossover

1. [Install on Windows (Deutsch)](windows-alpha-de.md) or [run from source](development/setup.md).
2. Follow [From measurements to a crossover](user-guide/getting-started.md).
   For the development version, see the [Driver Library](user-guide/driver-library.md).
   Review [measurement import, units and mirroring](user-guide/measurement-import.md).
3. [Edit and wire the circuit](user-guide/schematic-editor.md), then
   [read and inspect results](user-guide/simulation-workspace.md).
4. [Compare designs, undo changes and recover projects](user-guide/crossover-comparison.md).
   [Export graphics or a bill of materials](user-guide/export.md).

For the display see [layouts](user-guide/diagram-layouts.md),
[headers and axes](user-guide/diagram-headers.md) and
[appearance and curve colors](user-guide/appearance.md).

## Understand the results

| Question | Reference |
| --- | --- |
| How does the electrical network load the amplifier? | [Network solver](science/network-solver.md), [electrical response](science/electrical-response.md), [current balance](science/current-balance.md) |
| How are driver responses combined? | [Acoustic response](science/acoustic-response.md), [coherent summation](science/acoustic-summation.md), [group delay](science/group-delay.md) |
| Which angles and assumptions support a curve? | [Spinorama](science/spinorama.md), [rear energy and estimates](science/rear-energy.md), [result quality](science/result-quality.md) |
| How are plots updated and interpolated? | [Live spatial analysis](science/live-spatial.md), [sonograms](science/sonograms.md) |

## Develop and verify

- [Contribute](../CONTRIBUTING.md) and [set up Python, Qt and CI](development/setup.md).
- Review the [architecture](development/architecture.md), [project format](development/project-format.md),
  [error presentation](development/error-presentation.md) and [adaptive rendering](development/adaptive-sonograms.md).
- Check [Windows packaging and validation](windows-alpha.md), the
  [local distribution directory](development/local-distribution.md) and
  the [pre-release procedure](development/alpha-release.md).

## Follow development

Start with the [roadmap](internal/roadmap.md) and [backlog](internal/backlog.md).
The [Enclosure design study](design-studies/enclosure/README.md) illustrates
future work. Its example calculations are unsuitable for design validation.

For maintainers, the [session handover](internal/handover.md) links to the
[current status](internal/development-status.md), [decision index](internal/project-context.md)
and [historical evidence](internal/history/README.md). The internal directory
is public and contains project records only.
