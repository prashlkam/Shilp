"""Build the standalone program for this operating system.

    python tools/build_binary.py [output folder]     (default: dist/bin)

Run it with the Python version to bundle, in an environment with PyInstaller
installed. The result needs no Python: it contains Python's standard library
(except tkinter) and every language pack in packs/, ready for `shilp lang add`.
"""

import pkgutil
import sys
import tempfile
from pathlib import Path

import PyInstaller.__main__

MOOL = Path(__file__).resolve().parent.parent
CHHODO = {"tkinter", "turtle", "turtledemo", "idlelib", "test", "ensurepip", "venv", "antigravity", "this"}

# A bundled program starts without Python's `site` module, which is what
# normally provides help().
BOOT = """\
import builtins, _sitebuiltins
builtins.help = _sitebuiltins._Helper()
from shilp.cli import main
main()
"""


def modules() -> list[str]:
    names = sorted(n for n in sys.stdlib_module_names - CHHODO if not n.startswith("_"))
    for name in ("asyncio", "collections", "concurrent", "email", "encodings", "html", "http", "importlib",
                 "json", "logging", "multiprocessing", "unittest", "urllib", "xml"):
        package = __import__(name)
        names += [m.name for m in pkgutil.walk_packages(package.__path__, f"{name}.") if "__main__" not in m.name]
    return names


def main() -> None:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else MOOL / "dist" / "bin").resolve()
    with tempfile.TemporaryDirectory() as tmp:
        boot = Path(tmp) / "shilp_boot.py"
        boot.write_text(BOOT, encoding="utf-8")
        args = [str(boot), "--onefile", "--name=shilp", "--noconfirm", "--log-level=WARN",
                f"--paths={MOOL}",
                f"--add-data={MOOL}/shilp/shabdkosh/*.toml:shilp/shabdkosh",
                f"--distpath={out}", f"--workpath={tmp}/build", f"--specpath={tmp}"]
        args += [f"--hidden-import={m}" for m in modules()]
        args += [f"--exclude-module={m}" for m in sorted(CHHODO)]
        for pack in MOOL.glob("packs/*/*/pack.toml"):
            args.append(f"--add-data={pack}:{pack.parent.relative_to(MOOL)}")
        PyInstaller.__main__.run(args)


if __name__ == "__main__":
    main()
