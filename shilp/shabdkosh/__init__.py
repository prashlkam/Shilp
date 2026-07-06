"""शब्दकोश (word tables) — data-driven Hindi↔English mappings.

All mappings live in TOML files in this package so that additional Indian
language packs can be added later without touching the engine.
"""

import tomllib
from importlib import resources


def _load(name: str) -> dict:
    with resources.files(__package__).joinpath(name).open("rb") as f:
        return tomllib.load(f)


_kw = _load("keywords.toml")

#: Hindi → English, hard keywords only (reserved in Shilp).
KEYWORDS: dict[str, str] = dict(_kw["keywords"])

#: Hindi → English, soft keywords (match/case) — remappable, not reserved.
SOFT_KEYWORDS: dict[str, str] = dict(_kw["soft_keywords"])

#: Hindi → English, everything the transpiler rewrites.
SAB_KEYWORDS: dict[str, str] = {**KEYWORDS, **SOFT_KEYWORDS}

#: English → Hindi, hard keywords (for reverse translation & error messages).
ULTA_KEYWORDS: dict[str, str] = {v: k for k, v in KEYWORDS.items()}

#: English → Hindi, all keywords.
ULTA_SAB: dict[str, str] = {v: k for k, v in SAB_KEYWORDS.items()}

#: Hindi builtin alias → English builtin name.
BUILTINS: dict[str, str] = dict(_load("builtins.toml")["builtins"])

#: English exception/warning class name → Hindi display name.
EXCEPTION_NAAM: dict[str, str] = dict(_load("exceptions.toml")["exceptions"])

#: (regex pattern, Hindi template) pairs for exception message translation.
SANDESH: list[tuple[str, str]] = [
    (m["pattern"], m["hindi"]) for m in _load("messages.toml")["messages"]
]
