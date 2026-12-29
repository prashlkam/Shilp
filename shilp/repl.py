"""अन्तरक्रियात्मक सत्र (REPL) — an interactive console in any language.

Each input buffer is transpiled to Python, compiled with codeop (so
multi-line constructs prompt for continuation), and executed in a shared
namespace with the language's builtins. Every successfully compiled buffer is
registered in linecache under a unique pseudo-filename so later tracebacks can
show the offending console line.

`:lang ta` switches language; variables are kept.
"""

import code
import linecache
import sys

from . import __version__, bhasha, nidhi, shabdkosh, truti
from .transpiler import AdhuraSrotTruti, shilp_se_python


class ShilpConsole(code.InteractiveConsole):
    def __init__(self, locals=None, pack=None):
        super().__init__(locals=locals, filename="<shilp>")
        self._ginti = 0
        self.bhasha_chuno(pack or bhasha.get(bhasha.default_code))

    def bhasha_chuno(self, pack):
        self.pack = pack
        self.locals["__builtins__"] = nidhi.builtins_for(pack)

    def runsource(self, source, filename="<shilp>", symbol="single"):
        if source.startswith(":lang"):
            self._bhasha_aadesh(source[5:].strip())
            return False
        try:
            py = shilp_se_python(source, filename, self.pack)
        except AdhuraSrotTruti:
            return True  # need more input
        except SyntaxError as e:
            truti.print_hindi_exception(type(e), e, None)
            return False
        self._ginti += 1
        naam = f"<shilp-{self._ginti}>"
        try:
            code_obj = self.compile(py, naam, symbol)
        except (OverflowError, SyntaxError, ValueError) as e:
            if isinstance(e, SyntaxError):
                truti.sudharit_syntax(e, source, self.pack)
                e.filename = filename
            truti.print_hindi_exception(type(e), e, None)
            return False
        if code_obj is None:
            return True
        shabdkosh.SROT[naam] = self.pack
        lines = source.splitlines(keepends=True)
        linecache.cache[naam] = (len(source), None, lines, naam)
        self.runcode(code_obj)
        return False

    def _bhasha_aadesh(self, name):
        if name:
            try:
                pack = bhasha.get(name)
            except bhasha.BhashaTruti as e:
                self.write(f"{e}\n")
                return
            self.bhasha_chuno(pack)
            shabdkosh.set_display(pack)
        self.write(f"{self.pack.name} ({self.pack.code})\n")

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
            data = truti.hindi_naam(KeyboardInterrupt) + "\n"
        sys.stderr.write(data)


def chalao(namespace=None) -> int:
    """Run the Shilp REPL. Returns the process exit code."""
    truti.install()
    try:
        import readline  # noqa: F401  (line editing & history, if available)
    except ImportError:
        pass
    ns = namespace if namespace is not None else {"__name__": "__main__", "__doc__": None}
    console = ShilpConsole(locals=ns)

    def dikhao(value):
        # Python stores the last result as `_` in its own builtins, which this
        # console's language-specific table would not see.
        sys.__displayhook__(value)
        if value is not None:
            ns["__builtins__"]["_"] = value

    purana, sys.displayhook = sys.displayhook, dikhao
    pack = shabdkosh.display()
    names = [console.pack.ulta_builtins.get(n, n) for n in ("help", "exit")]
    banner = f"{pack.ui('banner', __version__, sys.version.split()[0])}\n{pack.ui('banner_hint', *names)}"
    try:
        console.interact(banner=banner, exitmsg="")
        print(shabdkosh.display().ui("goodbye"))
    except SystemExit as e:
        print(shabdkosh.display().ui("goodbye"))
        return int(e.code or 0) if not isinstance(e.code, str) else 1
    finally:
        sys.displayhook = purana
    return 0
