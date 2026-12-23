[LoudspeakerStudio](https://github.com/{repo}) helps you design passive crossovers from loudspeaker measurements.

## Windows x64 downloads

- **Recommended** · [Windows x64 Installer](https://github.com/{repo}/releases/download/{tag}/{setup}) installs for your account and adds Windows file associations for projects, drivers and libraries. Setup checks the Visual C++ runtime early. With your consent it downloads and installs the required Microsoft package, then continues setup.
- **Alternative** · [Windows x64 Portable ZIP](https://github.com/{repo}/releases/download/{tag}/{windows}) runs from its fully extracted folder. Start the top-level **LoudspeakerStudio.exe**. If prompted, install the Microsoft runtime separately.

Both downloads are unsigned. Windows may show a SmartScreen warning. Compare your download with its matching SHA-256 file and keep Windows protection enabled. See the [German setup guide](https://github.com/{repo}/releases/download/{tag}/README-DE.md).

## What's new since Alpha 6

- **New Enclosure Workspace**. Save alternative designs for a project driver and compare Closed Box and Bass Reflex responses, impedance and cone excursion. Inspect port velocity and group delay in Analysis.
- **Cabinet Designer**. Start with a net volume or dimensions, explore cabinet proposals and account for walls and displaced volume.
- **Automatic recommendations and alignments**. Start from the driver's parameters, choose a preferred port bore or enter your own, then edit tuning frequency or physical length. Actual Fb shows the result with a buildable whole-millimetre length.
- **Series resistance and capacitor simulation**. New designs start with 0.5 Ω of extra resistance. Enable a series capacitor for GHP or BRHP and adjust its value and ESR.
- **Crossover**. Valid filters with strongly attenuated branches are less likely to stop with a current balance warning. Wiring hints stay at the lower left. Smart-Guides and intermediate wire contacts remain available.
- **Driver Library**. The progress window no longer blocks Merge or Replace after importing a library.

## Compatibility and limits

Alpha 7 opens Alpha 6 projects. Saving enclosure designs requires project format 7, which older releases cannot read. Use **Save As…** to keep an older copy. To upgrade, close the application and run the new installer.

Enclosure predictions use linear small-signal models and remain separate from the crossover. Check real port clearance, noise and excursion before building. Passive radiators support mechanical tuning only. Acoustic simulation and independent cabinet measurement comparisons are still pending.

## Moving from the Alpha 4 portable ZIP

Back up your work and close all copies. You can leave the old folder in place. Setup uses the same Windows user profile, so compatible preferences carry over. Existing project files stay where you saved them. After verifying the installation, check the old folder for personal files and move any you want to keep before removing it manually.

Opening an older project leaves it unchanged. Extended driver specifications or photos can require project format 6, which Alpha 4 cannot read. Choose **Save As…** to keep a compatible original.

This is experimental software. Native Windows 10 testing is still pending. Large angular sweeps can lag during editing. Keep separate backups and verify design decisions independently. [Report problems](https://github.com/{repo}/issues) without private data.

## Corresponding source

[Download the complete corresponding source ZIP](https://github.com/{repo}/releases/download/{tag}/{source}) for [this revision](https://github.com/{repo}/tree/{revision}). It includes application sources, build scripts, dependency sources, notices and provenance. GitHub’s automatic archives contain only the repository snapshot.
