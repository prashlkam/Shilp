"""त्रुटि — exceptions, tracebacks and warnings in the display language.

Three layers, per the plan:
  1. Exception class names   → the pack's [exceptions] (all builtin types).
  2. Message text            → PATTERNS + the pack's [messages]; captured values are
                               re-inserted verbatim; uncataloged messages fall
                               back to the original English text — the
                               translator itself never raises.
  3. Traceback rendering     → translated frame lines; source lines are read via
                               linecache from the .shilp file, so they appear
                               as they were written.

The English exception name is always shown in parentheses so learners can
search the web for it.
"""

import linecache
import os
import re
import sys
import traceback
import unicodedata
import warnings

from ..shabdkosh import HINDI, PATTERNS, SROT, Pack, display
from ..transpiler import mool_stambh

_PKG_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DESI_ANK = os.environ.get("SHILP_ANKA", "").lower() in ("deva", "devanagari", "native", "१")


def _num(n) -> str:
    if not _DESI_ANK:
        return str(n)
    return str(n).translate(str.maketrans("0123456789", display().digits))


def hindi_naam(etype) -> str:
    """Display name for an exception class, e.g. 'प्रकार त्रुटि (TypeError)'."""
    name = getattr(etype, "__name__", str(etype))
    hindi = display().exceptions.get(name)
    return f"{hindi} ({name})" if hindi else name


_KW_QUOTED = re.compile("'((?:%s)(?: (?:%s))*)'" % (("|".join(HINDI.ulta_keywords),) * 2))
_QUOTED = re.compile(r"'[^']*'|\"[^\"]*\"")


def _kw_wapas(msg: str, srot: Pack) -> str:
    """Show quoted English keywords as they are spelled in the program,
    e.g. \"after 'if' statement\" -> \"'अगर'\"."""
    return _KW_QUOTED.sub(
        lambda m: "'" + " ".join(srot.ulta_keywords[k] for k in m[1].split()) + "'", msg
    )


def _anudit_hai(msg: str) -> bool:
    """True if the message was written in an Indian language, by Shilp or by
    the program, rather than by Python; it must not be rewritten further."""
    return not _QUOTED.sub("", msg).isascii()


def _srot(value, tb=None) -> Pack:
    """The language of the file an error came from."""
    names = [value.filename] if isinstance(value, SyntaxError) else []
    while tb is not None:
        names.append(tb.tb_frame.f_code.co_filename)
        tb = tb.tb_next
    return next((SROT[n] for n in reversed(names) if n in SROT), display())


def hindi_sandesh(value: BaseException, srot: Pack | None = None) -> str:
    """Translate an exception's message via the catalog; fall back to the
    original text (with quoted keywords translated)."""
    if isinstance(value, KeyError) and len(value.args) == 1:
        return display().ui("key_missing", repr(value.args[0]))
    return _translate_plain(str(value), srot or _srot(value, value.__traceback__))


def antim_pankti(etype, value, srot: Pack | None = None) -> str:
    """The final 'ExceptionName: message' line."""
    msg = hindi_sandesh(value, srot)
    naam = hindi_naam(etype)
    return f"{naam}: {msg}\n" if msg else f"{naam}\n"


def _sthaan(name: str) -> str:
    if name == "<module>":
        return display().ui("top_level")
    if name == "<lambda>":
        return display().ulta_keywords["lambda"]
    return display().ui("function", name)


def _apna_frame(filename: str) -> bool:
    """True for frames inside the shilp package or import machinery — noise
    for the learner, hidden from tracebacks."""
    return filename.startswith("<frozen importlib") or (
        os.path.isabs(filename) and os.path.abspath(filename).startswith(_PKG_DIR)
    )


def _frame_lines(tb) -> list[str]:
    entries = traceback.extract_tb(tb)
    kept = [f for f in entries if not _apna_frame(f.filename)]
    if not kept:
        kept = list(entries)
    lines = []
    for f in kept:
        lines.append(f"  {display().ui('frame', f.filename, _num(f.lineno), _sthaan(f.name))}\n")
        src = f.line or linecache.getline(f.filename, f.lineno).strip()
        if src:
            lines.append(f"    {src.strip()}\n")
    return lines


def _chaudai(text: str) -> int:
    """Terminal cells `text` occupies. Combining marks such as the virama and
    anusvara take none, so counting characters would push the ^ marker right."""
    return sum(
        0 if unicodedata.category(c) in ("Mn", "Me", "Cf")
        else 2 if unicodedata.east_asian_width(c) in ("W", "F")
        else 1
        for c in text
    )


