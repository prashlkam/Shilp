"""Generate the VS Code extension's language data from Shilp's language packs.

    python tools/build_vscode.py            regenerate files in editors/vscode
    python tools/build_vscode.py --check    fail if they are out of date
    python tools/build_vscode.py --package  also write dist/shilp-lang-<version>.vsix

Uses hi.toml and every packs/*/*/pack.toml, so a corrected word reaches the
editor by running this again. Needs only Python.
"""

import json
import re
import sys
import unicodedata
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

MOOL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MOOL))

from shilp.shabdkosh import HINDI, Pack  # noqa: E402

EXT = MOOL / "editors" / "vscode"
PACKS = {p.code: p for p in [HINDI] + [
    Pack.from_text(f.read_text(encoding="utf-8")) for f in sorted(MOOL.glob("packs/*/*/pack.toml"))
]}

# --- Latin spellings, for typing words on an ordinary keyboard --------------

#: Usual spellings where the automatic ones are poor. Urdu does not write
#: short vowels, so its words cannot be spelled out automatically at all.
APNE = {
    "hi": {"if": "agar", "else": "anyatha", "elif": "anyatha_agar", "for": "har", "while": "jab_tak",
           "def": "karya", "class": "varg", "return": "vapas", "print": "chhapo", "input": "poochho",
           "try": "koshish", "except": "pakdo", "import": "aayat", "from": "se", "raise": "uthao",
           "range": "shreni", "break": "todo", "pass": "chhodo", "in": "mein", "not": "nahin", "and": "aur"},
    "ur": {"False": "ghalat", "True": "durust", "None": "khali", "and": "aur", "or": "ya", "not": "nahin",
           "is": "hai", "in": "mein", "if": "agar", "elif": "warna_agar", "else": "warna", "for": "har",
           "while": "jab_tak", "break": "toro", "continue": "jari", "pass": "chhoro", "def": "kaam",
           "return": "wapas", "lambda": "lambda", "class": "jamaat", "import": "daramad", "from": "se",
           "as": "bataur", "yield": "paidawar", "raise": "uthao", "try": "koshish", "except": "pakro",
           "finally": "aakhirkar", "with": "saath", "assert": "dawa", "del": "hatao", "global": "aalmi",
           "nonlocal": "ghair_maqami", "async": "async", "await": "intezar", "match": "milao",
           "case": "surat", "lazy": "muakhkhar", "print": "chhapo", "input": "poochho", "open": "kholo",
           "help": "madad", "int": "sahih_adad", "float": "aashariya", "str": "matn", "list": "fehrist",
           "tuple": "tuple", "dict": "lughat", "set": "majmua", "type": "qism", "len": "lambai",
           "range": "had", "sum": "jama", "min": "kam_se_kam", "max": "zyada_se_zyada", "sorted": "tarteeb",
           "round": "gol_karo", "abs": "mutlaq", "all": "sab", "any": "koi", "exit": "bahar"},
}
_VYANJAN = {"C": "ch", "CH": "chh", "TT": "t", "TTH": "th", "DD": "d", "DDH": "dh", "NN": "n", "NNN": "n",
            "NG": "ng", "NY": "ny", "LL": "l", "LLL": "zh", "RR": "r", "SS": "sh", "YY": "y", "KHANDA T": "t"}
_SVAR = {"AA": "a", "II": "i", "UU": "u", "EE": "e", "OO": "o", "VOCALIC R": "ri", "CANDRA E": "e",
         "CANDRA O": "o", "CANDRA A": "a"}
#: Languages that drop a word's final unwritten "a": वापस is "vapas".
_HALANT = {"hi", "mr", "gu", "pa", "bn"}


def roman(word: str, code: str) -> str:
    """A rough Latin spelling, worked out from the letters' Unicode names."""
    if code == "ur":
        return ""
    parts = []
    for part in unicodedata.normalize("NFD", unicodedata.normalize("NFC", word)).split("_"):
        out: list[str] = []
        inherent = False  # the last letter still carries its unwritten "a"
        for c in unicodedata.normalize("NFC", part):
            name = unicodedata.name(c, "")
            kind = name.split(" ", 1)[1] if " " in name else ""
            if kind.startswith("LETTER CHILLU"):
                if inherent:
                    out.append("a")
                out.append(kind.split()[-1].lower().replace("nn", "n").replace("ll", "l").replace("rr", "r"))
                inherent = False
            elif kind.startswith("LETTER "):
                if inherent:
                    out.append("a")
                sound = kind.removeprefix("LETTER ")
                if unicodedata.category(c) == "Lo" and sound.endswith("A") and sound not in ("A", "AA", "CANDRA A"):
                    out.append(_VYANJAN.get(sound[:-1], sound[:-1].lower()))
                    inherent = True
                else:
                    out.append(_SVAR.get(sound, sound.lower()))
                    inherent = False
            elif "VOWEL SIGN" in kind or "AU LENGTH MARK" in kind:
                sound = kind.split("SIGN ")[-1]
                out.append(_SVAR.get(sound, sound.lower()))
                inherent = False
            elif "VIRAMA" in kind:
                inherent = False
            elif "NUKTA" in kind:
                if out and out[-1] in ("d", "dh"):  # ड़ is said with an r
                    out[-1] = out[-1].replace("d", "r")
            elif any(s in kind for s in ("ANUSVARA", "CANDRABINDU", "BINDI", "TIPPI")):
                if inherent:
                    out.append("a")
                out.append("m" if code in ("te", "ml", "kn") else "n")
                inherent = False
        clustered = len(part) > 1 and any("VIRAMA" in unicodedata.name(c, "") for c in part[-3:-1])
        if inherent and (code not in _HALANT or clustered or len(out) == 1):
            out.append("a")
        parts.append("".join(out))
    return "_".join(parts)


