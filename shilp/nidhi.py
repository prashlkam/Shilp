"""निधि — each language's names for Python's builtins.

The aliases are the same objects as their English originals, so shadowing,
identity checks and isinstance all behave exactly like Python. English names
remain available, which keeps copied Python snippets working.

Every module gets the table for its own language as `__builtins__`, rather than
all languages sharing Python's: the same word can mean different things in,
say, Hindi and Marathi, and modules in both can be part of one program.
"""

import builtins as _builtins

from .shabdkosh import HINDI, Pack

_kosh: dict[str, dict] = {}


def _bahar(code=0):
    """कार्यक्रम से बाहर निकलें। (exit)"""
    raise SystemExit(code)


def _upnaam(pack: Pack) -> dict:
    names = {}
    for shabd, angrezi in pack.builtins.items():
        obj = _bahar if angrezi == "exit" else getattr(_builtins, angrezi, None)
        if obj is not None:  # e.g. frozendict before Python 3.15
            names[shabd] = obj
    return names


def builtins_for(pack: Pack) -> dict:
    """The `__builtins__` table for modules written in `pack`'s language."""
    if pack.code not in _kosh:
        _kosh[pack.code] = {**vars(_builtins), **_upnaam(pack)}
    return _kosh[pack.code]


def sthapit_karo(pack: Pack = HINDI) -> None:
    """Add one language's names to Python's own builtins, for programs that
    embed Shilp and exec() its output themselves."""
    for shabd, obj in _upnaam(pack).items():
        setattr(_builtins, shabd, obj)
