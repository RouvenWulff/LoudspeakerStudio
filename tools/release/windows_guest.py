"""Parallels guest worker. Only execute the host-digested copy via hybrid_windows."""

import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from importlib import import_module
from pathlib import Path
from typing import Any
from zipfile import ZipFile


def require(condition: object, reason: str) -> None:
    if not condition:
        raise RuntimeError(reason)


def sha(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def run(*args: str | Path, timeout: int = 900) -> None:
    subprocess.run(args, check=True, timeout=timeout)


def personal() -> bytes:
    """Compare local application files and user registry entries, never export them."""
    winreg = import_module("winreg")

    def snapshot(key: Any) -> list[Any]:
        subkeys, values, _ = winreg.QueryInfoKey(key)
        rows: list[Any] = [winreg.EnumValue(key, i) for i in range(values)]
        for i in range(subkeys):
            name = winreg.EnumKey(key, i)
            with winreg.OpenKey(key, name) as child:
                rows.append((name, snapshot(child)))
        return rows

    state = hashlib.sha256()
    for path in [
        "LoudspeakerStudio",
        "LoudspeakerStudio.Windows.x64",
        *("Classes\\" + kind for kind in (".lss", ".lssd", ".lssl")),
    ]:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Software\\" + path) as key:
                state.update(repr((path, snapshot(key))).encode())
        except FileNotFoundError:
            continue
    for folder in ("LoudspeakerStudio", "Programs/LoudspeakerStudio"):
        root = Path(os.environ["LOCALAPPDATA"]) / folder
        for file in sorted(root.rglob("*")):
            if file.is_file():
                require(
                    not file.is_symlink() and file.resolve().is_relative_to(root),
                    "Personal path alias",
                )
                state.update(str(file).encode())
                state.update(sha(file).encode())
    return state.digest()


def interpreter(work: Path) -> Path:
    """Keep the original NuGet installation intact and use the exact audited DLL."""
    base = Path(sys.base_prefix)
    copy = work / "python"
    dll = work / "sqlite3.dll"
    reviewed = "ef18d4493faf4c0d0674fe472dc8eec246f4dd22043d851997a3e3e5c868e9b5"
    local = "9044e1dea980cd0514dc2e266e039320e35b00c6326fd2c2d14c6b3301c8518d"
    require(sha(dll) == reviewed, "Unreviewed SQLite library")
    require(
        base.resolve() == base and not work.is_relative_to(base), "Unsafe CPython root"
    )
    shutil.copytree(
        base,
        copy,
        ignore=shutil.ignore_patterns(
            "site-packages", "__pycache__", "sqlite3.dll", "Doc", "tcl"
        ),
    )
    matches = [
        p for p in (base / "sqlite3.dll", base / "DLLs/sqlite3.dll") if p.is_file()
    ]
    require(
        len(matches) == 1 and sha(matches[0]) in {local, reviewed},
        "Unknown CPython runtime",
    )
    destination = copy / matches[0].relative_to(base)
    with dll.open("rb") as source, destination.open("xb") as target:
        shutil.copyfileobj(source, target)
    require(sha(destination) == reviewed, "Invalid SQLite copy")
    return copy / "python.exe"


def environment(work: Path, cache: Path) -> Path:
    """Create a fresh editable venv. Verify every wheel before offline installation."""
    cache.mkdir(parents=True, exist_ok=True)
    require(cache.resolve() == cache, "Wheel directory alias")
    pins = json.loads(Path("tools/release/windows-wheels.json").read_bytes())
    wheels = []
    for name, signature in pins.items():
        path = cache / name
        if not path.exists():
            project, version = name.split("-")[:2]
            run(
                sys.executable,
                "-I",
                "-m",
                "pip",
                "--isolated",
                "download",
                "--no-deps",
                "--only-binary=:all:",
                "--no-cache-dir",
                "--dest",
                cache,
                f"{project}=={version}",
            )
        require(not path.is_symlink() and sha(path) == signature, f"Bad wheel {name}")
        wheels.append(path)
    env = work / "v"
    run(interpreter(work), "-I", "-m", "venv", "--without-pip", env)
    python = env / "Scripts/python.exe"
    run(
        sys.executable,
        "-I",
        "-m",
        "pip",
        "--isolated",
        "--python",
        python,
        "install",
        "--no-index",
        "--no-deps",
        "--no-compile",
        *wheels,
    )
    run(
        python,
        "-I",
        "-m",
        "pip",
        "install",
        "--no-build-isolation",
        "--no-deps",
        "--no-index",
        "--editable",
        ".",
    )
    run(python, "-m", "pip", "check")
    run(
        python,
        "-I",
        "-c",
        "import ctypes,sqlite3,sys,pathlib,hashlib; k=ctypes.windll.kernel32; "
        "k.GetModuleHandleW.restype=ctypes.c_void_p; "
        "h=ctypes.c_void_p(k.GetModuleHandleW('sqlite3.dll')); "
        "buf=ctypes.create_unicode_buffer(32768); "
        "assert h and k.GetModuleFileNameW(h,buf,len(buf)); "
        "p=pathlib.Path(buf.value); assert p.is_relative_to(sys.base_prefix); "
        "assert sqlite3.sqlite_version=='3.50.4' and "
        "hashlib.sha256(p.read_bytes()).hexdigest()==sys.argv[1]; "
        "print('Loaded audited SQLite', sqlite3.sqlite_version,sys.argv[1])",
        sha(work / "sqlite3.dll"),
    )
    os.environ["PATH"] = str(python.parent) + os.pathsep + os.environ["PATH"]
    return python


def native(work: Path) -> Path:
    """Validate compiler, policy harness and the signed prerequisite without UAC."""
    with ZipFile(work / "llvm.zip") as archive:
        archive.extractall(work)
    (llvm,) = work.glob("llvm-mingw-*/bin")
    os.environ["LSS_WINDOWS_LLVM"] = str(llvm)
    clang = llvm / "x86_64-w64-mingw32-clang.exe"
    run(clang, "--version")
    flags = ["-O1", "-Wall", "-Wextra", "-Werror"]
    run(clang, *flags, "tools/windows/test_runtime.c", "-o", "test_runtime.exe")
    run(Path.cwd() / "test_runtime.exe")
    checker = Path.cwd() / "redist-check.exe"
    run(
        clang,
        *flags,
        "-municode",
        "tools/windows/redist_check.c",
        "-o",
        checker,
        "-lwintrust",
        "-lcrypt32",
        "-lversion",
    )
    run(checker, work / "VC_redist.x64.exe")
    for negative in (Path(os.environ["SystemRoot"]) / "System32/cmd.exe", checker):
        require(
            subprocess.run([checker, negative], timeout=120).returncode in {1, 2},
            "Unrelated or unsigned input accepted",
        )
    installer = work / "inno.exe"
    pin = json.loads(Path("tools/release/inputs.json").read_bytes())["inno"]
    require(sha(installer) == pin["sha256"], "Installer mismatch")
    os.environ["LSS_INNO"] = str(installer)
    os.environ["LSS_PUBLISHER"] = pin["publisher"]
    run(
        "powershell.exe",
        "-NoProfile",
        "-NonInteractive",
        "-Command",
        "$s=Get-AuthenticodeSignature -LiteralPath $env:LSS_INNO; "
        "if ($s.Status -ne 'Valid' -or $s.SignerCertificate.GetNameInfo("
        "'SimpleName',$false) -ne $env:LSS_PUBLISHER) {exit 1}",
    )
    folder = work / "compiler"
    flags = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"]
    run(
        installer,
        *flags,
        "/PORTABLE=1",
        "/CURRENTUSER",
        "/SP-",
        "/NOICONS",
        "/NOCLOSEAPPLICATIONS",
        "/DIR=" + str(folder),
    )
    compiler = folder / "ISCC.exe"
    run(compiler, "/O" + str(work), "tools/windows/test-runtime-flow.iss")
    run(work / "runtime-test.exe", *flags)
    return compiler


def execute(work: Path, request: dict[str, Any], shared: Path) -> None:
    revision = request["revision"]
    stage = request["stage"]
    dev = Path.cwd()
    original = os.environ.copy()
    running = subprocess.check_output(
        [
            "tasklist.exe",
            "/fi",
            "imagename eq LoudspeakerStudio.exe",
            "/fo",
            "csv",
            "/nh",
        ]
    )
    require(
        b"loudspeakerstudio.exe" not in running.lower(), "LoudspeakerStudio is in use"
    )
    for key in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP"):
        path = work / key
        path.mkdir()
        os.environ[key] = str(path)
    tempfile.tempdir = str(work / "TEMP")
    os.environ.update(
        GIT_CONFIG_NOSYSTEM="1",
        GIT_TERMINAL_PROMPT="0",
        PYTHONUTF8="1",
        PYTHONNOUSERSITE="1",
        PYTHONUNBUFFERED="1",
        LSS_REVISION=revision,
        QT_QPA_FONTDIR=str(Path(os.environ["SystemRoot"]) / "Fonts"),
    )
    for name, signature in request["files"].items():
        require(Path(name).name == name and ":" not in name, "Invalid input")
        if name != "guest.py":
            shutil.copyfile(shared / name, work / name)
            require(sha(work / name) == signature, f"Changed input {name}")
    with ZipFile(work / "git.zip") as archive:
        archive.extractall(work / "git")
    git = work / "git/cmd/git.exe"
    os.environ["PATH"] = str(git.parent) + os.pathsep + os.environ["PATH"]
    source = work / "s"
    run(git, "init", source)
    os.chdir(source)
    run(git, "config", "core.autocrlf", "false")
    run(git, "fetch", "--no-tags", work / "source.bundle", "HEAD")
    run(git, "checkout", "--detach", revision)
    run(git, "fsck", "--no-progress")
    require(
        subprocess.check_output([git, "rev-parse", "HEAD"]).decode().strip()
        == revision,
        "Wrong checkout",
    )
    lock = json.loads(Path("tools/release/inputs.json").read_bytes())
    require(platform.python_version() == lock["python"], "Wrong Windows Python")
    require(not subprocess.check_output([git, "status", "--porcelain"]), "Dirty guest")
    python = environment(work, dev / "h-cache-v2/wheels")
    result = work / "result"
    result.mkdir()
    start = time.monotonic()
    if stage == "validate":
        site = work / "v/Lib/site-packages"
        shutil.copyfile("tools/release/windows_guard.py", site / "_lss_guard.py")
        (site / "_lss_guard.pth").write_text(
            "import os; exec('try:\\n import _lss_guard\\n _lss_guard.activate()\\n"
            "except BaseException:\\n import traceback\\n traceback.print_exc()"
            "\\n os._exit(78)')\n",
            encoding="ascii",
        )
        # Keep the pytest cache inside this private campaign.
        os.environ.update(
            QT_QPA_PLATFORM="offscreen",
            LSS_WINDOWS_ROOT=str(work),
            PYTEST_ADDOPTS=f'-o "cache_dir={work.as_posix()}/pytest-cache"',
        )
        for mode in ("-I", "-IB"):
            run(
                python,
                mode,
                "-c",
                "import loudspeakerstudio, _lss_guard; _lss_guard.probe()",
            )
        run(python, "-m", "tools.release.hybrid_tests", "windows", result, timeout=9000)
    else:
        folder = Path("dist/alpha")
        times = {}
        if stage == "build":
            compiler = native(work)
            times["native"] = time.monotonic() - start
            os.environ.update(
                GITHUB_SHA=revision,
                GITHUB_RUN_ID=str(int(revision[:12], 16)),
                GITHUB_RUN_ATTEMPT="1",
                ImageVersion=f"Local-Windows-11-{platform.version()}",
                LSS_LOCAL_BUNDLE="1",
            )
            start = time.monotonic()
            run(python, "tools/windows/windows_bundle.py", timeout=2100)
            times["portable"] = time.monotonic() - start
            start = time.monotonic()
            run(python, "-m", "tools.release.installer", compiler, timeout=1200)
            times["installer"] = time.monotonic() - start
            shutil.copytree(folder, result / "files")
        elif stage == "verify":
            folder.mkdir(parents=True)
            for name in request["files"]:
                if name not in ("guest.py", "source.bundle", "git.zip", "sqlite3.dll"):
                    shutil.copyfile(work / name, folder / name)
            require(
                disposable(original),
                "Protected profile. Need a clean LSSReleaseTest VM.",
            )
            for key in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA"):
                if key in original:
                    os.environ[key] = original[key]
            os.environ.update(
                LSS_DISPOSABLE_PROFILE="1",
                RUNNER_TEMP=str(work / "TEMP"),
                LSS_BUILD_TEST="1",
                LSS_RUNNER_CLIPBOARD_TEST="1",
            )
            # Exercise the native clipboard only on the dedicated disposable guest.
            run(
                python,
                "-c",
                "import json,sys,pathlib; sys.path.insert(0,'tools/windows'); "
                "import windows_bundle as bundle; folder=pathlib.Path('dist/alpha'); "
                "m=json.loads((folder/'build.json').read_bytes()); "
                "bundle.verify(next(folder.glob('*.zip')), "
                "'Windows x64 #'+m['run']+' · '+m['revision'][:12])",
            )
            run(
                "pwsh.exe",
                "-NoProfile",
                "-NonInteractive",
                "-File",
                "tools/windows/verify-install.ps1",
                timeout=1800,
            )
            times["lifecycle"] = time.monotonic() - start
        else:
            raise RuntimeError("Unknown task")
        report = dict(
            revision=revision,
            files={p.name: sha(p) for p in folder.iterdir()},
            lifecycle=stage == "verify",
            seconds=times,
            python=platform.python_version(),
            platform=platform.version(),
            tools=request["files"],
        )
        (result / f"windows-{stage}.json").write_text(json.dumps(report, indent=2))
    run(git, "diff", "--exit-code", "HEAD")
    shutil.copytree(result, shared / "result")
    os.chdir(dev)


def disposable(env: dict[str, str]) -> bool:
    return (
        env.get("LSS_DISPOSABLE_VM") == "installer-lifecycle"
        and env.get("USERNAME") == "LSSReleaseTest"
        and env.get("USERPROFILE") == r"C:\Users\LSSReleaseTest"
        and shutil.which("pwsh.exe") is not None
    )


def main() -> None:
    msvcrt = import_module("msvcrt")

    require(
        platform.system() == "Windows"
        and platform.machine() == "AMD64"
        and int(platform.version().split(".")[2]) >= 22000,
        "Windows 11 x64 required",
    )
    dev = Path.cwd()
    require(
        dev.resolve() == dev and dev.name == "LoudspeakerStudioDev", "Unsafe VM folder"
    )
    shared = Path(sys.argv[1]).resolve().parent
    request = (shared / "request.json").read_bytes()
    require(hashlib.sha256(request).hexdigest() == sys.argv[2], "Invalid request")
    data = json.loads(request)
    with (dev / "task.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        if data["stage"] == "verify" and not disposable(dict(os.environ)):
            raise RuntimeError(
                "Protected VM. Need a dedicated disposable installer profile."
            )
        if data["stage"] == "verify":
            user = (
                subprocess.check_output(
                    [str(Path(os.environ["SystemRoot"]) / "System32/whoami.exe")],
                    text=True,
                )
                .strip()
                .lower()
            )
            require(
                user == os.environ["COMPUTERNAME"].lower() + r"\lssreleasetest",
                "Incorrect Windows account",
            )
            require(
                not (
                    Path(os.environ["LOCALAPPDATA"]) / "Programs/LoudspeakerStudio"
                ).exists()
                and not (
                    Path(os.environ["LOCALAPPDATA"]) / "LoudspeakerStudio"
                ).exists(),
                "Nonempty Windows test account",
            )
        before = personal() if data["stage"] != "verify" else None
        original = dict(os.environ)
        try:
            # A nested pytest process must not discover the development
            # checkout's pyproject, tools or plugins. Use a fresh sibling.
            with tempfile.TemporaryDirectory(
                dir=dev.parent, prefix="LSS-H-"
            ) as directory:
                try:
                    execute(Path(directory), data, shared)
                finally:
                    os.chdir(dev)
        finally:
            os.environ.update(original)
            if before is not None:
                require(before == personal(), "Personal profile changed")
                print("Protected settings and installation unchanged")


if __name__ == "__main__":
    main()