# --- highlighting -----------------------------------------------------------

_AAGE, _PEECHHE = r"(?<![\w\x{200C}\x{200D}])", r"(?![\w\x{200C}\x{200D}])"
_NAAM = r"[\w\x{200C}\x{200D}]+"
#: Letters that exist both as one character and as letter + mark.
_JOD = {unicodedata.normalize("NFD", c): c for c in map(chr, range(0x0600, 0x0E00))
        if len(unicodedata.normalize("NFD", c)) > 1}


def _roop(word: str) -> str:
    """A regex matching every way of encoding `word`."""
    text, out = unicodedata.normalize("NFD", word), ""
    while text:
        n = next((n for n in (3, 2) if text[:n] in _JOD and len(text) >= n), 1)
        out += f"(?:{text[:n]}|{_JOD[text[:n]]})" if n > 1 else re.escape(text[0])
        text = text[n:]
    return out


def _koi(words) -> str:
    # longest first, so that a word never hides a longer one that begins with it
    return "(?:" + "|".join(_roop(w) for w in sorted(set(words), key=lambda w: (-len(w), w))) + ")"


def _rules(packs: list[Pack], key: str) -> dict:
    """The highlighting rules for one language, or for several together."""
    def words(names, table="keywords"):
        return [w for p in packs for w, e in getattr(p, table).items() if names(e)]

    constants = ("True", "False", "None")
    keywords = words(lambda e: e not in constants)
    errors = {e for p in packs for e in p.exceptions}
    types = {"int", "float", "str", "bool", "list", "tuple", "dict", "set", "frozenset", "frozendict",
             "bytes", "bytearray", "complex", "object", "type", "slice", "range"}
    # a word that is a keyword in one of the languages is shown as a keyword
    taken = set(words(lambda e: True))

    def alias(names):
        return [w for w in words(names, "builtins") if w not in taken]

    code = [{"include": f"#{key}"}]
    # a format such as {x:#x} comes first: its # does not start a comment
    spec = {"match": r"(?:![rsa])?:[^{}\[\]()\"']*(?=[{}])", "name": "constant.other.format-spec.shilp"}
    embedded = {"begin": r"\{(?!\{)", "end": r"\}", "name": "meta.embedded.expression.shilp",
                "patterns": [spec, *code]}
    strings = []
    for f in (True, False):
        prefix = r"(?i:(?<![\w])(?:[ft]r?|r[ft]))" if f else r"(?i:(?<![\w])(?:r|u|b|br|rb))?"
        inner = [{"match": r"\{\{|\}\}", "name": "constant.character.escape.shilp"}, embedded] if f else []
        for quote, kind in (('"""', "triple"), ("'''", "triple"), ('"', "double"), ("'", "single")):
            strings.append({
                "begin": prefix + quote,
                "end": quote if kind == "triple" else rf"{quote}|(?<!\\)$",
                "name": f"string.quoted.{kind}.shilp",
                "patterns": [{"match": r"\\.", "name": "constant.character.escape.shilp"}, *inner],
            })
    return {"patterns": [
        {"match": "#.*$", "name": "comment.line.number-sign.shilp"},
        *strings,
        {"match": f"{_AAGE}({_koi(words(lambda e: e == 'def'))})\\s+({_NAAM})", "captures": {
            "1": {"name": "keyword.control.shilp"}, "2": {"name": "entity.name.function.shilp"}}},
        {"match": f"{_AAGE}({_koi(words(lambda e: e == 'class'))})\\s+({_NAAM})", "captures": {
            "1": {"name": "keyword.control.shilp"}, "2": {"name": "entity.name.type.class.shilp"}}},
        # after a dot it is an attribute, whatever the word
        {"match": rf"(?<=\.)\s*{_NAAM}", "name": "variable.other.member.shilp"},
        {"match": _AAGE + _koi(words(lambda e: e in constants)) + _PEECHHE, "name": "constant.language.shilp"},
        {"match": _AAGE + _koi(keywords) + _PEECHHE, "name": "keyword.control.shilp"},
        {"match": _AAGE + _koi(alias(lambda e: e in errors)) + _PEECHHE, "name": "support.type.exception.shilp"},
        {"match": _AAGE + _koi(alias(lambda e: e in types)) + _PEECHHE, "name": "support.type.shilp"},
        {"match": _AAGE + _koi(alias(lambda e: e not in types | errors)) + _PEECHHE,
         "name": "support.function.builtin.shilp"},
        {"match": _AAGE + r"(?:0[xX][0-9a-fA-F_]+|0[bBoO][0-7_]+|(?:[\p{Nd}_]+\.?[\p{Nd}_]*|\.\p{Nd}[\p{Nd}_]*)"
                          r"(?:[eE][+-]?\p{Nd}+)?[jJ]?)" + _PEECHHE, "name": "constant.numeric.shilp"},
        # consume other names whole, so that no rule matches inside them
        {"match": _NAAM},
    ]}


