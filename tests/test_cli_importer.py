"""CLI और आयातक परीक्षण — end-to-end via subprocess."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

MOOL = Path(__file__).resolve().parent.parent
UDAHARAN = MOOL / "examples"


def shilp(*args, cwd=None):
    # an empty SHILP_HOME keeps the developer's own language settings out
    env = dict(os.environ, PYTHONPATH=str(MOOL), SHILP_HOME=str(MOOL / "tests" / "nahin"))
    env.pop("SHILP_LANG", None)
    return subprocess.run(
        [sys.executable, "-m", "shilp", *args],
        capture_output=True,
        text=True,
        cwd=cwd,
        env=env,
        timeout=60,
    )


class CliTests(unittest.TestCase):
    def test_namaste(self):
        r = shilp("chalao", str(UDAHARAN / "namaste.shilp"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(
            r.stdout,
            "नमस्ते, अर्जुन!\nनमस्ते, प्रिया!\nनमस्ते, कबीर!\n",
        )

    def test_direct_file_invocation(self):
        r = shilp(str(UDAHARAN / "ginti.shilp"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("तीन-पाँच!", r.stdout)
        self.assertIn("१ से १५ तक का योग: 120", r.stdout)

    def test_varg(self):
        r = shilp(str(UDAHARAN / "varg.shilp"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("आशा की राशि: 1650.0", r.stdout)
        self.assertIn("त्रुटि पकड़ी गई", r.stdout)
        self.assertIn("लेन-देन समाप्त।", r.stdout)

    def test_hindi_traceback_on_error(self):
        r = shilp(str(UDAHARAN / "truti_udaharan.shilp"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("अनुरेखण (सबसे हालिया कॉल अंतिम):", r.stderr)
        self.assertIn("कार्य 'भाग'", r.stderr)
        self.assertIn("शून्य से भाग त्रुटि (ZeroDivisionError)", r.stderr)
        self.assertIn("शून्य से भाग संभव नहीं", r.stderr)
        # the traceback shows the original Hindi source line
        self.assertIn("वापस अ / ब", r.stderr)

    def test_importer_multi_file(self):
        r = shilp("chalao", str(UDAHARAN / "aayat" / "mukhya.shilp"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("[सहायक] नमस्ते, मुख्य कार्यक्रम!", r.stdout)
        self.assertIn("5.0", r.stdout)

    def test_anuvad(self):
        r = shilp("anuvad", str(UDAHARAN / "namaste.shilp"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("def अभिवादन(नाम):", r.stdout)
        self.assertIn("return f\"नमस्ते, {नाम}!\"", r.stdout)

    def test_anuvad_ulta(self):
        with tempfile.TemporaryDirectory() as d:
            py = Path(d) / "hisaab.py"
            py.write_text(
                "def add(a, b):\n"
                "    if a is not None:\n"
                "        return a + b\n"
                "    return b\n",
                encoding="utf-8",
            )
            r = shilp("anuvad", "--ulta", str(py))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("कार्य add(a, b):", r.stdout)
            self.assertIn("अगर a है नहीं रिक्त:", r.stdout)
            self.assertIn("वापस a + b", r.stdout)

            # -o writes Shilp that runs and matches the original Python
            out = Path(d) / "hisaab.shilp"
            r = shilp("anuvad", "--ulta", str(py), "-o", str(out))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("शिल्प कोड", r.stdout)
            (out.parent / "chalao.shilp").write_text(
                'आयात hisaab\nछापो(hisaab.add(२, ३))\n', encoding="utf-8"
            )
            r = shilp("chalao", str(out.parent / "chalao.shilp"), cwd=d)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("5", r.stdout)

    def test_jaanch_ok_and_fail(self):
        r = shilp("jaanch", str(UDAHARAN / "namaste.shilp"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("ठीक है ✓", r.stdout)

        with tempfile.TemporaryDirectory() as d:
            kharab = Path(d) / "kharab.shilp"
            kharab.write_text("अगर सत्य\n    छोड़ो\n", encoding="utf-8")
            r = shilp("jaanch", str(kharab))
            self.assertEqual(r.returncode, 1)
            self.assertIn("वाक्यविन्यास त्रुटि", r.stderr)

    def test_syntax_error_marker_in_real_files(self):
        # CPython re-reads files that exist on disk, so in-memory tests alone
        # would miss a wrong column here
        apekshit = "    x = १ अगर सत्य\n" + " " * 8 + "^" * 9 + "\n"
        with tempfile.TemporaryDirectory() as d:
            kharab = Path(d) / "kharab.shilp"
            kharab.write_text("x = १ अगर सत्य\n", encoding="utf-8")
            mukhya = Path(d) / "mukhya.shilp"
            mukhya.write_text("आयात kharab\n", encoding="utf-8")
            for name, args in (
                ("run", [str(kharab)]),
                ("check", ["jaanch", str(kharab)]),
                ("import", [str(mukhya)]),
            ):
                with self.subTest(name):
                    r = shilp(*args)
                    self.assertEqual(r.returncode, 1)
                    self.assertIn(apekshit, r.stderr)

    def test_anuvad_ulta_reports_name_clash(self):
        with tempfile.TemporaryDirectory() as d:
            py = Path(d) / "takrav.py"
            out = Path(d) / "takrav.shilp"
            py.write_text("हर = 1\n", encoding="utf-8")
            r = shilp("anuvad", "--ulta", str(py), "-o", str(out))
            self.assertEqual(r.returncode, 1)
            self.assertIn("'हर'", r.stderr)
            self.assertFalse(out.exists())

    def test_english_keyword_error_message(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "ang.shilp"
            f.write_text("for i in श्रेणी(3):\n    छापो(i)\n", encoding="utf-8")
            r = shilp(str(f))
            self.assertEqual(r.returncode, 1)
            self.assertIn("'for'", r.stderr)
            self.assertIn("'हर'", r.stderr)

    def test_version_and_help(self):
        r = shilp("--version")
        self.assertIn("शिल्प 0.1.0", r.stdout)
        r = shilp("--madad")
        self.assertIn("प्रयोग:", r.stdout)

    def test_repl_pipe(self):
        env = dict(os.environ, PYTHONPATH=str(MOOL))
        r = subprocess.run(
            [sys.executable, "-m", "shilp", "repl"],
            input="x = २१\nछापो(x * २)\nछापो(अनजान)\n",
            capture_output=True,
            text=True,
            env=env,
            timeout=60,
        )
        self.assertIn("42", r.stdout)
        self.assertIn("नाम त्रुटि (NameError)", r.stderr)
        self.assertIn("शिल्प", r.stderr + r.stdout)  # banner

    def test_sys_argv_passed(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "tark.shilp"
            f.write_text("आयात sys\nछापो(sys.argv[1])\n", encoding="utf-8")
            r = shilp(str(f), "नमस्ते-तर्क")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout, "नमस्ते-तर्क\n")


if __name__ == "__main__":
    unittest.main()
