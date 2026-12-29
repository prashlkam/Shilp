"""शब्दकोश (word tables) — language packs and the rules for loading them.

A pack is one TOML file holding a language's keywords, builtins, exception
names, messages and interface text. Hindi ships here as hi.toml; other packs
are separate downloads (see shilp/bhasha.py). A pack is only ever read as data
and is checked before use, so a bad or hostile pack cannot run code or give a
word a meaning outside the fixed lists below.
"""

import json
import keyword
import re
import string
import tomllib
import unicodedata
from importlib import resources

PACK_FORMAT = 1
SECTIONS = ("keywords", "builtins", "exceptions", "messages", "ui")

#: Contextual in Python, so they stay usable as ordinary names.
SOFT = frozenset({"match", "case", "lazy"})

_JOINERS = str.maketrans("", "", "\u200c\u200d")


class PackTruti(ValueError):
    """A language pack is malformed. The message lists every problem found."""


def maanak(shabd: str) -> str:
    """Canonical spelling of a word, for looking it up in the keyword tables.

    The same visible word can be typed as different code points: ड़ is either
    one character or ड + nukta, and some keyboards add invisible joiners.
    """
    return unicodedata.normalize("NFKC", shabd).translate(_JOINERS)


def _read(name: str) -> dict:
    with resources.files(__package__).joinpath(name).open("rb") as f:
        return tomllib.load(f)


#: message id → regex over CPython's English text, in matching order.
PATTERNS: dict[str, re.Pattern] = {k: re.compile(v) for k, v in _read("core.toml")["patterns"].items()}
_ENGLISH = _read("en.toml")
_HINDI = _read("hi.toml")

#: What a complete pack must define, taken from the built-in tables.
ZAROORI: dict[str, frozenset] = {
    "keywords": frozenset(keyword.kwlist) | SOFT,
    "builtins": frozenset(_HINDI["builtins"]),
    "exceptions": frozenset(_HINDI["exceptions"]),
    "messages": frozenset(PATTERNS),
    "ui": frozenset(_ENGLISH["ui"]),
}


def _slots(template: str) -> set[int]:
    """Numbers used as {0}, {1}… in a template; rejects anything fancier, such
    as {0.__class__}, which str.format would otherwise evaluate."""
    slots = set()
    for _, field, spec, conv in string.Formatter().parse(template):
        if field is None:
            continue
        if not (field.isascii() and field.isdigit()) or spec or conv:
            raise ValueError(f"only simple placeholders like {{0}} are allowed: {template!r}")
        slots.add(int(field))
    return slots


