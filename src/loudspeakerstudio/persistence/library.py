"""Personal SQLite store and portable, explicitly versioned driver archives."""

from __future__ import annotations

import math
import sqlite3
from collections.abc import Callable, Iterable, Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass, replace
from enum import Enum
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from uuid import UUID, uuid4
from zipfile import ZipFile

from loudspeakerstudio.models import DriverDefinition

from . import _library_archive as collection
from . import _measurements
from ._archive import (
    MAX_FILE,
    Archive,
    PersistenceError,
    check,
    decode,
    encode,
    fields,
    install,
    reading,
    sequence,
)
from ._library_archive import LIBRARY as LIBRARY
from ._library_archive import LIMIT as LIMIT
from ._library_archive import Cancelled as Cancelled
from ._library_archive import Progress as Progress
from ._library_archive import quiet
from ._project import Measurement, definition_data, read_definitions
from .datasheets import Datasheet, validate_filename

DRIVER = "LoudspeakerStudio Driver"


class LibraryConflict(PersistenceError):
    """The selected local row no longer matches the editor snapshot."""

    def __init__(self) -> None:
        super().__init__(
            "conflict", "Entry changed or was removed. Reload the library."
        )


class Attachment(Enum):
    KEEP = "keep"


type Record = tuple[DriverDefinition, Datasheet | None]
type EntryKey = tuple[str, int, bytes]


def _write(z: Archive, items: Iterable[Record], kind: str) -> None:
    records: dict[Measurement, int] = {}
    definitions = []
    attachments = []
    for i, (d, pdf) in enumerate(items):
        check(i < LIMIT, "Too many drivers.", "limit")
        definitions.append(definition_data(z, d, records, i, True))
        if pdf:
            digest = z.put(f"datasheets/{i}.pdf", pdf.data)
            attachments.append({"index": i, "name": pdf.name, "sha256": digest})
    check(kind == LIBRARY or len(definitions) == 1, "Expected a single driver.")
    data = {
        "drivers": definitions,
        "measurements": [_measurements.store(z, i, r) for r, i in records.items()],
    }
    version = (
        2
        if attachments
        or any("datasheet_url" in row["specifications"] for row in definitions)
        else 1
    )
    if version == 2:
        data["attachments"] = attachments
    digest = z.put("drivers.json", encode(data))
    z.put(
        "manifest.json", encode({"format": kind, "schema": version, "sha256": digest})
    )


def _records(
    path: Path | bytes, kind: str, progress: Progress = quiet
) -> Iterator[Record]:
    if kind == LIBRARY:
        with collection.archive(path) as (a, count, blocks):
            if count >= 0:
                seen: set[UUID] = set()
                for raw, pdf in collection.payloads(a, count, blocks, progress):
                    driver = _stored_driver(raw)
                    check(
                        driver.definition_id not in seen, "Duplicate driver identifier."
                    )
                    seen.add(driver.definition_id)
                    yield driver, pdf
                return
    yield from _legacy(path, kind, progress)


def _stored_driver(raw: bytes) -> DriverDefinition:
    ((driver, embedded),) = _legacy(raw, DRIVER, quiet)
    check(embedded is None, "Unexpected embedded PDF in a library record.")
    return driver


def _legacy(path: Path | bytes, kind: str, progress: Progress) -> Iterator[Record]:
    """Consume to exhaustion within the import transaction, one PDF at a time."""
    with reading(path) as z:
        manifest = fields(
            decode(z.read("manifest.json"), "manifest.json"), "format schema sha256"
        )
        check(
            kind in (DRIVER, LIBRARY) and manifest["format"] == kind,
            "Incorrect exchange format.",
        )
        check(
            type(manifest["schema"]) is int and manifest["schema"] in (1, 2),
            "Unsupported driver archive version.",
        )
        body = fields(
            decode(z.read("drivers.json", manifest["sha256"]), "drivers.json"),
            "drivers measurements"
            + (" attachments" if manifest["schema"] == 2 else ""),
        )
        rows = sequence(body["drivers"], LIMIT)
        check(kind == LIBRARY or len(rows) == 1, "Expected a single driver.")
        records = [
            _measurements.restore(z, i, r)
            for i, r in enumerate(sequence(body["measurements"], 4096))
        ]
        items = read_definitions(z, rows, records, True)
        check(
            len({d.definition_id for d in items}) == len(items),
            "Duplicate driver identifier.",
        )
        attachments = {}
        for descriptor in sequence(body.get("attachments", []), len(rows)):
            a = fields(descriptor, "index name sha256")
            idx = a["index"]
            check(
                type(idx) is int and 0 <= idx < len(rows) and idx not in attachments,
                "Invalid PDF reference.",
            )
            attachments[idx] = a
        for i, driver in enumerate(items):
            progress("Checking drivers", i, len(items))
            if i in attachments:
                a = attachments[i]
                yield (
                    driver,
                    Datasheet(a["name"], z.read(f"datasheets/{i}.pdf", a["sha256"])),
                )
            else:
                yield driver, None