def grammar() -> dict:
    marked = [{
        "begin": rf"^[ \t]*#.*?\bshilp:[ \t]*(?i:{code})\b.*$",
        "beginCaptures": {"0": {"name": "comment.line.number-sign.shilp"}},
        "end": r"(?!)",  # never: the marker holds for the rest of the file
        "contentName": f"meta.language.{code}.shilp",
        "patterns": [{"include": f"#{code}"}],
    } for code in PACKS]
    return {
        "$schema": "https://raw.githubusercontent.com/martinring/tmlanguage/master/tmlanguage.json",
        "information_for_contributors": ["Generated by tools/build_vscode.py. Do not edit by hand."],
        "name": "Shilp",
        "scopeName": "source.shilp",
        # an unmarked file may be in any language, so all of them are tried
        "patterns": [*marked, {"include": "#sab"}],
        "repository": {**{c: _rules([p], c) for c, p in PACKS.items()}, "sab": _rules(list(PACKS.values()), "sab")},
    }


# --- completions and typing -------------------------------------------------

#: Blocks offered as you type; {if} stands for the language's word.
SNIPPETS = {
    "if": ["{if} ${1:x}:", "\t$0"],
    "ifelse": ["{if} ${1:x}:", "\t$2", "{else}:", "\t$0"],
    "elif": ["{elif} ${1:x}:", "\t$0"],
    "else": ["{else}:", "\t$0"],
    "for": ["{for} ${1:x} {in} ${2:y}:", "\t$0"],
    "forrange": ["{for} ${1:x} {in} {range}(${2:10}):", "\t$0"],
    "while": ["{while} ${1:x}:", "\t$0"],
    "def": ["{def} ${1:f}($2):", "\t$0"],
    "class": ["{class} ${1:A}:", "\t{def} __init__(${2:self}):", "\t\t$0"],
    "try": ["{try}:", "\t$1", "{except} ${2:{Exception}} {as} ${3:e}:", "\t$0"],
    "tryf": ["{try}:", "\t$1", "{except} ${2:{Exception}} {as} ${3:e}:", "\t$4", "{finally}:", "\t$0"],
    "with": ["{with} ${1:x} {as} ${2:y}:", "\t$0"],
    "match": ["{match} ${1:x}:", "\t{case} ${2:y}:", "\t\t$0"],
    "from": ["{from} ${1:x} {import} $0"],
    "main": ["{if} __name__ == \"__main__\":", "\t$0"],
}


def data() -> dict:
    langs = {}
    for code, p in PACKS.items():
        words = {**p.ulta_keywords, **p.ulta_builtins}

        def latin(english):
            return APNE.get(code, {}).get(english) or roman(words[english], code)

        def fill(line):
            return re.sub(r"\{([A-Za-z]+)\}", lambda m: words[m[1]], line)

        langs[code] = {
            "name": p.name,
            "words": [[w, e, latin(e), "keyword" if e in p.ulta_keywords else
                       "class" if e in p.exceptions else "function"] for e, w in words.items()],
            "snippets": [[fill(body[0]).split(" ")[0].rstrip(":"), key,
                          latin("if" if key in ("ifelse", "main") else
                                "for" if key == "forrange" else "try" if key == "tryf" else key),
                          "\n".join(map(fill, body))] for key, body in SNIPPETS.items()],
        }
    return {"//": "Generated by tools/build_vscode.py. Do not edit by hand.", "languages": langs}


