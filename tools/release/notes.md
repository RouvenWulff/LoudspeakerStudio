[LoudspeakerStudio](https://github.com/{repo}) helps you design passive crossovers from loudspeaker measurements.

## Windows x64 downloads

- **Recommended** · [Windows x64 Installer](https://github.com/{repo}/releases/download/{tag}/{setup}) installs for your account and adds Windows file associations for projects, drivers and libraries. Setup checks the Visual C++ runtime early. With your consent it downloads and installs the required Microsoft package, then continues setup.
- **Alternative** · [Windows x64 Portable ZIP](https://github.com/{repo}/releases/download/{tag}/{windows}) runs from its fully extracted folder. Start the top-level **LoudspeakerStudio.exe**. If prompted, install the Microsoft runtime separately.

Both downloads are unsigned. Windows may show a SmartScreen warning. Compare your download with its matching SHA-256 file and keep Windows protection enabled. See the [German setup guide](https://github.com/{repo}/releases/download/{tag}/README-DE.md).

## What's new since Alpha 7

- **Passive radiator simulation**. Choose a radiator model, set the quantity and adjust the added mass per unit. Compare the combined response, driver and radiator contributions, impedance and excursion. The model has been validated mathematically. Physical validation against measured enclosures is still pending.
- **Windows startup**. A splash screen appears while the application opens. Driver input fields now appear inside the main window, avoiding the brief flash of separate windows during startup.
- **Measurement import**. A single horizontal or vertical response without a recognizable angle starts at an editable 0°. Angles in filenames still take priority. For a batch, enter any missing angles before importing. Existing measurements still require explicit replacement.
- **Impedance files**. Import conventional three-column ZMA files whose Data line names only impedance in ohms and phase in degrees.

## Compatibility and limits

Alpha 8 opens Alpha 7 projects. Use **Save As…** to preserve an older copy. Alpha 7 may reject projects saved with new passive radiator loss settings. Projects with enclosure designs require format 7. To upgrade, close the application and run the new installer.

Enclosure predictions use linear small-signal models and remain separate from the crossover. Check real clearances and excursion before building.

## Moving from the Alpha 4 portable ZIP

Back up your work and close all copies. You can leave the old folder in place. Setup uses the same Windows user profile, so compatible preferences carry over. Existing project files stay where you saved them. After verifying the installation, check the old folder for personal files and move any you want to keep before removing it manually.

Opening an older project leaves it unchanged. Extended driver specifications or photos can require project format 6, which Alpha 4 cannot read. Choose **Save As…** to keep a compatible original.

This is experimental software. Native Windows 10 testing is still pending. Large angular sweeps can lag during editing. Keep separate backups and verify design decisions independently. [Report problems](https://github.com/{repo}/issues) without private data.

## Corresponding source

[Download the complete corresponding source ZIP](https://github.com/{repo}/releases/download/{tag}/{source}) for [this revision](https://github.com/{repo}/tree/{revision}). It includes application sources, build scripts, dependency sources, notices and provenance. GitHub’s automatic archives contain only the repository snapshot.
