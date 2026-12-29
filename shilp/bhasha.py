"""भाषा — finding, choosing and installing language packs.

Two separate settings:

  source language   which keywords a file uses:
                    `# shilp: ta` marker > shilp.toml > --lang > SHILP_LANG
                    > user default > Hindi
  display language  errors, help and prompts:
                    --lang > SHILP_LANG > user default > Hindi

A file's own marker always wins, so a marked program means the same thing on
every computer.
"""

import hashlib
import io
import json
import os
import re
import sys
import tomllib
import urllib.error
import urllib.request
import zipfile
from importlib import metadata, util
from pathlib import Path

from . import shabdkosh
from .shabdkosh import HINDI, Pack, PackTruti

#: Languages with a pack, for lookup by name: code → (English, native).
JNAT = {
    "hi": ("Hindi", "हिन्दी"),
    "bn": ("Bengali", "বাংলা"),
    "gu": ("Gujarati", "ગુજરાતી"),
    "kn": ("Kannada", "ಕನ್ನಡ"),
    "ml": ("Malayalam", "മലയാളം"),
    "mr": ("Marathi", "मराठी"),
    "or": ("Odia", "ଓଡ଼ିଆ"),
    "pa": ("Punjabi", "ਪੰਜਾਬੀ"),
    "ta": ("Tamil", "தமிழ்"),
    "te": ("Telugu", "తెలుగు"),
    "ur": ("Urdu", "اردو"),
}
_CODE = re.compile(r"[a-z]{2,3}(-[a-z]{4})?")
_MARKER = re.compile(r"^[ \t]*#.*?\bshilp:[ \t]*([A-Za-z-]+)")
_MAX_PACK = 1 << 20  # 1 MiB; real packs are around 30 KB

#: Set by the CLI from --lang, SHILP_LANG and the user's settings.
default_code = "hi"
_cache: dict[str, Pack] = {"hi": HINDI}


class BhashaTruti(ImportError):
    """A language is unknown, not installed or invalid. Already translated."""


def _ui(key: str, *args) -> str:
    return shabdkosh.display().ui(key, *args)


# --- where things live -----------------------------------------------------


def ghar() -> Path:
    """Folder for the user's settings and packs. SHILP_HOME overrides it."""
    if env := os.environ.get("SHILP_HOME"):
        return Path(env)
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / "shilp"


def _likho(path: Path, text: str) -> None:
    """Write a whole file or nothing, so an interrupted write can't corrupt it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def _setting(path: Path) -> str | None:
    """The `language` value of a settings file, or None."""
    try:
        value = tomllib.loads(path.read_text(encoding="utf-8")).get("language")
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None
    return value if isinstance(value, str) else None


def _pip_packs() -> dict[str, Path]:
    """Packs installed with pip, located without importing them."""
    found = {}
    for ep in metadata.entry_points(group="shilp.packs"):
        try:
            spec = util.find_spec(ep.value) if ep.value.isidentifier() else None
        except (ImportError, ValueError):
            continue
        for folder in (spec and spec.submodule_search_locations) or ():
            if (path := Path(folder) / "pack.toml").is_file():
                found[ep.name] = path
    return found


def installed() -> dict[str, Path | None]:
    """code → pack file. Hindi, which is built in, maps to None."""
    found: dict[str, Path | None] = dict(_pip_packs())
    folder = ghar() / "packs"
    if folder.is_dir():
        found |= {p.stem: p for p in folder.glob("*.toml") if _CODE.fullmatch(p.stem)}
    return dict(sorted((found | {"hi": None}).items()))


# --- choosing a language ---------------------------------------------------


def code_for(name: str) -> str:
    """Accept a code, an English name or a native name."""
    wanted = shabdkosh.maanak(name.strip()).casefold()
    for code, names in JNAT.items():
        if wanted in (code, *(shabdkosh.maanak(n).casefold() for n in names)):
            return code
    if _CODE.fullmatch(wanted):
        return wanted
    raise BhashaTruti(_ui("lang_unknown", name))


def get(name: str) -> Pack:
    code = code_for(name)
    if code not in _cache:
        path = installed().get(code)
        if path is None:
            raise BhashaTruti(_ui("lang_missing", code, f"shilp lang add {code}"))
        _cache[code] = _parho(path.read_text(encoding="utf-8"), code)
    return _cache[code]


def _parho(text: str, code: str | None = None) -> Pack:
    try:
        pack = Pack.from_text(text)
        if code and pack.code != code:
            raise PackTruti(f"expected {code!r}, found {pack.code!r}")
        return pack
    except PackTruti as e:
        raise BhashaTruti(_ui("lang_invalid", e)) from None


def configure(cli_lang: str | None) -> None:
    """Apply --lang, SHILP_LANG and the user's saved default."""
    global default_code
    user = _setting(ghar() / "config.toml")
    if user:
        # Show even a "not installed" error in the user's language if possible.
        try:
            shabdkosh.set_display(get(user))
        except BhashaTruti:
            user = None
    chosen = cli_lang or os.environ.get("SHILP_LANG") or user
    if chosen:
        pack = get(chosen)
        shabdkosh.set_display(pack)
        default_code = pack.code


