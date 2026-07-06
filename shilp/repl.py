"""अन्तरक्रियात्मक सत्र (REPL) — a Hindi interactive console.

Each input buffer is transpiled to Python, compiled with codeop (so
multi-line constructs prompt for continuation), and executed in a shared
namespace with the Hindi builtins installed. Errors render in Hindi.
Every successfully compiled buffer is registered in linecache under a unique
pseudo-filename so later tracebacks can show the offending console line.
"""

import code
import linecache
import sys

from . import __version__, nidhi, truti
from .transpiler import AdhuraSrotTruti, shilp_se_python

BANNER = (
    f"शिल्प {__version__} (पायथन {sys.version.split()[0]} पर आधारित)\n"
    'मदद के लिए सहायता() लिखें। बाहर निकलने के लिए बाहर() लिखें या Ctrl-D दबाएँ।'
)
EXIT_MSG = "अलविदा!"


class ShilpConsole(code.InteractiveConsole):
    def __init__(self, locals=None):
        super().__init__(locals=locals, filename="<कंसोल>")
        self._ginti = 0

    def runsource(self, source, filename="<कंसोल>", symbol="single"):
        try:
            py = shilp_se_python(source, filename)
        except AdhuraSrotTruti:
            return True  # need more input
        except SyntaxError as e:
            truti.print_hindi_exception(type(e), e, None)
            return False
        self._ginti += 1
        naam = f"<कंसोल-{self._ginti}>"
        try:
            code_obj = self.compile(py, naam, symbol)
        except (OverflowError, SyntaxError, ValueError) as e:
            if isinstance(e, SyntaxError):
                truti.sudharit_syntax(e, source)
                e.filename = filename
            truti.print_hindi_exception(type(e), e, None)
            return False
        if code_obj is None:
            return True
        lines = source.splitlines(keepends=True)
        linecache.cache[naam] = (len(source), None, lines, naam)
        self.runcode(code_obj)
        return False

    def runcode(self, code_obj):
        try:
            exec(code_obj, self.locals)
        except SystemExit:
            raise
        except BaseException:
            etype, value, tb = sys.exc_info()
            truti.print_hindi_exception(etype, value, tb.tb_next if tb else tb)

    def write(self, data):
        # InteractiveConsole hard-codes this one English string on Ctrl-C.
        if data.strip() == "KeyboardInterrupt":
            data = "कुंजीपटल विराम (KeyboardInterrupt)\n"
        sys.stderr.write(data)


def chalao(namespace=None) -> int:
    """Run the Shilp REPL. Returns the process exit code."""
    nidhi.sthapit_karo()
    truti.install()
    try:
        import readline  # noqa: F401  (line editing & history, if available)
    except ImportError:
        pass
    ns = namespace if namespace is not None else {"__name__": "__main__", "__doc__": None}
    console = ShilpConsole(locals=ns)
    try:
        console.interact(banner=BANNER, exitmsg=EXIT_MSG)
    except SystemExit as e:
        print(EXIT_MSG)
        return int(e.code or 0) if not isinstance(e.code, str) else 1
    return 0
