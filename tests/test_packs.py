"""Language packs — every pack in packs/ goes through the same tests, so a new
language needs no new test code."""

import contextlib
import hashlib
import http.server
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path

from shilp import bhasha, nidhi, shabdkosh, truti
from shilp.shabdkosh import HINDI, PATTERNS, Pack, PackTruti
from shilp.transpiler import bhasha_badlo, python_se_shilp, shilp_se_python

MOOL = Path(__file__).resolve().parent.parent
FILES = {p.parents[1].name.removeprefix("shilp-"): p for p in sorted(MOOL.glob("packs/*/*/pack.toml"))}
PACKS = {code: Pack.from_text(p.read_text(encoding="utf-8")) for code, p in FILES.items()}
SAB = {"hi": HINDI, **PACKS}

PROGRAMS = [
    "total = 0\nfor i in range(10):\n    if i % 2 and not i == 3:\n        total += i\n    elif i > 8 or i is None:\n        break\n    else:\n        continue\nprint(total, len([1, 2]), max(3, 4))\n",
    "class A:\n    def __init__(self, n=2):\n        self.n = n\n    @property\n    def sq(self):\n        return self.n ** 2\nprint(A().sq, isinstance(A(), A))\n",
    "try:\n    int('x')\nexcept ValueError as e:\n    print(type(e).__name__)\nfinally:\n    print('done')\n",
    "def g():\n    yield from (x for x in range(3))\nprint(sum(g()), list(map(lambda v: v + 1, g())))\n",
    "def f(p):\n    match p:\n        case [x, y]:\n            return f'{x if x else 0}{y}'\n        case _:\n            return None\nprint(f([1, 2]), f(3))\n",
    "import math\nfrom math import sqrt as r\nprint(math.floor(2.5), r(4))\nx = 1\ndef h():\n    global x\n    x = 5\n    assert x\n    del x\n    x = 6\nh()\nwhile x > 5:\n    x -= 1\nprint(x)\n",
]


def chalao(py: str, pack: Pack | None = None) -> str:
    out = io.StringIO()
    ns = {"__name__": "__main__"}
    if pack:
        ns["__builtins__"] = nidhi.builtins_for(pack)
    with contextlib.redirect_stdout(out):
        exec(compile(py, "<t>", "exec"), ns)
    return out.getvalue()


class PackTests(unittest.TestCase):
    """Run for every pack, Hindi included."""

    def test_expected_packs_exist(self):
        self.assertEqual(set(PACKS), {"bn", "gu", "kn", "ml", "mr", "or", "pa", "ta", "te", "ur"})
        self.assertEqual(set(SAB), set(bhasha.JNAT))

    def test_complete_and_consistent(self):
        for code, pack in SAB.items():
            with self.subTest(code):
                self.assertEqual(pack.code, code)
                self.assertEqual(pack.missing(), [])
                self.assertEqual((pack.name_en, pack.name), bhasha.JNAT[code])

    def test_same_output_as_python(self):
        for code, pack in SAB.items():
            for i, py in enumerate(PROGRAMS):
                with self.subTest(code, program=i):
                    shilp = bhasha_badlo(py, pack)
                    self.assertNotRegex(shilp, r"\b(if|for|def|print|class|while)\b")
                    self.assertEqual(chalao(shilp_se_python(shilp, pack=pack), pack), chalao(py))

    def test_round_trip(self):
        for code, pack in SAB.items():
            for py in PROGRAMS:
                with self.subTest(code):
                    self.assertEqual(shilp_se_python(python_se_shilp(py, pack=pack), pack=pack), py)

    def test_native_digits(self):
        for code, pack in SAB.items():
            with self.subTest(code):
                d = pack.digits
                src = f'x = {d[1]}{d[2]}.{d[5]}\ny = f"{d[3]}{{{d[4]} + 1}}"\n'
                self.assertEqual(shilp_se_python(src, pack=pack), f'x = 12.5\ny = f"{d[3]}{{4 + 1}}"\n')

    def test_errors_are_translated(self):
        self.addCleanup(shabdkosh.set_display, HINDI)
        for code, pack in SAB.items():
            with self.subTest(code):
                shabdkosh.set_display(pack)
                self.assertEqual(
                    truti.antim_pankti(ZeroDivisionError, ZeroDivisionError("division by zero")),
                    f"{pack.exceptions['ZeroDivisionError']} (ZeroDivisionError): {pack.messages['zero_div']}\n",
                )
                for key in PATTERNS:
                    n = PATTERNS[key].groups
                    self.assertTrue(pack.messages[key].format(*"abcde"[:n]))

    def test_keywords_in_errors_use_the_files_language(self):
        # Kannada program, errors shown in Tamil
        self.addCleanup(shabdkosh.set_display, HINDI)
        shabdkosh.set_display(PACKS["ta"])
        kn = PACKS["kn"]
        src = f"{kn.ulta_keywords['if']} 1:\nx = 1\n"
        with self.assertRaises(SyntaxError) as cm:
            truti.compile_karo(shilp_se_python(src, "<kn>", kn), src, "<kn>", kn)
        text = "".join(truti.format_hindi_exception(SyntaxError, cm.exception, None))
        self.assertIn(f"'{kn.ulta_keywords['if']}'", text)
        self.assertIn("வரியில்", text)

    def test_marker_after_error_in_right_to_left_text(self):
        ur = PACKS["ur"]
        src = f"x = {ur.ulta_keywords['not']} 1 + )\n"
        with self.assertRaises(SyntaxError) as cm:
            truti.compile_karo(shilp_se_python(src, "<ur>", ur), src, "<ur>", ur)
        self.assertIn("    ^^^ )\n", truti._syntax_lines(cm.exception))


