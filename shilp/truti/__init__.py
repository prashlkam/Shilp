"""त्रुटि — Hindi rendering of exceptions, tracebacks and warnings.

Three layers, per the plan:
  1. Exception class names   → EXCEPTION_NAAM catalog (all builtin types).
  2. Message text            → SANDESH regex catalog; captured values are
                               re-inserted verbatim; uncataloged messages fall
                               back to the original English text — the
                               translator itself never raises.
  3. Traceback rendering     → Hindi frame lines; source lines are read via
                               linecache from the .shilp file, so they appear
                               in the original Hindi.

The English exception name is always shown in parentheses so learners can
search the web for it.
"""

import linecache
import os
import re
import sys
import traceback
import warnings

from ..shabdkosh import EXCEPTION_NAAM, SANDESH, ULTA_KEYWORDS

_PATTERNS = [(re.compile(p), h) for p, h in SANDESH]
_KW_QUOTED = re.compile(
    "'(" + "|".join(re.escape(k) for k in sorted(ULTA_KEYWORDS, key=len, reverse=True)) + ")'"
)
_PKG_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

_DEVA = str.maketrans("0123456789", "०१२३४५६७८९")
_DEVA_ANK = os.environ.get("SHILP_ANKA", "").lower() in ("deva", "devanagari", "१")

SHIRSHAK = "अनुरेखण (सबसे हालिया कॉल अंतिम):\n"
_KAARAN = "\nउपरोक्त त्रुटि निम्नलिखित त्रुटि का प्रत्यक्ष कारण बनी:\n\n"
_SANDARBH = "\nउपरोक्त त्रुटि को संभालते समय एक और त्रुटि हुई:\n\n"


def _num(n) -> str:
    return str(n).translate(_DEVA) if _DEVA_ANK else str(n)


def hindi_naam(etype) -> str:
    """Hindi display name for an exception class, e.g. 'प्रकार त्रुटि (TypeError)'."""
    name = getattr(etype, "__name__", str(etype))
    hindi = EXCEPTION_NAAM.get(name)
    return f"{hindi} ({name})" if hindi else name


def _kw_wapas(msg: str) -> str:
    """Map quoted English keywords inside a message back to their Hindi
    spellings, e.g. \"after 'if' statement\" -> \"'अगर'\"."""
    return _KW_QUOTED.sub(lambda m: f"'{ULTA_KEYWORDS[m.group(1)]}'", msg)


def _hindi_hai(msg: str) -> bool:
    """True if the message already contains Devanagari — i.e. it was authored
    in Hindi (e.g. by the transpiler) and must not be rewritten further."""
    return any("ऀ" <= c <= "ॿ" for c in msg)


def hindi_sandesh(value: BaseException) -> str:
    """Translate an exception's message via the catalog; fall back to the
    original text (with quoted keywords re-Hindi-fied)."""
    if isinstance(value, KeyError) and len(value.args) == 1:
        return f"कुंजी {value.args[0]!r} नहीं मिली"
    return _translate_plain(str(value))


def antim_pankti(etype, value) -> str:
    """The final 'ExceptionName: message' line, in Hindi."""
    msg = hindi_sandesh(value)
    naam = hindi_naam(etype)
    return f"{naam}: {msg}\n" if msg else f"{naam}\n"


def _sthaan(name: str) -> str:
    if name == "<module>":
        return "<मुख्य स्तर>"
    if name == "<lambda>":
        return "लैम्ब्डा"
    return f"कार्य '{name}'"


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
        lines.append(f'  फ़ाइल "{f.filename}", पंक्ति {_num(f.lineno)}, {_sthaan(f.name)} में\n')
        src = f.line or linecache.getline(f.filename, f.lineno).strip()
        if src:
            lines.append(f"    {src.strip()}\n")
    return lines


def _syntax_lines(value: SyntaxError) -> list[str]:
    lines = [f'  फ़ाइल "{value.filename or "<अज्ञात>"}", पंक्ति {_num(value.lineno or 0)}\n']
    text = (value.text or "").rstrip("\n")
    if text:
        stripped = text.lstrip()
        shift = len(text) - len(stripped)
        lines.append(f"    {stripped}\n")
        if value.offset:
            start = min(max(value.offset - 1 - shift, 0), len(stripped))
            end = value.end_offset if value.end_offset and value.end_offset > value.offset else value.offset + 1
            width = max(min(end - 1 - shift, len(stripped)) - start, 1)
            lines.append("    " + " " * start + "^" * width + "\n")
    return lines


def format_hindi_exception(etype, value, tb, *, chain: bool = True, _seen=None) -> list[str]:
    """Hindi equivalent of traceback.format_exception()."""
    if _seen is None:
        _seen = set()
    _seen.add(id(value))
    lines: list[str] = []

    if chain and value is not None:
        cause = getattr(value, "__cause__", None)
        context = getattr(value, "__context__", None)
        if cause is not None and id(cause) not in _seen:
            lines += format_hindi_exception(type(cause), cause, cause.__traceback__, _seen=_seen)
            lines.append(_KAARAN)
        elif (
            context is not None
            and not getattr(value, "__suppress_context__", False)
            and id(context) not in _seen
        ):
            lines += format_hindi_exception(type(context), context, context.__traceback__, _seen=_seen)
            lines.append(_SANDARBH)

    if tb is not None:
        lines.append(SHIRSHAK)
        lines += _frame_lines(tb)

    if isinstance(value, SyntaxError):
        lines += _syntax_lines(value)
        naam = hindi_naam(etype)
        # str(SyntaxError) appends the location tuple; translate .msg instead
        msg = _translate_plain(value.msg or "")
        lines.append(f"{naam}: {msg}\n" if msg else f"{naam}\n")
    else:
        lines.append(antim_pankti(etype, value))
    return lines


def _translate_plain(msg: str) -> str:
    """Translate a bare message string via the catalog; untranslated English
    messages get their quoted keywords re-Hindi-fied, while messages already
    written in Hindi pass through untouched."""
    if not msg:
        return ""
    for pattern, hindi in _PATTERNS:
        m = pattern.match(msg)
        if m:
            try:
                return _kw_wapas(hindi.format(*m.groups()))
            except (IndexError, KeyError):  # malformed catalog entry
                break
    return msg if _hindi_hai(msg) else _kw_wapas(msg)


def sudharit_syntax(err: SyntaxError, hindi_source: str) -> SyntaxError:
    """A SyntaxError raised while compiling *transpiled* Python carries the
    Python text line; swap in the original Hindi line (line numbers match
    one-to-one) and clamp the caret to it."""
    if err.lineno:
        lines = hindi_source.splitlines()
        if 1 <= err.lineno <= len(lines):
            err.text = lines[err.lineno - 1] + "\n"
            if err.offset and err.offset > len(err.text):
                err.offset = len(err.text)
            if err.end_lineno and err.end_lineno != err.lineno:
                err.end_offset = None
    return err


def print_hindi_exception(etype, value, tb, file=None) -> None:
    (file or sys.stderr).write("".join(format_hindi_exception(etype, value, tb)))


def excepthook(etype, value, tb) -> None:
    if etype is KeyboardInterrupt:
        sys.stderr.write("\nकार्यक्रम रोका गया (Ctrl-C)।\n")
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
    """Install the Hindi excepthook and warning renderer (idempotent)."""
    global _sthapit
    if _sthapit:
        return
    sys.excepthook = excepthook
    warnings.showwarning = _hindi_showwarning
    _sthapit = True
