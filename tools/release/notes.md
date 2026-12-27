[LoudspeakerStudio](https://github.com/{repo}) helps you design passive crossovers from loudspeaker measurements.

## Windows x64 downloads

- **Recommended** · [Windows x64 Installer](https://github.com/{repo}/releases/download/{tag}/{setup}) installs for your account and adds Windows file associations for projects, drivers and libraries. Setup checks the Visual C++ runtime early. With your consent it downloads and installs the required Microsoft package, then continues setup.
- **Alternative** · [Windows x64 Portable ZIP](https://github.com/{repo}/releases/download/{tag}/{windows}) runs from its fully extracted folder. Start the top-level **LoudspeakerStudio.exe**. If prompted, install the Microsoft runtime separately.

Both downloads are unsigned. Windows may show a SmartScreen warning. Compare your download with its matching SHA-256 file and keep Windows protection enabled. See the [German setup guide](https://github.com/{repo}/releases/download/{tag}/README-DE.md).

## What's new since Alpha 9

- **Start with a driver.** In Enclosure → Simulation, choose a project driver, select one from the library or create a new record. Compare recommended alignments before drawing a cabinet. Each enclosure principle remembers its own volume and tuning.
- **Compare designs.** Name and colour your simulations, choose which ones to show and switch driver and port contributions independently. Compare at a common input voltage while keeping separate electrical settings. Closely spaced cutoff labels now follow frequency order.
- **Edit linked driver data.** The Thiele-Small pencil saves to the library and updates linked drivers in the open project. Review any conflicting edit before saving. For project-only edits, use Drivers. Project Undo cannot reverse a library save.
- **Build a cabinet.** Start from a simulation, adjust dimensions, place drivers and ports in the drawing and divide the cabinet into chambers. Review net volume, displacement and reported conflicts. Inspect individual braces in a dimensioned view. Choose Shelf, Bar, Cross, T or Window braces, including split windows.
- **Inspect resonances.** Cabinet Designer and Resonances now follow the same physical design. Select axial, tangential and oblique cavity modes or duct resonances in Curves. Set the upper frequency in Axis Settings.
- **Read and export plots.** Absolute SPL plots start at 60–110 dB. Customize the range or use Reset View. Export PNG or PDF graphics from the diagram menu.

## Projects and limits

Alpha 10 opens earlier projects. Keep the original with **Save As…** before editing. New cabinet and simulation data can require formats 10–17, which Alpha 9 cannot open. T braces and extended window layouts can require format 17. To upgrade, close LoudspeakerStudio and run the new installer.

Check clearances against your actual hardware. A simplified mounting envelope cannot describe every basket or magnet. Resonance peaks indicate frequencies in idealized geometries. Their heights do not predict absolute sound levels. Position-dependent absolute port output, damping and coupled internal absorbers are outside this model.

Automatic coil resistance is an empirical estimate. Enter measured DCR manually when available.

Physical validation of the bass extension is limited. Choose a reliable overlap with measured phase and at least three samples. Measured electrical impedance remains the load. The extension affects on-axis sound only. A multi-driver enclosure contributes its combined response once. Separate active symbols cannot share a chamber. Conflicting links fall back to measurements where available.

## Moving from the Alpha 4 portable ZIP

Back up your work and close all copies. You can leave the old folder in place. Setup uses the same Windows user profile, so compatible preferences carry over. Existing project files stay where you saved them. After verifying the installation, check the old folder for personal files and move any you want to keep before removing it manually.

Opening an older project leaves it unchanged. Extended driver specifications or photos can require project format 6, which Alpha 4 cannot read. Choose **Save As…** to keep a compatible original.

This is experimental software. Native Windows 10 testing is still pending. Large angular sweeps can lag during editing. Keep separate backups and verify design decisions independently. [Report problems](https://github.com/{repo}/issues) without private data.

## Corresponding source

[Download the complete corresponding source ZIP](https://github.com/{repo}/releases/download/{tag}/{source}) for [this revision](https://github.com/{repo}/tree/{revision}). It includes application sources, build scripts, dependency sources, notices and provenance. GitHub’s automatic archives contain only the repository snapshot.
