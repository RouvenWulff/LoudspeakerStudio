# LoudspeakerStudio – Agent Instructions

## 1. Project Vision

LoudspeakerStudio is an open-source, cross-platform desktop application for professional loudspeaker design, simulation and optimization.

It is a personal passion project developed through AI-assisted development (vibe coding).

VituixCAD, BoxSim and XOver serve as functional references, but LoudspeakerStudio should develop its own identity, architecture and user experience.

Prioritize scientific accuracy, reliability, usability, maintainability and performance over rapid feature development.

## 2. Technology Stack

- Python
- PySide6 / Qt 6
- NumPy
- SciPy
- PyQtGraph
- SQLite
- pytest
- Git and GitHub
- GitHub Actions

Use pyproject.toml for project configuration and dependency management.

Use an isolated virtual environment (.venv).

Do not introduce alternative frameworks, programming languages or major dependencies without prior approval.

Rust or other compiled languages may be considered later for demonstrated performance bottlenecks.

## 3. Architecture

- Strictly separate the simulation engine from the graphical user interface.
- The simulation engine must operate independently of Qt.
- Keep numerical algorithms independent of application state and UI components.
- Separate simulation, data models, persistence, visualization and application logic.
- Prefer small, focused and independently testable modules.
- Avoid unnecessary abstractions and premature complexity.
- Design for future extensibility without implementing speculative features.

## 4. Cross-Platform Compatibility

LoudspeakerStudio must support:

- macOS (Intel and Apple Silicon)
- Windows
- Linux

Develop platform-independent code from the beginning.

Use pathlib for filesystem operations.

Avoid hardcoded absolute paths and operating-system-specific assumptions.

Clearly isolate platform-specific functionality when unavoidable.

Do not claim compatibility with a platform unless it has been tested.

When a configured Windows guest is available, read the ignored
`.vscode/LOCAL.md` and use the isolated Windows tasks for native checks.
Keep guest paths, user settings and build outputs local. Never run installer
replacement or removal tests on a personal installation.

## 5. Scientific and Mathematical Accuracy

Scientific correctness is a mandatory requirement.

Prioritize accuracy, reliability and interactive performance for passive
loudspeaker crossovers with freely connected RLC components and measured
complex driver impedances. Focus validation on realistic multi-way filters,
notches, impedance compensation, high-Q resonances and incomplete edits.
Preserve all extreme regression cases. When a reliable result cannot be
established, reject the calculation explicitly. Keep solutions proportionate
to loudspeaker engineering needs. General-purpose SPICE functionality,
arbitrary-precision circuit solving and universal topology support are out
of scope.

- Never invent physical equations, coefficients, constants or reference values.
- Use established electroacoustic models and reliable scientific sources.
- Clearly document equations, sources, assumptions and limitations.
- Use SI units internally unless a documented numerical requirement dictates otherwise.
- Perform explicit unit conversions at application boundaries.
- Clearly distinguish peak, peak-to-peak and RMS values.
- Handle complex numbers, phase conventions and logarithmic quantities consistently.
- Validate numerical stability and physical plausibility.
- Never silently replace missing physical models with approximations.
- Clearly identify approximations and their limitations.

When a physical model or scientific assumption is uncertain, consult the maintainer before implementing it.

Never present placeholder simulation results as physically accurate calculations.

## 6. Performance

- Prefer vectorized NumPy and SciPy operations.
- Avoid unnecessary Python loops in computationally intensive algorithms.
- Keep the graphical user interface responsive during simulations.
- Use background workers for computationally expensive operations.
- Cache intermediate results when appropriate.
- Measure performance before attempting optimization.
- Introduce compiled extensions only when justified by profiling.
- Never sacrifice numerical accuracy for performance without explicit approval.

## 7. Testing and Validation

Use pytest for automated testing.

- Write tests for every significant simulation algorithm.
- Include analytical reference cases, boundary conditions and invalid inputs.
- Validate simulation results against established equations, published reference data and trusted simulation tools where available.
- Use independently derived expected values.
- Define numerical tolerances explicitly.
- Add regression tests when fixing defects.
- Never fabricate test results.
- Never weaken or remove tests merely to make an implementation pass.
- Clearly distinguish verified functionality from unverified functionality.

### Reproducible validation

