"""Audit package edges, including imports inside methods and relative imports."""

import ast
from collections.abc import Iterator
from importlib.util import resolve_name
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "src/loudspeakerstudio"
LAYERS = {
    "models": set(),
    "io": {"models"},
    "persistence": {"models"},
    "simulation": {"models"},
    "application": {"models", "io", "persistence", "simulation"},
    "ui": {"models", "application", "diagnostics"},
}

# Only these presentation adapters may import the listed public names at runtime.
# Keeping both endpoints prevents a display dependency from authorizing a solver.
DISPLAY = {
    "simulation.directional.horizontal_mirrors": "driver_measurements",
    "simulation.energy.FRONT": "spatial_details",
    "simulation.partial.LW_PARTIAL": "curve_styles preferences spatial_details",
    "simulation.partial.PARTIAL_NAMES": "preferences",
    "simulation.port_design.BORES_MM": "tuning",
    "simulation.quality.Origin": "spatial_details",
    "simulation.quality.Reason": "results spatial_details",
    "simulation.quality.ResultQuality": "spatial_details",
    "simulation.resonances.Band": "mode_plot",
    "simulation.resonances.GROUPS": "mode_plot resonances",
    "simulation.resonances.envelope": "mode_plot",
    "simulation.sonogram.Difference": "sonogram_jobs",
    "simulation.sonogram.Sonogram": "sonogram_jobs sonogram_raster",
    "simulation.spatial.Direction": "comparison live_presentation results",
    **{
        f"simulation.partial.{name}": "curve_styles spatial_details"
        for name in ("AVAILABLE_DI", "HORIZONTAL", "HORIZONTAL_DI", "REAR", "REAR_DI")
    },
    "persistence.PersistenceError": (
        "datasheets library library_plots main_window simulation_picker"
    ),
    "persistence.datasheets.Datasheet": "datasheets",
    "persistence.library.Attachment": "datasheets library",
    "persistence.library.Cancelled": "library_exchange",
    "persistence.library.DRIVER": "library",
    "persistence.library.Entry": (
        "datasheets library library_list library_plots library_search"
    ),
    "persistence.library.EntryKey": "library",
    "persistence.library.Library": (
        "datasheets library library_plots main_window simulation_picker"
    ),
    "persistence.library.LibraryConflict": "datasheets library library_plots",
    "persistence.library.Progress": "library_exchange",
    "persistence.project.needs_upgrade": "project_actions",
    "persistence.project.required_schema": "project_actions",
}


def imports(tree: ast.AST, package: str) -> Iterator[tuple[str, bool]]:
    """Yield fully qualified targets and whether they only inform the type checker."""
    guarded = {
        child
        for branch in ast.walk(tree)
        if isinstance(branch, ast.If)
        and ast.unparse(branch.test) in ("TYPE_CHECKING", "typing.TYPE_CHECKING")
        for statement in branch.body
        for child in ast.walk(statement)
    }
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            base = resolve_name("." * node.level + (node.module or ""), package)
            for alias in node.names:
                yield f"{base}.{alias.name}", node in guarded
        elif isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name, node in guarded


def permitted(module: str, target: str, typing_only: bool) -> bool:
    layer, _, view = module.partition(".")
    if target.partition(".")[0] in {"PySide6", "pyqtgraph", "shiboken6"}:
        return layer == "ui"
    if not target.startswith("loudspeakerstudio."):
        return True
    name = target.removeprefix("loudspeakerstudio.")
    if module == "ui.modal_views":
        # Export menus only know the host interface. No route back to the shell.
        return False
    dest = name.partition(".")[0]
    if dest == layer or dest in LAYERS[layer]:
        return True
    if layer == "ui" and dest in {"simulation", "persistence"}:
        if typing_only:
            return not any(part.startswith("_") for part in name.split("."))
        return view in DISPLAY.get(name, "").split()
    return False


def test_package_directions() -> None:
    violations = []
    for layer in LAYERS:
        for path in (SOURCE / layer).rglob("*.py"):
            parts = path.relative_to(SOURCE).with_suffix("").parts
            module = ".".join(parts)
            package = ".".join(("loudspeakerstudio", *parts[:-1]))
            tree = ast.parse(path.read_bytes(), filename=str(path))
            for target, checking in imports(tree, package):
                if not permitted(module, target, checking):
                    violations.append(f"{module} -> {target}")
    assert not violations, sorted(violations)


def test_relative_local_and_type_only_imports() -> None:
    tree = ast.parse(
        "if TYPE_CHECKING:\n    from ..simulation.resonances import Band\n"
        "def load():\n    from ..simulation.resonances import cabinet_bands as solve\n"
        "    import loudspeakerstudio.persistence._library_archive\n"
        "    from . import main_window"
    )
    paths = dict(imports(tree, "loudspeakerstudio.ui"))
    assert paths == {
        "loudspeakerstudio.simulation.resonances.Band": True,
        "loudspeakerstudio.simulation.resonances.cabinet_bands": False,
        "loudspeakerstudio.persistence._library_archive": False,
        "loudspeakerstudio.ui.main_window": False,
    }
    assert not any(permitted("ui.modal_views", k, v) for k, v in paths.items())
    assert not permitted(
        "ui.resonances", "loudspeakerstudio.simulation.resonances.cabinet_bands", False
    )
    assert not permitted("models.tuning", "loudspeakerstudio.simulation", True)
    assert not permitted("application.session", "PySide6.QtCore", False)