def marker(source: str) -> str | None:
    """Language named by a `# shilp: ta` comment in the first two lines."""
    for line in source.split("\n", 2)[:2]:
        if m := _MARKER.match(line.lstrip("\ufeff")):
            return m[1].lower()
    return None


def _project(path: str | Path) -> str | None:
    for folder in Path(path).resolve().parents:
        if (f := folder / "shilp.toml").is_file():
            return _setting(f)
    return None


def for_source(source: str, path: str | Path | None = None) -> Pack:
    return get(marker(source) or (path and _project(path)) or default_code)


def looks_like(source: str, used: Pack) -> Pack | None:
    """For an unmarked file that failed: another installed language whose
    keywords fit it clearly better, if any."""
    if marker(source):
        return None
    words = [shabdkosh.maanak(w) for w in re.findall(r"[^\s!-/:-@\[-^`{-~]+", source)]

    def score(pack: Pack) -> int:
        return sum(w in pack.keywords or w in pack.builtins for w in words)

    best, best_score = None, max(1, 2 * score(used))
    for code in installed():
        try:
            pack = get(code)
        except BhashaTruti:
            continue
        if score(pack) > best_score:
            best, best_score = pack, score(pack)
    return best


# --- installing ------------------------------------------------------------


def _from_wheel(data: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            files = [i for i in z.infolist() if re.fullmatch(r"shilp_\w+/pack\.toml", i.filename)]
            if len(files) != 1 or files[0].file_size > _MAX_PACK:
                raise BhashaTruti(_ui("lang_invalid", "pack.toml"))
            return z.read(files[0]).decode("utf-8")
    except (zipfile.BadZipFile, UnicodeDecodeError) as e:
        raise BhashaTruti(_ui("lang_invalid", e)) from None


def _download(code: str) -> str:
    """Fetch the pack's wheel from PyPI and check it against its SHA-256."""
    index = os.environ.get("SHILP_INDEX", "https://pypi.org/pypi").rstrip("/")
    try:
        with urllib.request.urlopen(f"{index}/shilp-{code}/json", timeout=30) as r:
            files = json.load(r)["urls"]
        wheel = next(f for f in files if f["packagetype"] == "bdist_wheel")
        if not wheel["url"].startswith("https://") and "SHILP_INDEX" not in os.environ:
            raise BhashaTruti(_ui("lang_download", wheel["url"]))
        with urllib.request.urlopen(wheel["url"], timeout=60) as r:
            data = r.read(_MAX_PACK + 1)
        if len(data) > _MAX_PACK or hashlib.sha256(data).hexdigest() != wheel["digests"]["sha256"]:
            raise BhashaTruti(_ui("lang_download", "SHA-256"))
    except BhashaTruti:
        raise
    except urllib.error.HTTPError as e:
        raise BhashaTruti(_ui("lang_download", f"shilp-{code}: HTTP {e.code}")) from None
    except (OSError, ValueError, KeyError, TypeError, StopIteration) as e:
        raise BhashaTruti(_ui("lang_download", f"shilp-{code}: {e or type(e).__name__}")) from None
    return _from_wheel(data)


def add(what: str) -> Pack:
    """Install a pack from a wheel, a pack.toml, a pack folder or by name."""
    path = Path(what)
    code = None
    if path.suffix in (".whl", ".toml") or os.sep in what or "/" in what:
        found = sorted(path.glob("**/pack.toml")) if path.is_dir() else [path]
        if len(found) != 1 or not found[0].is_file():
            raise BhashaTruti(_ui("file_missing", what))
        path = found[0]
        if path.stat().st_size > _MAX_PACK:
            raise BhashaTruti(_ui("lang_invalid", path.name))
        text = _from_wheel(path.read_bytes()) if path.suffix == ".whl" else path.read_text(encoding="utf-8")
    else:
        code = code_for(what)
        if code == "hi":
            return HINDI
        # When running from a checkout of the repository, use its own packs.
        local = Path(__file__).parents[1] / "packs" / f"shilp-{code}" / f"shilp_{code.replace('-', '_')}" / "pack.toml"
        text = local.read_text(encoding="utf-8") if local.is_file() else _download(code)
    pack = _parho(text, code)
    if pack.code == "hi":
        raise BhashaTruti(_ui("lang_builtin", HINDI.name))
    _likho(ghar() / "packs" / f"{pack.code}.toml", text)
    _cache[pack.code] = pack
    return pack


def use(name: str) -> Pack:
    pack = get(name)
    _likho(ghar() / "config.toml", f'language = "{pack.code}"\n')
    shabdkosh.set_display(pack)
    return pack


def remove(name: str) -> str:
    code = code_for(name)
    if code == "hi":
        raise BhashaTruti(_ui("lang_builtin", HINDI.name))
    path = ghar() / "packs" / f"{code}.toml"
    if not path.is_file():
        if code in installed():  # installed by pip, so pip has to remove it
            raise BhashaTruti(f"pip uninstall shilp-{code}")
        raise BhashaTruti(_ui("lang_missing", code, f"shilp lang add {code}"))
    label = _cache[code].name if code in _cache else JNAT.get(code, (code, code))[1]
    path.unlink()
    _cache.pop(code, None)
    if _setting(ghar() / "config.toml") == code:
        (ghar() / "config.toml").unlink()
    return label