- Before every GUI test, benchmark, helper and Python child, enforce
  [disposable storage](docs/development/test-isolation.md). Fail before
  writes if source, identity, INI, home, temporary, SQLite, library,
  recovery, diagnostics or project destinations cannot be verified.
  Explicitly cover isolated interpreters. Never let personal settings
  change even temporarily.

- Verify the loaded source path in each test process, including isolated
  Python starts with `-I` and `-IB`. Use the editable installation for
  that worktree. Avoid forcing `src` ahead of installed package metadata.
- Use explicit temporary INI settings and temporary library, recovery
  and project locations for application probes. On macOS a different
  HOME alone cannot isolate native preferences.
  External pytest modules using project window helpers must require
  the local_ui_preferences fixture explicitly and load tests/conftest.py.
  A helper import alone does not install its autouse fixture. Compare
  the preferences digest before and after the first external probe.
- Separate unchanged references, justified numerical corrections and
  diagnostic-only changes before scientific integration. Record old,
  new and independent results, units, tolerances and remaining limits.
  Never rebaseline a failure without explaining its cause.
- For a requested combined final validation, run the complete suite on
  one stable integrated source and test tree. Preserve focused evidence
  separately from that result.

- For interactive optimizations, keep the same input sequence, sample
  grids and displays on both sides. Count delivered edits separately from
  rendered frames. Check the final result against a fresh computation.
  Run timing, coverage and memory instrumentation separately. See the
  [interactive checks](docs/development/interactive-performance.md).

### Risk-based validation

- For routine work, run new and directly affected tests plus neighboring
  regressions. Check Ruff lint and formatting for code changes, strict
  mypy where applicable, the Git diff and whitespace, and relevant
  documentation and links. Add checks in proportion to the actual risk.
- Run the complete automated suite before committing an approved package,
  for substantial architectural, cross-cutting or scientific changes,
  and when targeted failures suggest a wider regression. Reuse verified
  results when the relevant implementation, tests, configuration and
  execution environment are unchanged. Documentation-only edits normally
  leave application test results valid.
- Preserve scientific tests and tolerances. Run relevant analytical
  references, private data regressions and full scientific comparisons
  when calculations, preparation, solver behavior, scientific ownership
  or correctness are affected. Skip routine private C5 runs for unrelated
  presentation changes. Report failures and how they were addressed.
- Use focused measurements where sufficient. Reserve extensive benchmarks,
  stress tests and memory investigations for explicit optimization work,
  performance-critical changes, material changes to resource ownership
  or background work, suspected regressions and major milestones or
  releases. Keep benchmarks and full test suites separate.
- Target affected components at high DPI. Run comprehensive HiDPI and
  documentation checks at relevant milestones. Check dependency consistency
  after dependency or environment changes and before releases.
- Protect substantial uncommitted work before significant modifications.
  An adequate recoverable Git checkpoint usually suffices. Verify external
  research archives when changed or at relevant backup and release
  milestones. Preserve existing tests, archives and backups.
- Keep reports concise and distinguish new checks, reused results,
  findings and remaining limitations.

