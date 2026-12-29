"""Pygments lexer for Shilp — syntax highlighting in docs, Sphinx, mdBook etc.

Registered via the ``pygments.lexers`` entry point in pyproject.toml, so
``pygmentize -l shilp`` works once shilp is installed alongside pygments.
Pygments itself is an optional dependency.
"""

from . import bhasha
from .shabdkosh import HINDI, maanak

try:
    from pygments.lexers.python import PythonLexer
    from pygments.token import Keyword, Name

    class ShilpLexer(PythonLexer):
        name = "Shilp"
        aliases = ["shilp"]
        filenames = ["*.shilp"]
        mimetypes = ["text/x-shilp"]

        def get_tokens_unprocessed(self, text):
            try:
                pack = bhasha.for_source(text)
            except bhasha.BhashaTruti:
                pack = HINDI
            for index, token, value in super().get_tokens_unprocessed(text):
                if token in Name and maanak(value) in pack.keywords:
                    yield index, Keyword, value
                elif token in Name and maanak(value) in pack.builtins:
                    yield index, Name.Builtin, value
                else:
                    yield index, token, value

except ImportError:  # pragma: no cover

    class ShilpLexer:  # type: ignore[no-redef]
        def __init__(self, *args, **kwargs):
            raise ImportError("ShilpLexer needs pygments (pip install pygments)")
