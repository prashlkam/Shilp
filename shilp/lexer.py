"""Pygments lexer for Shilp — syntax highlighting in docs, Sphinx, mdBook etc.

Registered via the ``pygments.lexers`` entry point in pyproject.toml, so
``pygmentize -l shilp`` works once shilp is installed alongside pygments.
Pygments itself is an optional dependency.
"""

from .shabdkosh import BUILTINS, SAB_KEYWORDS

try:
    from pygments.lexers.python import PythonLexer
    from pygments.token import Keyword, Name

    class ShilpLexer(PythonLexer):
        name = "Shilp"
        aliases = ["shilp"]
        filenames = ["*.shilp"]
        mimetypes = ["text/x-shilp"]

        _KEYWORDS = frozenset(SAB_KEYWORDS)
        _BUILTINS = frozenset(BUILTINS) | {"बाहर"}

        def get_tokens_unprocessed(self, text):
            for index, token, value in super().get_tokens_unprocessed(text):
                if token in Name and value in self._KEYWORDS:
                    yield index, Keyword, value
                elif token in Name and value in self._BUILTINS:
                    yield index, Name.Builtin, value
                else:
                    yield index, token, value

except ImportError:  # pragma: no cover

    class ShilpLexer:  # type: ignore[no-redef]
        def __init__(self, *args, **kwargs):
            raise ImportError("ShilpLexer के लिए pygments आवश्यक है (pip install pygments)")
