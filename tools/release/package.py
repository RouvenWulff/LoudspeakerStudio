"""Build the source companion from Git objects and reviewed dependency inputs."""

import hashlib
import io
import json
import re
import shutil
import subprocess
import tomllib
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

from .mac_sources import append_sources

HERE = Path(__file__).parent
LOCK = json.loads((HERE / "inputs.json").read_bytes())
APP = "LoudspeakerStudio"
ROOT = APP + "/"
INTERNAL = ROOT + "app/_internal/"
README = "README-DE.md"


def require(condition: object, reason: str) -> None:
    if not condition:
        raise ValueError(reason)


def deployment_floor(native: str, operating_system: str) -> str:
    """Never claim an older system than this native verification host."""
    require(native == LOCK["macos"]["native_target"], "Review native macOS target")
    require(
        re.fullmatch(r"\d+\.\d+(?:\.\d+)?", operating_system), "Invalid macOS version"
    )
    parts = [int(x) for x in operating_system.split(".")]
    if len(parts) == 2:
        parts.append(0)
    require(parts >= [int(x) for x in native.split(".")], "Unsupported build host")
    return ".".join(map(str, parts))


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def member(z: ZipFile, name: str) -> str:
    checksum = hashlib.sha256()
    with z.open(name) as stream:
        while chunk := stream.read(1024 * 1024):
            checksum.update(chunk)
    return checksum.hexdigest()


def fingerprint(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args])


def inventory(z: ZipFile) -> set[str]:
    names = z.namelist()
    require(len(names) == len({n.casefold() for n in names}), "Duplicate ZIP entries")
    for n in names:
        require(
            not set(n.split("/")) & {"", ".", ".."} and not re.search(r"[:\\\r\n]", n),
            f"Unsafe ZIP entry {n}",
        )
    return set(names)


def reusable(z: ZipFile) -> dict[str, str]:
    """The enclosing archive must already match the reviewed SHA-256."""
    names = inventory(z)
    rows = z.read("SHA256SUMS").decode().splitlines()
    hashes = {line[66:]: line[:64] for line in rows}
    require(
        len(rows) == len(hashes) and hashes.keys() == names - {"SHA256SUMS"},
        "Incomplete input manifest",
    )
    upstream = json.loads(z.read("UPSTREAM.json"))
    require(
        len(upstream) == 27
        and set(upstream) == {n for n in names if n.startswith("Upstream/")},
        "Incomplete upstream inventory",
    )
    for n, data in upstream.items():
        require(
            data["url"].startswith("https://")
            and data["sha256"] == hashes[n]
            and data.get("upstream_sha256") in (None, hashes[n]),
            f"Bad provenance for {n}",
        )
    groups = {
        "Notices/Python/": 204,
        "Notices/Qt/": 473,
        "Notices/PDF/": 2564,
        "Provenance/": 3,
    }
    for prefix, count in groups.items():
        require(
            sum(n.startswith(prefix) for n in names) == count, f"Incomplete {prefix}"
        )
    return {
        n: h
        for n, h in hashes.items()
        if n == "UPSTREAM.json" or n in upstream or n.startswith(tuple(groups))
    }


def stable_entry(name: str) -> ZipInfo:
    """Keep retry checksums reproducible across clocks and runner platforms."""
    entry = ZipInfo(name)
    entry.create_system = 3
    entry.external_attr = 0o100644 << 16
    return entry


def dependencies(path: Path) -> None:
    if not path.exists() or digest(path) != LOCK["sha256"]:
        path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["curl", "-fLsS", "--retry", "3", "-o", str(path), LOCK["url"]], check=True
        )
        require(digest(path) == LOCK["sha256"], "Dependency archive checksum mismatch")


