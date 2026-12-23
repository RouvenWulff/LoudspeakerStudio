# Phase 8.3.2-E maintenance

This is an internal technical branch based on the published Windows Alpha 7
(d64a82c48b8ab7ac666ea0b01a2da078495f693f). It carries no authorization
to publish. The product version, scientific equations, project format and
released files stay unchanged.

## Startup

The shared property grid showed unparented labels and line edits before
the layout adopted them. Constructing Drivers and Enclosure caused 81
top-level Qt show events on each of three original Windows source starts
(54 labels, 27 editors). The corrected runs produced zero. In independent
8 ms native samples of the published binaries, extra Qt windows appeared
in five of six launches. Both launchers use the Windows GUI subsystem.
The defect reproduces without either launcher.

Measure in a fresh process with a dedicated database and settings file.
Record the parent clock immediately before launching Python, module imports,
application construction, MainWindow construction, show and first event
drain. Record toolbar transitions after processing events. Use the same
display and workload. These are engineering measurements, not guaranteed
latencies. No reboot or cache eviction was performed.

| Median to first event drain | Original | Updated |
| --- | ---: | ---: |
| Intel macOS, five runs | 4.46 s | 2.61 s |
| Windows 11 x64 VM, three runs | 12.93 s | 4.03 s |

The event logger adds overhead for each transient window. Do not compare
absolute source timings with frozen binaries. SciPy optimization loads at
the first computation requiring it. There is no deferred workspace build.
Use `tests/test_startup.py` to enforce ownership before showing controls.
Run `python -m tools.release.startup_probe EXE OUTPUT LABEL` on an isolated
interactive Windows desktop with no personal recovery state. The visible
test opens a blank project, exercises navigation and closes. Only use
`--baseline` to measure an uncorrected binary. The ready marker records
the first event-loop callback with the visible main window. Window sampling
can miss very short events. PrintWindow adds overhead.

The launcher embeds a build-time bitmap with the original letterforms,
a decorative response grid, version and native animated dots. It checks
the child after 500 ms, uses the pointer monitor's work area and per-monitor
DPI, and releases feedback on visible UI or process exit. Setup and smoke
probes do not request the splash. Check real hardware, mixed DPI, failure
and focus before any release. Visual acceptance belongs to the maintainer.

## Windows development

Use an isolated x64 Windows Python 3.13 environment with the pinned dev
and windows-build groups. Never share a venv or edit the host checkout
from Windows. On a configured Mac see the ignored `.vscode/LOCAL.md` and
the four development tasks. Keep guest paths, registered applications and
captures local. Use a disposable runner for installation and removal.
A private portable test cannot authorize public distribution.

## Release diagnosis and retry

Push CI 51361666015 and release 51361712723 ran in parallel. From the
14:54:28 UTC push the Windows job finished at 15:01:51. The package job
finished at 15:03:06. The two Windows partitions passed. Intel partition
one needed 1,299.98 seconds of tests on its successful third attempt.
The initial ARM crash occurred during pytest failure formatting. Test 591,
the light-theme wheel and properties case, is inferred from progress only.
The assertion and possible Qt lifetime issue remain unknown. Later ARM
attempts never received a runner. Capacity does not explain the first crash.
Verbose test names, short tracebacks and a 90-second stack dump retain
diagnostic information without retrying failures or changing assertions.

Under a one-off exception, manual transfers and verification of about
1.49 GB followed unsuccessful cross-platform validation. The public
prerelease appeared at 17:28:30 UTC, 154 minutes after push. That exception
expired. The normal workflow already assembles and promotes on GitHub.
Keep that route. Never download the full package to a workstation for
re-upload. Inspect failed jobs and rerun only failed jobs on the original
run. The validation client reports live state, fails closed on failure,
reports persistent queues after ten minutes and stops waiting after 35
minutes. CI runs independently. Resume validation once CI succeeds.
Existing partial drafts must match tag, target, notes and every uploaded
digest. Keep the same run and promote verified bytes. Never replace a
public release or create a competing draft.

The reviewed SHA-256 in `tools/release/inputs.json` pins a reusable source
base. Keep the full public companion per version. The cache is disposable.
The source builder checks provenance for 27 upstream archives, notices,
binary inventory and license hashes, and reads the project from Git blobs.
Normalized ZIP metadata makes reassembly reproducible for identical inputs.
Two local rehearsals from original verified Windows files produced the same
seven hashes in 34.5 and 28.8 seconds, including verification. The 3,780
manifest entries match the released source content. No publication or
network transfer is included in these numbers.

Review GPLv3 section 6(d), LGPLv3 section 4, the [distribution notices](../../tools/windows/THIRD-PARTY.md),
[Qt obligations](https://www.qt.io/development/open-source-lgpl-obligations),
[Qt for Python](https://doc.qt.io/qtforpython-6/licenses.html) and the
[PyInstaller exception](https://pyinstaller.org/en/stable/license.html).
Preserve compatible DLL replacement, rebuild instructions, notices and
accessible matching source including PDFium and embedded dependencies.
No new license interpretation or reliance on mutable upstream links.

Windows packages can be delivered for internal acceptance while macOS
runs. For a future independent Windows publication policy, require exact
revision, both complete Windows partitions including scientific and solver
tests, independent lint/types, native package, installation and source
checks. Classify capacity only with explicit GitHub evidence of no runner
allocation, across all attempts. Block any unexplained crash, test failure,
timeout, incomplete evidence or active job. Require separate review of
platform-specific failures. This is a proposal only. The existing six
successful partitions remain mandatory. A 10–15 minute target assumes
fast runners and hosted promotion. The measured Intel path exceeds it.