class BadloTests(unittest.TestCase):
    """Converting a program from one language to another."""

    def test_between_languages(self):
        for a in ("hi", "ta", "ur"):
            for b in ("mr", "ml"):
                for py in PROGRAMS:
                    with self.subTest(f"{a} to {b}"):
                        first = bhasha_badlo(py, SAB[a])
                        second = bhasha_badlo(first, SAB[b], frm=SAB[a])
                        self.assertEqual(second, bhasha_badlo(py, SAB[b]))

    def test_programs_own_names_are_kept(self):
        # `sum` is a variable here, not the builtin
        out = bhasha_badlo("sum = 1\nprint(sum)\n", PACKS["ta"])
        self.assertEqual(out, "sum = 1\nஅச்சிடு(sum)\n")

    def test_new_word_already_used_by_program(self):
        # the program has its own variable named with Tamil's word for `len`
        out = bhasha_badlo("நீளம் = 5\nx = len('ab')\n", PACKS["ta"])
        self.assertEqual(out, "நீளம் = 5\nx = len('ab')\n")

    def test_attributes_and_keyword_arguments_untouched(self):
        src = "x.print = 1\nf(max=2)\n'{}'.format(1)\n"
        self.assertEqual(bhasha_badlo(src, PACKS["ta"]), src)


class SurakshaTests(unittest.TestCase):
    """A pack must not be able to do anything beyond renaming."""

    def bigado(self, purana: str, naya: str):
        text = FILES["ta"].read_text(encoding="utf-8")
        self.assertIn(purana, text)
        with self.assertRaises(PackTruti) as cm:
            Pack.from_text(text.replace(purana, naya, 1))
        return str(cm.exception)

    def test_rejects(self):
        cases = {
            "unknown builtin": ('print = "', '__import__ = "'),
            "missing keyword": ('while = "வரை"\n', ""),
            "one word, two meanings": ('or = "அல்லது"', 'or = "மற்றும்"'),
            "english word": ('or = "அல்லது"', 'or = "while"'),
            "not a word": ('or = "அல்லது"', 'or = "அல்லது அது"'),
            "invisible joiner": ('or = "அல்லது"', 'or = "அல்\u200cலது"'),
            "attribute access in template": ("'{0}' என்ற பெயர் வரை", "'{0.__class__}' என்ற பெயர் வரை"),
            "extra placeholder": ("'{0}' என்ற பெயர் வரை", "'{7}' என்ற பெயர் வரை"),
            "terminal escape": ("சுழியால் வகுக்க", "\\u001b[2J"),
            "text direction override": ("சுழியால் வகுக்க", "\u202e"),
            "wrong format version": ("pack_format = 1", "pack_format = 99"),
            "path in code": ('code = "ta"', 'code = "../ta"'),
            "not toml": ("[keywords]", "[keywords"),
        }
        for name, (a, b) in cases.items():
            with self.subTest(name):
                self.bigado(a, b)


