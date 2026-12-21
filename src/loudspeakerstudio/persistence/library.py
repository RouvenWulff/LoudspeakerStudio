"""Personal SQLite store and portable, explicitly versioned driver archives."""

import sqlite3
from collections.abc import Callable, Iterable, Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass, replace
from enum import Enum
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import UUID, uuid4
from zipfile import ZipFile

from loudspeakerstudio.models import DriverDefinition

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
from ._project import Measurement, definition_data, read_definitions
from .datasheets import Datasheet, validate_filename

LIMIT = 10000
DRIVER = "LoudspeakerStudio Driver"
LIBRARY = "LoudspeakerStudio Library"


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


def _records(path: Path | bytes, kind: str) -> Iterator[Record]:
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


class Library:
    """Use short transactions. Reject stale changes from a second application."""

    def __init__(
        self, path: Path, thumbnail: Callable[[bytes], bytes] | None = None
    ) -> None:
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
                self._backup(version)
            if version < 3:
                self._migrate(db)
            db.execute("SELECT generation FROM drivers LIMIT 0")
            db.execute("SELECT id,name,digest,content FROM datasheets LIMIT 0")

    def _backup(self, version: int) -> None:
        """A separate reader sees the last commit under our reserved write lock."""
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
                source.backup(target)
                check(
                    target.execute("PRAGMA quick_check").fetchall() == [("ok",)]
                    and target.execute("PRAGMA user_version").fetchone() == (version,),
                    "The pre-migration backup could not be verified.",
                )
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

    def entries(self) -> list[Entry]:
        with self._connection() as db:
            entries: list[Entry] = []
            for (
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
                "SELECT id,revision,generation,manufacturer,model,"
                "classification,nominal,thumbnail,name FROM drivers "
                "LEFT JOIN datasheets USING(id)"
            ):
                check(
                    len(entries) < LIMIT
                    and all(isinstance(s, str) for s in (key, brand, model, category))
                    and type(rev) is int
                    and isinstance(generation, bytes)
                    and len(generation) == 16
                    and (nominal is None or isinstance(nominal, float))
                    and (
                        image is None
                        or isinstance(image, bytes)
                        and len(image) <= 65536
                    ),
                    "Invalid driver index.",
                )
                if filename is not None:
                    validate_filename(filename)
                entries.append(
                    Entry(
                        UUID(key),
                        rev,
                        generation,
                        brand,
                        model,
                        category,
                        nominal,
                        image,
                        filename,
                    )
                )
            return entries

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
        check(driver.definition_id == entry.id, "Driver index mismatch.")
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

    def export(self, path: Path, entry: Entry | None = None) -> None:
        """A consistent read snapshot, verified before atomic replacement."""
        check(
            path.resolve() != self.path.resolve(),
            "Cannot overwrite the library database.",
        )
        kind = DRIVER if entry else LIBRARY
        with self._connection() as db:

            def items() -> Iterator[Record]:
                if entry:
                    yield self._record(db, entry)
                else:
                    for key, data in db.execute(
                        "SELECT id,payload FROM drivers ORDER BY id"
                    ):
                        driver = read_drivers(data, DRIVER)[0]
                        check(
                            str(driver.definition_id) == key, "Driver index mismatch."
                        )
                        yield driver, self._pdf(db, key)

            install(
                path,
                lambda z: _write(z, items(), kind),
                lambda temp: read_drivers(temp, kind),
            )

    def import_file(self, path: Path, kind: str) -> list[UUID]:
        """Append only. Colliding identities receive a new UUID."""
        items = _records(path, kind)
        keys = []
        with self._connection(write=True) as db:
            for driver, pdf in items:
                if db.execute(
                    "SELECT 1 FROM drivers WHERE id=?", (str(driver.definition_id),)
                ).fetchone():
                    driver = replace(
                        driver,
                        definition_id=uuid4(),
                    )
                self._save(db, driver, None, pdf)
                keys.append(driver.definition_id)
        return keys
