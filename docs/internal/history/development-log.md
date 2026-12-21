# Development log through the Alpha 4 acceptance build

> Historical record from `29eeae8`. Each entry describes its own checkpoint.
> Instructions, open gates, timings and test counts below are historical.
> Start with the [handover](../handover.md) and [current status](../development-status.md).

## 7.8-F · Corrected Alpha 4 Windows acceptance build

The owner accepted the local [diagram continuity correction](../../science/live-spatial.md#presentation-during-live-edits)
on the Intel iMac. The earlier Windows acceptance artifact at `061b3c3`
remains unpublished and must be preserved. Keep `0.1.0a4` and prepare a
separate Windows acceptance package from the corrected revision with
`publish=false`. Record its workflow, digests and expiry separately.
Windows acceptance and publication approval remain outstanding.

## 7.8-F · Alpha 4 native acceptance

[Alpha 3](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.3)
was published from `d972236`. Alpha 4 (`0.1.0a4`) changes only presentation
of [pending diagram results](../../science/live-spatial.md#presentation-during-live-edits).
Keep the [Windows acceptance build](../../windows-alpha.md) unpublished. Preserve
the verified rehearsal ID and both artifact digests outside this checkout.
Check the recorded expiration date before any separately authorized
promotion. No draft or tag before native approval.

## 7.8-E · Alpha 3 handover

Release identity `0.1.0a3`, Windows resources `0.1.0.3`, public pre-release
tag `v0.1.0-alpha.3`. Use the exact [release gates](../../development/alpha-release.md) and
record run IDs, final checksums and public verification separately from
the source revision. Preserve both older releases. The first rollout
requires a publication-disabled rehearsal before promoting its artifacts.
Native Windows 10/11 startup, physical scroll and display checks remain
separate from hosted validation.

The first rehearsal at `dced0cf` blocked packaging. Project replacement
must withdraw inactive references, delay samples, menu actions and
diagnostics. Recovery must restore its conventional result even when
opened in Drivers. Check wheel steps separately from coalesced solves
and verify the final submission against the current project.

## 7.8-D · Drivers and shared dropdowns

[Mirror Horizontal Measurements](../../user-guide/measurement-import.md#horizontal-symmetry)
uses the existing policy and an accessible compact note. The shared combo
box paints the version selector arrow throughout the application.
[Phase 8.5](../ui-design-guidelines.md#low-frequency-transition-controls) remains
a product and UI decision only.

## 7.8-C · Wheel input and visibility

[Measured wheel results](performance-wheel.md) show faster conventional
plots and intermediate directional and image updates. Native sustained
frame-rate targets remain open, particularly on large spatial sweeps.
Keep original scientific resolution and checks. Recheck physical wheel
interaction, both maps and long sessions during native acceptance.

## 7.8-B · CI and release preparation

Preserve the published Alpha 1 and Alpha 2 tags and assets. The new
[release procedure](../../development/alpha-release.md) requires exact push CI, a verified
Windows build and a matching source companion. Rehearse before first use.
No branch protection or release settings changed.

## 7.8-A · Windows x64 Alpha 2 maintenance

[Alpha 1](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.1)
shipped from `3f24449`. Its tag, five assets and local evidence remain
the baseline. The owner confirmed startup on Windows 11 and accepted the
runtime update dialog. The later README change at `12db06b` is retained.

Alpha 2 (`0.1.0a2`) changes one default and one information label.
[Disconnect on move](../../user-guide/schematic-editor.md) applies when no valid local
choice exists. Keep both stored values and Alt/Option inversion. The
[automatic symmetry message](../../user-guide/measurement-import.md#horizontal-symmetry)
uses one compact label with an accessible explanation. Visibility logic,
movement algorithms, numerical methods, tolerances and project schemas
remain unchanged.

Intel macOS 15.5 with Python 3.13.3 and Qt 6.12.1 passed all 2,901
offscreen tests with warnings treated as errors. Focused checks passed
64 cases and another 28 at each of 125%, 150% and 200%. Six separate
processes confirmed both choices and no write on a fresh startup. Local
smoke, runtime policy, Ruff, strict mypy, dependency, documentation and
workflow checks passed.

The first Windows validation of `0cf6b49` passed 512 cases and failed
the new compact label test. The complete label needed 18 pixels at a
width of 713, exceeding the assumed 12 pixels plus four. Compare against
the same label at ample width to account for platform font metrics.
Require one line at normal width and taller unclipped text when narrow.
This correction changes only the test and its documentation.

The Windows distribution job for `12af336` passed 513 tests and the
extracted startup checks. The full CI matrix also exposed failures that
predate Alpha 2. Ubuntu failed the same enlarged-font centering assertion
as Alpha 1. Windows CI on `0cf6b49` failed the same 74 cases as `3f24449`.
Configure the Windows offscreen font directory as in the portable job.
Test the [documented placement interval](../../user-guide/diagram-headers.md#native-review-corrections)
at minimum and 1500 px window widths, plus unconditional centering at
2400 px. Retain the one-pixel tolerance and verify exact placement at
the available edge when the center is occupied. No product layout changes.

After the font correction, Ubuntu passed and Windows exposed a rounding
defect at the negative scroll limit. At 0.225 scale the viewport corner
could fall outside the drawing by one floating-point step. The regression
reproduced locally without relying on platform fonts. Check the combined
transform and the separate inverse of scrollbar and translation at
the limit, including near-unit scales Qt treats as translations. Preserve
the original bounds and tolerance. Local viewport, zoom and movement
tests passed 96 cases. This affects viewport positioning only.

The [Windows pipeline](../../windows-alpha.md) now checks the movement preference
and exercises both refinements in the extracted build. Keep the updated
internal checklist and verification records outside the public uploads.
Use the exact verified commit for `v0.1.0-alpha.2`. Windows 10, native
Alpha 2 acceptance, private C5 data, independent scientific comparisons
and long-session observation remain outstanding.

## Alpha 1 handover · icon and planning reference

Start with [AGENTS.md](../../../AGENTS.md) and [project context](../project-context.md)
for the specification and decision index. Icon commit `a0ddc57` is on
main. The [native checklist](ersttest-de.md) covers A–F including the
macOS–Windows round trip. Build and verify this documentation revision
before owner acceptance. Windows 10, the private C5 regression, independent
scientific comparisons and native long-session observation remain open.
The freeze continues. Publication requires separate owner authorization.

The [V3 study](../../design-studies/enclosure/README.md) is documentation only.
A local Chromium interaction check covered all four views, geometry,
IHA, diagram selection, enclosure types and 45 mm inset in print preview.
No scientific or manufacturing validation is implied. [Enclosure](../enclosure.md)
remains future work after external publication. Internal navigation,
library details and the proposed 8.6 and 8.7 assignments remain open.

## Alpha 1 application icon · Variant 03 “Frequenzweiche”

This presentation-only freeze exception starts from `d2e5cfd`. The
version remains 0.1.0a1. The eleven [original icon resources](../../../assets/icons/)
include two SVG sources, eight PNG sizes and one seven-size ICO.
Qt shares the size-specific PNGs between the application and main window.
Dialogs inherit the icon. The separately drawn 16 px version is preserved.
The original wordmark, exports and user preferences are unchanged.

The [Windows builder](../../windows-alpha.md#application-icon) uses the supplied
ICO for both executables and checks their embedded image data and the
runtime PNG files after extraction. Existing launcher prerequisite checks
and both startup paths remain unchanged. The existing workflow invokes
this builder. Include all eleven resources in the next source snapshot.

Intel macOS offscreen validation passed all 2,891 tests with warnings
treated as errors. Isolated source and simulated frozen startup, icon
selection and About also passed at 125%, 150% and 200%. Seven additional
branding and export checks passed at 150%. All eleven files matched
the supplied archive byte for byte. Ruff lint and format, strict mypy,
dependency checks, documentation links and whitespace checks passed.

The package for `d2e5cfd` predates the icon. Keep it intact. The new
Windows build must pass the executable checks before the owner can
complete [native acceptance, section F](ersttest-de.md). The earlier
Windows test results apply only to the earlier revision.

## Alpha 1 correction package on Intel macOS

Approved exceptions following `c8f4f7e`. Version 0.1.0a1 and the existing
joint impedance switch and separate export options are unchanged.
[Driver symmetry](../../user-guide/measurement-import.md#horizontal-symmetry) now defaults
to Automatic for new drivers. [Schema 5](../../development/project-format.md#schema-5)
persists only actual decisions and original data. Legacy inputs retain
the system policy. The [scientific comparison](../../science/live-spatial.md#driver-symmetry)
matches explicit signed data exactly for the tested complex, spatial and
sonogram results. The local C.1 and C.2 archives passed hash checks,
all 1,296 rows with six statistics and the independent and production
comparisons. The private 93-case C5 materials were unavailable on this iMac.

The view now stores exact logical pixel offsets. Dividing by the scale
on save and multiplying on restore had introduced a rounding error.
Existing stored scene-coordinate views remain valid. Regression coverage
includes repeated restores at all 24 levels. The ten-second sonogram
timeout recurred at the first mixed-cursor case in a full run, although
both scales passed in isolation and at 2×. In a 78-case sequence,
3,505 Qt top-level objects still existed before that case. Processing
previously queued DeferredDelete events before each Qt test reduced
this to 210. This addresses suite isolation without changing the
application worker, timeout, assertions or numerical tolerances.

The final isolated Intel macOS 15.5 suite (Python 3.13.3, Qt 6.12.1)
passed all 2,887 tests with warnings treated as errors. Focused 1.5×
and 2× UI checks, strict mypy, Ruff lint and format, pip check, imports
of all 20 simulation modules without Qt, the portable C policy checks,
actionlint and local documentation link checks passed.

The [Windows launcher](../../windows-alpha.md#native-startup-and-prerequisites)
checks v14 x64 before CPython or Qt. The previous binary started and
passed the owner's Windows 11 check after updating 14.34.31931.
The revised workflow tests the prerequisite policy, launcher PE imports,
extracted calculation path and regular visible startup. Keep its artifacts
together with the matching source companion. Native acceptance of this
revision is pending. Use the [German checklist](ersttest-de.md).
No release, tag, draft or external sharing before acceptance.

## Correction 1.12 — impedance marker defaults

Approved feature-freeze exception based on `938dc06`. Drivers and each
Crossover impedance plot retain one **Show Min/Max** switch. It starts
enabled and **Reset View** enables it on that plot. Local choices still
take precedence over the shared legacy setting where applicable. Layout
resets preserve these choices. [PNG and PDF](../../user-guide/export.md#impedance-annotations)
retain separate minimum and maximum options, both enabled by default
and after Graphics **Reset**. No change to calculation, tolerances,
label placement, legend behavior or project storage.

On Intel macOS 15.5 with Python 3.13.3 and Qt 6.12.1, 36 focused
offscreen tests passed, including isolated launch, restart, reset,
legacy settings and output. Nine focused checks also passed at 2×.
Ruff lint and formatting, strict mypy and dependency checks passed.

The two disjoint offscreen selections covered 2,853 tests with warnings
as errors. 2,851 passed and two failed. The sonogram readiness timeout
in `test_mixed_cursor_axes_and_resize[1.0]` did not recur alone or in
the nine-test sonogram UI module. Its cause is unconfirmed.
`test_reopen_geometry_and_logical_view[1.73]` reproducibly failed the
exact transform comparison after switching versions, including on an
isolated copy of unchanged `938dc06`. The vertical translation differed
by about 1.42 × 10⁻¹⁴ pixels on this iMac. The schematic and its tests
are unchanged.

[Native checks LS75-56 through LS75-58](phase-75-acceptance.md#impedance-defaults-for-correction-112)
remain pending. No release or tag before owner acceptance.

## Windows Alpha redistribution preparation — 2026-12-20

Preserve [build 50557012944](https://github.com/RouvenWulff/LoudspeakerStudio/actions/runs/50557012944)
at `3015ac1ced35af85209dc28b008e845ee5a675cc`. All 456 Windows tests and
the isolated frozen test passed. Review the [desktop packaging changes](../../windows-alpha.md#desktop-redistribution-build)
and [notices](../../../tools/windows/THIRD-PARTY.md) before sharing a replacement.
The new build uses Microsoft's separately installed x64 runtime and omits
unused virtual keyboard dependencies. Match the application ZIP to a
separate revision-specific source and notice archive. Keep verification
reports internal. Native Windows 10 and 11 acceptance remains outstanding.
No release, tag or external delivery is part of this preparation.

## Windows Alpha build validation — 2026-12-20

The [Alpha checkpoint](https://github.com/RouvenWulff/LoudspeakerStudio/commit/7071bb8c9b1208ee5b61da9dee1e3e02c3dc2847)
is on main. The [first Windows run](https://github.com/RouvenWulff/LoudspeakerStudio/actions/runs/50554299661)
passed 443 checks and failed nine PDF text checks and two layout checks
before packaging. The Windows offscreen plugin uses FreeType. Point its
test process at the runner's installed Fonts directory and verify font
availability. Keep the native frozen test independent of this setting.
The [second run](https://github.com/RouvenWulff/LoudspeakerStudio/actions/runs/50554647835)
found 56 font families and passed all 454 tests. PyInstaller then rejected
the version resource. Use the fixed file information parameter `ffi` and
check the constructor keywords in the portable resource test.
The [third run](https://github.com/RouvenWulff/LoudspeakerStudio/actions/runs/50555084452)
created the executable. Archive validation rejected the editable installation
URL collected by PyInstaller. Drop that URL and the installation file list
from the temporary application metadata copy. Keep the archive guard intact.
The [fourth run](https://github.com/RouvenWulff/LoudspeakerStudio/actions/runs/50555520824)
reached the separate extraction but the GUI process timed out. Capture
startup exceptions and blocked Python stacks only for the synthetic smoke
test. Keep the 120-second limit and require the complete result marker.
The [diagnostic run](https://github.com/RouvenWulff/LoudspeakerStudio/actions/runs/50556145853)
identified the excluded Qt PDF module imported by the purchasing dialog.
Include Qt PDF and exercise the actual PDF preview during smoke testing.
Include PDFium and its embedded libraries in the notice and source review.
The [first successful build](https://github.com/RouvenWulff/LoudspeakerStudio/actions/runs/50556467090)
passed 456 tests and the extracted smoke test. Inspection identified
development stubs and wheel installation records. Exclude these from
the final package, retain licenses and record the separate PDF wheel.
Require a passing build, artifact inspection, desktop validation and
redistribution review before external testing.

## 7.6 and Windows x64 Alpha preparation — 2026-12-20

Local preparation on main at `cbbbd6d125f6756bd4e524ebb637895b023bd5a5`.
No staging, commit, tag, remote build or publication. Follow the revised
[roadmap](alpha-plan.md#standalone-external-alpha). The first external
Alpha targets Windows x64 only. Keep the feature freeze and defer the
VituixCAD comparison until after publication. Continue long-session native
memory observation during Alpha alongside subsequent development.

- The [validation and build record](../../windows-alpha.md) distinguishes
  analytical checks from the outstanding external comparison. A new
  independent lossy filter reference covers both passive state variants.
  No simulation implementation or existing thresholds changed.
- Isolated fresh processes reproduced both schema 3 and 4 projects after
  source removal, editing and another save. No schema change. Recovery
  P-46 through P-49 now have automated coverage. Reject malformed recovery
  paths instead of treating them as unnamed projects. Native 7.5 counts
  below remain historical. Cross-machine transfer is still unverified.
- Refresh the editable installation for 0.1.0a1. About and Help provide
  release and build identity, system information and local error logs.
  The first [Windows workflow](../../../.github/workflows/windows-alpha.yml)
  builds an unsigned folder, tests its extracted executable, then supplies
  a ZIP, checksum and build record. Review the [German guide](../../windows-alpha-de.md).
- Next, after explicit authorization, publish the reviewed workflow on
  main and dispatch it manually. Require successful Windows tests, clean
  desktop checks and redistribution clearance before sending anything to
  testers. Long-term memory and packaging for other OSes remain open.

### Validation fingerprint

The checks ran on Apple Silicon macOS with CPython 3.13.18, PySide6
6.12.1, NumPy 2.5.5 and SciPy 1.18.1. The Windows job selects 3.13.17.
The local environment is independent of the Windows build tool group.

One complete Qt Offscreen run with isolated preferences and warnings as
errors passed **2,838 tests in 274.42 s** with eight known longdouble
precision or range skips, zero failures. Focused runs included 154
adjacent tests, six Alpha checks and 13 targeted 2× cases. These counts
overlap. The hidden source smoke test passed after waiting for diagram
publication. Ruff lint and formatting, strict mypy including build tools,
pip check, 56 Qt-free imports, actionlint 1.7.12, local document links,
Git integrity and whitespace passed. The Windows dependency dry run
checked wheel resolution only. No native Windows or packaged run yet.

Reproduce the two SHA-256 fingerprints from the repository root in the
same environment. The first includes the final actionlint-checked shell
failure handling. That workflow-only adjustment did not alter tested code.

```sh
git ls-files -co --exclude-standard -- src tests tools/windows/*.py assets pyproject.toml .github/workflows | LC_ALL=C sort | xargs shasum -a 256 | shasum -a 256
python -m pip --disable-pip-version --no-cache-dir freeze --all | shasum -a 256
```

| Scope | SHA-256 |
| --- | --- |
| 236 source, test, build, asset and configuration files | `1d929edbc85d619a4a81a3efd3ec8f37cf0e4c99f6488f646f6b8d0276e49153` |
| Local dependency listing including editable path | `163a84517a5c4338ae1455748f3d16354b11b68e4a503889928312269a92a4db` |

## Phase 7.5-A and 7.5-B complete — 2026-12-19

The owner accepted [editing, comparison and recovery](../../user-guide/crossover-comparison.md)
and [legends and exports](../../user-guide/export.md) on Apple Silicon macOS. The
[independent 55-case review](phase-75-acceptance.md#owner-results-and-focused-retest)
went from 48 passes, one failure and six skips to **51 passes, no unresolved
failures and four deferred recovery checks**. Immediate legend updates
and dragging (P-24), independent positions (P-25), zoom and reset (P-05),
numeric Undo/Redo (P-10), direct state actions and both sonogram planes
with references (P-34) passed the focused retest. The subsequent approved
removal of duplicate live legend tooltips has automated coverage only.

The [roadmap and backlog](../roadmap.md) govern future work. Ordinary
features are frozen until external Alpha publication. Next is **7.6-A,
independent scientific validation**. Keep [P-46 through P-49 and isolated
project portability](../product-requirements.md#phase-76-b-verification),
native memory observation and other platform checks open. No release
or further development phase is part of this checkpoint.

The initial automated checkpoint run found six failures in schematic view
restoration (2,816 passed, eight skipped in 277.08 s). Five invalid or absent
preferences exposed fractional initial positioning. One version switch
lost exact transform equality after a zoom and pan. Restoring the previous
inward whole-pixel start for existing layouts resolves both cases without
rounding later zoom anchors. The correction has automated coverage only.
No scientific thresholds or existing assertions changed in this cleanup.

### Final automated validation

The corrected build passed **2,822 tests in 273.13 s** with no failures
on Apple Silicon macOS (Python 3.13.18, Qt Offscreen, isolated preferences,
warnings as errors). Eight of 2,830 cases skipped because longdouble
lacks extra precision or exponent range here. All 11 targeted restoration
and zoom tests and 116 targeted 2× checks passed, including live legend
interaction and accessibility. Ruff lint and format, strict mypy, pip check,
50 Qt-independent submodule imports, local links and anchors, the 55
repository checklist rows, Git integrity and whitespace checks passed.

The 226-file source, test and configuration manifest is
`c64eed797f5e52655a03054a8a643f2292e34ccccbe8cb965538e2de79dbb85e`.
The dependency listing matched the earlier 7.5-B run. The two view modules
and legend test were the only code and test changes from the focused
acceptance build. All automated results above were obtained afresh.
Earlier private C5 and performance results remain historical evidence
only. They were neither repeated nor counted as new checkpoint checks.

## Historical checkpoint notes

Earlier validation counts, pending reviews and planning statements below
describe their respective stages. Use the current status above for handover.

## Phase 7.5 – final corrections before focused native retest

The following changes addressed the original owner observations.

- **P-24 failed.** The cached plot included its viewport children and
  could redisplay old pixels without painting the legend. The live key
  now moves as a separate widget above the plot. Qt restores the area
  it leaves. Plot moves also update the anchor while results are pending.
- **P-05 passed with an observation.** The [zoom measurements](phase-75-acceptance.md#zoom-measurements)
  distinguish a change of anchor from lost fractional scroll values.
  The view transform retains those fractions. Reset and Fit preserve the
  current upper-left point. Toolbar zoom still uses the viewport center.
- **P-10 passed with an observation.** One local Undo now reverses a
  manual numerical draft. A confirmed change uses project history.
- The additional usability correction exposes the three mutually exclusive
  passive states directly in the schematic context menu.

Qt Offscreen on Apple Silicon used isolated preferences and warnings as
errors. Before the fix, SPL, Directivity and Impedance had zero legend
paint events and unchanged window pixels on Always Show. The new
`tests/test_interaction_fixes.py` reads the offscreen window buffer
without forcing a widget paint. It checks two intermediate drag positions,
old pixels, release, mode switches, a second instance and cache reuse.
It also covers precision, numeric editing and the direct state actions.

All 288 neighboring tests passed. The first focused and 2× runs caught
a positioning issue during maximization while comparison data was
pending. After correcting that case, 261 focused tests and 115 selected
2× checks passed. Ruff lint and formatting, strict mypy, local links,
all 55 repository IDs and whitespace passed. The 226-file source, test
and configuration manifest is
`3c64d8506d69ad8c3fe3d1adef184553dbc99a8067d4b59258e068ded13193b3`.
The previous 225-file manifest matched before editing. All 78 existing
paths were preserved on main at `ae400049997c7fb476d1d526fce367f43e84064b`.
No staging, commit or push. Reserve the complete suite for the authorized
joint Git checkpoint. Phase 7.6 has not started.

## Phase 7.5 – third corrections before consolidated native testing

All 76 paths from the previous package were present and its 223-file
manifest matched before editing. The uncommitted changes on main at
`ae400049997c7fb476d1d526fce367f43e84064b` now include two additional
test modules. No pull, staging, commit or push was performed.

- [Interactive legends](../../user-guide/crossover-comparison.md#integrated-legends) in
  Automatic identify only visible comparison and reference sources.
  Always Show lists individual curves. Always Hide suppresses the key.
  The local per-instance mode and relative anchor survive a restart.
  Columns, wrapped names and scrollable details keep dense keys usable.
  Identical strokes or coincident curves still require inspection.
- [Aspect Ratio](../../user-guide/export.md#aspect-ratio) is local to each content type.
  Single diagrams start at 3:2. Drawings and layouts start at Automatic.
  Fixed dimensions include headers and keys. PDF fits within the chosen
  paper. Existing scientific data, export legend choices and the
  adaptive sonogram raster limits remain independent of live legends.
- Both output dialogs default to branding on, respect stored off values
  and reset independently. CSV remains free of presentation elements.

On Apple Silicon macOS, 75 focused cases and 249 adjacent regressions
passed with isolated settings, Qt Offscreen and warnings as errors.
Another 102 checks passed at 2× scale. The tests include real PNG sizes,
rendered PDF alignment, a separate process restart and 28 visible angle
traces grouped under four names. The 60 MP boundary used a bounded
preview. A regression exposed premature saving of a size rejected by the
diagram layout after Return. The corrected test verifies restoration of
the previous dimensions. Ruff lint and format, strict mypy, pip check,
local links, acceptance IDs and whitespace passed. The current 225-file
source, test and configuration manifest is
`a451e6ab7edae877291eb89027e7bbff45f54decd32b37b93e796bba05b38c8b`.

The [55 native scenarios](phase-75-acceptance.md) retain IDs 01–49
and add 50–55. Physical display, pointer and trackpad behavior, printing,
the owner's project and other platforms remain pending. Reserve the full
suite for the authorized checkpoint after consolidated native acceptance.
The external Alpha roadmap is unchanged.

## Phase 7.5 – second corrections

The second package builds on all 67 uncommitted paths from the first
correction review. The branch remains main at `ae400049997c7fb476d1d526fce367f43e84064b`.
The [49 native cases](phase-75-acceptance.md) keep their original IDs.

- [Graphics and purchasing](../../user-guide/export.md) remember separate local choices
  even on cancellation. Reset is scoped to the dialog. Graphic titles
  stay centered with the default two-color credit. PNG starts at 1200 px,
  supports 400–8192 px and checks output height and memory limits.
- All nine types are selectable. Duplicate names describe visible rows
  and columns. Other versions and hidden plots use a private presentation
  and detached calculation without switching the live project. An
  overlay alone cannot validate missing primary data. A temporary
  reference remains with the active version.
- Optional impedance extrema use the primary magnitude samples inside
  the frequency range. Automatic legend placement reserves the markers
  and text. Application selection fields share below-first placement.

On Apple Silicon macOS, 64 export and purchasing tests and 543 adjacent
tests passed with Qt Offscreen, isolated settings and warnings as errors.
An additional 91 cases passed at 2×. Checks included a separate process
restart, rendered title coordinates, actual PNG and PDF output, stale
requests, synthetic version results against separately requested solves,
and impedance against an analytical series load. Large dimensions were
checked with bounded previews and geometry assertions. Ruff lint and
format, strict mypy, pip check, local links, acceptance IDs and whitespace
passed. The 223-file source, test and configuration manifest is
`7a6b10b2e65ca534702ec3651aa13d29b0a7a01f4b16fb3efe0e4a2d95bc67dc`.
The dependency listing is unchanged.

Physical macOS dropdown placement, Retina and multi-display interaction,
actual printing, the owner's project and other platforms remain pending.
Run the complete suite at the authorized checkpoint after native review.
No commit or push was made.

## Phase 7.5-A and B – first correction package

An initial owner inspection led to twelve corrections on the uncommitted
combined implementation. Use the updated [scenarios](phase-75-acceptance.md)
for native review. No Git checkpoint has been made.

- Set Reference (or Restore and Clear) precedes Compare and Layout.
  [Fit](../../user-guide/schematic-editor.md#zoom-and-navigation) keeps the upper-left
  point. Content above or left of it requires manual panning.
- The [purchasing sheet](../../user-guide/export.md#export-bill-of-materials) defaults to
  opaque white A4 portrait. It uses schematic engineering units and
  compact quantities. Missing optional fields disappear only in print.
  Inactive parts carry inline labels when included. CSV keeps numeric
  values and units separate.
- Optional output branding follows the app's two-color wordmark. Both
  legend types use compact angles. [Export placement](../../user-guide/export.md#export-legends)
  checks line crossings at output size and falls back below the plot.
  Explicit controls allow corner selection and single-system labels.
  Live positions and scientific inputs stay independent of these options.

Targeted validation on Apple Silicon macOS used Qt Offscreen, isolated
settings and warnings as errors. All 272 selected cases passed, plus
99 repeat checks at 2× scale. The new `test_export_corrections.py`
covers rendered paper and wordmark colors, PDF text, seven synthetic
angles in a 1+2 layout, line crossings, dense legends and preview reuse.
Ruff lint and format, strict mypy, pip check, local documentation links,
acceptance IDs and whitespace passed. Native Retina interaction, actual
printing, the owner's project and other platforms remain unverified.
Run the full suite at the Git checkpoint after native acceptance.

The historical first-correction 218-file manifest using the
command below is `aad412b5d0b26d24a3b3b4a2a88e06dfeb3e494fd9df09630306f132862e92fe`.
The local dependency listing is unchanged.

## Phase 7.5-B – implementation before the consolidated corrections

A and B remain uncommitted on main at the same base. The owner will
review the [combined checklist](phase-75-acceptance.md) in one session on a working
copy, with a separate disposable environment for recovery. No native
acceptance, Git checkpoint or next phase is implied.

- Header and [integrated legends](../../user-guide/crossover-comparison.md#integrated-legends)
  replace the shared key. The affected UI modules are `appearance`,
  `comparison`, `comparison_controls`, `diagram_legend`, `diagram_selector`,
  `diagram_workspace`, `layout_picker`, `main_window` and `result_plots`.
- [Export](../../user-guide/export.md) uses `application.bom` and UI modules `bom_dialog`,
  `bom_pdf`, `export_chart`, `export_dialog`, `export_output`,
  `graphics_dialog` and `graphics_export`. No new dependencies, scientific
  changes or additional project schema are required.
- Regression coverage is in `test_bom.py`, `test_export.py`,
  `test_comparison.py` and `test_flexible_layouts.py`. The latter two
  reflect the new grouping and the removal of the shared row.

The combined Qt Offscreen run with warnings as errors passed 2,754 of
2,762 cases in 242.46 s on 2026-12-19. Eight existing longdouble cases
skipped for lack of extra precision or range. There were no failures.
The 22 added tests include all eight layouts, vector PDF text extraction,
CSV round trips and cancellation. During development 146 neighboring
checks and 84 checks at 2× passed. After preserving cosmetic stroke widths
under view transforms, 46 focused 2× checks passed on the final code.
The full run includes this correction. Ruff lint and format, strict mypy,
pip check, Qt-free BOM imports, local links and whitespace checks passed.
The private C5 suite was not repeated for B. Dialog disposal checks do
not establish long-session memory behavior. Native rendering, printing,
platform file pickers and other platforms still require review.

The following historical manifest identifies the pre-correction run only.
It no longer describes the current code. That run used Python
3.13.18, PySide6 6.12.1, PyQtGraph 0.14.0, NumPy 2.5.5, SciPy 1.18.1,
pytest 9.2.0 and pytest-qt 4.5.0 on Apple Silicon macOS. Generate the
manifest from the repository root in the same environment.

```sh
git ls-files -co --exclude-standard -- src tests pyproject.toml | LC_ALL=C sort | xargs shasum -a 256 | shasum -a 256
python -m pip --disable-pip-version --no-cache-dir freeze --all | shasum -a 256
```

| Manifest | SHA-256 |
| --- | --- |
| 216 source, test and configuration files | `30f5ea3a7ec3f044fb244f8daf2c2926ad30512beb6263bd40b641f62baa916f` |
| Local dependency listing including editable path | `f3a96eefd6ddb505036bc1c8a57d1f038998193b97ac11cab87244741ed1beef` |

## Phase 7.5-A – implementation before combined native acceptance

Work started on main at `ae400049997c7fb476d1d526fce367f43e84064b`.
[Editing, comparison and recovery](../../user-guide/crossover-comparison.md) use the
existing session transaction boundary, immutable project graph and
validated project writer. The session keeps 100 operations, up to two
comparison versions alongside the editable version and one temporary
reference. R, L and C state overrides require [schema 4](../../development/project-format.md#schema-4).
All-active designs still save as schema 3. Reset Zoom keeps the upper-left
viewport point. No solver acceptance threshold changed.

The A-only full suite with Qt Offscreen and warnings as errors passed
2,732 tests in 223.53 s on Apple Silicon macOS, with zero failures
and eight known skips for longdouble precision or exponent range.
The 38 new cases include cross-version redo, ideal branches, reference
ownership, cursor and map differences, recovery failures and stale writes.
All 183 focused 2× tests passed. The private C5 workflows passed all
93 configurations on 958 frequencies with the production solver checks
and finite returned branch currents. No private inputs are included.
Ruff lint and formatting, strict mypy, pip check and Qt-free imports
of the scientific and application layers passed. The entry-point test
now redirects recovery storage as well as preferences into its temporary
directory.

A focused Qt Offscreen check used two synthetic drivers, 13 directions
per driver and six mounted diagrams on Apple Silicon. Median synchronous
E12 step times were 9.76 ms alone, 15.99 ms with two comparison versions
and 15.77 ms with both plus the reference. Each measurement used twelve
alternating steps after two warm-ups. It excludes later event delivery,
spatial publication and painting. Comparison jobs were reused throughout
the edits. After 15 Set Reference/Clear cycles and worker completion, all
15 reference states were released. One recovery submission took 0.81 ms
and the subsequent edit remained pending. These observations provide no
long-term process memory or native responsiveness guarantee.

Numerical simulation result export is deferred. Persistent snapshots
are excluded. Use the [combined checklist](phase-75-acceptance.md)
for owner review. Intel macOS, Windows, Linux, extended memory
observation, direct trackpad editing on the drawing and outstanding
scientific research retain their previous status.

## Phase 7.4-G – completed with the approved zoom refinement

The product owner completed native acceptance of [schematic navigation](../../user-guide/schematic-editor.md#zoom-and-navigation),
the revised 100% reference (0.90) and Zoom to Fit on Apple Silicon macOS.
The owner then approved 24 discrete levels from 25% to 500% and waived
another native round for this final change. The toolbar and modified
wheel step from the displayed percentage. Pinch and one-time fitting
stay continuous. Fit stops at 100%. Very large drawings may still need
panning at 25%. Saved views keep compatible scales and clamp to the new
limits otherwise.

Before the final adjustment, 374 focused Qt Offscreen tests and 82
targeted 2× checks passed. After the adjustment, 80 targeted tests and
72 targeted 2× checks passed with isolated settings and warnings as
errors. These include all adjacent transitions in both directions,
continuous zoom, saved views and rounding at the limits.

The combined 7.4-F/G checkpoint run on Apple Silicon macOS used Qt
Offscreen and warnings as errors. Of 2,702 tests, 2,694 passed in 209.61 s
with zero failures. Eight skipped cases require extra longdouble precision
or exponent range unavailable on this platform. Ruff lint and formatting,
strict mypy and dependency checks passed. The final level adjustment
received automated validation only.

DCR and ESR remain in Component Properties. New schematic label lines
are separate [future work](../product-requirements.md#future-inductor-labels-and-component-specifications).
Direct trackpad adjustment on the drawing is deferred for consideration
after external Alpha feedback. Ordinary two-finger scrolling still pans.

## Phase 7.4-F – completed and accepted on Apple Silicon macOS

The owner accepted the interactive numeric fields and corrected trackpad
sensitivity on Apple Silicon macOS. Development started from 7.4-E at
`ddbc3e1533bc9608e29df53c6b06b58984a8f10a` on `main`.
[Component Properties](../../user-guide/schematic-editor.md#edit-component-properties)
supports intentional wheel and trackpad input, Up/Down and the existing
nominal −/+ buttons. Regular and Shift-based coarse steps are the only
modes. R, L and C move by one or five preferred values. DCR and ESR
move by 0.01 or 0.1 Ω. Source voltage uses 0.1 or 1 V RMS. Drafts remain
local until confirmed. The drawing keeps its own wheel behavior.

The owner reported missed slow two-finger adjustments on a MacBook Air.
The initial 60-pixel threshold, lost remainders on empty updates and
delta-unit changes, and a 500 ms timeout for unphased input could
impede slow adjustments. The exact native event stream was not recorded.
The correction uses 20 logical scroll pixels per step, retains partial
displacement without a timeout and rejects marked momentum. The
120-unit mouse detent and schematic and diagram gestures are unchanged.

All 103 focused NumericEdit and Component Properties tests passed after
the correction, with Qt Offscreen, isolated settings and warnings as
errors. Sixty single-pixel updates interleaved with empty updates now
give the same three steps as one 60-pixel movement. The owner positively
evaluated the corrected 20-pixel sensitivity on Apple Silicon macOS.
Individual Shift axis and unmarked inertia cases were not separately
confirmed.

Before the trackpad correction, on Apple Silicon macOS with isolated
Qt Offscreen settings and warnings as errors, all 362 targeted tests
passed, including 73 new cases. All
58 targeted 2× UI checks passed. A draft initially committed before a
button step because the scroll area took mouse focus. Tab focus on the
area and step buttons now keeps the draft intact. The live test checked
one solve and publication request per step, then compared the final
electrical and acoustic responses after rapid edits with a fresh solve.

Other platforms remain unverified. The approved
[Enclosure increments](../enclosure.md#interactive-numeric-input-fields)
use the same two modes. Major Enclosure work still follows the external
Alpha. Schema 3, solver, scientific tolerances and dependencies are
unchanged.

## Phase 7.4-E – completed and accepted on Apple Silicon macOS

The product owner [completed native acceptance](../../development/adaptive-sonograms.md#scientific-checks-and-acceptance)
on Apple Silicon macOS and reported that all tested interactions felt
responsive and smooth, including the adaptive sonogram views.

Based on the accepted 7.4-C/D checkpoint
`d7f20c4500c459f512bbf9b13517e9f56e4c3266` on `main`.
[Adaptive sonograms and live processing](../../development/adaptive-sonograms.md) use the
inner plot size, device scaling and visible ranges. Grids range from
960 × 361 to 1919 × 1081. Current pixels and contours scale during
geometry changes. After 80 ms of quiet only changed tiers need new work.
Inspection still samples the scientific field. Measurements, calculations,
tolerances, dependencies and schema 3 remain unchanged.

The controller requests the mounted planes and shared axes for each new
input. Spinorama and explicit analysis retain the full calculation.
The default layout settled in about 55, 72 and 82 ms on controlled two-,
three- and four-way edits, compared with 102, 138 and 155 ms for the
historical six diagrams. Detailed high-DPI images take longer to finish.
The [memory follow-up](../../development/adaptive-sonograms.md#memory) found no confirmed
ownership defect. Resident growth under repeated type changes remains
partly unexplained. The invisible Cocoa probe was a resource check only.

On Apple Silicon macOS with Qt Offscreen, isolated preferences and
warnings as errors, the full suite passed 2,570 of 2,578 cases in
196.96 s. Eight known cases skipped for longdouble precision or range.
All 142 targeted 2× cases passed across the initial run and one corrected
test. Its original expectation assumed 361 rows at any pixel ratio.
The test now checks the actual plot height at the current pixel ratio.
A comparison of 386 scientific arrays matched the accepted build exactly.

Continue monitoring long-session memory growth during release validation.
Native checks on Intel macOS, Windows and Linux remain open.

## Phases 7.4-C and 7.4-D – completed and accepted on Apple Silicon macOS

The owner [accepted the combined package](../../user-guide/diagram-layouts.md#native-layout-validation)
on Apple Silicon macOS, including the final reset and splitter corrections.
The eight graphical layouts support temporary maximization and restoration.
Single diagrams keep a top-aligned header above an approximately 4:3 chart.
The combined checkpoint builds on `8714758365d1f9dc8ae3f6b7b8e4cce97621937a`
on `main`.

[Layout selection and proportions](../../user-guide/diagram-layouts.md) now survive
application restarts independently of project data. Fresh profiles use
1 + 2. SPL fills the upper 60%. Horizontal
Directivity and Impedance split the lower 40%. Acoustic Phase, Spinorama
and Horizontal Sonogram occupy slots 4 to 6. Profiles with evidence of a
customized six-plot grid retain their original assignments. The layout
chosen in a previous C session alone left no recoverable preference.

Drag a divider to resize adjacent regions. A double-click on a divider
does nothing. Eligible diagram areas still toggle temporary maximization.
Reset Diagram Layout exits temporary maximization and restores only the
selected layout's default proportions across restarts. All assignments,
including hidden slots, individual display choices and other layouts'
proportions survive. Reset Workspace Layout remains independent. Schema 3,
scientific algorithms, tolerances, palette and dependencies remain unchanged.

The owner approved the [risk-based validation policy](../../../AGENTS.md#risk-based-validation).
Routine changes use affected and neighboring tests. Approved checkpoints
require full validation, reusing results for identical tested code and
environments where appropriate.

The final combined checkpoint run on Apple Silicon macOS used Qt
Offscreen, isolated preferences and warnings as errors. Of 2,564 tests,
2,556 passed in 192.50 s with no failures. Eight skipped cases require
extra longdouble precision or exponent range unavailable on this platform.
Ruff lint and formatting, strict mypy and Git integrity checks passed.

For the corrections, all 163 focused Qt Offscreen tests passed with
warnings as errors on Apple Silicon. All 43 layout and splitter tests
also passed at 2×. They cover all eight layouts, resetting while
maximized, isolated application restarts, inactive divider double-clicks
and subsequent dragging.

Before these corrections, Apple Silicon Qt Offscreen with warnings as
errors passed 2,548 of 2,556 tests in 189.10 s. Eight known longdouble precision and exponent
range skips remain. All 131 neighboring tests passed. The 17 C layout
cases and 18 D splitter cases passed at 2×. The new tests use isolated
settings and include separate application processes. Two test setup
errors were corrected during development. The cursor must be inside
the fixture's relative level bounds, and dragging a column must start
away from the row handle at an intersection. The tests now also check
which handle receives the intersection. A separate pixel check verified
hover feedback in both themes.

[7.4-E](../../development/adaptive-sonograms.md) follows up the original
[long-session memory observation](../../user-guide/diagram-layouts.md#measurements).
7.4-F covers interactive numeric fields. Diagram drag and drop remains
deferred pending external Alpha feedback.

### Phase 7.4-C implementation and validation history

Started on `main` at `8714758365d1f9dc8ae3f6b7b8e4cce97621937a`.
The [eight layouts](../../user-guide/diagram-layouts.md) share the six existing positions,
their nine type choices and the existing scientific results. **Layout**
before New Project and **View → Diagram Layout** open the same graphical
picker in Crossover. Maximize a visible diagram from the plot menu or
by double-clicking free header or plot space. The editor remains usable.
Workspace sizing remains independent of diagram layout.
In C the session layout survived project and version changes. Startup used
2 × 3 with locally remembered assignments and display preferences.

Normal headers remain 28 logical pixels. The single chart below the
header measured 860 × 645 at 1440 × 900. Compatible ranges follow the
active group and full-width rows can use additional frequency labels.
Hidden positions release display data and rejoin current publications.
No scientific algorithms, tolerances, palette definitions, schema 3
data or dependencies changed.

Apple Silicon Qt Offscreen with warnings as errors passed 2,530 of
2,538 tests in 195.25 s. Eight known longdouble precision and range
skips remain. The first run exposed a lost cursor anchor during resize.
The move handler now reprojects that anchor. The original test passed
unchanged alongside a new centered-plot regression. The sequential runs
also passed 491 targeted UI cases, 733 cases at 2× and 93 private C5
cases. Ruff lint and format, strict mypy, pip check, scientific import
isolation, documentation links and Git checks passed. All 149 scientific
arrays checked on synthetic and private inputs matched the baseline
bit for bit. See [measurements](../../user-guide/diagram-layouts.md#measurements) for
timings, resource checks and remaining memory and latency questions.

The combined acceptance covers Apple Silicon macOS. Cross-platform
checks and extended native performance investigations remain open.

## Phase 7.4-B – completed and accepted on Apple Silicon

Work started on `main` at `a408e2dbfbce25f4cf24b16c681f047ddfffd858`.
The product owner completed [native acceptance](../../user-guide/diagram-headers.md#native-acceptance)
of the corrected implementation on Apple Silicon macOS and authorized
the Git checkpoint. The compact headers center Curves where it fits.
Drivers and Crossover share regular-weight actions and joined range
buttons. The approved direction filters remain in Curves per instance.
The lower limit now carries Hz or kHz. At 1440 × 900 the single frequency
row and 28-pixel header recover 9.6% of the initial 7.4-B SPL view area
and 8.3% in Drivers Frequency Response. See the [geometry comparison](../../user-guide/diagram-headers.md#geometry)
and [interaction measurements](../../user-guide/diagram-headers.md#interaction-measurements).
Scientific calculations, display limits, Palette A, appearance preferences
and schema 3 remain unchanged. The recoverable initial worktree backup,
56-pair comparison gallery and raw measurements stay outside the repository.

After acceptance the View submenu became **Diagram Axes**. The two
synchronization actions, compatibility groups, per-diagram links and
local keys are unchanged. Follow the [validation workflow](../../../AGENTS.md#7-testing-and-validation)
for native owner review and targeted automated checks.

The checkpoint adds a regression test for the menu path, action order,
default checkmarks and keyboard selection. With Qt Offscreen and warnings
as errors, the separate full run passed 2,513 of 2,521 tests in 183.86 s.
The eight skips reflect known Apple Silicon longdouble precision and
exponent limits. All 474 targeted UI tests and 93 private C5 cases passed.
Ruff lint and format, strict mypy, pip check, 21 Qt-free scientific imports,
documentation links and Git integrity checks passed.

During concurrent runs, the pending-edit schematic test twice reached
its ten-second wait for background results. All six isolated repetitions
passed across 1× and 2× with the original timeout. After the full suite,
the separate 2× run passed all 716 tests in 178.59 s. The cause of the
concurrent timeouts remains unconfirmed.
All 96 geometry records matched the accepted build. The interaction
measurements above come from the earlier dedicated benchmark runs.

An exact cached-versus-fresh image test exposed a one-row tick discrepancy
in DI-only Spinorama after resizing. Stabilizing paint coordinates fixed
the mismatch at 1× and 2× with the existing pixel assertion intact.
The private comparison reproduced 15 arrays bit for bit. Ten theme
switches preserved 221 result buffers. Ten passes through unchanged
menus retained six plot images and a sonogram raster without new
scientific work.

Keep cross-platform and extended native performance checks open.
The [approved sequence](../roadmap.md#approved-sequence)
continues with eight graphical layouts and temporary maximization in
7.4-C, adjustable splitters and layout persistence in D, adaptive rendering
and performance validation in E and [interactive numeric input fields](../product-requirements.md#interactive-numeric-input-fields)
in F before the external Alpha. Diagram drag and drop remains deferred
pending external Alpha feedback. Major Enclosure implementation follows
the Alpha. Measured Phase stays the default. Minimum-phase-dependent
analysis and a future driver phase selector remain separate work.

## Phase 7.4-A – completed and accepted on Apple Silicon

The product owner completed [native acceptance](../../user-guide/appearance.md#native-acceptance)
on Apple Silicon macOS and explicitly approved scientific curve Palette A.
The development baseline was `a26ad683b35341e8187c5bbf505120f2db51dc1d`
on `main`. See [appearance and scientific curves](../../user-guide/appearance.md) for measurements.
View → Appearance defaults to System Default and follows supported Qt
desktop changes. Unknown displays Dark. Light, Dark and the existing
toolbar shortcut persist locally. Palette A covers SPL, Acoustic Phase
and conventional Group Delay with stable numbered schematic identities.
Impedance uses primary blue. Spatial, angular, sonogram and schematic
colors retain their own roles. No changes to project schema 3, scientific
algorithms, numerical acceptance criteria or dependencies.

Before native acceptance, the full Qt Offscreen run with warnings as errors passed
2,493 of 2,501 collected tests in 178.18 s. The eight known longdouble
precision and range skips remain. An earlier run exposed an obsolete
UI assertion equating the 0° reference with the system sum. Each has an
exact color check now. All 170 targeted UI cases, 645 cases at 2× and
93 private C5 cases passed. The private comparison reproduced 15 arrays
bit for bit. The local gallery of 41 pairs is outside version control.
In [400 switches](../../user-guide/appearance.md#local-measurements), tracked resources
remained bounded while allocator use increased on both revisions.
Repeat the longer memory review on a native desktop.

For the checkpoint, four new regression cases cover ordinary two-way
renames, shared recordings, version switching and reopening. The final
Offscreen run with warnings as errors passed 2,497 of 2,505 cases in
180.98 s with the same eight skips and no failures. Fresh checks passed
174 targeted cases, 86 affected cases at 2× and 93 private C5 cases.
All 15 reference arrays matched bit for bit. Ten appearance changes
preserved 221 buffers without restarting scientific calculations.

The [identity investigation](../../user-guide/appearance.md#identity-checks-at-the-checkpoint)
confirmed stable colors for ordinary two-way renames and documented
the limits of reconstructing former slots after structural edits. The
approved mapping is unchanged. Automated system notifications were
simulated. Keep the extended memory review, Intel macOS, Windows, Linux
and outstanding scientific validation open.

## Phase 7.3.1 – completed and accepted on Apple Silicon

The product owner completed [native acceptance](../../science/group-delay.md#native-acceptance)
of conventional Group Delay on an Apple Silicon MacBook Air running macOS.
The acceptance covers this implementation on that platform.

The initial external Alpha scope is [conventional Group Delay](../../science/group-delay.md)
for the coherent system and individual electrically filtered drivers.
The ninth type is available in all six positions. The system starts
visible at −2 to +8 ms. The default layout, solver, acoustic inputs,
acceptance tolerances, project schema 3 and dependencies are unchanged.
The working implementation is based on
`821125fc0116f171842d30f8e00cfa3d5dc5a06a` on `main`.

The earlier three-quantity UI and development files are archived locally
outside the checkout. The [scientific study](../../science/group-delay.md#boundary-experiments)
and automated reconstruction tests remain available. Minimum Phase GD,
Excess Group Delay and reconstruction settings are deferred. No
reconstruction runs in the diagram. A complete sample comparison with
the archived implementation reproduced the grids, complex responses,
delays and both masks bit for bit. See [measurements](../../science/group-delay.md#measurement-protocol)
for performance and shared result ownership.

At the checkpoint, Qt Offscreen with warnings as errors collected 2,474
tests on Apple Silicon. 2,466 passed in 179.61 s. Eight skips concern
longdouble precision and exponent range. All 120 targeted scientific and
workspace checks passed again. Source and test checksums matched the
accepted build, so the earlier 449 passes at 2× and 93 private C5 passes
still apply. The research archives and 19 review images stay outside Git.

The [future driver Phase Source](../product-requirements.md#future-driver-phase-source)
requires Measured Phase by default and explicit opt-in for reconstruction.
The owner approved Palette A and persistent application appearance for
7.4-A. See the current handover above. Preserve the outstanding reviews below.

## Phase 7.3-B – completed and accepted on Apple Silicon

Work started on clean `main` at
`2df5b02f933e4fb8437b913ecb57932f3ca32a85` on Apple Silicon. The
[two new sonograms](../../science/sonograms.md) bring the Crossover grid to eight
selectable types and 48 position/type combinations. They use the current
Directivity system sums, bounded magnitude interpolation, optional
existing plane symmetry and separate fixed display scales. Missing
vertical or rear observations remain unavailable. Local choices leave
project schema 3, solver tolerances and dependencies unchanged.

On ARM64 macOS both full Qt Offscreen runs with warnings as errors
collected 2,427 tests each. Each passed 2,419 with the eight expected
longdouble skips and no failures. The development run took 163.77 s and
the checkpoint run took 164.35 s. All 162 targeted checkpoint cases
passed. Both 2× runs passed 361 cases. Ruff lint and formatting,
strict mypy, pip check and Qt-free scientific imports passed.
All 93 private C5 cases passed again. Nine peak current-balance ratios
varied slightly after reinsertion. Changing node order reproduced both
sets of ratios. With the same order, all 90 comparisons matched the
baseline exactly across ten orders and nine capacitances.
Direct comparisons with the seven
horizontal lines matched all 6,706 samples with symmetry off and again
with symmetry on. The 24 local comparison images and all private data
remain outside version control.

The owner accepted the native presentation, default Turbo palette and
Crossover integration using a real horizontal-only project. The
[remaining native checks](../../science/sonograms.md#native-acceptance) and the
[earlier extended review](pre-sonogram-review.md#native-acceptance),
including stationary Option movement, remain open.

Follow up on [resolution, performance and memory](../../science/sonograms.md#future-evaluation)
when reviewing large plots and multi-way systems. Performance Optimization B
and the [Phase 4.4 VituixCAD comparison](../../user-guide/simulation-workspace.md#phase-44--deferred-validation)
remain deferred. Intel macOS, Windows and Linux remain unverified here.

## Pre-sonogram review – automated validation and native smoke test passed

The [extended review](pre-sonogram-review.md) starts at
`420156362673293d99ac80534178ace807a0580b` on Apple Silicon. Keep bounded
diagram reuse. The changes release deleted draft views, disconnect the
closed window from a reusable session and drop the final worker handle.
The [movement choice](../../user-guide/schematic-editor.md) now survives restarts locally.
Scientific methods, tolerances, schema 3, dependencies and diagram types
remain unchanged.

Both Qt Offscreen runs with warnings as errors collected 2,399 tests.
Each passed 2,391, including 13 new cases, and skipped eight longdouble
checks on Apple Silicon. The development run took 160.25 s and the
checkpoint run took 159.88 s. The targeted checks expanded from 233 to
306 passing cases. All 333 additional 2× UI cases and 93 private C5
checks passed. Hidden Cocoa at 2× covered 3,600 diagram changes.

The owner completed a native smoke test on the Apple Silicon MacBook Air
and reported no issues. The [extended native review](pre-sonogram-review.md#native-acceptance)
remains pending, including the stationary Option gesture. The next planned
phase at that checkpoint was 7.3-B, Horizontal and Vertical Sonograms. Performance Optimization B
stays deferred.
Intel macOS, Windows and Linux solver validation and the
[Phase 4.4 external comparisons](../../user-guide/simulation-workspace.md#phase-44--deferred-validation)
remain open. See the [roadmap](../roadmap.md#approved-sequence).

## Consolidated checkpoint – Phases 7.3-A.1 through 7.3-A.3

**Completed and natively accepted by the owner on the Apple Silicon
MacBook Air.** The final acceptance covers the accumulated package,
including the scientific solver correction and the 7.3-A.3 UI changes.
The checkpoint started from `a7eb48cf86e1155ebde3508856a9b7efdb22eae4`
with 44 modified and 17 new files. All 198 project files matched the
validated snapshot before the final documentation review.

- [Navigation](../../user-guide/simulation-workspace.md#shared-navigation)
  coordinates frequency labels and links compatible frequency and level
  ranges. Each diagram can retain independent axes and curve choices.
- [Visual refinements](visual-refinements.md) cover Spinorama and
  Directivity colors, delayed curve identification and Spatial Calculation
  Settings in the Spinorama context menu.
- [Schematic editing](../../user-guide/schematic-editor.md#feedback-and-counts) counts
  placed drivers and passive parts, highlights individual contacts and
  handles [partial wire overlaps](wire-review.md) during passive moves.
- The [current balance correction](../../science/current-balance.md) preserves small
  branch currents while retaining the original validation safeguards.

The [resource observations](performance-a.md#resource-observations)
led to the extended investigation above.

The following entries record the individual stages, local evidence and
reusable review checklists. File counts and timings refer to each stage.

## Phase 7.3-A.3 – Stable diagrams and schematic feedback

The [presentation review](../../development/error-presentation.md) covers consistent
diagnostics, stable controls, axes and references, invalid result
withdrawal and shared schematic accents. The editor stays quiet on
success. The UI changes preserve the corrected solver, tolerances,
schema 3 and dependencies.

On Apple Silicon, the final Qt Offscreen run with warnings as errors
collected 2,386 tests. 2,378 passed in 157.22 s, including 22 new cases.
Eight known longdouble capability tests skipped. All 582 targeted 2×
tests passed, followed by 25 passing 2× tests for the visual module
after isolating its initial event processing. The review records the
earlier timing failures. Ruff lint and formatting, strict mypy, pip check,
Qt-free simulation imports, local links and Git integrity checks passed.
All 93 private C5 regression cases passed. Other platforms remain untested.

The local sibling folder `LoudspeakerStudio-UI-7.3-A.3-20261218` holds
the verified pre-edit archive of 194 tracked and non-ignored untracked
files in `backup/worktree.tar.gz`. See `gallery/index.html` for 23
comparisons and `measurements/` for the checks, timings and A.3 patch.
Private C5 inputs and all external archives stay outside the repository.

## Scientific solver correction – native acceptance complete

The owner inserted C5 in the original two-way project and changed its
capacitance successfully on the Apple Silicon MacBook Air. The initial
191 files matched the verified pre-investigation backup.

[Current balance](../../science/current-balance.md) documents the historical rejection,
method comparison, one-step compensated refinement, retained criteria,
binary64 representation limit, accuracy and paired timings. The electrical
solver rechecks only the affected rows after correction. The reference
case now passes all 93 configurations. The old synthetic closed two-way
case also passes. Existing valid output rows and the three reference
projects retained their values. No UI, schema or dependency changes.

On Apple Silicon, Qt Offscreen with warnings as errors collected 2,364
tests. 2,356 passed in 158.12 s including 30 new regression cases.
Eight known longdouble capability cases skipped. Ruff lint and formatting,
strict mypy, pip check and Git integrity checks passed. Intel macOS,
Windows and Linux validation is outstanding.

For extended checks, place a new 10 µF series capacitor in the intact
two-way layout. Try 1 µF, repeated wheel changes, switching versions
during updates, saving, reopening, removing and reconnecting. Check all
seven horizontal measurements, relative levels, stable axes and restored
curves. Also repeat the wire and visual review below.

## Phase 7.3-A.2 – Wire interaction and passive movement

The local sibling folder
`LoudspeakerStudio-Wires-7.3-A.2-20261218` holds the verified pre-edit
snapshot of 188 files in `backup/worktree.tar.gz`, the 72 comparison
pairs in `gallery/index.html` and the separate measurements and patch.
Existing archives remain separate.

The [review](wire-review.md) explains the old C5 stub, pin and wire
priority, topology checks and timings. Single passive moves can shorten
a released lead, preserve boundary branches or reject an unsafe overlap.
Stored projects receive no automatic cleanup. The closed synthetic
two-way example reached the existing current-balance guard at 20 Hz on
both original builds. The subsequent solver correction resolved this case.
The moved open circuit agreed with the independent reference.

Apple Silicon Qt Offscreen with warnings as errors collected 2,334
cases, including 76 new ones. 2,326 passed in 199.29 s with eight known
longdouble skips and zero failures. All 374 focused and 588 targeted
2× cases passed. No changes to scientific algorithms, acceptance limits,
dependencies or schema 3.

For repeat checks, test wire
selection, junction and open-end hover in both themes and at different
zooms. Try the [C5 move](../../user-guide/schematic-editor.md#move-along-a-lead), a real
branch, a rejected crossing, Escape, save/reopen and version switching.
Reconnect the gap explicitly and verify D1 with the original measurements.
The extended native memory study remains required before sonograms.
Performance Optimization B remains deferred.

## Phase 7.3-A.2 – Native review corrections

The owner completed an initial two-way project review before the six
corrections. The local sibling directory
`LoudspeakerStudio-NativeReview-7.3-A.2-20261218` holds the verified
pre-correction snapshot in `backup/worktree.tar.gz`, the 94 comparison
pairs in `gallery/index.html` and the measurements and correction patch
in `measurements/`. Earlier archives and separate patches remain intact.

The [comparison report](visual-refinements.md#native-feedback-corrections)
covers the Spinorama color swap, stronger Light Directivity, shared
symbol and caption accents, actionable diagnostics, physical component
counts and the move of Spatial Calculation Settings to the Spinorama
context menu. The full Apple Silicon Qt Offscreen run with warnings as
errors passed 2,250 of 2,258 tests in 196.40 s. Eight known longdouble
tests skipped. All 420 targeted 2× tests passed. The three reference
projects retained identical data and metadata for 132 plotted traces.
Scientific calculations, tolerances, dependencies and schema 3 are unchanged.

### Final native acceptance checklist

- Check real partial and dense measurements in both themes and on Retina
  and external displays. Try DI-only, crossings, identification after
  550 ms, cursor and Data Tips, linked axes and rapid navigation.
- Check normal, hovered and selected components and captions at different
  zooms. Verify two drivers and twelve passives across versions and reload.
- Try rapid wheel edits and resolve a genuine missing measurement. Watch
  for flicker, a residual empty strip, zoom shifts or selection changes.
- Use the settings menu on multiple Spinorama plots, including hidden,
  pending and unavailable results. Cancel, apply, switch plots and reopen.
  Check minimum size and enlarged fonts.

The [requirements](../product-requirements.md) retain the L4/D2 spacing
observation for later work. The [roadmap](../roadmap.md#approved-sequence)
and [Enclosure plan](../enclosure.md) clarify the external Alpha sequence,
packaging, voluntary diagnostics, real-world validation, drive choices,
frequency markers and limit displays. Keep the extended native memory
investigation before sonograms. Optimization B remains deferred.

## Phase 7.3-A.2 – Initial curve identification and selection contrast

The initial comparison preserved the 24-file A.1 change set separately
because both phases shared a working tree.

The [visual report](visual-refinements.md) records palettes, pen widths,
timings, comparison scope and test changes. Open the sibling directory
`LoudspeakerStudio-Visuals-7.3-A.2-20261218/gallery/index.html` for the
local comparison. Its companion measurements include the A.1 baseline
patch. These files are local to this machine.

Qt Offscreen with warnings as errors on Apple Silicon collected 2,245
cases, including 25 new cases. 2,237 passed in 175.86 s, eight known
longdouble cases skipped and none failed. All 380 targeted 2× tests
passed. Ruff lint and format, strict mypy, pip check, isolation of all
16 simulation modules, local links and Git checks passed. Scientific
models, tolerances, provenance, dependencies and schema 3 are unchanged.

### Initial native review for 7.3-A.2

- Check real seven-angle horizontal data in both themes. Compare AAEA,
  HRDI, partial levels and indices, DI-only, full and eligible estimated
  results. Try filtered duplicates, both signs and dense sweeps.
- Hover slowly and rapidly over crossings and wraps. Check 550 ms names,
  real driver names, shared and mirrored directions, blank areas and
  near-edge placement. Compare synchronized Data Tips with the cursor on.
- Switch projects, versions, themes and diagram types while hovering
  and editing. Verify no stale labels, flicker or extra recalculation.
  Repeat the linked navigation checks below with wheel and trackpad.
- Check settings, context menus and selection at several schematic zooms.
  Verify passive parts, drivers, source and grounds, rotated captions,
  close spacing, wiring and selection without project changes.
- Check minimum window size, enlarged fonts, Retina and external displays,
  including transitions. Cross-platform review remains outstanding.

Keep separate approval for subsequent work in the [roadmap](../roadmap.md#approved-sequence).
The explicit DCR label requirement remains open. Retain the standalone
Alpha milestone, [Enclosure](../enclosure.md) requirements, Phase 4.4 external
validation and the extended native memory investigation before sonograms.
Optimization B remains deferred.

## Phase 7.3-A.1 – Synchronized diagram axes and navigation

The starting
checkpoint a7eb48cf86e1155ebde3508856a9b7efdb22eae4 matched GitHub.
The [navigation guide](../../user-guide/simulation-workspace.md#shared-navigation)
covers global and individual links, compatible references, migration,
DI-only suspension and reset. The [presentation controller](../../development/architecture.md#crossover-axis-links)
coordinates only Crossover. Drivers remains independent. No changes to
scientific calculations, numerical tolerances, schema 3 or dependencies.

The [performance report](performance-axes.md) compares equivalent workloads
and records the resize correction, remaining costs and cursor follow-up.
The separate local preview gallery is in the sibling directory
`LoudspeakerStudio-Axes-7.3-A.1-20261218/gallery/`. Offscreen previews
and synthetic input do not establish native acceptance.

### Automated validation

The final Apple Silicon Qt Offscreen run with warnings as errors collected
2,220 tests. 2,212 passed in 176.89 s. Eight known longdouble precision
and range cases skipped. No failures. All 297 targeted double-density
tests passed. The [26 new cases](../../../tests/test_axis_links.py) account for
the increase from 2,194. Existing UI tests now explicitly detach plots
when testing independence or local fitting, expect linked startup limits
and verify Shift changes the SPL upper bound while impedance stays unchanged.
The unchanged folder import test caught an unnecessary preference file
on fresh startup. The migration marker now waits for saved settings or a
real migration. Ruff lint and format, strict mypy, pip check, isolation
of all 16 scientific modules, local Markdown references and Git integrity
checks passed.

### Native acceptance checklist

- Check global switches under **View → Diagram Axes** and the individual
  context-menu actions. Compare two SPL copies with the second detached
  at 300–3500 Hz. Pan, change span, relink, replace a plot and restart.
- Try ordinary wheel and precise trackpad motion, Shift and Cmd modifiers,
  −/+, Axis Settings and Reset View. Verify one 5 dB step per increment,
  limits and immediate reversals. Restore the layout and check local choices.
- Compare absolute, relative, incomplete and empty cases. Check impedance
  and phase, mixed Spinorama, DI only and return to levels. Check the DI
  readout, Data Tip, highlight and common cursor across different ranges.
- Check long and rapid edits, all curves hidden, project and version
  switches during pending work and the final settled values. Verify that
  navigation alone leaves the project clean and Drivers independent.
- Resize across label thresholds using the splitter and window, including
  minimum and maximized sizes, both themes, larger fonts, Retina and display
  transitions. Check endpoints, consistent labels, flicker and responsiveness.

The subsequent **7.3-A.2** work is recorded above. Preserve the
[existing sequence](../roadmap.md#approved-sequence).
[Enclosure](../enclosure.md) remains unscheduled. Optimization B stays deferred.
Retain the extended native memory investigation before sonograms, platform
checks and Phase 4.4 external validation.

## Performance Optimization A and A.1

**Completed and accepted by the owner on the Apple Silicon MacBook Air.**
The owner reported that diagram flicker disappeared during component
edits, individual changes felt immediate and rapid wheel input stayed
responsive. Deferred spatial updates after rapid editing were acceptable.
The owner also tested and approved the final A.1 corrections and reported
no further issues. These observations apply to this native session only.

The combined main checkpoint builds on 0521852bb2aaca37e4dd6fccfc5f8a99cfc4ecb6.
[Compatible edits](../../science/live-spatial.md#presentation-during-live-edits) retain
the previous plot with inspection suspended. A unique current forward
response can serve both planes immediately. In the reference case A
reduced plot captures from 15 to 6 and system sums from 13 to 7.
A.1 stabilizes [Curves](performance-a.md#header-event-trace) even with
all curves hidden, adds [mixed and DI-only views](../../user-guide/simulation-workspace.md#spinorama-index-display)
and introduced solid pink AAEA, now blue in 7.3-A.2. Extreme ranges can clip DI or cause
overlap. Continuous input can skip intermediate spatial results.
**Optimization B remains deferred.** Preserve the [investigation scope](performance-a.md#continuous-input)
and the mandatory [extended native memory investigation](performance-a.md#resource-observations)
before sonograms.

### Validation of the combined package

The Qt Offscreen suite with warnings as errors passed 2,186 of 2,194
tests in 144.54 s with zero failures. Eight known Apple Silicon longdouble
range and precision cases skipped. All 269 targeted 2× tests passed.
The checkpoint review matched the source and tests to the archived A.1
patch and reran 411 targeted regressions successfully. The [30 live cases](../../../tests/test_live_presentation.py)
cover delayed and obsolete work, ownership, inspection, invalidation and
independent sums. The [19 A.1 cases](../../../tests/test_spinorama_presentation.py)
cover button events, pending preferences, DI projection and clipping,
cursor values, local settings, pixels and AAEA styling. All 30 scientific
reference comparisons matched exactly. See the [timings and limitations](performance-a.md).
Scientific algorithms, tolerances, dependencies, project schema and scheduler
policy are unchanged. The separate local audit, A and A.1 archives passed
their manifest checks (39, 71 and 120 entries respectively).

### Handover after A and A.1

The [approved sequence](../roadmap.md#approved-sequence) identified
7.3-A.1 as the next stage at that checkpoint. See the subsequent [Spinorama header decision](../ui-design-guidelines.md#spinorama-header-in-phase-73-a2)
and [delayed curve identification](../ui-design-guidelines.md#delayed-curve-identification). The optional [Enclosure workspace](../enclosure.md)
is approved in concept and unscheduled. These requirements are documented
only. Outstanding platform checks and [Phase 4.4 external validation](../../user-guide/simulation-workspace.md#phase-44--deferred-validation)
remain open.

## Phase 7.3-A – Flexible Diagram Selection and Extensible Diagram Architecture

The previous checkpoint a3ab89c on main was independently verified on
GitHub with parent 3ea7f04 and the reviewed tree. No earlier changes
were missing. The owner reports practical native use of SPL, Impedance,
Directivity and AAEA. This confirms only the reviewed workflows. Individual
items from the previous native checklist remain open where unverified.

The six fixed positions now accept any implemented type independently
through the title menu. See the [current layout reset behavior](../../user-guide/diagram-layouts.md#local-preferences-and-reset).
[Local settings](../../user-guide/simulation-workspace.md#workspace-layout)
preserve distinct selections, ranges, sign filters and impedance options.
The three scientific settings stay shared. [Plot replacement](../../development/architecture.md#flexible-diagram-selection)
reuses the current results. No changes to scientific methods, project
schema 3, serialization, dependencies or existing tests.

On Apple Silicon, Python 3.13.18 and PySide6 6.12.1, the baseline
selection passed 256 tests. The full Qt Offscreen run with warnings as
errors passed 2,137 of 2,145 in 212.96 s, with the same eight longdouble
range and precision skips. All 220 targeted 2× UI tests passed. The
[17 new cases](../../../tests/test_diagram_workspace.py) include all 36 assignments,
six copies, delayed publication during replacement, process restart,
cache release and project archive comparison. Ruff lint and formatting,
strict mypy, pip check and isolated imports of 16 simulation modules
passed. Synthetic previews used Qt Offscreen outside the repository.
See the [timings and memory observations](../../development/architecture.md#phase-73-a-performance).

**Native acceptance completed on the Apple Silicon MacBook Air.** The
owner found title selection exceptionally effective and approved the
header control placement. Two instances could be configured independently.
Measurement Cursor continued working after replacement. Dynamic highlighting,
Reset Diagram Layout and restoration after restart worked as expected.
General interaction felt fluid and responsive. These observations do not
establish long-duration memory stability or acceptance on other platforms.

The owner authorized this checkpoint and reviewed the subsequent
independent performance audit. The [findings](performance-a.md) led to
Performance Optimization A. Compatible dB range
transfer followed in **7.3-A.1**.

Follow the [approved sequence](../roadmap.md#approved-sequence)
through 7.5. The [Phase 4.4 comparison](../../user-guide/simulation-workspace.md#phase-44--deferred-validation)
of AAEA with VituixCAD remains deferred, including reduced angular
resolution and reduced angular coverage.

## Phase 7.2.2-B checkpoint on main

Implementation and automated scientific and technical validation are
complete. The owner authorized the Git checkpoint on main and the push
to origin/main before native acceptance. The checkpoint was pushed and
verified at a3ab89c.

Starting point on main was 3ea7f04 with a clean tree and matching remote.
The owner approved the 7.2.2-A research. Its local archive is the sibling
directory `LoudspeakerStudio-Research-7.2.2-A-20261217/` outside this
checkout. All 21 entries in MANIFEST.sha256 verified before and after
replay, 22 files including the manifest, 378,135,163 bytes. Manifest SHA-256
`b410d31253b3788257d5235009781b5b43b158a6120c6a5b26de09e04e95d023`.
No independent backup was verified. Neither raw data nor generated study
datasets are distributed with the application.

The [six restricted metrics](../../science/spinorama.md#practical-spinorama-with-incomplete-angular-coverage)
use the existing summed system directions and solved grids. The
[quality records](../../science/result-quality.md#restricted-results)
keep complete, partial and estimated definitions distinct. For seven H+
measurements, [Spinorama](../../user-guide/simulation-workspace.md#spatial-analysis) starts
with On Axis, Listening Window (Partial) and AAEA (dotted at that
checkpoint, solid pink in Performance Optimization A.1 and solid blue
after 7.3-A.2 native feedback).
The three additional horizontal results and the two partial rear results
are opt-in when supported. All six choices persist locally. Schema 3,
scientific settings, dependencies and pixel criteria are unchanged.

On Apple Silicon with Python 3.13.18 and PySide6 6.12.1, the baseline
passed 2,088 of 2,096 tests. Phase 7.2.2-B passed 2,120 of 2,128 tests
with Qt Offscreen and warnings as errors. Each run skipped the same
eight longdouble precision and range cases. All 203 targeted UI tests
passed at 2×. Ruff lint and format, strict mypy, pip check and isolated
imports of 16 simulation modules passed. [Research comparisons](../../science/spinorama.md#evidence-and-limits)
reproduced 260 partial curves. [Live measurements](../../science/live-spatial.md#phase-722-b-live-comparison)
include overlapping edits and version and project replacement.

Remaining native checks include seven H+ angles, asymmetric
bilateral and complete projects, changing coverage with saved selections,
actual DI readings, light and dark themes, narrow windows, rapid schematic
changes, version switching and closing during an update. Offscreen checks
do not establish native latency. The VituixCAD comparison still needs
matched numerical exports. The [revised roadmap](spatial-milestones.md#approved-roadmap)
places flexible type selection before independent sonogram diagrams.

## Phases 7.1.4-B, 7.1.4-C, 7.2 and 7.2.1 completed

The owner approved the combined implementation after native visual
inspection on Apple Silicon. The interface looked good and the owner
found Measurement Cursor
interaction calmer after vertical Data Tip stabilization. In a preliminary
visual comparison, AAEA appeared identical to the corresponding VituixCAD
curve. This observation establishes neither numerical equivalence nor
identical algorithms. Matching exports are still needed.

The owner's horizontal-only measurements produced no estimated Sound
Power with E90 enabled. This is expected under the approved eligibility
rules. The [availability details](../../science/result-quality.md) now identify missing
vertical front coverage. Both planes need support through ±90°. The
compact settings dialog keeps the three defaults off and explains the
forward-radiator assumption. Scientific code, dependencies and schema 3
are unchanged.

[Spinorama and Directivity](../../user-guide/simulation-workspace.md#spatial-analysis)
show supported AAEA by default and start each plane in Positive. Existing
users can select AAEA in Curves and Positive in each header without
resetting preferences. Explicit selections persist. Dashed indices retain
their own adjustable scale and dB cursor readings without right-hand ticks.
See the [rendering comparison](../../science/live-spatial.md#phase-721-rendering-comparison).

Apple Silicon validation used Python 3.13.18, PySide6 6.12.1 and Qt
Offscreen with warnings as errors. Of 2,096 tests, 2,088 passed in
133.14 s and eight were skipped for the documented longdouble limits.
All 195 targeted UI tests passed at both 1× and 2×. Tests that inspect
negative traces now explicitly select Both. Pixel equality and scientific
tolerances are unchanged. Ruff lint and format, strict mypy, pip check
and isolated Qt-free imports of all 15 scientific modules passed.
Offscreen previews used synthetic systems. No visible native test ran
during automated validation. The final checkpoint review repeated 388
targeted tests in 44.94 s with no failures or skips, including schema 3
compatibility, snapshot publication, rendering and cursor interaction.

The visual approval does not establish quantitative native performance.
Check rendering latency during overlapping calculations, rapid schematic
edits, cursor motion, project changes and shutdown on the native display.
The [compact headers](../../user-guide/diagram-headers.md) were completed in Phase 7.4-B.
The subsequent 7.2.2-A investigation and 7.2.2-B implementation are
covered above.

## Initial combined package for phases 7.1.4-B, 7.1.4-C and 7.2

On main at 22a08d8 the desktop now has [local scientific preferences](../../science/live-spatial.md#desktop-analysis),
independent sign filters, latest-request background calculation and the
[interactive Spinorama diagram](../../user-guide/simulation-workspace.md#spatial-analysis).
All assumptions initially default to off. System symmetry and experimental
E90 settings persist across project and version changes and restarts.
The project schema stays at 3. No new dependencies or scientific formulas.
The window restores normal geometry and maximization. Data Tips keep
their previous horizontal choice and stay above the anchor subject to
top-edge containment.

[Apple Silicon measurements](../../science/live-spatial.md#apple-silicon-integration-measurements)
cover two to four ways and overlapping edits. The median three-way GUI
refresh for a full sweep fell from 103.75 to 18.78 ms. Native performance
measurements for rapid edits and redraws remain outstanding.
Inspect both themes, minimum sizes and scaling, both DI and level tips,
estimated labels, per-result evidence, filters and settings after restart.
Check cancellation, switching versions and opening another project during
calculation. Windows, Linux and Intel have not been tested for these changes.
Phase 4.4 external validation, sonograms, delay analysis and Phase 7.4
remain separate. No formal CTA compliance or general E90 accuracy is claimed.

### Integration validation notes

Final Apple Silicon validation on Python 3.13.18 and PySide6 6.12.1
used Qt Offscreen and pytest with warnings as errors. Of 2,086 collected,
2,078 passed in 124.87 s with zero failures and only the eight documented
longdouble skips. The additional 120-test 2× run passed. Ruff lint and
format, strict mypy, pip check, isolated imports of all 15 scientific
modules, local Markdown links and Git integrity and whitespace passed.
No visible native UI test or Git checkpoint was performed.

The first integrated full run caught a cache measurement starting before
the initial Spinorama paint. Publication and queued scene updates are
separate. Two reuse tests now await publication and capture the six
panels once before recording keys. The cursor path must still reuse
the exact same keys. The underlying Driver image equality test remains
unchanged. Three repetitions passed per scale. The shared physical
forward axis now makes the former last vertical trace order-dependent,
so its numerical test selects −15° explicitly with unchanged tolerances.
Other legacy assertions now check Spinorama and matching sign-pair hues.

## Apple Silicon baseline correction at 22a08d8

Before live integration, Qt Offscreen with warnings as errors gave 2,056
passes, eight expected longdouble skips and one failure in 448.18 s.
The original Driver cursor replacement test failed repeatedly in isolation
and in suite order. The cached 363 × 170 image missed 286 pixels on the
110 dB grid edge (x 53–346 at y 38), or 580 pixels at 2×. Alpha, text,
curves, highlights, tips and measurement state agreed. Recapturing or
hiding the overlay made no difference in either theme. Hiding the grid
removed the discrepancy. The same edge mapped to 9.999999999999998 in
the plot and exactly 38 under its 28 px header. Qt clipped the first row.

The cosmetic grid now rounds transformed coordinates to ten decimal
places in logical pixels before painting. Scientific coordinates, caching
and exact pixel comparisons are unchanged. Two translated-edge tests fail
on the old renderer and pass on the new one. Three isolated reruns and
69 related tests passed at each scale. Median cursor plus paint stayed
near 0.7 ms with one image per 120 moves and 40 images per 40 replacements
(about 3.7 ms each). Renewed baseline on ARM64 Python 3.13.18 passed
2,059 of 2,067 in 516.83 s with just the eight established longdouble
skips (three exponent, three underflow and two precision). Ruff, format,
strict mypy, pip check, 15 isolated simulation imports and diff checks passed.

## Phase 7.1.4-A completed and approved

Based on `afb8ce9` on Intel macOS 15.5 with Python 3.13.3, NumPy 2.5.5
and Qt 6.12.1. The [live spatial request](../../science/live-spatial.md) connects actual
crossover solutions, original driver measurements, angular processing,
system symmetry, Spinorama, AAEA, optional E90 and quality reporting.
Call `WorkspaceSimulation.spatial` explicitly. All three scientific
settings default to off. No visible UI, dependency or schema changes.

All 2,065 tests passed in 327.52 s with Qt offscreen and warnings as
errors, including 2,036 existing and 29 new cases. Zero failures or
skips. The 386 targeted tests and all eight Intel extended-precision
tests also passed separately. Ruff lint and format, strict mypy, pip
check and isolated imports of all 15 simulation modules passed.
The approval checkpoint retained this unchanged baseline and repeated
an expanded set of 634 targeted tests plus the eight Intel cases.
All passed. The analytical comparison again matched 135 fresh curves
and stayed within tolerance over 531,690 complex values.

[Validation and timings](../../science/live-spatial.md#validation-on-the-intel-imac)
include analytical multiway comparisons, seven matching baseline
comparisons and repeated component edits. Median cold requests ranged
from 50.19 ms for a two-way E90 example to 255.14 ms for a complete
four-way example. Median unchanged requests were below 2 ms. Full
desktop rendering and other platforms remain unverified.

The original per-version storage proposal is superseded. Use
[local preferences](../../science/live-spatial.md#desktop-analysis). Study
[angular interpolation with measured data](../../science/live-spatial.md#evidence-required-before-adding-interpolation-controls)
before adding further controls.

Coordinate [frequency label density](../product-requirements.md#frequency-axes-in-phase-73-a1)
across comparable visible plots in 7.3-A.1. Preserve the existing
[roadmap](spatial-milestones.md#approved-roadmap), the local research archives,
[E90 limitations](../../science/rear-energy.md#limits-and-further-validation) and
[Phase 4.4](../../user-guide/simulation-workspace.md#phase-44--deferred-validation),
including the VituixCAD comparison and phase investigation.

## Phase 7.1.3-D completed and approved

Based on `5898ab8` on Intel macOS 15.5 with Python 3.13.3, NumPy 2.5.5
and Qt 6.12.1. The [scientific quality report](../../science/result-quality.md) inspects
the seven regular curves, five reflection groups, two optional E90
estimates and AAEA. It separates availability, bin validity, actual
derivations, assumptions, dependencies and spatial weights. Existing
scientific formulas and default assumptions are unchanged. This work
adds no live integration, UI, storage or dependency changes.

All 2,036 tests passed in 343.02 s with offscreen Qt and warnings
treated as errors. No failures or skips. This preserves 1,999 cases,
including all eight Intel extended-precision checks, and adds 37 cases.
Ruff lint and format, strict mypy, pip check and isolated imports of all
14 simulation modules passed. The five measured examples and corrected
synthetic direction counts of 281/288 and 228/288 reproduced.

The checkpoint repeated 357 scientific and package tests and all eight
Intel precision tests successfully. Curve and failure digests matched
C.2 in six cases. Across 160 shuffled inputs, 2,400 paired results
retained their classifications and coverage. [Report generation](../../science/result-quality.md#processing-cost-on-the-intel-imac)
took 0.336–1.026 ms median across six cases with 958 frequency bins.
The E90 case took 0.540 ms median and 0.790 ms P95, retaining 57.1 KiB.
These measurements exclude the live solver and UI.

With both symmetries and 15° front sweeps, 37 of 70 positions support
53.94% of the Sound Power weight. E90 estimates integrated rear energy
for the remaining 46.06% without reconstructing individual directions.
The [five comparisons](../../science/rear-energy.md) from 500 Hz to 16 kHz gave mean
absolute Sound Power errors of 0.371 dB across the three conventional
examples and 1.002 dB across all five. These results establish neither
general accuracy nor CTA-2034-A compliance.

The earlier per-version settings proposal was superseded by
[application-wide preferences](../../science/live-spatial.md#desktop-analysis).
The quality display still requires visual approval.

The [roadmap](spatial-milestones.md#approved-roadmap) also records contextual
simulation diagnostics in 7.4, future inductor labels and specifications,
and Schematic Export & Bill of Materials (BOM). No UI changes are included.
[Phase 4.4](../../user-guide/simulation-workspace.md#phase-44--deferred-validation), including
practical VituixCAD comparisons and the observed phase differences, more
real and sub-500 Hz measurements, other platforms and live performance
remain open. Preserve both local research archives outside Git.

## Phase 7.1.3-C.2 completed and approved

The owner approved the C.2 implementation and scientific validation
following the C.1 investigation. Based on
`885d649` on Intel macOS 15.5, the [scientific energy API](../../science/rear-energy.md)
adds a separate Available-Angle Energy Average and optional Estimated
Sound Power and Estimated SPDI. E90 is off by default. It requires a
supported 37-position front and no rear evidence. All seven regular
calculations remain independent. No live simulation, UI, project format
or dependency changes. Estimates carry no CTA-2034-A compliance claim.

The C.1 research archive and C.2 reproduction supplement are local,
outside Git. Preserve both. The five real cases reproduced. A
[crossover export correction](../../science/rear-energy.md#synthetic-fields-and-crossover-changes)
identifies an E/E90 label swap in C.1. The corrected E90 direction counts
are 281/288 and 228/288 for the two synthetic rear conditions.

All 1,999 tests passed in 320.75 s with offscreen Qt and warnings as
errors, including 1,946 existing tests, all eight Intel precision cases
and 53 new tests. No failures or skips. Ruff lint and format, strict
mypy, pip check and isolated imports of all 13 simulation modules passed.
This run establishes no other platform or native UI acceptance.

The [scientific roadmap](spatial-milestones.md#approved-roadmap) places
result quality and provenance before live integration and the
three independent spatial settings in 7.1.4. Separate 180°
estimation, partial rear coverage and diffraction models remain future
research. Phase 4.4 includes the [observed phase difference](../../user-guide/simulation-workspace.md#phase-44--deferred-validation)
with VituixCAD. Further real measurements, validation below 500 Hz and
testing on other platforms remain open.

The original delay proposal was narrowed to [conventional Group Delay](../product-requirements.md#group-delay-in-phase-731)
for 7.3.1. The owner also approved [shared frequency axes](../product-requirements.md#frequency-axes-in-phase-73-a1)
and [optional synchronized navigation](../product-requirements.md#synchronization)
in 7.3-A.1. Only the requirements are recorded here. The six default diagrams
and their current interactions remain unchanged.

## Phase 7.1.3-B completed and approved

The owner approved independent horizontal and vertical symmetry and
its automated validation. External validation with real measurements
remains open. This approval establishes no formal CTA-2034-A compliance.

Based on `0bbb621` on Intel macOS 15.5, Python 3.13.3, NumPy 2.5.5 and
PySide6 6.12.1. The [scientific angular API](../../science/spinorama.md#independent-plane-symmetry-713-b)
now supports independent horizontal and vertical symmetry. Both are off
by default. Original measurements and failed observations take priority.
Retain upstream failures and pass their directions in `unavailable`.
Reflection and interpolation preserve separate provenance. No live
simulation, UI, project format or metric weights changed.

Two 0° to 90° sweeps in 15° steps with a shared forward response, both
assumptions and supported interpolation yield 37 of 70 required directions.
On Axis and Listening Window are available. The rear axis is missing for
Early Reflections and 33 directions are missing for Sound Power. Both
indices and the room prediction remain unavailable. See the [reference
cases and timings](../../science/spinorama.md#practical-coverage).

All 1,946 tests passed in 326.02 s with offscreen Qt and warnings treated
as errors. No failures or skips. This retains 1,905 existing cases,
including all eight extended-precision checks, and adds 41 symmetry
cases. Ruff lint and format, strict mypy, pip check and isolated imports
of all twelve simulation modules passed. No new native UI or other
platform acceptance is implied.

The [7.1.4 settings and Directivity filters](../product-requirements.md#spatial-settings-and-directivity-in-phase-714)
are now implemented. [Shared menu conventions](../ui-design-guidelines.md#planned-context-menu-consistency)
remain future work. Preserve angular provenance through 7.2 to
7.4. Phase 4.4 and further platform validation remain outstanding.

## Measurement Cursor, Data Tips and curve highlighting approved

The owner completed native visual and functional acceptance on the Intel
iMac. The Measurement Cursor responded with practically no perceptible
latency. The owner rated the appearance of the dynamic highlighting as
excellent and found it very helpful when following curves. Acceptance
covers the combined cursor, diagram-specific Data Tips and independent
hover interaction. See the [interaction rules](../ui-design-guidelines.md#diagram-inspection)
for all seven plots and the [rendering architecture](../../development/architecture.md#curve-highlighting).

Phase 7.4 also includes
[consistent diagram headers and controls](../product-requirements.md#consistent-diagram-headers-and-controls).
Header layout changes remain future work.

### Comparison with the optimized cursor

The same offscreen three-way project, 1320 × 940 window, 23 visible curves,
seven directions per plane and event sequence as in the preceding study
were used. These are warm complete cycles in ms, with 16 initial moves
followed by three runs of 60 moves. Pending updates were drained and the
last frequency checked. The comparison baseline includes the local Data
Tips. The largest median increase was 0.153 ms. This includes compositing
the selected line and normal run-to-run variation.

| Theme and scale | Prior median | Handler | Qt processing | Median | P95 | P99 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Dark 1× | 2.209 | 0.443 | 1.776 | 2.239 | 2.960 | 3.191 |
| Light 1× | 2.246 | 0.490 | 1.877 | 2.351 | 3.305 | 4.436 |
| Dark 2× | 3.285 | 0.492 | 2.911 | 3.438 | 4.362 | 4.973 |
| Light 2× | 3.191 | 0.476 | 2.844 | 3.331 | 4.215 | 4.613 |

With the cursor off, the light SPL sweep took 0.197 / 0.508 / 0.922 ms
at 1× and 0.198 / 0.658 / 1.125 ms at 2× (median / P95 / P99).
Alternating two curves took 0.449 / 0.851 / 0.965 ms at 1× and
0.556 / 0.964 / 1.069 ms at 2×.

Separate dark interaction trials measured the complete cycle, including
events with no effective visual change. Entries give median / P95 / P99
in ms. The two toggle columns start in their indicated modes and alternate
on each step. The hover radius applies only with the cursor off.

| Scenario | Cursor 1× | Hover 1× | Cursor 2× | Hover 2× |
| --- | --- | --- | --- | --- |
| SPL sweep | 2.47 / 4.86 / 7.77 | 0.22 / 0.55 / 0.96 | 4.25 / 5.61 / 6.73 | 0.21 / 0.68 / 0.89 |
| Follow one trace | 1.20 / 3.32 / 4.08 | 0.22 / 0.39 / 0.54 | 1.65 / 4.78 / 9.36 | 0.20 / 0.33 / 0.49 |
| Alternate two traces | 1.47 / 2.58 / 3.11 | 0.56 / 1.33 / 3.78 | 1.95 / 3.03 / 5.65 | 0.74 / 1.13 / 1.64 |
| Vertical motion | 1.27 / 2.08 / 2.56 | 0.23 / 0.62 / 0.85 | 1.56 / 2.59 / 3.51 | 0.19 / 0.67 / 0.89 |
| Alternate panels | 2.68 / 5.95 / 8.68 | 0.69 / 1.50 / 2.38 | 3.96 / 5.47 / 6.13 | 1.03 / 1.89 / 2.42 |
| Empty space | 2.55 / 4.13 / 6.03 | 0.20 / 0.31 / 0.43 | 4.12 / 5.98 / 6.95 | 0.20 / 0.28 / 0.45 |
| Enter and exit | 2.39 / 3.46 / 4.54 | 0.41 / 0.63 / 0.92 | 3.81 / 5.12 / 6.25 | 0.56 / 0.95 / 1.24 |
| Overlapping directions (seven) | 2.64 / 3.67 / 4.40 | 0.28 / 0.56 / 0.76 | 3.82 / 4.95 / 5.21 | 0.26 / 0.46 / 0.58 |
| Wrapped phase switches | 2.55 / 3.76 / 5.09 | 0.59 / 1.05 / 8.49 | 3.87 / 5.34 / 6.25 | 0.80 / 1.25 / 1.46 |
| Toggle and move | 2.56 / 4.99 / 6.49 | 2.62 / 4.62 / 6.35 | 3.51 / 5.20 / 6.18 | 3.45 / 5.24 / 5.89 |
| One direction | 2.50 / 4.03 / 4.46 | 0.13 / 0.31 / 0.56 | 3.81 / 5.00 / 6.09 | 0.14 / 0.29 / 0.49 |
| Thirteen directions | 2.92 / 4.25 / 5.96 | 0.38 / 0.61 / 0.82 | 3.59 / 4.65 / 5.27 | 0.39 / 0.68 / 0.89 |

The dark instrumented run counted zero static viewport, curve or axis
paints over 100 movements in either mode, with 500 overlay paints for
the synchronized cursor and 13 for hover. At 1× / 2×, median lookup
across five plots including snapping took 0.212 / 0.201 ms. Independent
hover picking took 0.111 / 0.106 ms without invoking measurement selection.
A cached highlight paint on a hover change took 0.044 / 0.090 ms.
Repainting a whole path directly on every event would be especially
costly for Acoustic Phase. A forced first overlay render of the dense
wrapped sum took 9.52 / 20.19 ms compared with 2.55 / 4.86 ms for SPL.

The mixed seven-direction scenarios retained 2.61 / 10.43 MiB of
highlight pixels and 0.64 MiB of segment arrays after visiting SPL,
Acoustic Phase and horizontal directivity. The five visible backgrounds
use another 1.94 / 7.74 MiB, now also available in hover mode. These
are observed buffer sizes excluding Qt and Python overhead. Each diagram
retains at most four highlight images. Segment storage depends on visible
sample count. Hiding the workspace releases the rendering caches.

On actual changes, median cumulative background capture time was
7.29 / 8.01 ms for visibility, 12.63 / 17.86 ms for an axis step,
149.04 / 257.39 ms for a theme change and 140.64 / 249.01 ms for a
resize. Subsequent ordinary moves required zero further captures.

### Continuous input and limitations

Both modes and themes ran three 1.2 s trials per input rate at each scale.
The table gives approximate CPU as a percentage of one core including the
event producer, and time in ms from posting the represented event to the
last overlay paint in the group. Each pair is cursor / independent hover.
Hover needs a paint only when the emphasized item changes. The times
exclude physical input and display latency.

| Dark input | 1× CPU % | 1× median ms | 2× CPU % | 2× median ms |
| --- | --- | --- | --- | --- |
| 10 Hz | 4 / 2 | 2.881 / 0.711 | 6 / 2 | 3.952 / 1.107 |
| 60 Hz | 17 / 5 | 2.555 / 0.734 | 27 / 5 | 4.461 / 0.998 |
| 125 Hz | 33 / 7 | 2.506 / 0.704 | 50 / 8 | 3.849 / 0.940 |
| 500 Hz | 101 / 20 | 2.984 / 0.565 | 101 / 24 | 4.454 / 0.780 |

In the light theme, 125 Hz used 34 / 8% at 1× and 50 / 8% at 2×.
All final positions and highlights agreed with the last input. At 500 Hz
intermediate positions coalesced and the synchronized cursor still used
about one core. Occasional longer cycles occurred, including a 75.84 ms
outlier in the 2× same-curve trial. Warm percentile results do not guarantee
frame times after changes, cache misses or during system load.

### Local validation and native review

On Intel macOS 15.5 with Python 3.13.3, PySide6 6.12.1 and NumPy 2.5.5,
all 1,905 tests passed in 269.82 s with offscreen Qt and warnings as
errors, including the previous 1,893 and 12 new cases. No failures or
skips. Ruff lint and formatting, strict mypy and dependency checks passed.
All eight extended precision cases passed separately. All 38 selected
cursor, highlight and workspace cases passed at 2×. Visual checks covered
112 offscreen states across both modes, themes, scales and seven plots
at normal and minimum sizes including enlarged fonts. Another 26 cases
passed at 1.5×. Across 700 moves in the seven panels, neither mode
called application or numerical code or changed the project, results
or dirty flag. A newly enabled secondary axis can defer its first static
capture until the next overlay paint. Existing background images remained
stable throughout the warm audit.

For further platform validation, check proximity and overlap selection,
dual axes, fast transitions, stationary toggles, dense phase and annotation
contrast. Repeat after changing visibility, themes, views, splitters,
project and version. The Intel acceptance does not establish behavior on
Apple Silicon, Windows or Linux.

## Preceding Measurement Cursor and Data Tip optimization

Based on integrated main `da00c20`. The [inspection architecture](../../development/architecture.md)
keeps the original frequency grids, sample lookup, snapping and interpolation.
Only the active diagram shows its [Data Tip](../ui-design-guidelines.md#diagram-inspection).
No solver, summation, project edit or result replacement occurred during motion
in the instrumented run. Cursor inspection remains independent of the planned
Spinorama and sonogram UI.

### Intel offscreen measurements

Synthetic three-way, seven directions per plane, complex loads and wrapped
acoustic phase, 958 frequencies, 23 visible curves across five linked views.
The Qt offscreen window measured 1320 × 940 logical pixels with a 329 × 208
SPL view. Each timed case used 16 warm-up moves and three runs of 60 cycles
with identical positions and data across revisions. Wall time includes
event delivery and Qt processing through painting. The optimized runs
also explicitly drain posted update requests and check the final position.
Separate instrumented runs counted paints and checked synchronized frequencies.
These are warm software rendering measurements on one Intel iMac. They
exclude physical mouse, compositor and monitor latency.

The original 1× dark median split was 0.459 ms in the handler and 59.781 ms
in subsequent Qt processing. Acoustic Phase took about 56% of instrumented
plot painting. A narrow repaint strip still drew 23 curves (18.02 ms).
An effect without retained pixels took 63.96 ms. Device caching per curve
took 5.98 ms but retained five viewport paints and scaled with curve count.
The per-plot prototype took 2.34 ms. These short trials informed the choice
of one static image per plot and separate dynamic overlays.

Full cycle times in milliseconds follow. Part A includes rendering and event
handling. Part B adds local Data Tips. Individual stage medians need not sum
to the cycle median.

| Theme and scale | Revision | Handler | Qt processing | Median | P95 | P99 | Max |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Dark 1× | Original | 0.459 | 59.781 | 60.328 | 64.647 | 66.407 | 72.889 |
| Dark 1× | A | 0.481 | 1.845 | 2.343 | 3.546 | 5.429 | 5.796 |
| Dark 1× | B | 0.441 | 1.740 | 2.209 | 3.860 | 4.713 | 6.053 |
| Light 1× | Original | 0.454 | 58.386 | 58.837 | 63.488 | 80.531 | 150.764 |
| Light 1× | A | 0.478 | 1.813 | 2.294 | 3.830 | 5.470 | 7.542 |
| Light 1× | B | 0.465 | 1.779 | 2.246 | 3.680 | 4.482 | 5.015 |
| Dark 2× | Original | 0.463 | 118.216 | 118.694 | 130.459 | 146.566 | 185.443 |
| Dark 2× | A | 0.499 | 2.812 | 3.329 | 5.363 | 6.883 | 6.981 |
| Dark 2× | B | 0.471 | 2.797 | 3.285 | 4.167 | 4.621 | 4.906 |
| Light 2× | Original | 0.463 | 114.714 | 115.190 | 121.088 | 127.117 | 194.275 |
| Light 2× | A | 0.480 | 2.748 | 3.249 | 4.144 | 5.895 | 7.469 |
| Light 2× | B | 0.460 | 2.696 | 3.191 | 3.889 | 4.116 | 4.572 |

The gain came primarily from part A. The small differences between A and B
include run-to-run variation. For 100 distinct movements the viewport,
curve and axis paint counts fell from 500, 2,300 and 1,000 to zero. Overlay
paints remained at 500 and requests fell from 600 to 500. A separate set
of 144 identical events produced only five overlay paints in total.

| Other dark cases | Original 1× median | Final 1× median | Final 2× median |
| --- | ---: | ---: | ---: |
| Two-way | 46.361 | 2.166 | 3.190 |
| One direction per plane | 44.162 | 2.131 | 3.236 |
| Thirteen directions per plane | 73.269 | 2.216 | 3.258 |
| Missing vertical results | 50.296 | 2.186 | 3.249 |
| Empty | 4.295 | 1.931 | 2.918 |
| Drivers | 6.248 | 1.988 | 2.110 |
| Same position | 59.561 | 0.061 | 0.062 |
| Subpixel horizontal motion within one pixel | 59.902 | 0.062 | 0.063 |
| Vertical motion | 59.745 | 1.055 | 1.315 |
| Twelve moves per cycle | 63.395 | 3.070 | 4.164 |

Continuous input used three 1.2 s runs per rate in the dark theme. Times
measure posting the represented event through completion of its fifth
overlay. CPU is approximate process time as a percentage of one core,
including the event producer. Each cell gives original 1× / final 1× / final 2×.

| Hz | Events | Paint groups | Median ms | CPU % |
| ---: | ---: | --- | --- | --- |
| 10 | 36 | 36 / 36 / 36 | 60.532 / 2.505 / 3.522 | 62 / 4 / 5 |
| 60 | 216 | 61 / 216 / 216 | 62.163 / 2.493 / 3.469 | 96 / 17 / 23 |
| 125 | 450 | 59 / 450 / 450 | 64.559 / 2.490 / 3.501 | 100 / 34 / 46 |
| 500 | 1,800 | 48 / 1,336 / 862 | 67.446 / 3.001 / 4.256 | 100 / 102 / 103 |

At 125 Hz the median gap on a 5 ms event loop timer fell from 64.96 ms
to 4.95 ms at both scales. At 500 Hz intermediate positions coalesced.
All final positions were drawn with zero frequency mismatches or stale
handled positions. Native timing and uninterrupted frame delivery are
unverified.

Five retained 32-bit images occupied 1.94 MiB at 1× and 7.74 MiB at 2×,
excluding Qt internals and temporary buffers. Real changes still incur
scene drawing. Median cumulative time in capture draws over eight trials
was 6.42 / 8.53 ms for one visibility change, 11.79 / 16.77 ms for an
axis step, 131.05 / 251.71 ms for a theme change and 127.31 / 246.29 ms
for a resize (1× / 2×). Layout changes could require two draws per plot.
Subsequent warm movements needed no further captures.

### Validation before curve highlighting

Intel macOS 15.5, Python 3.13.3, PySide6 6.12.1 and NumPy 2.5.5.
All 1,893 tests passed in 269.03 s with offscreen Qt and warnings as
errors, including 14 new regression cases. No failures or skips. All
eight extended precision tests passed separately, as did 26 selected
inspection and workspace tests at 2×. Ruff lint and formatting, strict
mypy and dependency checks passed. Offscreen checks covered both themes
at 1× and 2×, all seven plots, window minimums and enlarged fonts. The
252 inspected positions had one active tip inside the panel and synchronized
frequencies. Regression checks compared cached pixels against fresh renders.

The owner accepted the native responsiveness of this optimization. For
future platform reviews, check both workspaces and themes with
normal and enlarged fonts. Move rapidly between diagrams and vertically
between curves, reverse direction, stop, leave and toggle the cursor.
Check phase gaps, hidden phase, extrema, wheel zoom, panning, axes,
splitters, project and version changes, and moving between displays.
Look for stale pixels, clipping, blur or changes to the modified flag.

## Combined Phase 6.4 and Spinorama baseline

The integration branch `integration/phase-6.4-spinorama` brings together
two independently approved commits based on `3b6bcc8`. The desktop and
schema 3 come from `5574bfd` on `main`. The Qt-independent
[Spinorama calculations](../../science/spinorama.md) come from `ea5dae1` on
`feature/phase-7.1-spinorama`. The only overlapping file was this handover.
Both sets of source files and tests are preserved. The workspace still
shows measured directions and has no live Spinorama calculation or display.

### Scientific branch validation on Apple Silicon

The feature branch started from the 1,550 tests of Phase 6.3.1. Each
ARM64 run used offscreen Qt with warnings as errors. All eight skips per
run were the existing platform-dependent extended precision cases.

| Phase | Added tests | Passed | Skipped |
| --- | ---: | ---: | ---: |
| 7.1.1 spatial responses and energetic averaging | 58 | 1,600 | 8 |
| 7.1.2 seven Spinorama metrics | 88 | 1,688 | 8 |
| 7.1.3-A local angular interpolation | 29 | 1,717 | 8 |

These 175 additions complement the 1,704 Intel tests below. The ARM64
results describe the scientific branch before integration.

### Combined validation on the Intel iMac

On Intel macOS 15.5 (x86_64), Python 3.13.3, PySide6 6.12.1 and NumPy
2.5.5, all 1,879 tests passed in 236.21 s with Qt offscreen and warnings
as errors. No failures or skips. All eight extended precision cases also
passed separately. Dependency checks, Ruff lint and format, strict mypy,
Git whitespace and local documentation checks passed. All twelve simulation
modules imported with Qt, UI and application imports blocked. The integration
involved no new native UI session.

An independent synthetic two-way check used two 8 Ω loads, inductor DCR,
capacitor ESR, one inverted symbol and an open branch. At 70 directions
and 958 frequencies the maximum relative errors were below 5.6 × 10⁻¹⁵
for input impedance and 4.0 × 10⁻¹⁵ for the coherent sum. Opposite
directions had complementary energies. All seven metrics agreed with
analytical expectations within 4.3 × 10⁻¹⁴ dB. Original measurement
identities and assumed references survived conversion to spatial responses.
Duplicate axes, incomplete sums, unequal grids and conflicting known
excitation could not silently enter a spatial average.

A separate 0° to 90° sweep at 15° spacing preserved seven originals and
produced twelve supported intermediate values on a 5° grid. Wrapped
angular phase required an explicit shortest-arc assumption. Targets outside
the sweep remained unavailable. These checks exercise the numerical APIs
without connecting them to live diagrams. The previous 1,024 path checks
and 8,622 analytical comparisons including schema 3 reload also passed
on the combined revision.

### Next work requiring separate approval

Follow the [scientific roadmap](spatial-milestones.md#approved-roadmap). Preserve
measured values and gaps. Remaining phases address incomplete coverage,
provenance and live integration. Phase 4.4 remains deliberately deferred.

## Handover to the Apple Silicon MacBook Air

**Phases 6.4 and 6.4.1 are complete and approved.** The owner completed
native visual and functional acceptance on the Intel iMac for `5574bfd`.
The following handover and Intel runs describe that desktop baseline.
The combined revision still needs separate platform validation on ARM64,
Windows and Linux.

### Resume on the MacBook Air

1. Read [AGENTS.md](../../../AGENTS.md) and check `git status --short --branch`.
   Only on clean local `main`, run `git pull --ff-only origin main`.
   Preserve local changes and skip the pull on a dirty tree or another
   branch. Stop on unexpected divergence or conflicts. Leave the local
   iMac backup stash on that machine untouched.
2. Check `git log -1 --oneline` and re-read updated instructions and this
   handover. Use the MacBook Air's own [virtual environment](../../../README.md).
   Check Python and `platform.machine()` (expect `arm64`), dependency
   versions and `.venv/bin/python -m pip check`. Keep settings local.
3. For platform validation, run
   `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -W error -ra`.
   Record actual NumPy `longdouble` precision and exponent range and
   inspect any skips. Earlier ARM64 runs skipped eight cases requiring
   wider precision or range. Do not assume the Intel result or relax
   the criteria. Session setup alone needs no full rerun. Obtain approval
   before visible native tests. Leave GitHub Actions independent.

### Release decisions

- The [schematic editor](../../user-guide/schematic-editor.md#edit-component-properties)
  accepts free values and E6/E12/E24 stepping. Unset DCR or ESR contributes
  zero nominal loss and remains distinct from explicit zero. Tolerances
  are metadata. Driver assignment uses the first unused driver or an
  explicit creation or reuse decision. Acoustic polarity is per symbol.
- The [project format](../../development/project-format.md) preserves original measurements.
  The reader supports schemas 1 and 2 with inherited polarity. Saving
  writes schema 3. Editing content marks a project
  modified. Switching versions alone leaves that flag unchanged. Explicit
  saves record the active version. Viewports are local per project and
  version. Splitter preferences and E-series selection are application-wide.
- The [architecture](../../development/architecture.md) keeps the solver independent of Qt.
  The [workspace](../../user-guide/simulation-workspace.md) selects closed source paths by
  connectivity before resolving loads. Inactive objects stay in the
  drawing. Missing required data on an active path still blocks the
  affected result.
- Ordinary relative simulation assumes compatible timing, level and
  excitation without a References confirmation. These assumptions confer
  no absolute calibration. [Coherent summation](../../science/acoustic-summation.md)
  uses complex responses independently in each available direction.
  See the sections below for phase, multi-angle curves, Measurement Cursor,
  display limits and stable axis spacing.

### Intel validation

The Intel iMac used Qt 6.12.1, SciPy 1.18.1, PyQtGraph
0.14.0, pytest 9.2.0, pytest-qt 4.5.0, Ruff 0.17.7 and mypy 2.4.1.
NumPy `longdouble` reported 18 decimal digits of precision, 63 explicit
mantissa bits, `minexp = -16382` and `maxexp = 16384`.

The final plot width run on Intel macOS 15.5 (x86_64), Python 3.13.3,
PySide6 6.12.1 and NumPy 2.5.5 passed all 1,704 cases in 228.83 s with
Qt offscreen and warnings as errors. No failures or skips. This includes
all eight extended precision cases and eight new font and rendering
regressions. A separate 2× run passed all 58 UI consistency and measurement
plot cases in 28.72 s. Additional cursor and splitter checks covered
192 offscreen captures at 1×, 1.5× and 2×. Dependency consistency, Ruff
lint and format, strict mypy, Git whitespace and documentation checks passed.

The final review reused the full run because source and tests were
unchanged. Collection confirmed 1,704 cases. All 136 targeted checks of
component fields, topology and project compatibility passed, as did a
separate rerun of the eight extended precision cases. Independent path
enumeration agreed on all 1,024 five-node network variants. A synthetic
two-way crossover with series losses, one inverted radiator and an open
branch matched analytical input impedance, complex pressure sum and phase
at 8,622 points across three directions and three states (initial,
tolerance edit and schema 3 reload). Frequency, level and phase arrays
survived the round trip byte for byte.

### Earlier validation runs

The previous axis limit run on Intel macOS 15.5 (x86_64), Python 3.13.3,
PySide6 6.12.1 and NumPy 2.5.5 passed all 1,696 cases in 218.49 s with
Qt offscreen and warnings as errors. No failures or skips. All eight
extended precision cases passed. Ten new cases cover navigation in
seven plots, both directional ranges and measured out-of-view extrema.
An additional 2× run passed all 50 UI consistency and measurement plot
cases in 28.32 s. The offscreen review covered 272 captures across both
themes, normal and minimum sizes, standard and enlarged fonts and 1×
and 2× scaling. A separate check compared 30,000 multi-step gestures
with single-step reference adjustments, including fractional limits.
All matched. Dependency consistency, Ruff lint and format, strict mypy,
Git whitespace and documentation checks passed.

The preceding UI consistency run on Intel macOS 15.5 (x86_64), Python 3.13.3,
PySide6 6.12.1 and NumPy 2.5.5 passed all 1,686 tests in 236.27 s with
offscreen Qt and warnings treated as errors. All 1,671 earlier cases
remain, including all eight extended precision cases. No failures or skips.
The 15 new cases also passed separately at 2× in 11.76 s. The offscreen
review covered 240 captures across both themes, minimum and normal
window sizes, standard and 35% larger fonts and 1× and 2× scaling.
It included the actual plotting rectangles, active markers, placement
previews, menus and splitter restoration. Dependency, Ruff lint and
format, strict mypy, Git whitespace and documentation checks passed.

The preceding workspace refinement run on Intel macOS 15.5 (x86_64),
Python 3.13.3, PySide6 6.12.1 and NumPy 2.5.5 passed all 1,671 cases
in 206.20 s with Qt offscreen and warnings as errors. No failures or
skips. All eight extended precision cases passed. The two native review
regression modules also passed all 38 cases at 2× in 25.92 s. Dependency,
Ruff lint and format, strict mypy, Git whitespace and documentation
checks passed.

The earlier 6.4.1 run on Intel macOS 15.5 (x86_64), Python 3.13.3,
PySide6 6.12.1 and NumPy 2.5.5 passed all 1,656 tests in 186.64 s
with offscreen Qt and warnings as errors. No failures or skips. All
eight extended precision tests ran. Dependency, Ruff lint and format,
strict mypy, Git whitespace and local documentation checks passed.

The approved 6.3 and 6.3.1 validation on Intel macOS 15.5 (x86_64), Python 3.13.3,
PySide6 6.12.1 and NumPy 2.5.5 passed all 1,550 tests in 160.20 s with Qt
offscreen and warnings as errors. No failures or skips. All eight extended
precision cases ran. Dependency, Ruff lint and format, strict mypy, Git
whitespace and documentation checks passed. The closing review reused
that run because only documentation changed afterward. The smaller
test counts below describe earlier stages of development.

### Outstanding validation

The [Phase 4.4 comparison](../../user-guide/simulation-workspace.md#phase-44--deferred-validation)
with VituixCAD and measured loudspeakers remains intentionally deferred.
The owner reports agreement in an initial native comparison using real
measurements and a self-built crossover. This is positive practical evidence
for the reviewed case. Independent systematic validation remains outstanding.
The combined editor still needs validation on Apple Silicon, Windows and
Linux. Check scaling, native focus and physical input with the scenarios
below. Qt can report identical events for different pointing devices.
Only plain, unsynthesized vertical wheel detents in multiples of 120 angle
units step a selected R, L or C. Phased gestures and recognized trackpads
pan. Fine wheels may pan too. Use the adjustment buttons if needed.
See the [wheel conventions](../product-requirements.md#wheel-navigation-and-value-editing-in-phase-64).

### Phase 6.4.1 — Plot area width

Drivers and Crossover share [font-based axis spacing](../ui-design-guidelines.md#drivers-and-crossover-diagram-interactions).
Measure the ViewBox in scene coordinates at the same window and splitter
sizes. These offscreen results are in logical pixels on the Intel iMac.
The impedance column includes the optional phase overlay.

| Window | Font | Crossover SPL | Crossover impedance with phase | Drivers frequency response |
| --- | --- | ---: | ---: | ---: |
| 1320 × 940 | Standard | 315 → 329 | 256 → 290 | 509 → 523 |
| 820 × 600 | Standard | 165 → 179 | 106 → 140 | 284 → 298 |
| 1320 × 940 | 35% larger | 301 → 317 | 230 → 269 | 495 → 511 |
| 828 × 630 | 35% larger | 153 → 169 | 82 → 121 | 317 → 333 |

The comparison covered 160 matched plot widths and 192 captures per
revision across both themes and 1× and 2× scaling. Each panel retained
its outer size and the same plot rectangle throughout range changes.
The default 40:60 workspace split was unchanged. On other platforms,
inspect negative and decimal labels at minimum size, toggle phase and
scroll through 95 to 100 dB with the cursor enabled.

### Phase 6.4.1 — Vertical display limits

The [primary display limits](../ui-design-guidelines.md#engineering-grids-and-plot-ranges)
apply across Drivers and Crossover. Level plots allow ±150 dB, impedance
magnitude 0 to 150 Ω and wrapped Acoustic Phase ±180°. Default views
and step sizes are unchanged. Automatic directional views respect the same
boundaries. Original data, secondary phase axes and full-series extrema
remain independent of navigation. Check physical wheel reversal at each
boundary and the **Outside view** label for peaks above 150 Ω on each platform.

### Phase 6.4.1 — Final UI consistency

The schematic and placement previews stack the reference and value above
horizontal RLC symbols or to the right of vertical ones. The five active
Crossover plots share axis controls and frequency inspection. Drivers retains
its separate paired cursor. Tick changes leave plot geometry stable. Phase
moves in 45° steps inside ±180°. Directivity uses 5 dB steps. **Curves**
menus allow individual deselection down to zero and **Show All**.

On other platforms, check caption clearance during placement and rotation,
the 95 to 100 dB transition, synchronized cursor values and gaps, and all
four visibility menus. Check physical wheel and Cmd/Ctrl gestures, keyboard
access, both themes, enlarged fonts and splitter restoration.

See the approved [electrical and acoustic phase displays](../product-requirements.md#electrical-and-acoustic-phase-in-phase-7)
and the future [VituixCAD import feasibility study](../product-requirements.md#future-import-export-and-interoperability).
Both remain future work.

### Phase 6.4.1 — Final workspace and diagram refinements

The [fixed six-panel workspace](../../user-guide/simulation-workspace.md#workspace-layout)
pairs SPL with Acoustic Phase, Impedance with Power & DI and Horizontal
with Vertical Directivity. SPL has no secondary phase axis or phase
controls. The adjacent plot has independent visibility for individual
driver phases and the phase of the complex sum. Both directivity plots
display all valid signed directions simultaneously. Use the independent
**Curves** menus to identify colors, toggle directions, restore all
and inspect unavailable directions. Measured 0° is neutral and heavier.
No direction is inferred. Power & DI remains unimplemented. Spinorama
will take its place in the default grid once scientifically available.

Crossover defaults to 40% editing and 60% diagrams. All four existing
workspace splitters persist locally across projects. The properties panel
retains a logical height and the others use relative weights. Temporary
clamping leaves the preferences intact. Reset applies to the visible
workspace. No schema or dependency changes were needed.

The 15 added regression cases cover the grid, magnitude-only SPL, phase
curves, coherent horizontal and vertical sums, visibility, missing data,
cancellation, range consent, invalid preferences and separate Qt processes.
Existing checks now use the dedicated phase plot for wraps, the new grid
and split defaults and multi-angle visibility in place of single selection.
No numerical tolerance changed.

An independent divider calculation checked two synthetic drivers at four
directions in each plane. A full-range solve supplied eight separate sums
at 958 frequencies per state. Changing series resistance and then polarity
gave 22,992 samples across three states. Maximum relative complex error
was below 6.2 × 10⁻¹⁶. Displayed levels agreed exactly in this comparison.
Maximum absolute phase error was below 3.2 × 10⁻¹⁴ degrees.

Offscreen automation checked 96 states with seven measured angles per
plane, three phase curves and all three new menus. Coverage included both
themes, normal and minimum sizes, 35% larger fonts, 1× and 2× scaling and
restored splits. A separate process test wrote settings at 1×, temporarily
clamped them at 2× and read them back at 1×. On each new platform,
check menu readability, angular overlays, input gestures and
the restored arrangement after restarting with a different project.

### Phase 6.4.1 — Native acceptance corrections

The first native review of 6.4 led to these changes, superseding older
workflow descriptions below.

- The desktop previously resolved every load before checking for closed
  electrical paths. A dangling wire provided a node where a bare pin
  failed validation. The [workspace](../../user-guide/simulation-workspace.md) now checks
  single-source topology first. **Active paths only** identifies excluded
  objects. No drawing or measurement data are removed.
- The previous compatibility gate blocked ordinary sums. The desktop now
  supplies assumed common timing, excitation and amplitude, with shortest
  arcs for unspecified phase formats. It does not confirm evidence. Known
  conflicts, missing required phase and ambiguous interpolation still block
  the sum. Deliberate radiator reuse and range reduction remain explicit.
- SPL now shows 0° with **Curves**, a neutral **Sum** and individual colors.
  The phase and directional panels previously had grids without result
  bindings. The initial correction showed summed phase and one direction
  per plane. The final refinements above supersede that presentation.
  **Power & DI** remains a placeholder pending live integration.
- A five-row form height replaces the proportional properties allocation.
  The divider stores a global preference. Driver **Invert** and the form
  share schema 3 polarity. Upright + and − replace the name prefix.
- Version selection bypasses the content edit flag. Explicit saves still
  record the active UUID. Reopening previously centered the scene despite
  identical layout data. A two-way offscreen reproduction at 1220 × 930
  moved the source from y = 75 to 190 logical pixels. It now remains at
  75. Local preferences preserve the scene corner and zoom per project
  and version. See [file boundaries](../../development/project-format.md).

Validation covers all 1,618 Phase 6.4 tests plus 38 new cases. Earlier
expectations for inactive components, explicit reference review, direction
selection, split height and empty diagrams changed to match the approved
workflow. Numerical criteria are unchanged. Independent path enumeration
covers all 64 four-node edge subsets with a parallel branch. A 10 µF series
capacitor and an 8 Ω measured load matched the analytical high-pass over
958 frequencies. Maximum relative errors were below 2.2 × 10⁻¹⁵ for input
impedance, 4.6 × 10⁻¹⁶ for transfer and 1.6 × 10⁻¹⁵ for the complex
acoustic result. Quadrature sources verify coherent level and phase.

The first full run exposed three remaining expectations for detached
components in the schematic edit tests. These now verify the open source
diagnostic and unchanged impedance and acoustic sum with a loose inductor.
The final run also covers the choice between two measured 0° planes with
different phase availability.

Offscreen checks covered 192 states in both themes at normal and minimum
size, with default and 35% larger fonts and scale factors 1 and 2. A
separate 2× run passed all 23 new UI cases in 10.49 s. Restarting across
three processes at scales 1×, 2× and 1× retained both logical corners,
zoom factors (1.73 and 1.25) and drawing coordinates. Offscreen checks
cannot establish native menu behavior or physical input handling.

On other platforms, repeat the open branch and disconnected driver
examples, then reconnect. Check Sum, phase, both planes, menu and form
inversion, selection stability, manual height, version switching and
the saved view after a restart. Repeat in both themes. The
[rotation during movement refinement](../../user-guide/schematic-editor.md#future-refinement)
remains future work.

### Phase 6.4 — Interactive component values and driver assignment

Use [Component Properties](../../user-guide/schematic-editor.md#edit-component-properties)
for free nominal input, optional loss, tolerance, drive, designation,
driver assignments and independent symbol polarity. E6/E12/E24 stepping
uses a global preference, initially E12. Tolerance edits reuse nominal
calculations. Confirmed circuit edits refresh the existing workspace.
The first unused driver in the active version appears in the preview.
Creation or deliberate reuse and placement are atomic.

The owner approved [schema 3](../../development/project-format.md) for per-symbol polarity.
Schemas 1 and 2 load with inherited polarity and their original drawing
semantics. Use Save As to preserve copies readable by older builds.

Intel macOS 15.5, Python 3.13.3, PySide6 6.12.1 and NumPy 2.5.5 passed
1,618 tests in 202.92 s offscreen with warnings as errors, including the
eight extended-precision cases. All 1,550 previous cases were retained
with updated interaction and schema expectations. The 68 additions cover
component fields, stepping, preferences, assignments, navigation, archive
validation and integration. No failures or skips. Independent complex
divider checks include resistive, RC, RL and second-order filters. Synthetic
two- and three-way projects check impedance, transfer, pressure sums and
round trips. Repeated radiators still require explicit confirmation.
Dependency consistency, Ruff lint and format, strict mypy, Git whitespace
and local documentation checks passed.

Offscreen review captured 96 states at minimum size in both themes,
with normal and 35% larger fonts at scale factors 1 and 2. A separate
2× run passed all 22 selected UI and diagram checks in 12.31 s. The loss
placeholder reads Unset to fit the narrow form. Separate offscreen timing
of 20 alternating wheel edits per design after warm-up, including Qt
event processing, gave medians of 52.7 ms (two ways) and 66.7 ms (three).
These offscreen timings do not establish native performance.

For cross-platform review, build a passive two-way crossover with imported
measurements. Check live updates, invalid input, independent polarity,
driver reuse, persistence and both themes. Test plain, Shift and Cmd/Ctrl
wheel gestures, two-finger pan and pinch. In measurement and simulation
diagrams check ordinary pan and Cmd/Ctrl upper-limit adjustment. See the
[wheel conventions](../product-requirements.md#wheel-navigation-and-value-editing-in-phase-64).

### Approved Phase 7 diagram presentation

The [Spinorama calculations](../../science/spinorama.md#spinorama-sources-and-scope)
use CTA-2034-A for On Axis, Listening Window, Early Reflections, Sound
Power, both directivity indices and Predicted In-Room Response. Keep the
room estimate separately selectable in the future UI. Calculate the
complex sum per direction before spatial averaging. Retain the
[coverage and presentation requirements](../product-requirements.md#spinorama-and-spatial-results)
for estimates, sonograms, configurable layouts and final acceptance.

The [approved eight layouts](../product-requirements.md#diagram-configuration)
supersede the initial proposal for four layouts and a maximize icon.
Preserve axes, curves and inspection settings without recalculating.

Plan group delay and keep impedance phase optional. Give Filter Transfer
an electrical magnitude and optional electrical filter phase. Distinguish both phase
quantities from acoustic phase in labels and controls.

Plan horizontal and vertical frequency-angle sonograms with a color scale
and legend. Use absolute or on-axis-normalized levels only where supported.
Distinguish measurements, interpolation and gaps. Never invent angular data.
The current directivity panels overlay available measured directions.
Two-dimensional coverage handling and color rendering remain future work. See the
[Phase 7 requirements](../product-requirements.md#diagram-configuration)
and [reuse assessment](../../development/architecture.md#diagram-presentation).

Future calculated tolerance envelopes need an independent display
toggle, dashed boundaries and subtle shading. Wait for scientific support
before displaying any envelope. Retain the [multi-component analysis
requirements](../product-requirements.md#component-tolerances) for worst-case
and Monte Carlo analysis. Other approved future work includes right-click
rotation while moving placed components, Undo/Redo and the long-term
[VituixCAD import and interoperability study](../product-requirements.md#future-import-export-and-interoperability).

## Phase 6.3.1 — Schematic editing refinements

The [editor guide](../../user-guide/schematic-editor.md) covers direct terminal, wire,
branch and Ground attachments, including placing one fully open part
by dragging it. Clear series insertion has priority. Double-click empty
space while wiring for a persistent free end. Click it to continue.
Double-click a clear wire to start a provisional branch. Dots identify
actual branches. Local cleanup preserves necessary bends and anchors.

The link tools choose **Keep connections** or **Disconnect on move**.
Alt/Option temporarily reverses the mode. Explicit disconnection can
split a shared contact and leave the external wire in place. Enclose
complete symbols and wires, Shift-add and move or delete the selection
in one transaction. Schema 2, schema 1 reading, dependencies and the
scientific solver are unchanged. Legacy cuts with unexplained connections
and unsafe wire geometry still require a different edit.

### Phase 6.3.1 series insertion at segment boundaries

The previous three-step clearance on each side rejected an exact fit
from C1 to a bend. A clear span now needs two steps from the snapped
center to each pin. Validate both boundary contacts separately. Retain
outside bends and branches, and keep only nonempty leads. Junctions
inside the span and ambiguous crossings still prevent insertion. The
two former clearance tests now allow a pin at a junction or terminal
and check rejection one step beyond the boundary.

The full Intel Qt offscreen run with warnings as errors passed 1,550
tests in 160.20 s with no skips or failures, including all eight precision
cases. All 1,516 previous cases remain, with 34 additional cases.
Dependency, Ruff lint and formatting, strict typing, documentation and
Git whitespace checks passed.

The two-capacitor circuit matched an independently wired reference for
input impedance and load voltage at five frequencies. The impedance
also matched the analytical series sum. Separate checks of 256 combinations
of tool, direction, axis and residual length verified each remaining
grid edge and terminal polarity. Offscreen review covered 32 states in
both themes at 1× and 2×. The owner subsequently approved the final
combined implementation. See the [two-capacitor example](../../user-guide/schematic-editor.md#place-a-series-component).

### Previous Phase 6.3.1 toolbar rotation and component deletion

Right-click while holding the left button during toolbar placement to
toggle the displayed orientation. A manual turn overrides automatic
alignment. Check the contact rings and series preview before releasing.
Delete removes only selected wires. Unselected leads keep their paths
and end at surviving contacts or amber free ends. Deleting a series part
leaves a gap for a replacement. Mixed deletions still protect sources,
shared references and project driver data.

The full Intel Qt offscreen run with warnings as errors passed 1,516 tests
in 154.08 s with no skips or failures, including all eight precision cases.
All 1,483 prior cases remain. Fourteen cases in seven test functions now
expect preserved leads. Added 19 placement and 14 deletion cases.
An independent check of 231 single, pair and triple symbol selections
on the two-way example preserved all 61 grid steps of unselected wiring
and the reference node. Dependency, lint, formatting, strict typing,
documentation and Git whitespace checks passed.

Offscreen review covered 32 states across both themes at 1× and 2×.
Checks included repeated secondary clicks during a toolbar drag, Escape,
series insertion, deletion and replacement across the amber ends.

### Previous Phase 6.3.1 wire reconnection and free wires

The owner confirmed single-component reconnection on the iMac. In
**Disconnect on move**, wires, groups and mixed selections now use the
same snapped destination checks for exposed terminals and wire ends.
Preview and release evaluate the same edit. Internal connections remain
intact. Crossings and ambiguous targets do not create contacts.

Double-click empty grid space to start a wire, click to add bends and
double-click empty space to finish with an open end. A click on a valid
contact connects it. Escape discards the preview. Schema 2 stores free
wires using the existing junctions and routes. A wire network without
any component or reference connection leaves simulation results and
confirmation choices intact. Changes to circuit connectivity still
invalidate results.

The full Intel Qt offscreen run with warnings as errors passed 1,483
tests in 146.09 s with no skips or failures, including all eight precision
cases. All 1,419 previous cases remain. Four expectations now account for
valid destination contacts. The 64 additional cases cover reconnection,
free wires, cancellation, persistence, version isolation and simulation.
A low-pass wired before component placement matched analytical impedance
and load voltage at five frequencies. Synthetic two- and three-way
networks retained their results with electrically irrelevant wiring.

Offscreen checks covered 32 states across both themes at 1× and 2×.
Dependency, Ruff lint and formatting, strict mypy, documentation and Git
whitespace checks passed. Regression cases cover drawing a free wire,
moving both ends onto two capacitor terminals, detaching and returning
it, branching and cancelling a move.

### Previous Phase 6.3.1 reconnection and movement controls

In **Disconnect on move**, a single detached part can reconnect at the
original or a different pair of free ends. Other clear contacts include
terminals, junctions and wire segments. A single Ground can reconnect.
Aligned leads can replace a clear wire span in series. The preview shows
cuts and new contacts together. Escape cancels the gesture and release
publishes one validated change. Group, wire selection and protected source
rules are unchanged. The two movement modes now share a compact switch at
the right of the component toolbar.

The full Intel Qt offscreen run with warnings as errors passed 1,419 tests
in 172.03 s with no skips or failures, including all eight precision cases.
All previous 1,400 cases remain, with 19 new cases. Reconnecting a driver
twice restored the original circuit, complex impedance and acoustic sum.
Separate checks covered 16 unambiguous returns across four component types
and four orientations and a move between parallel paths. A conductor passing
through the other open end makes the target ambiguous. Route it clear first.

Verified 28 offscreen canvas states in both themes at 1× and 2× and checked
the toolbar at 820 and 1500 logical pixels of window width. The 16-pixel
icons retain 28 × 28 targets and a single 31-pixel toolbar row. The gap
from Driver to the mode controls grew from 25 to 263 logical pixels.
Dependency, Ruff lint and formatting, strict typing, Git whitespace and
documentation checks passed.

### Previous Phase 6.3.1 connection refinements

Following native review, placement and single open-part movement now use
the snapped geometry for both preview and confirmation. The previous
three- and five-pixel pointer checks no longer apply. Series clearance,
contact ambiguity and alternative path checks remain. Ground rings show
local attachment independently of the global reference. The directly
attached source return keeps its seamless appearance.

On the Intel iMac the full Qt offscreen run with warnings as errors passed
1,400 tests in 161.32 s with zero failures or skips. All eight precision
cases ran. The 1,378 previous cases remain, with 22 additional cases.
The zoomed four-pixel offset now confirms insertion on a clear span.
A separate drop near the junction retains the insufficient-clearance
check. Dependency, Ruff lint and formatting, strict mypy, documentation
and Git whitespace checks passed.

Offscreen review covered 32 states across both themes at 1× and 2×.
Checked a capacitor on a horizontal wire, a Ground on a separate return,
open rings before attachment and after disconnection, and the source
return. Additional checks covered Ground on a pin, junction and free end.

### Earlier Phase 6.3.1 validation

The full Intel Qt offscreen run with warnings as errors passed 1,378
tests in 144.71 s. Zero failures or skips. All eight precision cases ran.
The original 1,328 cases remain. Expectations now cover two extra toolbar
buttons, toolbar detachment, retained free ends and removal of redundant
taps after cutting or deleting a branch. The 50 new tests cover contact
and gesture sequences, drawing and version round trips, selection and
transaction boundaries. Dependency, lint, formatting, strict typing,
Git whitespace and local documentation checks passed.

A directly assembled second-order low-pass matched its analytical voltage
and complex impedance at five frequencies. Adding a direct shunt and Ground
to synthetic two-way and three-way designs matched independent circuits for
driver transfer, complex input impedance, individual acoustic responses
and coherent totals. The comparison used the existing tolerances of
3 × 10⁻¹² relative and 10⁻¹² absolute. Editing an open spur on an existing
node preserved the current result. Disconnecting the shunt invalidated it.

Offscreen checks covered 12 visual states per theme at 1× and 2×, with
enlarged fonts at 2×. The toolbar stayed one row of 31 logical pixels at
the respective minimum window sizes (820 × 600 and 1104 × 840). Checked
attachment and branch previews, open and joined paths, bends, crossings,
both movement modes, shared contacts, marquee selection, deletion and
cleanup. Labels near the viewport edge may require panning or zooming.

## Phase 6.3 — Interactive Wiring and Advanced Schematic Editing

The [editor guide](../../user-guide/schematic-editor.md) covers direct wiring, orthogonal
waypoints, explicit taps, wire deletion, series insertion, multiple selection,
marquee and connected or disconnected movement. Open pins have amber rings.
The single-symbol rotation command is **Rotate**. The [transaction rules](../../development/architecture.md#interactive-wiring-and-editing-transactions)
preserve schema 2 with schema 1 reading. Ambiguous unrouted cuts are refused.
Dense layouts may need manual spacing. No general router or undo stack.

### Intel baseline and review

Before Phase 6.3, the local offscreen suite at `8243ab0` on macOS 15.5
x86_64, CPython 3.13.3, PySide6 6.12.1 and NumPy 2.5.5 passed all 1,273
cases in 126.68 s with warnings as errors. Zero skipped or failed. All eight
extended-precision cases skipped on ARM64 passed on Intel. Dependency,
Ruff, formatting, strict mypy and Git checks passed. The owner confirmed
startup, placement, movement, physical wheel zoom and middle-button
panning in the Phase 6.2 schematic editor. The later combined editor
approval includes toolbar placement. Normal and Shift-wheel input on
both measurement plots still requires separate physical checks.

### Phase 6.3 validation

On the same Intel environment, the final full Qt offscreen run with
warnings as errors passed 1,328 cases in 157.97 s, zero skipped or failed.
All eight precision cases ran. The 1,273 existing cases include the
zoomed drop regression, now offset four pixels from the wire for open
placement. One of the 55 additional cases checks series insertion at the
original one-pixel offset. Four initial preview failures depended on
offscreen cursor delivery. Those tests now send button-free Qt movement
events directly to the viewport and check the delivered coordinates.
Dependency, Ruff lint and formatting, strict mypy, Git whitespace and
local documentation link checks passed.

Offscreen review covered both themes at minimum size, 1× and 2× scaling,
enlarged text, pin states, routing, clear and blocked insertion targets,
crossings, junctions, selected wires, marquee, both group previews and
synthetic two-way and three-way drawings. Voltage labels now clear short
vertical returns of up to three grid steps. Check spacing in dense drawings.

An independent check of 192 single-edge deletions across all 64 graphs of
four contacts matched the remaining conductive paths. Wired low-pass and
high-pass filters, a series notch branch, impedance compensation and a
balanced bridge matched analytical references. Synthetic two-way and
three-way networks built from open pins agreed with directly constructed
ones for complex impedance, individual responses and coherent totals at
958 frequencies and 0°, 15° and 30° horizontally. Maximum absolute impedance
difference was below 2 × 10⁻¹³ Ω. Reopening and resaving preserved the
archive member contents. These checks do not replace Phase 4.4.

The first native review led to Phase 6.3.1 above. The owner approved both
phases together on the Intel iMac. Further platform validation on
Apple Silicon, Windows and Linux remains outstanding for this phase.

## Committed milestones

| Completed work | Git reference |
| --- | --- |
| Python tooling, modular package layout and cross-platform CI configuration | `cee4887`, `8fad702`, `6424f7e`, `6a2185e` |
| Immutable measurements, drivers, settings, circuits and crossover versions through Phase 1.5 project integration | `4b20472` through `7c31375` |
| Desktop shell, in-memory project and version management, themes and About dialog | `38a01b9`, `6349af7` |
| Single-file acoustic and impedance import, atomic acoustic batches and angle validation | `bddd78e`, `2cf1932` |
| Drivers workspace with validated property editing | `6c06c55` |
| [Measurement review, import, replacement, removal and plotting](../../user-guide/measurement-import.md) in Drivers | `6eeeb1c` |
| Drivers refinements and interactive measurement diagrams (2.5.1 and 2.6) | `8e727cc` |
| Complex impedance and passive electrical component foundations (3.1) | `8a2d510` |
| Frequency grids, common coverage and complex impedance interpolation (3.2) | `05751ae` |
| Electrical network solver using modified nodal analysis (3.3) | `0c1dc41` |
| Electrical transfer functions and system input impedance (3.4) | `9da0b3b` |
| Individual acoustic driver transfer functions (4.1) | `ad868d6` |
| Coherent acoustic summation (4.2) | `ae8fa58` |
| Simulation results and synchronized diagram tools (4.3 and 4.3.1) | `32aeb3c` |
| [Portable project persistence foundation](../../development/project-format.md) (5.1) | `e9fb22f` |
| Desktop file management and compact measurement import dialogs (5.2) | `c420287` |
| Schematic editor foundation and version-specific graphical layouts (6.1) | `584e3b9` |
| Interactive placement and manipulation (6.2) | `8243ab0` |
| [Interactive wiring and advanced schematic editing](../../user-guide/schematic-editor.md) (6.3 and 6.3.1) | `3b6bcc8` |
| Component editing and simulation workspace (6.4 and 6.4.1) | `5574bfd` |
| [Spatial analysis, Spinorama and angular interpolation](../../science/spinorama.md) (7.1.1 through 7.1.3-A) | `ea5dae1` |

## Phase 6.2 — Interactive Component Placement (completed and approved)

The [five placement tools](../product-requirements.md#single-shot-placement)
support one-shot insertion, snapped previews, selection, movement, two-state
rotation and deletion. The approved defaults are 1 Ω, 1 mH and 10 µF.
Sources are protected. A directly attached Ground follows its source
and remains separately editable. New parts are open and drivers unassigned.
[Session transactions](../../development/architecture.md#schematic-geometry-and-rendering)
validate the version and preserve schema 2 and schema 1 reading.

The owner completed native visual and functional review and approved
Phase 6.2 including all refinements. Toolbar clicks, shortcuts and direct
drag placement share one confirmation path. The R/L/C/G/D toolbar uses
a simplified driver icon. Previews retain the full symbol. New drivers
face right with positive above negative. Rotation preserves
[legacy angle pairs](../../development/architecture.md#schematic-geometry-and-rendering).
The localized voltage (e.g. 2,83V) appears below the attached Ground.
Dense layouts may need manual spacing between values and nearby symbols.

Only local wire ends are adjusted. Unsafe bends reject the edit. There is
no obstacle avoidance, value editing, driver assignment, source insertion
or undo history. Loaded source-less versions remain source-less. Direct
terminal wiring without W or a Wire tool followed in Phase 6.3.

Full macOS ARM64 offscreen validation with Python 3.13.18 and warnings as
errors covered 1,273 cases (1,263 retained and 10 new). 1,265 passed,
eight existing extended-precision cases skipped and none failed. Ruff,
formatting, strict mypy, dependency and Git whitespace checks passed.
Synthetic two-way and three-way edits preserved cached results on graphical
changes and invalidated them for open parts. Both themes were inspected at
minimum size with enlarged text and 2× offscreen scaling. With a series
inductor or capacitor connected directly at the positive terminal, its
value and the source voltage remained separate. Legacy short Ground returns
also have a regression test. The toolbar and driver drag preview were
inspected in both themes at 1× and 2×. A zoomed drop over a wire preserved
the existing routes, junctions and electrical nodes.

See the Intel handover above for later results and remaining platform checks.
Use `python -m loudspeakerstudio` for the workspace and
`python -m loudspeakerstudio.dev_schematic` for connected examples.

## Phase 6.1 — Schematic Editor Foundation (completed and approved)

The owner approved version-local immutable layouts and [schema 2](../../development/project-format.md)
with schema 1 reading. Only the application session seeds new blank designs
with a grounded 2.83 V RMS source and an open positive terminal. The
[schematic view](../../development/architecture.md#schematic-geometry-and-rendering) shows
six vector symbols, labels, explicit junctions, routes and independent
Ground symbols sharing one reference. Selection, pan and zoom are transient.
Legacy projects show an unrouted inventory and retain the original circuit.
Save As preserves a separate copy for older applications.

The owner completed native visual and functional review and approved the
compact layout, source arrangement and navigation, including the final
upper and left boundaries. The 100% grid uses
15 logical pixels and 60 between terminals. New designs start with the
source at the upper left, its RMS value alone visible and Ground directly
attached to the negative terminal. Previous routed layouts are unchanged.
Both earlier schema 2 test archives retained byte-identical member contents
on resave. No migration or change to electrical topology was needed.

Pan and zoom now stop at the initial top and left edges, allowing extra
space for existing content outside the opening view. Limits belong to
the view only. Offscreen checks covered both themes at minimum window
size and 2× scaling, immediate drag reversal, diagonal scrolling, pinch
and wheel zoom, negative coordinates and workspace changes.

Run `python -m loudspeakerstudio.dev_schematic` and switch between Two-way
and Symbols for native inspection. Zoom out for the full sheets. Phase 6.2
adds placement and movement. Property editing and undo/redo remain pending.
Phase 6.3 added direct wiring without a Wire tool.

Full offscreen validation on macOS ARM64, Python 3.13.18, with warnings as
errors covered 1,232 cases (1,227 retained and five new). 1,224 passed,
eight existing extended-precision cases skipped and none failed. Ruff,
formatting, strict mypy, dependency and Git whitespace checks passed.
Two-way and three-way acoustic responses and system impedance survived
graphical round trips bit for bit. Empty and populated files written by
Phase 5.2 also opened without inserted components.

Offscreen review covered both themes, all rotations, the minimum window,
enlarged fonts, 2× scaling and synthetic two-way and three-way drawings.
Synthetic Qt tests covered pointer-anchored wheel and pinch zoom, middle
and Space drag, two-axis scrolling, gesture overlap and view preservation.
The owner later confirmed physical wheel zoom and middle-button dragging
on the Intel iMac. Qt may report ambiguous scroll events
as described in the [UI guidelines](../ui-design-guidelines.md#engineering-grids-and-plot-ranges).
Further platform validation remains outstanding.

## Phase 5.2 — Project File Management and UI Integration (completed and approved)

[Desktop file management](../product-requirements.md#phase-52-project-navigation-and-import-dialogs)
uses the existing schema 1 API. Startup and New Project open Drivers.
Open and Open Recent validate files and restore the active version in
Crossover. Save and Save As preserve the workspace and project name.
The session tracks the associated file, edits and reference confirmations.
Pending edits are completed before saving. New, Open, Open Recent, Close
and Quit protect unsaved changes. The ten most recent paths and the last
directory are local preferences. Compact acoustic and impedance import
dialogs adapt to batch size and advanced parsing settings.

On macOS ARM64 with Python 3.13.18, the full offscreen suite with warnings
as errors covered 1,186 cases (1,156 retained and 30 new). 1,178 passed
and eight existing extended-precision cases were skipped. Ruff lint and
formatting, strict mypy, dependency and Git whitespace checks passed.
Synthetic two-way and three-way projects reproduced acoustic totals and
system impedance bit for bit. A relocated project retained FRD and ZMA
bytes and the relative sum after removal of its source files.

Offscreen checks included both themes, minimum window size, enlarged
fonts at 2× scaling and cancellation of application quit. The owner approved
the native visual and functional review, including the macOS save confirmation.
The Python icon at development startup is an accepted packaging limitation.
File operations run synchronously. Phase 5.2 validation on Intel macOS,
Windows and Linux remains outstanding.

## Phase 5.1 — Project Persistence Foundation (completed and reviewed)

The [native file API](../../development/project-format.md) saves and restores self-contained
`.lss` snapshots using schema 1. It preserves graph identities, shared
measurements, embedded source files, exact binary64 arrays, incomplete
edits, versions and reference state. Pass the corresponding simulation
workspace to save declarations and applicable confirmations. The writer
reopens and validates its temporary file before replacement.

Full offscreen validation on macOS ARM64, Python 3.13.18, with warnings
as errors collected 1,156 cases (1,084 existing and 72 new). 1,148 passed
and eight existing extended-precision cases were skipped. Ruff lint and
formatting, strict mypy, dependency and Git whitespace checks passed.
An independent round-trip check relocated synthetic two-way and three-way
projects with level, delay and polarity edits. Frequency grids, individual
responses, totals and system impedance matched bit for bit in both versions
at 0°, 15° and 30° horizontally. Tests included detached source files,
invalid archives, stale confirmations and failed replacement. No new
Intel, Windows or Linux validation.

Local medians over seven runs after one warm-up, including temporary-file
verification and file sync on save. Each synthetic driver had 37 horizontal
and 19 vertical responses plus one impedance measurement, each with
2,048 samples, phase and embedded text. Each project had three versions.
Load excludes subsequent simulation.

| Network | File bytes | Save | Load |
| --- | ---: | ---: | ---: |
| Two-way | 15,641,565 | 55.94 ms | 16.69 ms |
| Three-way | 23,462,227 | 78.70 ms | 24.92 ms |

## Phases 4.3 and 4.3.1 — completed and approved

The owner approved the combined native visual and functional review,
including the final diagram refinements and removal of the Advanced
acoustic settings button and dialog. The separate import settings remain
available.

[Simulation results workspace](../../user-guide/simulation-workspace.md) connects the active
project snapshot to interactive SPL and system impedance plots. Ordinary
FRD and ZMA recordings with phase need no individual configuration. One
project confirmation covers compatible excitation, level, timing and the
shortest-arc assumption for unspecified phase formats. It follows unchanged
recordings across versions and directions. New or changed recordings need
fresh confirmation. Relative design preserves imported levels and applies
the electrical ratio. Manual calibration, voltage and phase representation
controls are deferred. The scientific API retains recording declarations
and known metadata. The import dialog retains advanced parsing and column
settings. Crossover → References handles the explicit phase assumption.
Phase 5.2 saves applicable confirmations. The SPL header selects measured
direction and visible curves. Show Min/Max is a persistent global preference. Automatic fitting has been removed.

Phase 4.3.1 links cursor frequency within each workspace. The floating
readout uses a consistent format for original and interpolated values.
Global impedance extrema appear directly in the plot, including labels for off-screen values. Both tools
are independent of layout, session edits and simulation. In very small
plots the cursor takes priority over static labels. See the
[inspection rules](../../user-guide/simulation-workspace.md#inspecting-a-curve).

Use `python -m loudspeakerstudio.dev_crossover` in the project environment
for the isolated two-way development circuit. No measurements are bundled.
The normal application still starts empty.

Extrema annotations stay in the plot, including Outside view labels.
When space runs out, hovering over Ω provides the values. See the current
[regional formatting rules](../ui-design-guidelines.md#diagram-inspection).
Interpolation retains its internal flag
without a visible prefix.

Full combined offscreen validation on macOS ARM64 with Python 3.13.18
and warnings as errors collected 1,084 cases. All 1,081 previous cases
remain, with manual declaration coverage moved to the model. Three new
import-to-References cases cover cancellation, relative simulation and
rejection of missing or ambiguous phase. 1,076 passed, eight
platform-dependent extended-precision cases skipped and none failed.
Dependency consistency, Ruff lint and formatting, strict mypy and Git
whitespace checks passed. The application calculation imports without Qt.
Offscreen checks covered both workspaces and themes, 820 × 600 and
normal sizes, 150% scaling, simultaneous cursor and extrema, and clipped
extrema. Earlier placement checks also covered larger fonts. Automated
GUI validation ran offscreen. The owner performed the native review.

The final review reused the unchanged full test run. A separate Qt-free
comparison of the application results for synthetic two-way and three-way
networks checked individual complex responses, their coherent sum and
input impedance against analytical voltage dividers and parallel branches.
All six combinations of network and horizontal direction (0°, 15°, 30°)
agreed across 958 frequencies. Maximum absolute impedance error was below
4 × 10⁻¹³ Ω.

Before the project confirmation simplification, median times in ms for one direction at 958 frequencies with synthetic loads,
phase display off, 1,200 × 780 offscreen, 30 level changes after five warmups.

| Network | Application calculation | Plot update | Event processing and diagram capture | End to end |
| --- | ---: | ---: | ---: | ---: |
| Two-way | 6.60 | 5.94 | 8.48 | 21.01 |
| Three-way | 10.76 | 7.19 | 9.10 | 27.12 |

Calculation includes grid, impedance interpolation, solve and acoustic results.
Plot update uses the current result. Capture includes the entire six-panel
widget and is not a native frame-time measurement. Medians are independent.

### Phase 4.4 — deferred real-world validation

Follow the [comparison plan](../../user-guide/simulation-workspace.md#phase-44--deferred-validation).
Use identical files and configurations in LoudspeakerStudio and VituixCAD.
Investigate differences in references, interpolation and settings. Compare
with measured finished loudspeakers where possible. Private measurements
require explicit approval before publication. This work has not started.

## Phase 4.2 — completed and reviewed

[Coherent acoustic summation](../../science/acoustic-summation.md) combines all required
driver components at one exact plane and angle. Missing contributions block
the total. Absolute and relative scales cannot be mixed. Explicit declarations
distinguish known and assumed references. Unknown excitation requires separate
confirmation. Repeated project driver assignments require confirmation of
distinct radiators. No angular integration or UI changes in Phase 4.2.

Full offscreen validation on macOS 15.3.2 ARM64 with Python 3.13.18 with
warnings as errors collected 1,043 cases (1,022 existing and 21 new).
1,035 passed and eight platform-dependent extended-precision cases were skipped.
Dependency consistency, Ruff lint and formatting and strict mypy passed.
A separate process calculated both networks without Qt. The source path check
agreed with independent path enumeration for 1,024 five-node configurations.

Synthetic two-way and three-way filters were compared with independent complex
voltage dividers and analytical acoustic sums. On 958 frequencies and three
horizontal directions, median time per calculation over seven sets of ten
runs was 1.06 / 2.45 ms for individual responses and sums from a solved
electrical response, or 6.92 / 12.02 ms including grid, load interpolation
and electrical solution. Fixture construction was excluded. Validation with
real driver measurements remains outstanding. The caller must verify the
physical basis of all compatibility declarations.

Final review confirmed the unchanged 1,043-case suite. Independent synthetic
two-way and three-way examples included woofer impedance compensation, a
tweeter notch, signed delays, gain and inverted tweeter polarity. At 0.5,
4 and 12 V RMS across three angles, individual curves, input impedance,
total level and phase agreed with analytical references. The largest
absolute complex pressure error across 17,244 total samples was below
1 × 10⁻¹² Pa. Two project drivers sharing one definition retained separate
identities and gains without requiring duplicate-assignment confirmation.

For integration, retain the electrical response for system impedance and its
validity mask. The directional result carries individual curves, references,
diagnostics and the optional total. Acoustic phase validity is given by finite
phase samples. Only complete absolute results may be labeled as system SPL.

## Phase 4.1 — completed and reviewed

[Individual acoustic responses](../../science/acoustic-response.md) use the solved circuit,
project driver and explicit version. Project-wide gain and time offset and
version-specific polarity apply once per recording. Absolute pressure requires
explicit calibration and measurement voltage. Otherwise results are relative.
Unknown phase remains unknown. No distance correction, angular synthesis,
summation or UI integration was included in Phase 4.1.

On macOS 15.3.2 ARM64 with Python 3.13.18, the full offscreen suite with
warnings as errors collected 1,022 tests (1,000 existing and 22 new).
1,014 passed and eight existing extended-precision cases were skipped.
Dependency consistency, Ruff lint and formatting, and strict mypy passed.
A separate process calculated both networks without loading Qt.

Synthetic two-way and three-way tests compare against analytical voltage
dividers with complex loads and delayed acoustic responses on 958 points.
Using the fixtures in `tests/test_acoustic.py` with three horizontal angles
per driver, median time per calculation across seven sets of ten runs was
0.84 / 1.25 ms for acoustic processing alone and 6.70 / 10.81 ms including
grid generation, load interpolation, network solve and electrical response.
Fixture construction was excluded. Cross-recording reference checks follow in Phase 4.2.

Final review confirmed the unchanged 1,022-case suite. Independent
series/parallel calculations added shunt filters to the two-way and
three-way examples. Across 43,110 complex pressure comparisons at 0.25,
5.6 and 15 V RMS with a 2 V measurement reference, signed delays, gain
adjustments and inverted tweeter polarity, maximum relative error was
below 1.1 × 10⁻¹³. These checks used synthetic data only.

Relative amplitude and unknown timing are independent. Phase representation
does not establish timing compatibility. Coherent summation requires
explicitly compatible amplitude and timing references.

## Phase 3.4 — completed and reviewed

[Electrical response analysis](../../science/electrical-response.md) derives complex driver
voltage ratios, RMS terminal voltages, gain, phase and complete input
impedance from a single-source network result. The API preserves driver
component UUIDs and diagnostics. Zero input voltage prevents normalization.
Zero transfer yields −∞ dB and undefined phase. A solved zero current
gives infinite impedance magnitude with invalid complex value and phase.
Multiple sources remain supported by the solver alone.

On macOS 15.3.2 ARM64 with Python 3.13.18, the full offscreen suite with
warnings as errors collected 1,000 tests (973 existing and 27 new).
992 passed and eight existing extended-precision cases were skipped.
Dependency consistency, Ruff lint and formatting, and mypy passed.
An isolated Python process ran the calculation without Qt. Independent
series/parallel references verified both benchmark circuits on all 958
frequencies. Median complete runtime was 6.12 ms (two-way) and 10.69 ms
(three-way). No new results for other platforms or native GUI execution.

The final review confirmed the unchanged 1,000-case suite. Additional
two-way and three-way examples combined woofer impedance compensation
with a tweeter notch. Driver ratios, terminal voltages, input current
and impedance agreed with independent series/parallel calculations at
0.2, 2.83 and 15 V RMS across all 958 frequencies.

Validation with explicitly supplied real driver measurements remains
pending. The examples use synthetic data. No acoustic processing or
desktop integration was added in Phase 3.4.

## Phase 3.3 — completed and reviewed

The Qt-independent [electrical network solver](../../science/network-solver.md) uses
modified nodal analysis on the existing circuit and an explicit grid.
Callers supply resolved complex driver loads by component UUID. Results
include immutable RMS node and branch voltages, branch and source currents,
and series resistance assumptions.

The [product scope](../product-requirements.md#simulation-and-scientific-accuracy)
prioritizes interactive passive loudspeaker crossover analysis. Preserve
extreme cases as regression checks. Explicit rejection is acceptable
when reliable results cannot be established.

- A global voltage tolerance masked a 1 A KCL error in a 1 V divider with
  10⁻²⁰ Ω and 1 Ω in series. Independent blocks sharing only ground now
  have separate solves and checks. With or without the unloaded 10¹⁵ V
  source the unrepresentable voltage drop triggers `current_balance`.
  The same diagnostic now covers both non-ground attachment points of
  the unloaded source. The smallest active source magnitude caps the
  rounding allowance within a block.
- Ordinary stamp accumulation lost a 1 S contribution in 16 of 24 orders.
  Compensated Cartesian sums, bounded reciprocal checks and local branch
  validation now give −1 A for all 24 permutations of the 1 V parallel
  network with 2⁻⁶⁰ Ω, 1 Ω and −2⁻⁶⁰ Ω. See the [reliability policy](../../science/network-solver.md#reliability-policy).

On macOS 15.3.2 ARM64 with Python 3.13.18, the full offscreen suite with
warnings as errors collected 973 tests (967 existing and six new). 965
passed and eight existing extended-precision cases were skipped. Dependency
consistency, Ruff lint and formatting, and mypy passed. Additional checks
covered a three-way filter with synthetic complex loads, an unfinished
midrange branch, two notch circuits, a high-Q resonance and an RC Zobel.
Median times for 958 points were 5.46 ms for the two-way and 7.60 ms
for the bridged three-load network.
No Intel, Windows, Linux or native GUI validation for this phase.

The final application review confirmed the unchanged 973-case suite.
An additional Qt-free check used a two-way crossover with a shunt notch
and synthetic complex driver samples on two different frequency grids.
At 0.1, 2.83 and 20 V RMS with 37° excitation, source current, woofer
current and tweeter voltage agreed with independent series/parallel
calculations across all 958 frequencies. The input samples stayed intact.
This check used synthetic data and did not verify physical driver measurements.

The dense solver can reject extreme but solvable networks. Precision lost
in float64 node potentials cannot be restored by subtracting them.
Project-level measurement selection, desktop wiring, transfer functions
and acoustic calculations were outside Phase 3.3.

## Phase 3.2 — completed and reviewed

The [simulation API](../../development/architecture.md#simulation-frequency-grid-and-impedance-interpolation)
generates logarithmic grids (20 Hz to 20 kHz, 96 intervals per octave by
default), reports limiting measurements and requires explicit acceptance
of reduced coverage. Electrical impedance interpolation uses real and
imaginary parts over log frequency. It rejects missing phase and extrapolation.
Analytical components are evaluated directly. A finer grid cannot recover
missing detail. An interpolated zero does not establish a physical short.

On macOS ARM64 with Python 3.13.18, the offscreen suite with warnings as
errors collected 877 tests (803 prior to Phase 3.2, 55 initial additions
and 19 cancellation review cases). 869 passed and eight
existing extended-precision cases were skipped. Dependency consistency,
Ruff lint and formatting, and mypy passed. An isolated process ran the
documented example without loading Qt. No new native GUI or other-platform
results. Display smoothing remains a future requirement.

The [cancellation correction](../../development/architecture.md#cancellation-and-precision)
recomputes sensitive components from the stored inputs with bounded
precision and exact rational checks. Both 200 Hz review cases now return
their exact results (0.5 Ω and 0 Ω). All 1,000 additional comparisons
against 140-digit base-10 logarithm references agreed after float64
rounding. Ordinary interpolation showed no slowdown in local timing
checks at 958 and 10,000 targets. Frequent severe cancellation costs
more. Unresolved rounding and underflow to zero raise explicit errors.

The final review reproduced both corrected results and verified 180
exact rational references across 30 interior positions, including zero
and adjacent signed residuals on both axes. With rational recognition
deliberately disabled for one exact zero, the fallback reported unresolved
cancellation after 64, 128 and 256 digits. The implementation and tests
were unchanged since the full run. Collection confirmed all 877 cases.

## Approved phases

The owner approved the native visual and functional review of both phases.

- **Phase 2.5.1** refined navigation, driver rows, classification, import
  diagnostics, curve counts, Show All and native Qt compatibility.
- **Phase 2.6** standardized dropdown placement and added independent Drivers
  [diagram controls](../../user-guide/measurement-import.md#diagram-controls), measured phase,
  fitting and reset. Crossover diagrams remain unchanged.

## Phase 3.1 — completed and reviewed

The Qt-independent [impedance API](../../development/architecture.md#complex-impedance-foundations)
evaluates nominal R, L and C components and converts measured magnitude
and phase on the original frequency grid. Missing DCR or ESR contributes
0 Ω with an optional structured assumption diagnostic. Explicit zero and
unspecified values remain distinct. Missing measured phase is an error.
The final scientific review checked the RMS and positive-exponent phasor
convention, reactance signs, units, numerical limits and measurement fidelity.
Independent checks covered 2,000 component cases and 2,000 scalar phasors.
No grid alignment, network solver or desktop integration is included.

On macOS ARM64 with Python 3.13.18, the full offscreen suite with warnings
as errors collected 803 tests (767 existing and 36 new), passed 795 and
skipped eight existing extended-precision cases. No failures. Dependency
consistency, Ruff lint and formatting, and mypy passed. An isolated Python
process exercised both calculations without loading Qt. The final targeted
review passed all 44 impedance and package tests. No new native GUI
or other-platform results for this numerical phase.

## Pending items

- [Fractional-octave smoothing](../product-requirements.md#display-smoothing)
  remains a display-only requirement. Keep measurements and calculations
  unsmoothed.
- [Bass-reflex port end corrections](../product-requirements.md#bass-reflex-port-end-corrections)
  are approved for future enclosure simulation. Both tuning directions
  and three correction modes are required. Model selection, UI design
  and essential validation against real enclosures belong to that phase.
- Revisit optional classification-specific icons with the owner during
  personal driver library development. No design decision has been made.

- Check physical wheel and trackpad behavior on both measurement diagrams
  across devices. The legacy Shift + wheel combination was not separately
  verified on the iMac. The current upper-limit gesture uses Cmd/Ctrl.
- Previously observed sporadic native Qt focus failures remain unresolved.
  See the Phase 2.5.1 and 2.6 validation notes below.

## Phase 2.6 validation

On macOS 15.3.2 ARM64, Python 3.13.18 and PySide6 6.12.1, the full
offscreen suite with warnings as errors collected 767 tests, passed 759
and skipped the same eight extended-precision cases described below.
All 18 targeted native Qt checks passed. Dependency consistency, Ruff lint,
formatting and mypy passed. Native 2× captures covered dark and light
themes, phase overlays, menus and axis settings, including an 820 × 600
window with a larger font.

The native focus failures below did not recur in targeted testing.
Native dropdown confirmation and cancellation restored focus. Offscreen
popup dismissal can leave no active window even with the correct local
focus. The historical intermittent native finding remains unexplained.

Qt-injected wheel and secondary-click events cover direction, Shift, fine
deltas, duplicate suppression, momentum and menus. Automated checks
do not establish physical-device behavior or mixed-DPI screen handling.
See [input limitations](../../development/architecture.md#interactive-diagram-state).
No new platform results for Intel, Windows or Linux.

## Limits and open decisions

- Driver library
  integration, its schema, storage details and user interface remain open.
- Drivers plots show original
  measurements with adjustable views and no project corrections. Import validation
  cannot establish compatible measurement references or angular coverage.
- Circuit assignments identify the required measurements.
  Zero driver impedance currently prevents solving. Distance correction and
  derived metrics remain open. Reference evidence requires caller input.
  See [product requirements](../product-requirements.md) for the approved
  symmetry policy and remaining editor, diagram and smoothing decisions.

## Phase 2.5.1 local validation

On macOS 15.3.2 ARM64 with Python 3.13.18 and PySide6 6.12.1, both native
and offscreen `python -m pytest -W error` runs collected 758 tests each.
Each run passed 750 with 8 skipped and 0 failed. The eight existing skips
require extended precision or exponent range unavailable with this platform's
`longdouble`. All three native regressions below passed. An intermediate
GUI run also saw intermittent focus failures during editing, Tab traversal
and About link activation. They did not recur in isolated checks or the
final full run. Their cause remains unconfirmed.

Dependency consistency, Ruff lint and formatting, and mypy passed. Native
2× window captures covered both themes, a populated list, narrow layout,
large fonts and import errors. Other platforms have no new results here.

## Historical local validation

Each computer uses its own clone, local `.venv` and authenticated GitHub
access. The records below do not establish results for a specific commit.

- **iMac, macOS Intel x86_64, Python 3.13.3.** The README documents initial
  environment verification on macOS 15.5 and local offscreen Qt testing.
  See the Phase 6.3 handover above for later Intel results.
- **MacBook Air, macOS Apple Silicon ARM64, Python 3.13.18, PySide6 6.12.1.**
  The owner reported successful application startup and `pip check`.

| MacBook Air test run | Collected | Passed | Skipped | Failed |
| --- | ---: | ---: | ---: | ---: |
| `QT_QPA_PLATFORM=offscreen python -m pytest -W error` | 755 | 747 | 8 | 0 |
| Native Qt | 755 | 744 | 8 | 3 |

All three historical native failures in [test_driver_workspace.py](../../../tests/test_driver_workspace.py)
were reproduced on ARM64. Phase 2.5.1 addresses the following Qt behavior.

- `test_keyboard_at_minimum_size` — native Tab traversal skipped the Notes
  button. Explicit forward and reverse traversal includes Notes and the
  non-editable classification selector.
- `test_classification_popup_cancel_and_explicit_choice` — native menu
  flashing delayed popup closure. The selector disables flashing locally.
- `test_tab_bar_background_and_active_indicator` — the native document tab
  base covered the themed background. The tab bar omits that base.

Windows and Linux are configured CI targets. No remote CI results are
confirmed here.
