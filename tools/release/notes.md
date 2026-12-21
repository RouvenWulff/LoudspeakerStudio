[LoudspeakerStudio](https://github.com/{repo}) helps you design passive crossovers from loudspeaker measurements.

## Windows x64 downloads

- **Recommended** · [Windows x64 Installer](https://github.com/{repo}/releases/download/{tag}/{setup}) installs for your account and adds Windows file associations for projects, drivers and libraries. Setup checks the Visual C++ runtime early. With your consent it downloads and installs the required Microsoft package, then continues setup.
- **Alternative** · [Windows x64 Portable ZIP](https://github.com/{repo}/releases/download/{tag}/{windows}) runs from its fully extracted folder. Start the top-level **LoudspeakerStudio.exe**. If prompted, install the Microsoft runtime separately.

Both downloads are unsigned. Windows may show a SmartScreen warning. Compare your download with its matching SHA-256 file and keep Windows protection enabled. See the [German setup guide](https://github.com/{repo}/releases/download/{tag}/README-DE.md).

## What's new since Alpha 5

- **Smart-Guides** help you align components and drivers precisely. Dashed horizontal and vertical lines show which terminals line up as you place or move a part or draw a wire.
- **Wire previews** highlight every intermediate terminal that will connect. Completing the wire connects those terminals in one edit. The editor warns you about unintended component bypasses and ambiguous connections before you finish.

**Existing saved circuits retain their original electrical connectivity.** Review previously drawn wires that visually cross open component terminals. Redraw them where you intended a connection. Wire crossings without a junction remain separate.

Alpha 6 uses the same project format as Alpha 5. To upgrade an installed copy, close the application and run the new installer.

## Moving from the Alpha 4 portable ZIP

Back up your work and close all copies. You can leave the old folder in place. Setup uses the same Windows user profile, so compatible preferences carry over. Existing project files stay where you saved them. After verifying the installation, check the old folder for personal files and move any you want to keep before removing it manually.

Opening an older project leaves it unchanged. Extended driver specifications or photos can require project format 6, which Alpha 4 cannot read. Choose **Save As…** to keep a compatible original.

This is experimental software. Native Windows 10 testing is still pending. Large angular sweeps can lag during editing. Keep separate backups and verify design decisions independently. [Report problems](https://github.com/{repo}/issues) without private data.

## Corresponding source

[Download the complete corresponding source ZIP](https://github.com/{repo}/releases/download/{tag}/{source}) for [this revision](https://github.com/{repo}/tree/{revision}). It includes application sources, build scripts, dependency sources, notices and provenance. GitHub’s automatic archives contain only the repository snapshot.
