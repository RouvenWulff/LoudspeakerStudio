[LoudspeakerStudio](https://github.com/{repo}) helps you design passive crossovers from loudspeaker measurements.

## Windows x64 downloads

- **Recommended** · [Windows x64 Installer](https://github.com/{repo}/releases/download/{tag}/{setup}) installs for your account and adds Windows file associations for projects, drivers and libraries. Setup checks the Visual C++ runtime early. With your consent it downloads and installs the required Microsoft package, then continues setup.
- **Alternative** · [Windows x64 Portable ZIP](https://github.com/{repo}/releases/download/{tag}/{windows}) runs from its fully extracted folder. Start the top-level **LoudspeakerStudio.exe**. If prompted, install the Microsoft runtime separately.

Both downloads are unsigned. Windows may show a SmartScreen warning. Compare your download with its matching SHA-256 file and keep Windows protection enabled. See the [German setup guide](https://github.com/{repo}/releases/download/{tag}/README-DE.md).

## Before you upgrade

**Back up your projects and use Export Library… to save a separate copy of your Driver Library.** In earlier versions, changing one Thiele-Small parameter in the library could overwrite other local values in linked drivers in the open project. Alpha 11 transfers only the fields you change and asks before replacing a conflicting local value. It cannot reconstruct values already lost. Check older backups if you suspect a change.

The pencil in Enclosure → Simulation saves to the library. Use Drivers for project-only edits. Project Undo cannot reverse a library save.

## What changed since Alpha 10

- **Projects and libraries.** More checks run before saving an edit, recovering a project or merging a library. Switching projects preserves the saved selection. Scrolling over inactive parameter fields no longer changes their values.
- **Cabinets.** Resonance plots follow the selected cabinet even when there are too many modes to display. Port checks account for each mounting panel, flush ends and blocked openings.
- **Measurements.** Conflicting readings at equivalent angles and incompatible measurement references can prevent a misleading sum. Explicitly unwrapped phase is respected on new imports. Check warnings about ambiguous phase, units and negative resistance.
- **Calculations.** Corrections to repeated cavity modes, passive radiator loading, zero excursion limits and the ideal inductive coil fit can change results for affected designs. The parts list identifies extrapolated coil resistance estimates.

## Projects and limits

Alpha 11 opens earlier projects without introducing a new project format. Use **Save As…** to keep an older original. Formats 10–17 require Alpha 10 or later. Close all copies before running the installer.

The bass extension still uses a half-space model without finite-baffle correction. Check the transition against your measurements. Physical validation of the passive radiator model remains limited.

Check clearances against your actual hardware. A simplified mounting envelope cannot describe every basket or magnet. Resonance peaks indicate frequencies in idealized geometries. Their heights do not predict absolute sound levels. Position-dependent absolute port output, damping and coupled internal absorbers are outside this model.

Automatic coil resistance is an empirical estimate. Enter measured DCR manually when available.

Physical validation of the bass extension is limited. Choose a reliable overlap with measured phase and at least three samples. Measured electrical impedance remains the load. The extension affects on-axis sound only. A multi-driver enclosure contributes its combined response once. Separate active symbols cannot share a chamber. Conflicting links fall back to measurements where available.

## Moving from the Alpha 4 portable ZIP

Back up your work and close all copies. You can leave the old folder in place. Setup uses the same Windows user profile, so compatible preferences carry over. Existing project files stay where you saved them. After verifying the installation, check the old folder for personal files and move any you want to keep before removing it manually.

Opening an older project leaves it unchanged. Extended driver specifications or photos can require project format 6, which Alpha 4 cannot read. Choose **Save As…** to keep a compatible original.

This is experimental software. Native Windows 10 testing is still pending. Large angular sweeps can lag during editing. Keep separate backups and verify design decisions independently. [Report problems](https://github.com/{repo}/issues) without private data.

## Corresponding source

[Download the complete corresponding source ZIP](https://github.com/{repo}/releases/download/{tag}/{source}) for [this revision](https://github.com/{repo}/tree/{revision}). It includes application sources, build scripts, dependency sources, notices and provenance. GitHub’s automatic archives contain only the repository snapshot.
