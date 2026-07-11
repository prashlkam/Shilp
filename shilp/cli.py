"""शिल्प कमांड-लाइन इंटरफ़ेस।

  shilp                            → REPL
  shilp <फ़ाइल.shilp> [तर्क...]     → कार्यक्रम चलाएँ
  shilp chalao <फ़ाइल> [तर्क...]    → कार्यक्रम चलाएँ (run)
  shilp anuvad <फ़ाइल> [-o <आउट>]  → उत्पन्न पायथन कोड दिखाएँ/लिखें (translate)
  shilp anuvad --ulta <file.py>    → पायथन कोड को शिल्प में बदलें (reverse translate)
  shilp jaanch <फ़ाइल>             → केवल वाक्यविन्यास जाँचें (check)
"""

import sys
import types
from pathlib import Path

from . import __version__, importer, nidhi, truti
from .transpiler import python_se_shilp, shilp_se_python

MADAD = f"""शिल्प — हिन्दी प्रोग्रामिंग भाषा (संस्करण {__version__})

प्रयोग:
  shilp                            अन्तरक्रियात्मक सत्र (REPL) शुरू करें
  shilp <फ़ाइल.shilp> [तर्क...]     शिल्प कार्यक्रम चलाएँ
  shilp chalao <फ़ाइल> [तर्क...]    कार्यक्रम चलाएँ (run)
  shilp anuvad <फ़ाइल> [-o <आउट>]  उत्पन्न पायथन कोड दिखाएँ / फ़ाइल में लिखें
  shilp anuvad --ulta <file.py>    पायथन कोड को शिल्प में बदलें (reverse translate)
  shilp jaanch <फ़ाइल>             वाक्यविन्यास जाँचें, चलाएँ नहीं (check)
  shilp repl                       REPL शुरू करें
  shilp --sanskaran, --version     संस्करण दिखाएँ
  shilp --madad, --help, -h        यह सहायता दिखाएँ
"""


def _padho(path: str) -> str:
    p = Path(path)
    if not p.is_file():
        sys.stderr.write(f"शिल्प: फ़ाइल नहीं मिली: '{path}'\n")
        raise SystemExit(2)
    try:
        return p.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        sys.stderr.write(f"शिल्प: '{path}' UTF-8 में नहीं है।\n")
        raise SystemExit(2)


def _sankalan(source: str, path: str):
    """Transpile + compile, printing a Hindi syntax error on failure."""
    try:
        py = shilp_se_python(source, path)
    except SyntaxError as e:
        truti.print_hindi_exception(type(e), e, None)
        raise SystemExit(1)
    try:
        return compile(py, path, "exec"), py
    except SyntaxError as e:
        truti.sudharit_syntax(e, source)
        truti.print_hindi_exception(type(e), e, None)
        raise SystemExit(1)


def chalao(path: str, args: list[str]) -> int:
    source = _padho(path)
    nidhi.sthapit_karo()
    importer.sthapit_karo()
    truti.install()
    code_obj, _ = _sankalan(source, path)

    main_mod = types.ModuleType("__main__")
    main_mod.__file__ = str(Path(path).resolve())
    main_mod.__builtins__ = __builtins__
    sys.modules["__main__"] = main_mod
    sys.argv = [path] + args
    sys.path.insert(0, str(Path(path).resolve().parent))

    try:
        exec(code_obj, main_mod.__dict__)
    except SystemExit:
        raise
    except KeyboardInterrupt:
        sys.stderr.write("\nकार्यक्रम रोका गया (Ctrl-C)।\n")
        return 130
    except BaseException:
        etype, value, tb = sys.exc_info()
        truti.print_hindi_exception(etype, value, tb)
        return 1
    return 0


def anuvad(path: str, out: str | None, ulta: bool = False) -> int:
    source = _padho(path)
    if ulta:
        # पायथन → शिल्प (reverse translation): keywords are rendered in Hindi.
        try:
            code = python_se_shilp(source, path)
        except SyntaxError as e:
            truti.print_hindi_exception(type(e), e, None)
            raise SystemExit(1)
        label = "शिल्प कोड"
    else:
        # शिल्प → पायथन (forward translation, compiled for validation).
        _, code = _sankalan(source, path)
        label = "पायथन कोड"
    if out:
        Path(out).write_text(code, encoding="utf-8")
        print(f"{label} '{out}' में लिखा गया।")
    else:
        sys.stdout.write(code)
    return 0


def jaanch(path: str) -> int:
    source = _padho(path)
    _sankalan(source, path)
    print(f"ठीक है ✓ — '{path}' का वाक्यविन्यास मान्य है।")
    return 0


def main(argv: list[str] | None = None) -> None:
    args = list(sys.argv[1:] if argv is None else argv)

    if not args:
        from . import repl

        raise SystemExit(repl.chalao())

    cmd = args[0]
    if cmd in ("-h", "--help", "--madad", "madad", "सहायता"):
        print(MADAD)
        raise SystemExit(0)
    if cmd in ("-V", "--version", "--sanskaran", "sanskaran", "संस्करण"):
        print(f"शिल्प {__version__} (पायथन {sys.version.split()[0]})")
        raise SystemExit(0)
    if cmd in ("repl",):
        from . import repl

        raise SystemExit(repl.chalao())
    if cmd in ("chalao", "run"):
        if len(args) < 2:
            sys.stderr.write("शिल्प: चलाने के लिए फ़ाइल दें। (shilp chalao <फ़ाइल.shilp>)\n")
            raise SystemExit(2)
        raise SystemExit(chalao(args[1], args[2:]))
    if cmd in ("anuvad", "translate"):
        rest = args[1:]
        ulta = False
        if "--ulta" in rest:
            ulta = True
            rest = [a for a in rest if a != "--ulta"]
        out = None
        if "-o" in rest:
            i = rest.index("-o")
            try:
                out = rest[i + 1]
            except IndexError:
                sys.stderr.write("शिल्प: -o के बाद आउटपुट फ़ाइल का नाम दें।\n")
                raise SystemExit(2)
            rest = rest[:i] + rest[i + 2 :]
        if not rest:
            uda = "<file.py>" if ulta else "<फ़ाइल.shilp>"
            sys.stderr.write(f"शिल्प: अनुवाद के लिए फ़ाइल दें। (shilp anuvad {uda})\n")
            raise SystemExit(2)
        raise SystemExit(anuvad(rest[0], out, ulta))
    if cmd in ("jaanch", "check"):
        if len(args) < 2:
            sys.stderr.write("शिल्प: जाँच के लिए फ़ाइल दें। (shilp jaanch <फ़ाइल.shilp>)\n")
            raise SystemExit(2)
        raise SystemExit(jaanch(args[1]))
    if cmd.endswith(".shilp"):
        raise SystemExit(chalao(cmd, args[1:]))

    sys.stderr.write(f"शिल्प: अनजान आदेश '{cmd}'। मदद के लिए: shilp --madad\n")
    raise SystemExit(2)


if __name__ == "__main__":
    main()