class Target:
    def __init__(self, revision: str, version: str) -> None:
        require(
            re.fullmatch("[0-9a-f]{40}", revision)
            and git("rev-parse", "HEAD").decode().strip() == revision,
            "Expected full checked-out revision",
        )
        config = tomllib.loads(git("show", revision + ":pyproject.toml").decode())
        require(
            re.fullmatch(r"\d+\.\d+\.\d+a\d+", version)
            and config["project"]["version"] == version,
            "Incorrect release version",
        )
        for group, pins in LOCK["groups"].items():
            require(
                config["dependency-groups"][group] == pins,
                "Review corresponding sources before changing dependencies",
            )
        self.revision = revision
        self.version = version
        self.display = version.replace("a", " Alpha ")
        self.tag = "v" + version.replace("a", "-alpha.")
        self.binary = f"{APP}-{self.tag[1:]}-Windows-x64.zip"
        self.setup = self.binary.removesuffix(".zip") + "-Setup.exe"
        self.source = f"{APP}-Sources-{revision[:12]}.zip"
        self.windows_files = {
            self.binary,
            self.setup,
            self.binary + ".sha256",
            self.setup + ".sha256",
            "build.json",
            "installer.json",
        }
        self.files = {
            README,
            self.binary,
            self.setup,
            self.setup + ".sha256",
            self.source,
            self.binary + ".sha256",
            self.source + ".sha256",
        }

        self.macs = {
            arch: f"{APP}-{self.tag[1:]}-macOS-{label}.dmg"
            for arch, label in (("x86_64", "Intel"), ("arm64", "Apple-Silicon"))
        }
        self.public_files = self.files | {
            n for name in self.macs.values() for n in (name, name + ".sha256")
        }

    def mac_receipt(
        self, arch: str, run: str, receipt: bytes, checksum: str, sidecar: bytes
    ) -> None:
        """Bind a native test receipt and exact sidecar to the hosted image."""
        record = json.loads(receipt)
        name = self.macs[arch]
        require(
            record["revision"] == self.revision
            and record["version"] == self.version
            and record["run"] == run
            and record["arch"] == arch
            and record["signing"] == "ad-hoc"
            and re.fullmatch(r"[a-f0-9]{64}", checksum)
            and record["sha256"] == checksum
            and record.get("qt") == LOCK["macos"]["bindings"]
            and record.get("native_target") == LOCK["macos"]["native_target"]
            and type(record.get("native_count")) is int
            and record["native_count"] > 0
            and isinstance(record.get("macos"), str)
            and record["minimum"]
            == deployment_floor(record["native_target"], record["macos"])
            and sidecar == f"{checksum}  {name}\n".encode(),
            f"Invalid macOS evidence for {arch}",
        )

    def receipt(self, raw: bytes, portable: str, setup: str) -> bytes:
        """Bind both downloads to the same build and reviewed compiler."""
        return json.dumps(
            {
                "revision": self.revision,
                "version": self.version,
                "run": json.loads(raw)["run"],
                "compiler": LOCK["inno"],
                "signed": False,
                "sha256": {self.binary: portable, self.setup: setup},
            },
            sort_keys=True,
            indent=2,
        ).encode()

    def windows(self, path: Path, run: str) -> tuple[bytes, bytes]:
        with ZipFile(path) as z:
            names = inventory(z)
            # The post-Alpha 4 driver art is an exact addition to the reviewed
            # baseline. Neither an omitted file nor any other extra path passes.
            artwork = {INTERNAL + p: h for p, h in LOCK["driver_artwork"].items()}
            for name, expected in artwork.items():
                require(
                    name in names
                    and hashlib.sha256(z.read(name).replace(b"\r\n", b"\n")).hexdigest()
                    == expected,
                    f"Missing or changed driver artwork {name}",
                )
            normalized = sorted(
                n.replace(
                    f"loudspeakerstudio-{self.version}.dist-info",
                    "loudspeakerstudio.dist-info",
                )
                for n in names - artwork.keys()
            )
            require(
                fingerprint(normalized) == LOCK["paths"],
                "Unreviewed Windows file inventory",
            )
            inputs = {
                n: member(z, n)
                for n in names
                if n.lower().endswith((".dll", ".pyd"))
                or n.startswith(ROOT + "licenses/")
            }
            require(
                fingerprint(inputs) == LOCK["native_and_licenses"],
                "Changed native dependencies or license texts",
            )
            raw = z.read(INTERNAL + "build.json")
            meta = json.loads(raw)
            expected = {
                "revision": self.revision,
                "version": self.version,
                "packages": LOCK["packages"] | {APP: self.version},
                "python": LOCK["python"],
                "signed": False,
            }
            require(
                all(meta[k] == v for k, v in expected.items())
                and re.fullmatch(re.escape(run) + r"\.[1-9]\d*", meta["run"]),
                "Wrong Windows build identity",
            )
            require(
                self.source.encode() in z.read(ROOT + "SOURCE-CODE.txt")
                and self.revision.encode() in z.read(ROOT + "SOURCE-CODE.txt"),
                "Wrong corresponding source reference",
            )
            for dest, original in [
                (README, "docs/windows-alpha-de.md"),
                ("LICENSE.txt", "LICENSE"),
                ("THIRD-PARTY.md", "tools/windows/THIRD-PARTY.md"),
                ("licenses/LGPL-3.0.txt", "tools/windows/LGPL-3.0.txt"),
            ]:
                require(
                    z.read(ROOT + dest).replace(b"\r\n", b"\n")
                    == git("show", self.revision + ":" + original),
                    dest,
                )
            for prefix in (ROOT, ROOT + "app/"):
                require(
                    self.display.encode("utf-16le") in z.read(prefix + APP + ".exe"),
                    "Incorrect executable version",
                )
            require(z.testzip() is None, "Windows archive CRC error")
            print("Verified Windows inventory", len(names), meta["run"])
            return raw, z.read(ROOT + README)

    def project(self) -> dict[str, bytes]:
        tree = {
            name: entry.split()[2]
            for line in git("ls-tree", "-r", self.revision).decode().splitlines()
            for entry, name in [line.split("\t", 1)]
        }
        with ZipFile(io.BytesIO(git("archive", "--format=zip", self.revision))) as z:
            files = {f.filename: z.read(f) for f in z.infolist() if not f.is_dir()}
        require(tree.keys() == files.keys(), "Incomplete Git archive")
        for n, b in files.items():
            require(
                hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()
                == tree[n],
                f"Git content mismatch {n}",
            )
        return {ROOT + n: b for n, b in files.items()}

    def prepare(self, build: Path, out: Path, cache: Path, run: str) -> None:
        require(
            {p.name for p in build.iterdir()} == self.windows_files,
            "Incomplete Windows artifact",
        )
        binary = build / self.binary
        checksum = digest(binary)
        require(
            (build / (self.binary + ".sha256")).read_text().split()
            == [checksum, self.binary],
            "Invalid Windows checksum",
        )
        raw, guide = self.windows(binary, run)
        require((build / "build.json").read_bytes() == raw, "Mismatched build manifest")
        setup = build / self.setup
        setup_hash = digest(setup)
        receipt = self.receipt(raw, checksum, setup_hash)
        require(
            (build / (self.setup + ".sha256")).read_text().split()
            == [setup_hash, self.setup]
            and (build / "installer.json").read_bytes() == receipt,
            "Mismatched installer checksum or build receipt",
        )
        dependencies(cache)
        out.mkdir()
        shutil.copyfile(binary, out / self.binary)
        shutil.copyfile(setup, out / self.setup)
        (out / README).write_bytes(guide)
        readme = (
            f"# {APP} {self.display} source companion\n\nCommit {self.revision}\n\n"
            f"Windows build {json.loads(raw)['run']}\n\n"
            f"Windows ZIP SHA-256 {checksum}\n\n"
            f"Windows installer SHA-256 {setup_hash}\n\n"
        )
        files = self.project() | {
            "build.json": raw,
            "installer.json": receipt,
            "README.md": readme.encode() + (HERE / "source-guide.md").read_bytes(),
        }
        with (
            ZipFile(cache) as base,
            ZipFile(out / self.source, "x", compression=ZIP_STORED) as z,
        ):
            hashes = reusable(base)
            for n in hashes:
                with (
                    base.open(n) as src,
                    z.open(stable_entry(n), "w", force_zip64=True) as dst,
                ):
                    shutil.copyfileobj(src, dst, 1024 * 1024)
            append_sources(z, hashes, cache.parent, LOCK["macos"]["sources"])
            for n, b in files.items():
                z.writestr(stable_entry(n), b)
                hashes[n] = hashlib.sha256(b).hexdigest()
            z.writestr(
                stable_entry("SHA256SUMS"),
                "".join(f"{h}  {n}\n" for n, h in sorted(hashes.items())),
            )
        with ZipFile(out / self.source) as z:
            require(
                inventory(z) == hashes.keys() | {"SHA256SUMS"}, "Incomplete companion"
            )
            require(
                {
                    line[66:]: line[:64]
                    for line in z.read("SHA256SUMS").decode().splitlines()
                }
                == hashes,
                "Invalid companion manifest",
            )
            for n, h in hashes.items():
                require(member(z, n) == h, f"Corrupt member {n}")
            print("Verified corresponding sources", len(hashes))
        for n, h in [
            (self.binary, checksum),
            (self.setup, setup_hash),
            (self.source, digest(out / self.source)),
        ]:
            (out / (n + ".sha256")).write_text(f"{h}  {n}\n")

    def verify(
        self, out: Path, run: str, *, complete: bool = False
    ) -> dict[str, tuple[int, str]]:
        require(
            {p.name for p in out.iterdir()}
            == (self.public_files if complete else self.files),
            "Unexpected release inventory"
            if complete
            else "Expected exactly seven assets",
        )
        assets = {
            p.name: (p.stat().st_size, "sha256:" + digest(p)) for p in out.iterdir()
        }
        for name in (
            self.binary,
            self.source,
            self.setup,
            *(self.macs.values() if complete else ()),
        ):
            require(
                (out / (name + ".sha256")).read_text()
                == f"{assets[name][1][7:]}  {name}\n",
                f"Invalid checksum {name}",
            )
        raw, guide = self.windows(out / self.binary, run)
        require((out / README).read_bytes() == guide, "Installation guide mismatch")
        with ZipFile(out / self.source) as z:
            installer_hash = assets[self.setup][1][7:]
            require(
                z.read("build.json") == raw
                and z.read("installer.json")
                == self.receipt(raw, assets[self.binary][1][7:], installer_hash)
                and installer_hash.encode() in z.read("README.md")
                and assets[self.binary][1][7:].encode() in z.read("README.md"),
                "Mismatched source companion",
            )
        return assets
