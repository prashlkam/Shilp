"""स्रोत रूपांतरक — token-level, position-preserving Shilp ↔ Python translation.

Pipeline (shilp_se_python):
  1. Indian-script digits (०-९, ௦-௯, ۰-۹ …) outside string literals are rewritten to
     ASCII so they lex as NUMBER tokens.
  2. The source is tokenized with Python's own tokenizer; the language's keywords arrive
     as NAME tokens and are remapped to their English spellings.
  3. Token positions are recomputed per physical line so untokenize() emits
     Python source whose line numbers match the Hindi source exactly.

English hard keywords appearing as NAME tokens in Shilp source are reported as
errors (with a "did you mean" hint) — they can never be identifiers in the
generated Python, so silently passing them through would produce a confusing
downstream SyntaxError.
"""

import ast
import io
import keyword
import tokenize
import unicodedata

from .shabdkosh import HINDI, SROT, Pack, display, maanak

#: English hard keywords that must not appear in Shilp source.
_NISHIDDH = frozenset(keyword.kwlist)


class AdhuraSrotTruti(SyntaxError):
    """Raised when the source ends mid-construct (REPL 'need more input')."""


def _anka_badlo(src: str) -> str:
    """Convert Indian-script digits to ASCII everywhere except inside string
    literal text and comments. Inside f-string replacement fields ({...})
    digits ARE converted, since that region is code."""
    out: list[str] = []
    i, n = 0, len(src)
    # Stack entries: ("str", quote, triple, fstr) or ("expr", brace_depth)
    stack: list[tuple] = []

    while i < n:
        c = src[i]
        top = stack[-1] if stack else None

        if top is not None and top[0] == "str":
            _, quote, triple, fstr = top
            if c == "\\":
                out.append(src[i : i + 2])
                i += 2
                continue
            if fstr and c == "{":
                if src[i + 1 : i + 2] == "{":
                    out.append("{{")
                    i += 2
                    continue
                out.append(c)
                i += 1
                stack.append(("expr", 0))
                continue
            if fstr and c == "}" and src[i + 1 : i + 2] == "}":
                out.append("}}")
                i += 2
                continue
            if c == quote:
                if triple:
                    if src[i : i + 3] == quote * 3:
                        out.append(quote * 3)
                        i += 3
                        stack.pop()
                        continue
                else:
                    out.append(c)
                    i += 1
                    stack.pop()
                    continue
            if not triple and c == "\n":
                # Unterminated single-line string; let the tokenizer report it.
                out.append(c)
                i += 1
                stack.pop()
                continue
            out.append(c)
            i += 1
            continue

        # code context (top-level or inside an f-string replacement field)
        if top is not None and top[0] == "expr":
            if c == "{":
                stack[-1] = ("expr", top[1] + 1)
                out.append(c)
                i += 1
                continue
            if c == "}":
                if top[1] == 0:
                    stack.pop()
                else:
                    stack[-1] = ("expr", top[1] - 1)
                out.append(c)
                i += 1
                continue

        if c == "#":
            j = src.find("\n", i)
            j = n if j == -1 else j
            out.append(src[i:j])
            i = j
            continue

        if c in "\"'":
            # Look back for a string prefix (r/b/f/u, up to two letters) that
            # is not itself the tail of a longer identifier.
            k = i - 1
            prefix: list[str] = []
            while k >= 0 and src[k] in "rRbBfFuU" and len(prefix) < 2:
                prefix.append(src[k].lower())
                k -= 1
            if k >= 0 and (src[k].isalnum() or src[k] == "_" or not src[k].isascii()):
                prefix = []
            fstr = "f" in prefix
            triple = src[i : i + 3] == c * 3
            out.append(c * 3 if triple else c)
            i += 3 if triple else 1
            stack.append(("str", c, triple, fstr))
            continue

        if not c.isascii() and c.isdecimal():
            out.append(str(unicodedata.decimal(c)))
            i += 1
            continue

        out.append(c)
        i += 1

    return "".join(out)


def _tokens(source: str):
    return tokenize.generate_tokens(io.StringIO(source).readline)


