"""शिल्प कमांड-लाइन इंटरफ़ेस।

  shilp                            → REPL
  shilp <file.shilp> [args...]     → run a program          (run, chalao)
  shilp translate <file> [-o out]  → show the Python code   (anuvad)
  shilp translate --reverse <py>   → Python → Shilp         (--ulta)
  shilp translate <file> --to ta   → convert to another language
  shilp check <file>               → check the syntax only  (jaanch)
  shilp new <file.shilp>           → create a marked file
  shilp lang ...                   → manage languages       (bhasha)

`--lang <code>` before the command chooses the language for one run. The
command names above always work; a pack may define its own as well.
"""

import sys
import types
from pathlib import Path

from . import __version__, bhasha, importer, nidhi, shabdkosh, truti
from .bhasha import BhashaTruti
from .shabdkosh import HINDI, Pack
from .transpiler import bhasha_badlo, python_se_shilp, shilp_se_python


def _ui(key: str, *args) -> str:
    return shabdkosh.display().ui(key, *args)


def _ruko(text: str, code: int = 2):
    """Print a message and stop."""
    sys.stderr.write(text + "\n")
    raise SystemExit(code)


def madad() -> str:
    pack = shabdkosh.display()
    ui, cmd = pack.ui, pack.commands
    f, a = ui("file"), ui("args")
    rows = [
        ("shilp", "h_repl"),
        (f"shilp <{f}.shilp> [{a}...]", "h_run"),
        (f"shilp {cmd['run']} <{f}> [{a}...]", "h_run"),
        (f"shilp {cmd['translate']} <{f}> [-o <{f}>]", "h_translate"),
        (f"shilp {cmd['translate']} {cmd['reverse']} <{f}.py>", "h_reverse"),
        (f"shilp {cmd['translate']} <{f}> --to ta", "h_to"),
        (f"shilp {cmd['check']} <{f}>", "h_check"),
        (f"shilp new <{f}.shilp>", "h_new"),
        ("shilp lang [list | add | use | remove | words]", "h_lang"),
        ("shilp --version", "h_version"),
        (f"shilp {cmd['help']}", "h_help"),
    ]
    lines = [ui("about", __version__), "", ui("usage")]
    for left, key in rows:
        lines.append(f"  {left}")
        lines.append(f"      {ui(key)}")
    return "\n".join(lines)


def _padho(path: str) -> str:
    p = Path(path)
    if not p.is_file():
        _ruko(_ui("file_missing", path))
    try:
        return p.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        _ruko(_ui("not_utf8", path))


def _sankalan(source: str, path: str):
    """Transpile + compile, printing a translated syntax error on failure."""
    pack = bhasha.for_source(source, path)
    try:
        py = shilp_se_python(source, path, pack)
        return truti.compile_karo(py, source, path, pack), py, pack
    except SyntaxError as e:
        truti.print_hindi_exception(type(e), e, None)
        if other := bhasha.looks_like(source, pack):
            sys.stderr.write(_ui("looks_like", other.name, f"# shilp: {other.code}") + "\n")
        raise SystemExit(1)


def chalao(path: str, args: list[str]) -> int:
    source = _padho(path)
    importer.sthapit_karo()
    truti.install()
    code_obj, _, pack = _sankalan(source, path)

    main_mod = types.ModuleType("__main__")
    main_mod.__file__ = str(Path(path).resolve())
    main_mod.__dict__["__builtins__"] = nidhi.builtins_for(pack)
    sys.modules["__main__"] = main_mod
    sys.argv = [path] + args
    sys.path.insert(0, str(Path(path).resolve().parent))

    try:
        exec(code_obj, main_mod.__dict__)
    except SystemExit:
        raise
    except KeyboardInterrupt:
        sys.stderr.write(f"\n{_ui('interrupted')}\n")
        return 130
    except BaseException:
        etype, value, tb = sys.exc_info()
        truti.print_hindi_exception(etype, value, tb)
        return 1
    return 0


def _marker_lagao(source: str, code: str) -> str:
    """Set the `# shilp: xx` line, keeping any #! line first."""
    lines = source.splitlines(keepends=True)
    if bhasha.marker(source):
        i = next(i for i, line in enumerate(lines) if bhasha.marker(line))
        del lines[i]
    at = 1 if lines and lines[0].startswith("#!") else 0
    lines.insert(at, f"# shilp: {code}\n")
    return "".join(lines)


def anuvad(path: str, out: str | None, ulta: bool = False, to: str | None = None) -> int:
    source = _padho(path)
    target = bhasha.get(to) if to else None
    if ulta or target:
        frm = None if ulta else bhasha.for_source(source, path)
        try:
            if target:
                code = bhasha_badlo(source, target, path, frm)
            else:
                target = bhasha.get(bhasha.default_code)
                code = python_se_shilp(source, path, target)
        except SyntaxError as e:
            truti.print_hindi_exception(type(e), e, None)
            raise SystemExit(1)
        if to or target is not HINDI:
            code = _marker_lagao(code, target.code)
        label = "written_shilp"
    else:
        # Shilp → Python, compiled as well so that errors are caught here.
        _, code, _ = _sankalan(source, path)
        label = "written_python"
    if out:
        Path(out).write_text(code, encoding="utf-8")
        print(_ui(label, out))
    else:
        sys.stdout.write(code)
    return 0


