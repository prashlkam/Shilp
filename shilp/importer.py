"""आयातक — import hook so Shilp modules can आयात each other.

A MetaPathFinder that resolves `आयात मेरा_मॉड्यूल` to `मेरा_मॉड्यूल.shilp`
(or a package directory with `__init__.shilp`) on sys.path, transpiles it and
executes it. Each module may be in a different language. Regular Python imports are untouched — Shilp programs can import
any Python module or pip package as-is.
"""

import sys
from importlib.abc import Loader, MetaPathFinder
from importlib.machinery import ModuleSpec
from pathlib import Path

from . import bhasha, nidhi, truti
from .transpiler import shilp_se_python


class ShilpLoader(Loader):
    def __init__(self, path: Path):
        self.path = Path(path)

    def create_module(self, spec):
        return None  # default module creation

    def get_source(self, fullname):
        return self.path.read_text(encoding="utf-8")

    def exec_module(self, module):
        source = self.get_source(module.__name__)
        pack = bhasha.for_source(source, self.path)
        py = shilp_se_python(source, str(self.path), pack)
        code = truti.compile_karo(py, source, str(self.path), pack)
        module.__dict__["__builtins__"] = nidhi.builtins_for(pack)
        exec(code, module.__dict__)


class ShilpFinder(MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        name = fullname.rpartition(".")[2]
        dirs = path if path is not None else sys.path
        for entry in dirs:
            base = Path(entry or ".")
            f = base / f"{name}.shilp"
            if f.is_file():
                spec = ModuleSpec(fullname, ShilpLoader(f), origin=str(f))
                spec.has_location = True
                return spec
            pkg = base / name / "__init__.shilp"
            if pkg.is_file():
                spec = ModuleSpec(fullname, ShilpLoader(pkg), origin=str(pkg), is_package=True)
                spec.has_location = True
                spec.submodule_search_locations = [str(base / name)]
                return spec
        return None


def sthapit_karo() -> None:
    """Register the .shilp import hook (idempotent)."""
    if not any(isinstance(f, ShilpFinder) for f in sys.meta_path):
        sys.meta_path.append(ShilpFinder())
