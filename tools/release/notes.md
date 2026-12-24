[LoudspeakerStudio](https://github.com/{repo}) helps you design passive crossovers from loudspeaker measurements.

## Windows x64 downloads

- **Recommended** · [Windows x64 Installer](https://github.com/{repo}/releases/download/{tag}/{setup}) installs for your account and adds Windows file associations for projects, drivers and libraries. Setup checks the Visual C++ runtime early. With your consent it downloads and installs the required Microsoft package, then continues setup.
- **Alternative** · [Windows x64 Portable ZIP](https://github.com/{repo}/releases/download/{tag}/{windows}) runs from its fully extracted folder. Start the top-level **LoudspeakerStudio.exe**. If prompted, install the Microsoft runtime separately.

Both downloads are unsigned. Windows may show a SmartScreen warning. Compare your download with its matching SHA-256 file and keep Windows protection enabled. See the [German setup guide](https://github.com/{repo}/releases/download/{tag}/README-DE.md).

## What's new since Alpha 8

- **Faster measurement import**. Files with clear decimal separators and angles import directly. You can still resolve ambiguous data and confirm replacements before overwriting measurements.
- **Inductor settings**. Choose Air, I or H core and 0.7, 1.0 or 1.4 mm wire. Resistance follows inductance continuously with DCR-2. You can edit resistance and tolerance independently. Read DCR on the schematic and check coil details in the bill of materials.
- **Extend bass response**. Link a crossover driver to a Closed Box, Bass Reflex or Passive Radiator design. The software matches level and timing to your measurement. Drag the markers to tune the blend, initially 200–250 Hz where available. Changes to the linked design update the response.
- **Check the blend**. Select the driver in Crossover. The blue segment marks the transition. Orange dashes show the system sum with the original measurement and green dashes show it with the aligned enclosure response. Deselect to hide these editing aids.

## Compatibility and limits

Alpha 9 opens Alpha 8 projects. Use **Save As…** to keep an older copy. Coil settings and bass links can require project formats 8 and 9 that older versions cannot open. To upgrade, close the application and run the new installer.

Automatic coil resistance is an empirical estimate. Enter measured DCR manually when available.

Physical validation of the bass extension is limited. Choose a reliable overlap with measured phase and at least three samples. Measured electrical impedance remains the load. The extension affects on-axis sound only. A multi-driver enclosure contributes its combined response once. Separate active symbols cannot share a chamber. Conflicting links fall back to measurements where available.

## Moving from the Alpha 4 portable ZIP

Back up your work and close all copies. You can leave the old folder in place. Setup uses the same Windows user profile, so compatible preferences carry over. Existing project files stay where you saved them. After verifying the installation, check the old folder for personal files and move any you want to keep before removing it manually.

Opening an older project leaves it unchanged. Extended driver specifications or photos can require project format 6, which Alpha 4 cannot read. Choose **Save As…** to keep a compatible original.

This is experimental software. Native Windows 10 testing is still pending. Large angular sweeps can lag during editing. Keep separate backups and verify design decisions independently. [Report problems](https://github.com/{repo}/issues) without private data.

## Corresponding source

[Download the complete corresponding source ZIP](https://github.com/{repo}/releases/download/{tag}/{source}) for [this revision](https://github.com/{repo}/tree/{revision}). It includes application sources, build scripts, dependency sources, notices and provenance. GitHub’s automatic archives contain only the repository snapshot.
