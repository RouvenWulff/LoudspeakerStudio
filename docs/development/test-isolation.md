# Isolated application checks

Use a fresh private root for each campaign. Check its ownership, reject
aliases and compare the application's personal preference digest before
and after the first window and the entire campaign. Report a difference
and stop. Do not repair personal files automatically.

1. Before importing the application, verify the expected source file, a
   temporary home, configuration, data, cache and temporary directories.
   Set HOME, the platform's user profile paths and Qt test mode before
   creating a QApplication. Give probes their own application identity.
   The entry-point test must check the real application and organization
   names. Keep a distinct organization domain and force file-backed
   settings even there.
2. Pin QSettings to an explicit INI inside the test root and disable
   fallbacks. Verify its resolved file name and format. The window owner
   and the chart inspection preferences both have defaults. Cover both.
   Verify the SQLite path, local data directory, diagnostics, recovery
   and project destinations before opening any window. Recent documents,
   geometry, layouts and chart preferences belong to the temporary INI.
   Use generated projects or disposable copies.
3. Keep the guard active in children. A test-only environment can install
   a startup guard via a private site-packages .pth file. Bootstrap errors
   must terminate the child because site initialization can log an import
   failure and continue. Check ordinary, -I and -IB launches independently.
   Never install the guard into the development or system interpreter.
   Do not rely on HOME, PYTHONPATH, Qt test mode or a post-run digest alone.
4. For external pytest files load the checkout's conftest explicitly and
   require local_ui_preferences. Running a GUI helper as a script bypasses
   pytest. Use a guarded process even for a single external window.
   Confirm that an invalid destination and an aliased INI fail before
   writing. If the check fails, abort the experiment.
5. Protect files independently of the Qt layer. The audit used a
   process-local Python write and SQLite guard alongside explicit Qt
   destinations and temporary storage. Such hooks are additional checks
   for trusted test programs, not a sandbox for untrusted code.

The repository fixture isolates in-process UI defaults. Its scope ends
at fixture teardown. It does not guard arbitrary native libraries or child
interpreters. See the [interactive checks](interactive-performance.md).