def read_drivers(path: Path | bytes, kind: str) -> list[DriverDefinition]:
    """Verify all archive members and return only the project-safe definitions."""
    return [driver for driver, _ in _records(path, kind)]


def _payload(driver: DriverDefinition) -> bytes:
    buffer = BytesIO()
    with ZipFile(buffer, "w", allowZip64=False) as z:
        _write(Archive(z), [(driver, None)], DRIVER)
    payload = buffer.getvalue()
    read_drivers(payload, DRIVER)
    return payload


@dataclass(frozen=True)
class Entry:
    """Searchable index. Measurements and photos load only on selection."""

    id: UUID
    revision: int
    generation: bytes
    manufacturer: str
    model: str
    classification: str
    nominal: float | None
    thumbnail: bytes | None
    filename: str | None = None

    @property
    def key(self) -> EntryKey:
        return str(self.id), self.revision, self.generation

    @property
    def title(self) -> str:
        return " ".join((self.manufacturer, self.model)).strip() or "Unnamed driver"


def _index_text(raw: bytes) -> object:
    """Let the row validator isolate invalid SQLite text before displaying it."""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return object()


def _snapshot(db: sqlite3.Connection, progress: Progress) -> bytes:
    """Bind the entire staged content to the transaction that validated it."""
    digest = sha256()
    count = db.execute("SELECT count(*) FROM drivers").fetchone()[0]
    check(count <= LIMIT, "Driver capacity exceeded.")
    check(
        not db.execute("PRAGMA foreign_key_check").fetchone(),
        "Orphaned library attachment.",
    )
    rows = db.execute(
        "SELECT id,revision,generation,manufacturer,model,classification,"
        "nominal,thumbnail,payload,name,digest,content FROM drivers "
        "LEFT JOIN datasheets USING(id) ORDER BY drivers.rowid"
    )
    for i, row in enumerate(rows):
        progress("Verifying import", i, count)
        # Separate SQLite storage types and frame each value, including NULL.
        for value in row:
            data = value if isinstance(value, bytes) else repr(value).encode()
            digest.update(b"B" if isinstance(value, bytes) else b"S")
            digest.update(len(data).to_bytes(8))
            digest.update(data)
    return digest.digest()


def _verify_index(driver: DriverDefinition, entry: Entry) -> None:
    check(
        driver.definition_id == entry.id
        and (driver.model or "") == entry.model
        and (driver.manufacturer or "") == entry.manufacturer
        and (driver.classification or "") == entry.classification
        and driver.specifications.nominal_ohm == entry.nominal,
        "Driver index mismatch.",
    )