def _remap(
    source: str,
    table: dict[str, str],
    filename: str,
    pack: Pack,
    *,
    ulta: bool = False,
    names: dict[tuple[int, int], str] | None = None,
    badlav: dict[int, list[tuple[int, int, int, int]]] | None = None,
) -> str:
    """Rewrite NAME tokens per `table`, recomputing positions per physical
    line so line numbers (and spacing) are preserved exactly.

    `ulta` marks the Python → Shilp direction. `names` gives replacements for
    the NAME tokens at particular (line, column) positions. If `badlav` is given, it is
    filled with the rewritten tokens of each line, as (source start, source
    end, output start, output end) columns."""
    result = []
    deltas: dict[int, int] = {}  # physical line -> cumulative column shift
    try:
        for tok in _tokens(source):
            typ, txt, (sr, sc), (er, ec), line = tok
            new = txt
            if typ == tokenize.NAME:
                shabd = maanak(txt)
                if names and (sr, sc) in names:
                    new = names[sr, sc]
                elif shabd in table:
                    new = table[shabd]
                elif ulta and shabd in pack.keywords:
                    # Left as-is, this name would turn into a keyword when the
                    # Shilp file is run. Renaming it could change behaviour
                    # (keyword arguments, other modules), so leave that to the
                    # author.
                    err = SyntaxError(display().ui("name_clash", txt, pack.keywords[shabd]))
                    err.filename = filename
                    err.lineno = sr
                    err.offset = sc + 1
                    err.end_lineno = er
                    err.end_offset = ec + 1
                    err.text = line
                    raise err
                elif not ulta and txt in _NISHIDDH:
                    ui = display().ui
                    hint = ui("did_you_mean", pack.ulta_keywords[txt])
                    err = SyntaxError(f"{ui('english_keyword', txt)} {hint}")
                    err.filename = filename
                    err.lineno = sr
                    err.offset = sc + 1
                    err.text = line
                    raise err
            sc2 = sc + deltas.get(sr, 0)
            if er == sr:
                ec2 = sc2 + len(new)
            else:
                ec2 = ec + deltas.get(er, 0)
            if new != txt:
                deltas[er] = deltas.get(er, 0) + (len(new) - len(txt))
                if badlav is not None:
                    badlav.setdefault(sr, []).append((sc, ec, sc2, ec2))
            result.append((typ, new, (sr, sc2), (er, ec2), line))
    except tokenize.TokenError as e:
        msg = e.args[0] if e.args else str(e)
        lineno = e.args[1][0] if len(e.args) > 1 and isinstance(e.args[1], tuple) else 1
        if "EOF" in msg or "was never closed" in msg:
            err: SyntaxError = AdhuraSrotTruti(display().ui("incomplete", msg))
        else:
            err = SyntaxError(msg)
        err.filename = filename
        err.lineno = lineno
        raise err from None
    except IndentationError as e:
        e.filename = filename
        raise
    return tokenize.untokenize(result)


def shilp_se_python(source: str, filename: str = "<शिल्प>", pack: Pack = HINDI) -> str:
    """Translate Shilp source to canonical Python source."""
    SROT[filename] = pack
    return _remap(_anka_badlo(source), pack.keywords, filename, pack)


def python_se_shilp(source: str, filename: str = "<python>", pack: Pack = HINDI) -> str:
    """Translate Python source to Shilp source (keywords only; identifiers,
    builtins and string contents are left untouched).

    Raises SyntaxError if a name in the program is itself a Shilp keyword."""
    return _remap(source, pack.ulta_keywords, filename, pack, ulta=True)


def bhasha_badlo(source: str, to: Pack, filename: str = "<शिल्प>", frm: Pack | None = None) -> str:
    """Translate a program's keywords and builtins to another language.

    `frm` is the language of `source`, or None if it is Python. Names the
    program defines itself, strings and comments are left as they are."""
    py = shilp_se_python(source, filename, frm) if frm else source
    aliases = frm.builtins if frm else {}
    tree = ast.parse(py, filename)
    # Every name used other than by reading a variable. If a builtin's word is
    # among them the program may have redefined it, so it is not touched.
    own = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load)}
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            own.add(n.name)
        elif isinstance(n, ast.arg):
            own.add(n.arg)
        elif isinstance(n, ast.alias):
            own.add(n.asname or n.name.partition(".")[0])
        elif isinstance(n, ast.ExceptHandler) and n.name:
            own.add(n.name)
        elif isinstance(n, (ast.MatchAs, ast.MatchStar)) and n.name:
            own.add(n.name)
        elif isinstance(n, ast.MatchMapping) and n.rest:
            own.add(n.rest)
    lines = py.splitlines(keepends=True)
    names: dict[tuple[int, int], str] = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and n.id not in own:
            english = aliases.get(n.id, n.id)
            word = to.ulta_builtins.get(english)
            if word is None and n.id == english:
                continue
            # English names always work, so fall back to them if the program
            # already uses the new word for something else.
            if word is None or word in own:
                word = english
            col = len(lines[n.lineno - 1].encode()[: n.col_offset].decode())
            names[n.lineno, col] = word
    return _remap(py, to.ulta_keywords, filename, to, ulta=True, names=names)


def mool_stambh(source: str, lineno: int, col: int, *, ant: bool = False, pack: Pack = HINDI) -> int:
    """Map a 0-based column in the generated Python back to the Shilp source.

    A column inside a rewritten keyword maps to that keyword's start, or to its
    end when `ant` is true (for the exclusive end of a range)."""
    badlav: dict[int, list[tuple[int, int, int, int]]] = {}
    _remap(_anka_badlo(source), pack.keywords, "<शिल्प>", pack, badlav=badlav)
    shift = 0
    for src_start, src_end, py_start, py_end in badlav.get(lineno, ()):
        if col >= py_end:
            shift = src_end - py_end
        elif col > py_start:
            return src_end if ant else src_start
        else:
            break
    return col + shift