class Pack:
    """One language: word tables in both directions plus its display text."""

    def __init__(self, data: dict):
        self._galat: list[str] = []
        info = data.get("pack")
        info = info if isinstance(info, dict) else {}
        for key in ("code", "name", "name_en"):
            if not isinstance(info.get(key), str) or not info[key].isprintable():
                raise PackTruti(f"[pack] {key} is missing")
        if not re.fullmatch(r"[a-z]{2,3}(-[a-z]{4})?", info["code"]):
            raise PackTruti(f"[pack] code {info['code']!r} is not a language code")
        if info.get("pack_format") != PACK_FORMAT:
            raise PackTruti(f"pack_format must be {PACK_FORMAT} for this version of Shilp")
        self.code: str = info["code"]
        self.name: str = info["name"]
        self.name_en: str = info["name_en"]
        self.status: str = str(info.get("status", "draft"))
        self.digits: str = str(info.get("digits", "0123456789"))
        if len(self.digits) != 10 or [unicodedata.decimal(c, -1) for c in self.digits] != list(range(10)):
            self._galat.append("[pack] digits must be the digits 0 to 9 in order")

        sections = {}
        for name in SECTIONS:
            table = data.get(name, {})
            sections[name] = table if isinstance(table, dict) else {}
            for key in sections[name].keys() - ZAROORI[name]:
                self._galat.append(f"[{name}] unknown entry {key!r}")

        #: every word → python keyword, and the main word for each keyword.
        self.keywords, self.ulta_keywords = self._words(sections["keywords"], "keywords", {})
        for key in ZAROORI["keywords"] - self.ulta_keywords.keys():
            self._galat.append(f"[keywords] {key} is missing")
        self.builtins, self.ulta_builtins = self._words(sections["builtins"], "builtins", self.keywords)

        self.exceptions = self._texts(sections["exceptions"], "exceptions", lambda _: 0)
        for english, text in self.exceptions.items():
            word = maanak(text.replace(" ", "_"))
            if word.isidentifier() and word not in self.keywords and word not in self.builtins:
                self.builtins[word] = english
                self.ulta_builtins.setdefault(english, word)

        self.messages = self._texts(sections["messages"], "messages", lambda k: PATTERNS[k].groups)
        self._ui = self._texts(
            sections["ui"], "ui", lambda k: len(_slots(_ENGLISH["ui"][k]))
        )
        commands = data.get("commands", {})
        self.commands: dict[str, str] = dict(_ENGLISH["commands"])
        for key, value in (commands if isinstance(commands, dict) else {}).items():
            if key in self.commands and isinstance(value, str) and re.fullmatch(r"[^\s/\\]+", value):
                self.commands[key] = value
            else:
                self._galat.append(f"[commands] {key} is not valid")
        if self._galat:
            raise PackTruti("; ".join(sorted(self._galat)))

    @classmethod
    def from_text(cls, text: str) -> "Pack":
        try:
            return cls(tomllib.loads(text))
        except tomllib.TOMLDecodeError as e:
            raise PackTruti(str(e)) from None

    def _words(self, table: dict, section: str, taken: dict) -> tuple[dict, dict]:
        words: dict[str, str] = {}
        main: dict[str, str] = {}
        for english, value in table.items():
            if english not in ZAROORI[section]:
                continue
            for raw in value if isinstance(value, list) else [value]:
                if not isinstance(raw, str):
                    self._galat.append(f"[{section}] {english} must be text")
                    continue
                word = unicodedata.normalize("NFKC", raw)
                if maanak(word) != word:
                    self._galat.append(f"[{section}] {raw!r} contains an invisible joiner")
                elif not word.isidentifier() or word.isascii():
                    self._galat.append(f"[{section}] {raw!r} cannot be used as a word")
                elif word in words or word in taken:
                    other = words.get(word) or taken[word]
                    self._galat.append(f"[{section}] {raw!r} means both {other} and {english}")
                else:
                    words[word] = english
                    main.setdefault(english, word)
        return words, main

    def _texts(self, table: dict, section: str, allowed) -> dict[str, str]:
        texts = {}
        for key, value in table.items():
            if key not in ZAROORI[section]:
                continue
            # Joiners are normal in prose; other invisible characters, such as
            # those that reverse text direction, are not.
            if not isinstance(value, str) or not value or not value.translate(_JOINERS).isprintable():
                self._galat.append(f"[{section}] {key} must be one line of text")
                continue
            try:
                if section != "exceptions" and any(n >= allowed(key) for n in _slots(value)):
                    raise ValueError(f"{key} uses a placeholder that does not exist")
            except ValueError as e:
                self._galat.append(f"[{section}] {e}")
                continue
            texts[key] = value
        return texts

    def ui(self, key: str, *args) -> str:
        """Interface text, in English where the pack has no translation."""
        return (self._ui.get(key) or _ENGLISH["ui"][key]).format(*args)

    def missing(self) -> list[str]:
        """Entries still falling back to English, as 'section.key'."""
        have = {
            "keywords": self.ulta_keywords,
            "builtins": self.ulta_builtins,
            "exceptions": self.exceptions,
            "messages": self.messages,
            "ui": self._ui,
        }
        return sorted(f"{s}.{k}" for s in SECTIONS for k in ZAROORI[s] - have[s].keys())

    def __repr__(self) -> str:
        return f"<Pack {self.code} {json.dumps(self.name, ensure_ascii=False)}>"


HINDI = Pack(_HINDI)

#: Language of errors, prompts and help. The CLI sets this from the user's
#: settings; code that embeds Shilp gets Hindi unless it changes it.
_dikhao = HINDI


def display() -> Pack:
    return _dikhao


def set_display(pack: Pack) -> None:
    global _dikhao
    _dikhao = pack


#: filename → language it was written in, so that an error can quote keywords
#: as they appear in the file even when the message is in another language.
SROT: dict[str, Pack] = {}

# Hindi tables under their original names, for code that imports them.
KEYWORDS: dict[str, str] = {w: e for w, e in HINDI.keywords.items() if e not in SOFT}
SOFT_KEYWORDS: dict[str, str] = {w: e for w, e in HINDI.keywords.items() if e in SOFT}
SAB_KEYWORDS: dict[str, str] = HINDI.keywords
ULTA_KEYWORDS: dict[str, str] = {e: w for e, w in HINDI.ulta_keywords.items() if e not in SOFT}
ULTA_SAB: dict[str, str] = HINDI.ulta_keywords
BUILTINS: dict[str, str] = HINDI.builtins
EXCEPTION_NAAM: dict[str, str] = HINDI.exceptions
