"""स्रोत रूपांतरक — token-level, position-preserving Shilp ↔ Python translation.

Pipeline (shilp_se_python):
  1. Devanagari numeric digits (०-९) outside string literals are rewritten to
     ASCII so they lex as NUMBER tokens.
  2. The source is tokenized with Python's own tokenizer; Hindi keywords arrive
     as NAME tokens and are remapped to their English spellings.
  3. Token positions are recomputed per physical line so untokenize() emits
     Python source whose line numbers match the Hindi source exactly.

English hard keywords appearing as NAME tokens in Shilp source are reported as
errors (with a "did you mean" hint) — they can never be identifiers in the
generated Python, so silently passing them through would produce a confusing
downstream SyntaxError.
"""

import io
import keyword
import tokenize

from .shabdkosh import SAB_KEYWORDS, ULTA_KEYWORDS, ULTA_SAB

_DEVA_ANKA = "०१२३४५६७८९"
_ANKA_MAP = str.maketrans(_DEVA_ANKA, "0123456789")

#: English hard keywords that must not appear in Shilp source.
_NISHIDDH = frozenset(keyword.kwlist)


class AdhuraSrotTruti(SyntaxError):
    """Raised when the source ends mid-construct (REPL 'need more input')."""


def _anka_badlo(src: str) -> str:
    """Convert Devanagari digits to ASCII everywhere except inside string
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

        if c in _DEVA_ANKA:
            out.append(c.translate(_ANKA_MAP))
            i += 1
            continue

        out.append(c)
        i += 1

    return "".join(out)


def _tokens(source: str):
    return tokenize.generate_tokens(io.StringIO(source).readline)


def _remap(source: str, table: dict[str, str], filename: str, *, forbid_english: bool) -> str:
    """Rewrite NAME tokens per `table`, recomputing positions per physical
    line so line numbers (and spacing) are preserved exactly."""
    result = []
    deltas: dict[int, int] = {}  # physical line -> cumulative column shift
    try:
        for tok in _tokens(source):
            typ, txt, (sr, sc), (er, ec), line = tok
            new = txt
            if typ == tokenize.NAME:
                if txt in table:
                    new = table[txt]
                elif forbid_english and txt in _NISHIDDH:
                    hindi = ULTA_KEYWORDS.get(txt)
                    hint = f" क्या आपका मतलब '{hindi}' था?" if hindi else ""
                    err = SyntaxError(
                        f"अंग्रेज़ी कीवर्ड '{txt}' शिल्प में मान्य नहीं है।{hint}"
                    )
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
            result.append((typ, new, (sr, sc2), (er, ec2), line))
    except tokenize.TokenError as e:
        msg = e.args[0] if e.args else str(e)
        lineno = e.args[1][0] if len(e.args) > 1 and isinstance(e.args[1], tuple) else 1
        if "EOF" in msg or "was never closed" in msg:
            err: SyntaxError = AdhuraSrotTruti(f"स्रोत अधूरा है: {msg}")
        else:
            err = SyntaxError(msg)
        err.filename = filename
        err.lineno = lineno
        raise err from None
    except IndentationError as e:
        e.filename = filename
        raise
    return tokenize.untokenize(result)


def shilp_se_python(source: str, filename: str = "<शिल्प>") -> str:
    """Translate Shilp source to canonical Python source."""
    return _remap(_anka_badlo(source), SAB_KEYWORDS, filename, forbid_english=True)


def python_se_shilp(source: str, filename: str = "<python>") -> str:
    """Translate Python source to Shilp source (keywords only; identifiers,
    builtins and string contents are left untouched)."""
    return _remap(source, ULTA_SAB, filename, forbid_english=False)


def sankalan(source: str, filename: str = "<शिल्प>", mode: str = "exec"):
    """Transpile + compile Shilp source into a code object whose filename and
    line numbers point back into the Hindi source."""
    py = shilp_se_python(source, filename)
    return compile(py, filename, mode)