class Library:
    """Use short transactions. Reject stale changes from a second application."""

    def __init__(
        self, path: Path, thumbnail: Callable[[bytes], bytes] | None = None
    ) -> None:
        self.last_backup: Path | None = None
        self._validated: bytes | None = None
        self.path = path
        self.thumbnail = thumbnail
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise PersistenceError("library", str(exc)) from exc
        with self._connection(create=True) as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                check(
                    not db.execute("SELECT 1 FROM sqlite_master").fetchone(),
                    "Unrecognized database. Choose a new location.",
                )
                db.execute("""CREATE TABLE drivers(
                id TEXT PRIMARY KEY, revision INTEGER NOT NULL,
                manufacturer TEXT NOT NULL, model TEXT NOT NULL,
                classification TEXT NOT NULL,
                nominal REAL, thumbnail BLOB, payload BLOB NOT NULL)""")
            db.execute(
                "SELECT id,revision,manufacturer,model,"
                "classification,nominal,thumbnail,payload FROM drivers LIMIT 0"
            )
            if version in (1, 2):
                self.last_backup = self._backup(version)
            if version < 3:
                self._migrate(db)
            db.execute("SELECT generation FROM drivers LIMIT 0")
            db.execute("SELECT id,name,digest,content FROM datasheets LIMIT 0")

    def _backup(self, version: int, progress: Progress = quiet) -> Path:
        """A separate reader sees the last commit under our reserved write lock."""
        collection.space(self.path.parent, self.path.stat().st_size)
        with NamedTemporaryFile(
            dir=self.path.parent,
            prefix=self.path.name + f".v{version}-",
            suffix=".bak",
            delete=False,
        ) as out:
            backup = Path(out.name)
        try:
            with (
                closing(
                    sqlite3.connect(self.path.resolve().as_uri() + "?mode=ro", uri=True)
                ) as source,
                closing(sqlite3.connect(backup)) as target,
            ):
                source.backup(
                    target,
                    pages=256,
                    progress=lambda _, left, total: progress(
                        "Creating recovery backup", total - left, total
                    ),
                )
                progress("Verifying recovery backup", 0, 0)
                check(
                    target.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
                    and not target.execute("PRAGMA foreign_key_check").fetchone()
                    and target.execute("PRAGMA user_version").fetchone() == (version,),
                    "The recovery backup could not be verified.",
                )
            return backup
        except (sqlite3.Error, PersistenceError, OSError):
            backup.unlink(missing_ok=True)
            raise

    @staticmethod
    def _migrate(db: sqlite3.Connection) -> None:
        if db.execute("PRAGMA user_version").fetchone()[0] < 2:
            db.execute("""CREATE TABLE datasheets(
            id TEXT PRIMARY KEY REFERENCES drivers(id) ON DELETE CASCADE,
            name TEXT NOT NULL,digest TEXT NOT NULL,content BLOB NOT NULL)""")
        # A generation belongs to one insertion, never to the portable payload.
        db.execute(
            "ALTER TABLE drivers ADD COLUMN generation BLOB NOT NULL DEFAULT X''"
        )
        db.execute("UPDATE drivers SET generation=randomblob(16)")
        db.execute("CREATE UNIQUE INDEX driver_generation ON drivers(generation)")
        db.execute("PRAGMA user_version=3")

    @contextmanager
    def _connection(
        self, *, create: bool = False, write: bool = False
    ) -> Iterator[sqlite3.Connection]:
        try:
            mode = "rwc" if create else "rw"
            with (
                closing(
                    sqlite3.connect(
                        self.path.resolve().as_uri() + "?mode=" + mode,
                        uri=True,
                        timeout=10 if create else 1,
                    )
                ) as db,
                db,
            ):
                db.execute("PRAGMA trusted_schema=OFF")
                db.execute("PRAGMA foreign_keys=ON")
                db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_FILE + 1024**2)
                db.execute("BEGIN IMMEDIATE" if write or create else "BEGIN")
                version = db.execute("PRAGMA user_version").fetchone()[0]
                check(
                    version == 3 or (create and version in (0, 1, 2)),
                    "Unsupported library schema. The file was preserved.",
                )
                yield db
        except (sqlite3.Error, OSError, ValueError, TypeError, OverflowError) as exc:
            raise PersistenceError("library", f"Driver Library: {exc}") from exc

    def entries(
        self,
        previous: list[Entry] | None = None,
        *,
        invalid_rows: list[int] | None = None,
    ) -> list[Entry]:
        with self._connection() as db:
            check(
                db.execute("SELECT count(*) FROM drivers").fetchone()[0] <= LIMIT,
                "Driver capacity exceeded.",
            )
            if invalid_rows is not None:
                db.text_factory = _index_text
            if previous:
                # After an edit, reconcile all keys in one snapshot. Reuse unchanged
                # thumbnails and labels while still observing other writers.
                known = {e.key: e for e in previous}
                keys = list(
                    db.execute(
                        "SELECT id,revision,generation FROM drivers ORDER BY rowid"
                    )
                )
                changed = [key for key in keys if key not in known]
                if len(changed) <= 32 and (not changed or invalid_rows is None):
                    for key in changed:
                        for item in self._index(db, " WHERE id=?", (key[0],)):
                            check(item.key == key, "Invalid driver index.")
                            known[item.key] = item
                    return [known[key] for key in keys]
            return list(self._index(db, invalid_rows=invalid_rows))

    @staticmethod
    def _index(
        db: sqlite3.Connection,
        where: str = "",
        args: tuple[str, ...] = (),
        *,
        invalid_rows: list[int] | None = None,
    ) -> Iterator[Entry]:
        for (
            rowid,
            key,
            rev,
            generation,
            brand,
            model,
            category,
            nominal,
            image,
            filename,
        ) in db.execute(
            "SELECT drivers.rowid,id,revision,generation,manufacturer,model,"
            "classification,nominal,thumbnail,name FROM drivers "
            "LEFT JOIN datasheets USING(id)" + where,
            args,
        ):
            try:
                check(
                    all(isinstance(s, str) for s in (key, brand, model, category))
                    and type(rev) is int
                    and 1 <= rev < 2**63
                    and isinstance(generation, bytes)
                    and len(generation) == 16
                    and any(generation)
                    and (
                        nominal is None
                        or isinstance(nominal, float)
                        and math.isfinite(nominal)
                        and nominal > 0
                    )
                    and (
                        image is None
                        or isinstance(image, bytes)
                        and len(image) <= 65536
                    ),
                    "Invalid driver index.",
                )
                uid = UUID(key)
                check(str(uid) == key and uid.int != 0, "Invalid driver identity.")
                if filename is not None:
                    validate_filename(filename)
            except (PersistenceError, ValueError, TypeError) as exc:
                if invalid_rows is None:
                    raise PersistenceError(
                        "library", f"Invalid driver index at row {rowid}."
                    ) from exc
                invalid_rows.append(rowid)
                continue
            yield Entry(
                uid, rev, generation, brand, model, category, nominal, image, filename
            )

    @staticmethod
    def _load(db: sqlite3.Connection, entry: Entry) -> DriverDefinition:
        row = db.execute(
            "SELECT payload FROM drivers WHERE id=? AND revision=? AND generation=?",
            entry.key,
        ).fetchone()
        if row is None:
            raise LibraryConflict()
        check(isinstance(row[0], bytes), "Invalid driver payload.")
        driver = read_drivers(row[0], DRIVER)[0]
        current = next(Library._index(db, " WHERE id=?", (str(entry.id),)))
        _verify_index(driver, current)
        _verify_index(driver, entry)
        return driver

    def load(self, entry: Entry) -> DriverDefinition:
        with self._connection() as db:
            return self._load(db, entry)

    def _record(self, db: sqlite3.Connection, entry: Entry) -> Record:
        driver = self._load(db, entry)
        return driver, self._attachment(db, entry)

    def _attachment(self, db: sqlite3.Connection, entry: Entry) -> Datasheet | None:
        pdf = self._pdf(db, str(entry.id))
        check((pdf.name if pdf else None) == entry.filename, "Missing or changed PDF.")
        return pdf

    def record(self, entry: Entry) -> Record:
        """Capture a recoverable draft including the PDF in one read snapshot."""
        with self._connection() as db:
            return self._record(db, entry)

    @staticmethod
    def _pdf(db: sqlite3.Connection, key: str) -> Datasheet | None:
        row = db.execute(
            "SELECT name,digest,content FROM datasheets WHERE id=?", (key,)
        ).fetchone()
        if row is None:
            return None
        name, digest, data = row
        pdf = Datasheet(name, data)
        check(pdf.digest == digest, "Damaged PDF attachment.", "integrity")
        return pdf

    def attachment(self, entry: Entry) -> Datasheet | None:
        with self._connection() as db:
            if not db.execute(
                "SELECT 1 FROM drivers WHERE id=? AND revision=? AND generation=?",
                entry.key,
            ).fetchone():
                raise LibraryConflict()
            return self._attachment(db, entry)

    def _save(
        self,
        db: sqlite3.Connection,
        d: DriverDefinition,
        entry: Entry | None,
        pdf: Datasheet | Attachment | None = Attachment.KEEP,
    ) -> None:
        spec = d.specifications
        thumb = self.thumbnail(spec.photo) if self.thumbnail and spec.photo else None
        check(not thumb or len(thumb) <= 65536, "Thumbnail too large.")
        args = (
            d.manufacturer or "",
            d.model or "",
            d.classification or "",
            spec.nominal_ohm,
            thumb,
            _payload(d),
        )
        if entry is None:
            check(
                db.execute("SELECT count(*) FROM drivers").fetchone()[0] < LIMIT,
                "Driver capacity reached.",
            )
            db.execute(
                "INSERT INTO drivers(manufacturer,model,"
                "classification,nominal,thumbnail,payload,id,revision,generation) "
                "VALUES(?,?,?,?,?,?,?,1,randomblob(16))",
                (*args, str(d.definition_id)),
            )
        else:
            if not isinstance(entry, Entry) or entry.id != d.definition_id:
                raise LibraryConflict()
            check(entry.revision < 2**63 - 1, "Driver revision limit reached.")
            result = db.execute(
                "UPDATE drivers SET manufacturer=?,model=?,classification=?,"
                "nominal=?,thumbnail=?,payload=?,revision=revision+1 "
                "WHERE id=? AND revision=? AND generation=?",
                (*args, *entry.key),
            )
            if result.rowcount != 1:
                raise LibraryConflict()

        if pdf is not Attachment.KEEP:
            check(pdf is None or isinstance(pdf, Datasheet), "Invalid PDF change.")
            db.execute("DELETE FROM datasheets WHERE id=?", (str(d.definition_id),))
            if isinstance(pdf, Datasheet):
                db.execute(
                    "INSERT INTO datasheets(id,name,digest,content) VALUES(?,?,?,?)",
                    (str(d.definition_id), pdf.name, pdf.digest, pdf.data),
                )

    def save(
        self,
        d: DriverDefinition,
        entry: Entry | None = None,
        *,
        pdf: Datasheet | Attachment | None = Attachment.KEEP,
    ) -> EntryKey:
        with self._connection(write=True) as db:
            self._save(db, d, entry, pdf)
            key = str(d.definition_id)
            revision, generation = db.execute(
                "SELECT revision,generation FROM drivers WHERE id=?", (key,)
            ).fetchone()
            return key, revision, generation

    def duplicate(self, entry: Entry) -> UUID:
        with self._connection(write=True) as db:
            driver, pdf = self._record(db, entry)
            key = uuid4()
            self._save(db, replace(driver, definition_id=key), None, pdf)
            return key

    def delete(self, entry: Entry) -> None:
        with self._connection(write=True) as db:
            result = db.execute(
                "DELETE FROM drivers WHERE id=? AND revision=? AND generation=?",
                entry.key,
            )
            if result.rowcount != 1:
                raise LibraryConflict()

    def export(
        self, path: Path, entry: Entry | None = None, *, progress: Progress = quiet
    ) -> None:
        """Read a consistent snapshot and verify the closed temporary output."""
        check(
            path.resolve() != self.path.resolve(),
            "Cannot overwrite the library database.",
        )
        with self._connection() as db:
            if entry:
                install(
                    path,
                    lambda z: _write(z, [self._record(db, entry)], DRIVER),
                    lambda temp: read_drivers(temp, DRIVER),
                )
                return
            count, size = db.execute(
                "SELECT count(*),coalesce(sum(length(payload)+"
                "coalesce(length(content),0)),0) "
                "FROM drivers LEFT JOIN datasheets USING(id)"
            ).fetchone()
            check(
                not db.execute("PRAGMA foreign_key_check").fetchone(),
                "Orphaned library attachment.",
            )

            def items() -> Iterator[collection.Payload]:
                for item in self._index(db, " ORDER BY id"):
                    raw = db.execute(
                        "SELECT payload FROM drivers WHERE id=?", (str(item.id),)
                    ).fetchone()[0]
                    check(isinstance(raw, bytes), "Invalid driver payload.")
                    _verify_index(_stored_driver(raw), item)
                    yield raw, self._attachment(db, item)

            def verify(temp: Path) -> None:
                actual = sum(1 for _ in _records(temp, LIBRARY, progress))
                check(actual == count, "Incomplete library export.")
                progress("Installing library", count, count)

            collection.write_library(path, count, size, items(), verify, progress)

    def import_file(
        self, path: Path, kind: str, *, progress: Progress = quiet
    ) -> list[UUID]:
        """Append only. Colliding identities receive a new UUID."""
        if kind == LIBRARY:
            with TemporaryDirectory(dir=self.path.parent) as folder:
                staged = self.stage(path, Path(folder), progress)
                return self.apply_library(staged, progress=progress)
        return self._append(path, kind, progress)

    def _append(self, path: Path, kind: str, progress: Progress) -> list[UUID]:
        keys = []
        with self._connection(write=True) as db:
            for driver, pdf in _records(path, kind, progress):
                if db.execute(
                    "SELECT 1 FROM drivers WHERE id=?", (str(driver.definition_id),)
                ).fetchone():
                    driver = replace(driver, definition_id=uuid4())
                self._save(db, driver, None, pdf)
                keys.append(driver.definition_id)
            if kind == LIBRARY:
                self._validated = _snapshot(db, progress)
        return keys

    def stage(self, path: Path, folder: Path, progress: Progress = quiet) -> Library:
        """Validate every record in a fresh private directory before the mode prompt."""
        try:
            collection.space(folder, path.stat().st_size)
        except OSError as exc:
            raise PersistenceError("io", str(exc)) from exc
        target = folder / "staging.sqlite3"
        check(not target.exists(), "Use an empty staging directory.")
        staged = Library(target, self.thumbnail)
        staged._append(path, LIBRARY, progress)
        return staged

    def inventory(self) -> frozenset[EntryKey]:
        with self._connection() as db:
            return self._inventory(db)

    @staticmethod
    def _inventory(db: sqlite3.Connection) -> frozenset[EntryKey]:
        return frozenset(db.execute("SELECT id,revision,generation FROM drivers"))

    def apply_library(
        self,
        staged: Library,
        *,
        replace_existing: frozenset[EntryKey] | None = None,
        progress: Progress = quiet,
    ) -> list[UUID]:
        """Publish staged rows atomically against the confirmed inventory."""
        keys: list[UUID] = []
        with staged._connection() as source, self._connection(write=True) as db:
            checked = staged._validated
            check(
                checked is not None and checked == _snapshot(source, progress),
                "The staged library changed. Import the original file again.",
            )
            count = source.execute("SELECT count(*) FROM drivers").fetchone()[0]
            current = self._inventory(db)
            progress("Preparing import", 0, count)
            needed = staged.path.stat().st_size
            if replace_existing is None:
                check(
                    len(current) + count <= LIMIT,
                    "Merge would exceed 10,000 drivers. Remove entries first.",
                )
                collection.space(self.path.parent, needed)
            else:
                check(
                    current == replace_existing,
                    "The library changed. Reload and review the counts again.",
                )
                collection.space(
                    self.path.parent, needed + 2 * self.path.stat().st_size
                )
                self.last_backup = self._backup(3, progress)
                progress("Replacing drivers", 0, count)
                db.execute("DELETE FROM drivers")

            existing = (
                {key for key, _, _ in current} if replace_existing is None else set()
            )
            for row in source.execute(
                "SELECT id,manufacturer,model,classification,nominal,thumbnail,"
                "payload FROM drivers ORDER BY rowid"
            ):
                progress("Importing drivers", len(keys), count)
                key = row[0]
                if key in existing:
                    driver = replace(_stored_driver(row[-1]), definition_id=uuid4())
                    self._save(db, driver, None, self._pdf(source, key))
                    keys.append(driver.definition_id)
                else:
                    db.execute(
                        "INSERT INTO drivers(id,manufacturer,model,classification,"
                        "nominal,thumbnail,payload,revision,generation) "
                        "VALUES(?,?,?,?,?,?,?,1,randomblob(16))",
                        row,
                    )
                    attachment = source.execute(
                        "SELECT id,name,digest,content FROM datasheets WHERE id=?",
                        (key,),
                    ).fetchone()
                    if attachment:
                        db.execute(
                            "INSERT INTO datasheets(id,name,digest,content) "
                            "VALUES(?,?,?,?)",
                            attachment,
                        )
                    keys.append(UUID(key))
            check(len(keys) == count, "Incomplete library import.")
            progress("Finishing import", count, count)
        return keys
