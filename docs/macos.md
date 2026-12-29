# LoudspeakerStudio for macOS

Alpha 12 requires **macOS 26.0 or later**. The PySide6 and Shiboken slices
declare this deployment target even though the underlying Qt frameworks
declare a lower minimum. Python, Homebrew and developer tools are not needed.

1. Choose Apple menu → About This Mac. With an **Intel** processor download
   the Intel DMG. For an **Apple M-series** chip download Apple Silicon.
   Each disk image contains only its own architecture.
2. Download the matching SHA-256 file from the same GitHub pre-release.
   Compare the digest with `shasum -a 256` followed by the path to the DMG.
   Stop if the values differ.
3. Back up projects and export your Driver Library. Close any running copy.
   Open the DMG and drag LoudspeakerStudio onto Applications. Eject the
   image and start the copy in Applications. To upgrade, replace the
   application with the new copy. Keep personal files outside the app.
4. The app is **ad-hoc signed**. It has no Apple Developer ID signature
   or notarization. Gatekeeper can block it. If you have verified the
   download and trust the source, try opening it once, then use System
   Settings → Privacy & Security → Open Anyway if available. See
   [Apple’s guidance](https://support.apple.com/102445). Stop if macOS
   reports damage or malware. Never disable system protections.
5. Open one project (.lss), driver (.lssd) or library (.lssl) at a
   time. Use Save As for older projects. Help → Check for Updates opens
   the shared release page when a newer version is available. Select
   the correct chip again. Updates are manual.

For notices and library replacement instructions see
[Mac notices](../tools/macos/Notices.md) and Contents/Resources/Licenses
inside the app. Use the complete corresponding source ZIP for rebuilding.
