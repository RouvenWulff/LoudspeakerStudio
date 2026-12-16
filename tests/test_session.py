"""Project session transitions without widgets or event dispatch."""

import subprocess
import sys
from uuid import uuid4

import pytest

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import Project


def test_new_session_and_noop_edits_are_clean() -> None:
    session = ProjectSession()
    initial = session.project
    assert isinstance(initial, Project)
    assert not initial.drivers
    assert initial.active_version.name == "Version 1"
    circuit = initial.active_version.circuit
    (source,) = circuit.components
    assert source.reference == "V1" and source.positive_node_id is None
    assert source.negative_node_id == circuit.ground_node_id is not None
    session.rename_project("Untitled")
    session.rename_version("Version 1")
    session.activate_version(initial.active_version.version_id)
    assert session.project is initial
    assert not session.modified


def test_project_edits_and_replacement() -> None:
    session = ProjectSession()
    initial = session.project
    session.rename_project("Monitor")
    assert session.modified
    assert session.project.name == "Monitor"
    assert session.project.project_id == initial.project_id
    assert initial.name == "Untitled"
    session.new_project()
    assert not session.modified
    assert session.project.project_id != initial.project_id
    assert session.project.name == "Untitled"
    assert session.project.active_version.number == 1


def test_session_uses_domain_numbering_selection_and_duplicate_names() -> None:
    session = ProjectSession()
    first = session.project.active_version.version_id
    session.duplicate_version()
    assert session.modified
    second = session.project.active_version.version_id
    assert second != first
    session.rename_version("Version 1")
    session.activate_version(first)
    assert session.project.active_version.version_id == first
    session.activate_version(second)
    session.delete_version()
    assert session.project.active_version.version_id == first
    session.create_version()
    assert session.project.active_version.name == "Version 3"
    assert session.project.crossover_versions.next_number == 4


def test_failed_operations_leave_session_and_modified_state_intact() -> None:
    session = ProjectSession()
    for changed in (False, True):
        if changed:
            session.rename_project("Test")
        before = session.project
        with pytest.raises(ValueError):
            session.delete_version()
        with pytest.raises(KeyError):
            session.activate_version(uuid4())
        with pytest.raises(ValueError):
            session.rename_version("   ")
        with pytest.raises(ValueError):
            session.rename_project("")
        assert session.project is before
        assert session.modified is changed


def test_project_workflow_does_not_import_qt() -> None:
    program = """
import sys
from loudspeakerstudio.application.session import ProjectSession
session = ProjectSession()
session.create_version()
session.delete_version()
print(*sys.modules, sep="\\n")
"""
    result = subprocess.run(
        [sys.executable, "-I", "-c", program],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert not {"PySide6", "pyqtgraph", "loudspeakerstudio.ui"}.intersection(
        result.stdout.splitlines()
    )
