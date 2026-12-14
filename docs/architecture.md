# SonicForge architecture

The packages under [`src/sonicforge/`](../src/sonicforge/) establish the
boundaries for future code. They currently contain only package descriptions.
Keep package imports free of startup work such as creating a Qt application,
opening a database or loading a project.

## Responsibilities and dependency direction

The last column lists the other SonicForge packages each package may import.
Read each row from left to right. Each name is relative to `sonicforge`.

| Package | Responsibility | Allowed internal imports |
| --- | --- | --- |
| `ui` | Handle user input and display results with PySide6 and PyQtGraph. | `application`, `models` |
| `application` | Manage project state and coordinate loading, calculation and saving. | `models`, `simulation`, `persistence`, `io` |
| `simulation` | Compute numerical and electroacoustic results with NumPy and SciPy. | `models` |
| `persistence` | Store and retrieve native projects and local user libraries. | `models` |
| `io` | Validate and convert external measurement and exchange formats. | `models` |
| `models` | Define platform-independent data, physical quantities and their constraints. | None |

Keep shared domain data in `models` so results can travel back to callers
without reverse imports. Keep Qt types, database records and file formats out
of these models. The application coordinates operations that span packages.

## Running a simulation

For example, when a user selects a measurement file, the UI passes the
selection to the application. The application asks `io` to parse and validate
the file, passes the resulting data to `simulation` and returns the results
to the UI for plotting.

Simulation functions take explicit in-memory inputs and return data. They
must run without Qt, a display, application state, a database or filesystem
access. Convert units at input and output boundaries. Use SI units internally
and document any numerical exceptions, phase conventions and amplitude
definitions. Schedule expensive work outside the GUI thread while keeping
thread management out of the numerical algorithms.

## Cross-platform design

Target macOS on Intel and Apple Silicon, Windows and Linux. Use `pathlib` for
paths and isolate platform-specific directory selection from the models and
calculations. Keep display scaling and theme handling in `ui`. Verify each
target separately before claiming support.

## Future persistence

Keep projects and user libraries available offline. SQLite is the planned
storage engine for local libraries. The project file format remains open.
Keep database queries, transactions, schema versions and migrations within
`persistence`. Validate stored and imported data before use and never execute
content from a file. External format changes should affect `io` independently
of native project storage.

## Testing

Follow the [local setup](../README.md#local-development) and run
`python -m pytest` from the repository root. The initial tests import each
package and check the modules loaded by importing `sonicforge.simulation`
in a fresh interpreter. This check covers startup imports only.

As features are added, test each responsibility separately.

- Test models and calculations without Qt. Document the equations, sources
  and assumptions behind each algorithm. Use independently derived reference
  values, explicit tolerances, boundary cases and invalid inputs.
- Test application workflows with in-memory data. Exercise persistence and
  file conversion with temporary files and databases, including round trips,
  malformed input and schema upgrades.
- Use pytest-qt for interaction and rendering checks. Run integration tests
  on each target platform and record which environments were verified.