Use Qt Offscreen for routine automated UI workflows. Run visible native
tests only when a specific risk requires the real operating system or
display, such as native file pickers, focus, window ownership, packaging
or platform rendering. State the reason, minimize visible interactions
and use isolated settings and data. Avoid repeating equivalent offscreen
cases on screen. Preserve required release gates, scientific validation
and functional regression coverage. Create screen recordings, GIFs or
videos only on explicit request for the current task. See the
[UI test strategy](docs/development/setup.md#ui-test-strategy).

The maintainer performs visual acceptance in the native application.
Record the reported scope and platform separately from automated results.
Continue functional, scientific and UI regression tests, relevant HiDPI
checks, geometry and layout assertions, targeted rendering and pixel
comparisons, and appropriate performance and resource measurements.
Avoid routine before-and-after galleries, large screenshot archives and
bulk manual inspection. Generate HTML review galleries only on explicit
request. Use targeted temporary screenshots for specific rendering defects
or visual behavior that cannot otherwise be verified.

## 8. Code Quality

- Follow PEP 8 conventions.
- Use descriptive names and type annotations.
- Prefer readable and maintainable code over clever solutions.
- Document public interfaces and non-obvious algorithms.
- Avoid unnecessary code duplication.
- Handle errors explicitly.
- Validate external and user-provided data.
- Do not silently suppress exceptions.
- Remove obsolete code when replacing functionality.
- Keep changes focused on the requested task.

## 9. User Interface and User Experience

LoudspeakerStudio should provide a modern, professional desktop user experience.

- Support high-DPI displays.
- Maintain consistent typography, spacing, colors and terminology.
- Support light and dark themes.
- Prioritize usability for complex engineering workflows.
- Provide responsive and interactive diagrams.
- Clearly label physical quantities and units.
- Use accessible colors and controls.
- Avoid unnecessary visual complexity.
- Keep presentation logic separate from simulation logic.

Do not copy the visual design, branding or proprietary assets of existing applications.

Major UI and workflow decisions require approval from the maintainer.

Follow the [native UI consistency rules](docs/internal/ui-design-guidelines.md#native-workspace-review).
Before adding a workspace, compare the nearest production views. Reuse
native controls, theme tokens, typography, diagrams and interaction
patterns. Use live variants for Simulation comparisons. Cabinet Designer
and Resonances share a single active cabinet and chamber. Keep Crossover
references independent of any future acoustic construction target.
Use the shared absolute SPL scale (60–110 dB, 5 dB step) for defaults and
reset. Keep manual scales stable, normalized plots separate and cutoff
labels in frequency order. Keep resonance display controls in the plot.
Avoid permanent technical footers under charts. Keep units, legends and
meaningful markers on the chart. Route model context to headers, tooltips
or documentation and show actionable warnings when limits apply.
Check single-system quantity colours, comparisons and
theme inheritance when recreating charts. Keep one main window. Label model limits at the point of use.
Check actual rendering in both themes at compact and large sizes and
HiDPI. Compare with adjacent workspaces and correct inconsistencies before
handover. Record automated checks separately from native visual review
and leave final visual acceptance to the maintainer.

## 10. Documentation and Language

- Source code, code comments and technical documentation must be written in English.
- The application interface should initially be in English.
- Design the application so that additional languages can be supported later.
- Explain implementation decisions, questions and results to the maintainer in German.
- Assume the maintainer has no formal software development background.
- Explain technical concepts clearly without unnecessary jargon.
- Keep documentation consistent with the actual implementation.
- Do not advertise functionality that has not been implemented.

## 11. Open Source and Licensing

LoudspeakerStudio is licensed under GNU GPL v3.0.

- Use dependencies compatible with the project's license.
- Verify dependency licenses before introducing them.
- Respect third-party copyright and attribution requirements.
- Never copy proprietary source code.
- Do not incorporate third-party measurement databases, driver specifications or assets without verifying their usage rights.
- Obtain approval before introducing dependencies with unclear licensing terms.

## 12. Security and Privacy

LoudspeakerStudio is an offline-first desktop application.

- Do not introduce mandatory cloud services.
- Do not introduce telemetry or analytics without explicit approval.
- Never commit credentials, API keys, access tokens or private keys.
- Do not access unrelated files or directories.
- Do not modify system-wide settings without approval.
- Do not install system-wide dependencies without approval.
- Treat imported files and external data as untrusted input.
- Do not execute code embedded in imported project or measurement files.

## 13. Git Workflow

- Inspect the repository state before making changes.
- Preserve existing user changes.
- Keep changes small, coherent and reviewable.
- Never perform destructive Git operations without explicit approval.
- Always run relevant local validation checks before requesting commit approval.
- Never create commits, push changes or publish releases without explicit user authorization.
- After a successful authorized push, report the commit hash, push status and local validation results.
- Let GitHub Actions workflows run independently of the Codex session. Do not wait for, poll or monitor them unless the user explicitly requests it.
- Report remote CI checks as successful only after verifying their results. Report any known CI failures encountered.
- Do not modify repository visibility or GitHub settings without approval.
- Suggest a meaningful commit message after completing each development task.
- Keep generated files, virtual environments and temporary files out of version control.

### Release validation

Use the [hybrid release procedure](docs/development/hybrid-release.md)
on `develop`. Preserve all scientific, technical, licensing,
native and installation gates. Use a single native Apple Silicon allocation
for tests and packaging. Run Intel and Windows workloads in isolated
environments on the host and guest. Do not duplicate the old push matrix
or launch the historical release workflow for a hybrid candidate.
Review every failed attempt. Reuse only exact, verified evidence. Keep
the pull-request matrix. Never reclassify product failures as capacity.
Do not enable real promotion until the hybrid evidence and publication
adapter have been accepted. The offline simulation cannot grant approval.
Never publish without explicit authorization and native acceptance.

Follow the [local distribution procedure](docs/development/local-distribution.md)
in the sibling `LoudspeakerStudio-Distribution` directory. Deliver a verified
platform acceptance package as soon as its own checks pass. Leave unrelated
platform jobs running independently. Require every mandatory local and hosted
check on the exact revision before publication.

Keep active acceptance paths stable. Use the local indexer to record build
identity and update `00 - Latest Build` only after successful verification.
Keep every release with its verified source archive where available, the
two latest successful internal builds and all necessary evidence. Inventory
older candidates before quarantine. Preserve unique sources, user files and
verification records. Permanent cleanup requires separate explicit approval.

### Multi-computer sessions and handover

- On `feature/86a-driver-based-simulation`, read the
  [acceptance checklist](docs/internal/acceptance-86a.md) with the handover.
  Use the checked-out workspace and a local Python 3.13 environment.
  Keep private examples and personal libraries out of tests. Start with
  generated example 27. Await explicit direction before phase 8.6-B.

- Start each session by reading the [session handover](docs/internal/handover.md)
  and [current status](docs/internal/development-status.md)
  and checking `git status --short --branch` before editing files.
- Use `develop` for new work. Confirm the repository, upstream and branch
  explicitly because a default clone opens `main`. On clean `develop` tracking
  `origin/develop` run `git pull --ff-only origin develop` before editing.
  Re-read updated instructions. Do not edit or pull the release branch
  during development setup. Never pull a different branch into a worktree.
- Keep one persistent development checkout per active machine. Follow the
  [workspace and recovery rules](docs/development/workspace.md) for private
  research, temporary worktrees, reproducibility and closeout. Keep unique
  data and release evidence independent of GitHub. Verify recovery before
  removal and require explicit authorization for permanent cleanup.
- At milestones and before changing machines, document the verified SHA,
  local delta, outstanding validation and recovery point. Propose a reviewed
  commit and synchronization. Only commit and push when explicitly authorized.
  Review inactive branches, worktrees, environments and builds monthly.
- With local changes, skip the pull and report the unsynchronized state.
  Never discard, overwrite or silently stash local changes. Stop and report
  unexpected divergence or merge conflicts.
- Keep each clone's virtual environment and machine-specific settings local.
  Skip historical reviews and full validation solely for session setup unless
  requested or necessary. All task-specific checks and approval rules still apply.
- At significant milestones update [status](docs/internal/development-status.md),
  [handover](docs/internal/handover.md), relevant [decisions](docs/internal/project-context.md)
  and [backlog](docs/internal/backlog.md). Reconcile the [roadmap](docs/internal/roadmap.md)
  when priorities change. For routine work update only affected documents.
  Include necessary updates in the same approved development commit.
  Keep historical records separate from public guides. All tracked files,
  including `docs/internal/`, are public.

## 14. AI Development Workflow

Before implementing a significant task:

1. Understand the requirement.
2. Inspect the existing architecture and implementation.
3. Identify relevant assumptions, dependencies and risks.
4. Present a concise implementation plan.
5. Obtain approval for major architectural decisions.
6. Implement the requested functionality.
7. Run relevant tests and validation.
8. Summarize the changes and remaining limitations.

Do not implement unrelated features or perform unnecessary refactoring.

If a requirement is ambiguous and the decision has significant consequences, ask the maintainer before proceeding.

Never claim that code works unless it has been tested.

At the end of each implementation task, report in German:

- What was implemented
- Which files were created or modified
- Which tests were executed
- Test results
- Known limitations or unresolved issues
- A suggested Git commit message

## 15. Definition of Done

A development task is considered complete when:

- The agreed requirements are implemented.
- The architecture remains consistent.
- Relevant tests pass.
- Scientific assumptions are documented.
- Known limitations are disclosed.
- Documentation is updated where necessary.
- No unrelated modifications have been introduced.
- The implementation is ready for review by the maintainer.
