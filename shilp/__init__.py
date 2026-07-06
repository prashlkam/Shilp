"""शिल्प (Shilp) — हिन्दी में लिखी जाने वाली, पायथन पर आधारित प्रोग्रामिंग भाषा।

A Hindi programming language whose semantics are identical to Python.
Shilp source (.shilp) is transpiled token-for-token to Python and executed
by CPython; keywords, builtins and runtime messages are in Hindi.
"""

__version__ = "0.1.0"

from .transpiler import shilp_se_python, python_se_shilp  # noqa: F401