def configuration() -> dict:
    def words(*names):
        # JavaScript regexes here have no \x{...} or useful \b for these scripts
        found = {f for p in PACKS.values() for w, e in p.keywords.items() if e in names
                 for f in (w, unicodedata.normalize("NFD", w))}
        return "(" + "|".join(sorted(found, key=lambda w: (-len(w), w))) + ")"

    pairs = [["{", "}"], ["[", "]"], ["(", ")"]]
    return {
        "comments": {"lineComment": "#"},
        "brackets": pairs,
        "autoClosingPairs": [{"open": a, "close": b} for a, b in pairs]
        + [{"open": q, "close": q, "notIn": ["string", "comment"]} for q in "\"'"],
        "surroundingPairs": pairs + [['"', '"'], ["'", "'"]],
        "wordPattern": {"pattern": r"[\p{L}\p{M}\p{N}_\u200c\u200d]+", "flags": "u"},
        "indentationRules": {
            "increaseIndentPattern": r"^\s*[^#\s].*:\s*(#.*)?$",
            "decreaseIndentPattern": rf"^\s*{words('else', 'elif', 'except', 'finally')}(\s.*)?:\s*(#.*)?$",
        },
        "onEnterRules": [{
            "beforeText": {"pattern": rf"^\s*{words('return', 'break', 'continue', 'pass', 'raise')}(\s.*)?$"},
            "action": {"indent": "outdent"},
        }],
    }


# --- output -----------------------------------------------------------------


def files() -> dict[Path, str]:
    def dump(value):
        return json.dumps(value, ensure_ascii=False, indent=1) + "\n"

    return {
        EXT / "syntaxes" / "shilp.tmLanguage.json": dump(grammar()),
        EXT / "language-configuration.json": dump(configuration()),
        EXT / "languages.json": json.dumps(data(), ensure_ascii=False, indent=None, separators=(",", ":")) + "\n",
    }


def package() -> Path:
    """Write the .vsix, which is a zip file with a manifest."""
    info = json.loads((EXT / "package.json").read_text(encoding="utf-8"))
    prop = "".join(f'<Property Id="Microsoft.VisualStudio.{k}" Value="{escape(v)}"/>' for k, v in {
        "Code.Engine": info["engines"]["vscode"], "Code.ExtensionDependencies": "", "Code.ExtensionPack": "",
        "Code.ExtensionKind": "ui,workspace,web", "Code.LocalizedLanguages": "", "Code.ExecutesCode": "true",
        "Services.GitHubFlavoredMarkdown": "true", "Services.Content.Pricing": "Free"}.items())
    manifest = f"""<?xml version="1.0" encoding="utf-8"?>
<PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011">
<Metadata>
<Identity Language="en-US" Id="{info['name']}" Version="{info['version']}" Publisher="{info['publisher']}"/>
<DisplayName>{escape(info['displayName'])}</DisplayName>
<Description xml:space="preserve">{escape(info['description'])}</Description>
<Tags>shilp,snippet,__ext_shilp,__web_extension</Tags>
<Categories>{escape(','.join(info['categories']))}</Categories>
<GalleryFlags>Public</GalleryFlags>
<Properties>{prop}</Properties>
</Metadata>
<Installation><InstallationTarget Id="Microsoft.VisualStudio.Code"/></Installation>
<Dependencies/>
<Assets>
<Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true"/>
<Asset Type="Microsoft.VisualStudio.Services.Content.Details" Path="extension/README.md" Addressable="true"/>
</Assets>
</PackageManifest>
"""
    types = "".join(f'<Default Extension=".{e}" ContentType="{t}"/>' for e, t in (
        ("json", "application/json"), ("js", "application/javascript"), ("md", "text/markdown"),
        ("vsixmanifest", "text/xml")))
    out = MOOL / "dist" / f"{info['name']}-{info['version']}.vsix"
    contents = {
        "extension.vsixmanifest": manifest,
        "[Content_Types].xml": '<?xml version="1.0" encoding="utf-8"?>\n<Types xmlns="http://schemas.openxmlformats'
                               f'.org/package/2006/content-types">{types}</Types>\n',
    }
    for name in ("package.json", "README.md", "extension.js", "languages.json", "language-configuration.json",
                 "syntaxes/shilp.tmLanguage.json"):
        contents[f"extension/{name}"] = (EXT / name).read_text(encoding="utf-8")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in contents.items():
            z.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), text, zipfile.ZIP_DEFLATED)
    return out


def main() -> int:
    if "--check" in sys.argv:
        old = [p for p, text in files().items() if not p.is_file() or p.read_text(encoding="utf-8") != text]
        for p in old:
            print(f"out of date: {p.relative_to(MOOL)}")
        return bool(old)
    for path, text in files().items():
        path.write_text(text, encoding="utf-8")
        print(path.relative_to(MOOL), len(text.encode()))
    if "--package" in sys.argv:
        print(package().relative_to(MOOL))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