def jaanch(path: str) -> int:
    _sankalan(_padho(path), path)
    print(_ui("check_ok", path))
    return 0


def nayi(path: str) -> int:
    """Create a small program, marked with its language."""
    pack = bhasha.get(bhasha.default_code)
    text = f'# shilp: {pack.code}\n\n{pack.ulta_builtins.get("print", "print")}("{pack.ui("hello")}")\n'
    try:
        with open(path, "x", encoding="utf-8") as f:
            f.write(text)
    except OSError as e:
        _ruko(truti.antim_pankti(type(e), e).rstrip())
    print(_ui("new_done", path))
    return 0


# --- shilp lang ------------------------------------------------------------


def _suchi(sab: bool) -> None:
    installed = bhasha.installed()
    for code in sorted(installed.keys() | (bhasha.JNAT.keys() if sab else set())):
        if code in installed:
            try:
                pack = bhasha.get(code)
                name, english, note = pack.name, pack.name_en, pack.status
            except BhashaTruti as e:
                name, english, note = code, code, str(e)
        else:
            english, name = bhasha.JNAT[code]
            note = f"shilp lang add {code}"
        star = "*" if code == bhasha.default_code else " "
        print(f"{star} {code:<4} {english:<10} {name}  [{note}]")


def _shabd(pack: Pack) -> None:
    for main in (pack.ulta_keywords, pack.ulta_builtins):
        for english, word in main.items():
            print(f"{english:<28} {word}")
        print()


def lang(args: list[str]) -> int:
    sub, rest = (args[0], args[1:]) if args else ("list", [])
    if sub == "list":
        _suchi("--all" in rest)
    elif sub == "words" and len(rest) <= 1:
        _shabd(bhasha.get(rest[0] if rest else bhasha.default_code))
    elif sub == "add" and rest:
        for what in rest:
            pack = bhasha.add(what)
            print(_ui("lang_added", pack.name))
            if pack.status == "draft":
                print(_ui("lang_draft"))
    elif sub == "use" and len(rest) == 1:
        pack = bhasha.use(rest[0])
        print(_ui("lang_using", pack.name))
    elif sub == "remove" and rest:
        for what in rest:
            print(_ui("lang_removed", bhasha.remove(what)))
    else:
        _ruko(_ui("unknown_command", " ".join(["lang", *args]), "shilp --help"))
    return 0


def _repl() -> int:
    from . import repl

    importer.sthapit_karo()
    return repl.chalao()


def _aadesh(word: str) -> str:
    """Map a pack's own command name to the standard one."""
    for pack in (shabdkosh.display(), HINDI):
        for name, own in pack.commands.items():
            if word == own:
                return name
    return word


def main(argv: list[str] | None = None) -> None:
    args = list(sys.argv[1:] if argv is None else argv)
    chosen = None
    if args and args[0].startswith("--lang="):
        chosen, args = args[0].partition("=")[2], args[1:]
    elif args and args[0] == "--lang":
        chosen, args = " ".join(args[1:2]), args[2:]
    try:
        bhasha.configure(chosen)
        code = _chuno(args)
    except BhashaTruti as e:
        _ruko(str(e))
    raise SystemExit(code)


def _chuno(args: list[str]) -> int:
    if not args:
        return _repl()
    raw, rest = args[0], args[1:]
    cmd = _aadesh(raw)

    if cmd in ("-h", "--help", "help", "madad", "सहायता"):
        print(madad())
        return 0
    if cmd in ("-V", "--version", "--sanskaran", "sanskaran", "संस्करण"):
        print(_ui("banner", __version__, sys.version.split()[0]))
        return 0
    if cmd == "repl":
        return _repl()
    if cmd in ("lang", "bhasha"):
        return lang(rest)
    if cmd == "new":
        return nayi(rest[0]) if rest else _ruko(_ui("need_file", "shilp new x.shilp"))
    if cmd == "run":
        return chalao(rest[0], rest[1:]) if rest else _ruko(_ui("need_file", f"shilp {raw} x.shilp"))
    if cmd == "check":
        return jaanch(rest[0]) if rest else _ruko(_ui("need_file", f"shilp {raw} x.shilp"))
    if cmd == "translate":
        ulta = any(_aadesh(a) in ("reverse", "--reverse") for a in rest)
        rest = [a for a in rest if _aadesh(a) not in ("reverse", "--reverse")]
        values: dict[str, str | None] = {"-o": None, "--to": None}
        for opt in values:
            if opt in rest:
                i = rest.index(opt)
                if i + 1 >= len(rest):
                    _ruko(_ui("need_output") if opt == "-o" else _ui("lang_unknown", ""))
                values[opt] = rest[i + 1]
                del rest[i : i + 2]
        if not rest:
            _ruko(_ui("need_file", f"shilp {raw} {'x.py' if ulta else 'x.shilp'}"))
        return anuvad(rest[0], values["-o"], ulta, values["--to"])
    if raw.endswith(".shilp"):
        return chalao(raw, rest)
    _ruko(_ui("unknown_command", raw, f"shilp {shabdkosh.display().commands['help']}"))


if __name__ == "__main__":
    main()
