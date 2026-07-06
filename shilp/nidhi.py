"""निधि — Hindi builtin aliases, injected into the `builtins` module.

The aliases are the same objects as their English originals, so shadowing,
identity checks and isinstance all behave exactly like Python. English names
remain available, which keeps copied Python snippets working.
"""

import builtins as _builtins

from .shabdkosh import BUILTINS

_sthapit = False


def _bahar(code=0):
    """बाहर(कोड=0) — कार्यक्रम से बाहर निकलें। (exit)"""
    raise SystemExit(code)


def sthapit_karo() -> None:
    """Install the Hindi builtin aliases (idempotent)."""
    global _sthapit
    if _sthapit:
        return
    for hindi, angrezi in BUILTINS.items():
        obj = getattr(_builtins, angrezi, None)
        if obj is not None:
            setattr(_builtins, hindi, obj)
    setattr(_builtins, "बाहर", _bahar)
    _sthapit = True