def _syntax_lines(value: SyntaxError) -> list[str]:
    ui = display().ui
    lines = [f"  {ui('frame_short', value.filename or ui('unknown'), _num(value.lineno or 0))}\n"]
    text = (value.text or "").rstrip("\n")
    if text:
        stripped = text.lstrip()
        shift = len(text) - len(stripped)
        lines.append(f"    {stripped}\n")
        if value.offset:
            start = min(max(value.offset - 1 - shift, 0), len(stripped))
            end = value.end_offset if value.end_offset and value.end_offset > value.offset else value.offset + 1
            end = max(min(end - 1 - shift, len(stripped)), start + 1)
            if any(unicodedata.bidirectional(c) in ("R", "AL") for c in stripped):
                # Terminals reorder right-to-left text, so a column on screen
                # means nothing here; quote the spot instead.
                lines.append(f"    ^^^ {stripped[start:end]}\n")
            else:
                width = max(_chaudai(stripped[start:end]), 1)
                lines.append("    " + " " * _chaudai(stripped[:start]) + "^" * width + "\n")
    return lines


def format_hindi_exception(etype, value, tb, *, chain: bool = True, _seen=None) -> list[str]:
    """Translated equivalent of traceback.format_exception()."""
    if _seen is None:
        _seen = set()
    _seen.add(id(value))
    lines: list[str] = []

    if chain and value is not None:
        cause = getattr(value, "__cause__", None)
        context = getattr(value, "__context__", None)
        if cause is not None and id(cause) not in _seen:
            lines += format_hindi_exception(type(cause), cause, cause.__traceback__, _seen=_seen)
            lines.append(f"\n{display().ui('cause')}\n\n")
        elif (
            context is not None
            and not getattr(value, "__suppress_context__", False)
            and id(context) not in _seen
        ):
            lines += format_hindi_exception(type(context), context, context.__traceback__, _seen=_seen)
            lines.append(f"\n{display().ui('context')}\n\n")

    if tb is not None:
        lines.append(display().ui("traceback") + "\n")
        lines += _frame_lines(tb)

    if isinstance(value, SyntaxError):
        lines += _syntax_lines(value)
        naam = hindi_naam(etype)
        # str(SyntaxError) appends the location tuple; translate .msg instead
        msg = _translate_plain(value.msg or "", _srot(value))
        lines.append(f"{naam}: {msg}\n" if msg else f"{naam}\n")
    else:
        lines.append(antim_pankti(etype, value, _srot(value, tb)))
    return lines


def _translate_plain(msg: str, srot: Pack) -> str:
    """Translate a bare message via the pack. Untranslated English messages
    only get their quoted keywords translated, while messages already in an
    Indian language pass through untouched."""
    templates = display().messages
    for key, pattern in PATTERNS.items():
        if key in templates and (m := pattern.match(msg)):
            return _kw_wapas(templates[key].format(*m.groups("")), srot)
    return msg if _anudit_hai(msg) else _kw_wapas(msg, srot)


def sudharit_syntax(err: SyntaxError, source: str, pack: Pack = HINDI) -> SyntaxError:
    """A SyntaxError raised while compiling *transpiled* Python carries the
    Python text line; swap in the original line (line numbers match
    one-to-one) and move the caret to the matching columns."""
    if err.lineno:
        lines = source.splitlines()
        if 1 <= err.lineno <= len(lines):
            err.text = lines[err.lineno - 1] + "\n"
            if err.end_lineno and err.end_lineno != err.lineno:
                err.end_offset = None
            if err.offset and err.offset > 0:
                col = mool_stambh(source, err.lineno, err.offset - 1, pack=pack)
                err.offset = min(col + 1, len(err.text))
                if err.end_offset and err.end_offset > 0:
                    col = mool_stambh(source, err.lineno, err.end_offset - 1, ant=True, pack=pack)
                    err.end_offset = min(col + 1, len(err.text))
    return err


def compile_karo(py: str, source: str, filename: str, pack: Pack = HINDI):
    """Compile transpiled Python; a SyntaxError is raised already pointing at
    the Shilp source."""
    try:
        return compile(py, filename, "exec")
    except SyntaxError as e:
        err = e
    # If `filename` exists on disk, CPython works out the error column from the
    # line in that file, which is the Shilp line rather than `py`, and gets it
    # wrong. Compile again under a name that is not a file for the real column.
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            compile(py, "<शिल्प>", "exec")
    except SyntaxError as e:
        err = e
        err.filename = filename
        sudharit_syntax(err, source, pack)
    raise err from None


def print_hindi_exception(etype, value, tb, file=None) -> None:
    (file or sys.stderr).write("".join(format_hindi_exception(etype, value, tb)))


def excepthook(etype, value, tb) -> None:
    if etype is KeyboardInterrupt:
        sys.stderr.write(f"\n{display().ui('interrupted')}\n")
        return
    print_hindi_exception(etype, value, tb)


def _hindi_showwarning(message, category, filename, lineno, file=None, line=None):
    text = f"{filename}:{_num(lineno)}: {hindi_naam(category)}: {message}\n"
    try:
        (file or sys.stderr).write(text)
    except OSError:
        pass


_sthapit = False


def install() -> None:
    """Install the translated excepthook and warning renderer (idempotent)."""
    global _sthapit
    if _sthapit:
        return
    sys.excepthook = excepthook
    warnings.showwarning = _hindi_showwarning
    _sthapit = True
