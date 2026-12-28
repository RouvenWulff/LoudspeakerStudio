"""Verify the exact SQLite contents and index at the point of use."""

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from test_library_exchange import PDF, sample

from loudspeakerstudio.models import DriverDefinition
from loudspeakerstudio.persistence import PersistenceError
from loudspeakerstudio.persistence.library import Library


def alter(db: Library, sql: str) -> None:
    with closing(sqlite3.connect(db.path)) as conn, conn:
        conn.execute(sql)


@pytest.mark.parametrize("replace_all", [True, False])
@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE drivers SET payload=x'CC'",
        "UPDATE drivers SET model='other'",
        "UPDATE drivers SET thumbnail=x'CD'",
        "UPDATE datasheets SET content=x'BB'",
        "UPDATE datasheets SET name='other.pdf'",
        "DELETE FROM datasheets",
    ],
)
def test_changed_content(tmp_path: Path, sql: str, replace_all: bool) -> None:
    db, out, _ = sample(tmp_path)
    staged = db.stage(out, tmp_path)
    keys = staged.inventory()
    target = Library(tmp_path / "local")
    target.save(DriverDefinition(model="keep"), pdf=PDF)
    before = target.entries()
    alter(staged, sql)
    assert staged.inventory() == keys
    with pytest.raises(PersistenceError, match="staged library changed"):
        target.apply_library(
            staged, replace_existing=target.inventory() if replace_all else None
        )
    assert target.entries() == before
    assert target.record(before[0]) == (target.load(before[0]), PDF)
    assert target.load(before[0]).model == "keep"


@pytest.mark.parametrize(
    "change",
    [
        "revision=-2",
        "model=CAST(X'FE' AS TEXT)",
        "id=CAST(X'FE' AS TEXT)",
        "nominal=1e999",
        "nominal=0",
        "generation=zeroblob(16)",
        "id='00000000-0000-0000-0000-000000000000'",
    ],
)
def test_index_partial(tmp_path: Path, change: str) -> None:
    db = Library(tmp_path / "db")
    db.save(DriverDefinition(model="invalid"))
    db.save(DriverDefinition(model="usable"))
    alter(db, f"UPDATE drivers SET {change} WHERE model='invalid'")
    with pytest.raises(PersistenceError):
        db.entries()
    bad: list[int] = []
    (good,) = db.entries(invalid_rows=bad)
    assert bad == [1] and db.load(good).model == "usable"


@pytest.mark.parametrize(
    "column",
    [
        "model='other'",
        "manufacturer='different'",
        "classification='Passive Radiator'",
        "nominal=123",
    ],
)
def test_index_drift(tmp_path: Path, column: str) -> None:
    db, out, _ = sample(tmp_path)
    old = db.entries()[0]
    alter(db, "UPDATE drivers SET " + column)
    for entry in (old, db.entries()[0]):
        with pytest.raises(PersistenceError, match="index mismatch"):
            db.load(entry)
    with pytest.raises(PersistenceError, match="index mismatch"):
        db.export(tmp_path / "out.lssl")
    assert out.exists()