class LangCommandTests(unittest.TestCase):
    """`shilp lang` and language selection, end to end."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name)
        self.env = {**os.environ, "PYTHONPATH": str(MOOL), "SHILP_HOME": str(self.d / "home")}
        for key in ("SHILP_LANG", "SHILP_INDEX"):
            self.env.pop(key, None)

    def shilp(self, *args, code=0, input=None, **env):
        r = subprocess.run(
            [sys.executable, "-m", "shilp", *map(str, args)],
            capture_output=True, text=True, encoding="utf-8", input=input,
            cwd=self.d, env={**self.env, "PYTHONIOENCODING": "utf-8", **env}, timeout=60,
        )
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        self.assertNotIn("Traceback (most", r.stderr)
        return r.stdout + r.stderr

    def likho(self, name: str, text: str) -> Path:
        path = self.d / name
        path.write_text(text, encoding="utf-8")
        return path

    def test_add_use_run_remove(self):
        self.assertIn("shilp lang add ta", self.shilp("lang", "use", "ta", code=2))
        self.shilp("lang", "add", "தமிழ்", "Kannada")  # native and English names
        self.assertIn("தமிழ்", self.shilp("lang", "use", "tamil"))
        self.assertRegex(self.shilp("lang"), r"\* ta")
        self.assertIn("பயன்பாடு:", self.shilp("--help"))
        self.shilp("new", "a.shilp")
        self.assertIn("வணக்கம், உலகமே!", self.shilp("a.shilp"))
        self.shilp("new", "a.shilp", code=2)  # never overwrites
        self.shilp("lang", "remove", "ta")
        self.assertIn("प्रयोग:", self.shilp("--help"))  # back to Hindi
        self.shilp("lang", "remove", "hi", code=2)

    def test_example_of_every_pack(self):
        self.shilp("lang", "add", *PACKS)
        for code, pack in PACKS.items():
            with self.subTest(code):
                out = self.shilp(MOOL / "packs" / f"shilp-{code}" / "examples" / "namaste.shilp")
                self.assertEqual(len(out.splitlines()), 5)
                self.assertIn(": 6", out)

    def test_marker_beats_every_setting(self):
        self.shilp("lang", "add", "ta", "kn")
        kn = PACKS["kn"].ulta_builtins["print"]
        f = self.likho("k.shilp", f"# shilp: kn\n{kn}(1)\n")
        self.assertEqual(self.shilp("--lang", "ta", f), "1\n")
        self.assertEqual(self.shilp(f, SHILP_LANG="ta"), "1\n")

    def test_project_file(self):
        self.shilp("lang", "add", "mr")
        self.likho("shilp.toml", 'language = "mr"\n')
        self.assertEqual(self.shilp(self.likho("m.shilp", "छापा(बेरीज([१, २]))\n")), "3\n")

    def test_modules_in_different_languages(self):
        # योग is `sum` in Hindi but an ordinary name in Marathi, and the
        # other way round for बेरीज; neither may leak into the other
        self.shilp("lang", "add", "mr", "ta")
        self.likho("m1.shilp", "# shilp: mr\nकार्य f(x):\n    परत बेरीज(x)\n")
        self.likho("m2.shilp", "# shilp: ta\nசெயல் g(x):\n    திருப்பு கூட்டுத்தொகை(x)\n")
        main = self.likho("m.shilp", "# shilp: hi\nआयात m1, m2\nछापो(m1.f([१]), m2.g([२]), योग([३]))\nछापो(बेरीज)\n")
        out = self.shilp(main, code=1)
        self.assertIn("1 2 3\n", out)
        self.assertIn("'बेरीज' परिभाषित नहीं है", out)

    def test_missing_language_and_wrong_language_hint(self):
        f = self.likho("t.shilp", "# shilp: ta\nஅச்சிடு(1)\n")
        self.assertIn("shilp lang add ta", self.shilp(f, code=2))
        self.shilp("lang", "add", "ta")
        g = self.likho("u.shilp", "செயல் f():\n    திருப்பு 1\nஅச்சிடு(f())\n")
        self.assertIn("# shilp: ta", self.shilp(g, code=1))

    def test_convert_command(self):
        self.shilp("lang", "add", "te")
        self.shilp("translate", MOOL / "examples" / "varg.shilp", "--to", "te", "-o", "v.shilp")
        text = (self.d / "v.shilp").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# shilp: te\n"))
        self.assertEqual(self.shilp("v.shilp"), self.shilp(MOOL / "examples" / "varg.shilp"))

    def test_repl_switches_and_keeps_variables(self):
        self.shilp("lang", "add", "ta")
        out = self.shilp(input="x = ५\n:lang ta\nஅச்சிடு(x + ௧)\n_y\n")
        self.assertIn("6\n", out)
        self.assertIn("'_y' என்ற பெயர்", out)

    def _wheel(self, code="ta", text=None) -> bytes:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr(f"shilp_{code}/pack.toml", text or FILES[code].read_text(encoding="utf-8"))
            z.writestr(f"shilp_{code}/__init__.py", "raise SystemExit('pack code was run')")
        return buf.getvalue()

    def test_offline_install_from_wheel(self):
        w = self.d / "shilp_ta-0.1.0-py3-none-any.whl"
        w.write_bytes(self._wheel())
        self.assertIn("தமிழ்", self.shilp("lang", "add", w))
        self.assertIn("அச்சிடு", self.shilp("lang", "words", "ta"))
        w.write_bytes(b"not a zip")
        self.shilp("lang", "add", w, code=2)

    def test_download_is_checked(self):
        good = self._wheel()
        files = {"/good.whl": good, "/bad.whl": good + b"x"}

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                base = f"http://127.0.0.1:{self.server.server_port}"
                if m := re.fullmatch(r"/(good|bad)/shilp-ta/json", self.path):
                    body = json.dumps({"urls": [{
                        "packagetype": "bdist_wheel", "url": f"{base}/{m[1]}.whl",
                        "digests": {"sha256": hashlib.sha256(good).hexdigest()},
                    }]}).encode()
                else:
                    body = files.get(self.path)
                self.send_response(200 if body else 404)
                self.end_headers()
                self.wfile.write(body or b"")

            def log_message(self, *args):
                pass

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"
        # Hide the repository's own packs/ so that `add ta` has to download.
        (self.d / "lib").mkdir()
        (self.d / "lib" / "shilp").symlink_to(MOOL / "shilp")
        env = {"PYTHONPATH": str(self.d / "lib"), "no_proxy": "*"}
        self.assertIn("SHA-256", self.shilp("lang", "add", "ta", code=2, SHILP_INDEX=f"{base}/bad", **env))
        self.assertIn("404", self.shilp("lang", "add", "ta", code=2, SHILP_INDEX=f"{base}/none", **env))
        self.assertIn("தமிழ்", self.shilp("lang", "add", "ta", SHILP_INDEX=f"{base}/good", **env))


class LexerTests(unittest.TestCase):
    def test_highlights_marked_language(self):
        try:
            from pygments.token import Keyword
        except ImportError:
            self.skipTest("pygments not installed")
        from shilp.lexer import ShilpLexer

        bhasha._cache["ta"] = PACKS["ta"]
        self.addCleanup(bhasha._cache.pop, "ta", None)
        self.assertIn((Keyword, "எனில்"), list(ShilpLexer().get_tokens("# shilp: ta\nஎனில் x:\n")))


if __name__ == "__main__":
    unittest.main()
