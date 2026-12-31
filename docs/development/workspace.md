# Development workspace and recovery

## Start and synchronize

Keep one permanent development checkout per active machine. Before
creating another one, inspect the existing checkout and its worktrees.
For a new machine with no existing project directory, clone the full
history and tags from GitHub.

```sh
git clone --branch develop https://github.com/RouvenWulff/LoudspeakerStudio.git
cd LoudspeakerStudio
git status --short --branch
git worktree list
git rev-parse HEAD origin/develop
```

Compare the SHA with the latest authorized handover. Preserve any local
changes. Update clean `develop` by fast-forward only after checking the
upstream. Start substantial features on temporary `feature/…` branches.
Reserve `experimental/…` for work suitable for public review. Keep private
studies, original measurements, projects, credentials, library databases
and personal settings outside the repository, CI and public issue reports.

Keep `main` at the latest published revision. Never rewrite a release tag.
Review work on `develop` before proposing a release. CI on this development
line covers pull requests to `main` and explicit dispatch. A push to
`develop` supplies no CI evidence. Follow the [hybrid procedure](hybrid-release.md)
and all existing release gates. Resolve any requirement for a candidate
on `main` in a separately approved release plan. Do not advance `main`,
enable promotion or publish as a side effect of development.

## Local setup

Use native CPython 3.13 and the checkout-local `.venv`. On macOS run
`/bin/sh tools/setup_macos.sh` at the final path. Open
`LoudspeakerStudio.code-workspace` in VS Code, explicitly select
`.venv/bin/python` and use the macOS Development task. Check the import
location, architecture, Qt runtime and `pip check`. The Intel desktop
development baseline uses PySide6 6.12.1 and raster rendering. The
macOS packaging group remains separate. See [setup](setup.md) for the
other platforms. Never transplant a virtual environment between machines
or directories. Use [isolated storage](test-isolation.md) for all tests
and probes, with the same checked-out source in child interpreters.

## Storage outside the checkout

Keep sibling directories with distinct ownership.

- `LoudspeakerStudio-Distribution` holds verified releases, the current
  acceptance link, internal candidates and evidence. Use the existing
  [index and retention procedure](local-distribution.md). Preserve original
  published files and corresponding sources, checksums and licensing.
  Reuse verified artifacts by reference when safe. Keep the latest two
  successful internal builds and all necessary evidence.
- `LoudspeakerStudio-Research` holds dated studies by topic and source SHA.
  Include input provenance, procedure, tool versions, scripts, reference
  values, necessary raw data, rejected approaches, decisions and a manifest.
  Separate disposable outputs and test profiles from original data.
- `LoudspeakerStudio-Archive` holds compact verified recovery points for
  unique historical material, local deltas and exceptional binaries.
  Do not archive a full checkout after every small edit. Record the base
  commit and only the material needed beyond recoverable Git history.

## Closeout

Create a temporary worktree only for an identified need such as an isolated
release rehearsal. Record its owner, base SHA, path, purpose and end point.
At completion check status, upstream, stashes, staged, unstaged, ignored
and untracked files, open processes, launchers, links and manifests.
Preserve unique material and a rollback path before using Git worktree
removal. Check ancestry and equivalent patches before retiring branches.
Do not infer integration from a name or date.

Retain a Python environment only for a current need. Capture package
versions, custom wheels, local changes and installation instructions.
Prove a rebuild before retiring an obsolete environment. Record any
remaining exceptions and review temporary locations at each milestone
and monthly. Require separate approval for destructive actions.

Keep an independent backup of private originals and recovery points.
A local copy or rolling backup alone cannot guarantee long-term retention.
Rehearse restoration in a fresh directory, check SHA-256, Git integrity,
source identity, dependencies and representative data, and log the
result. Stop removal for any item without a verified recovery route.
Never overwrite a working tree or a personal profile during a drill.
