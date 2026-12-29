"""त्रुटि-अनुवाद परीक्षण — Hindi exception names, messages and tracebacks."""

import unicodedata
import unittest

from shilp import truti
from shilp.transpiler import shilp_se_python


def pakdo(shilp_src: str) -> BaseException:
    py = shilp_se_python(shilp_src)
    try:
        exec(compile(py, "<परीक्षण>", "exec"), {"__name__": "__main__"})
    except BaseException as e:
        return e
    raise AssertionError("कोई त्रुटि नहीं उठी")


class NaamTests(unittest.TestCase):
    def test_known_names(self):
        self.assertEqual(truti.hindi_naam(TypeError), "प्रकार त्रुटि (TypeError)")
        self.assertEqual(truti.hindi_naam(ZeroDivisionError), "शून्य से भाग त्रुटि (ZeroDivisionError)")

    def test_unknown_name_falls_back(self):
        class AnokhiTruti(Exception):
            pass

        self.assertEqual(truti.hindi_naam(AnokhiTruti), "AnokhiTruti")


class SandeshTests(unittest.TestCase):
    def test_name_error(self):
        e = pakdo("छापो(अनजान_चर)\n")
        self.assertIn("परिभाषित नहीं है", truti.hindi_sandesh(e))
        self.assertIn("अनजान_चर", truti.hindi_sandesh(e))

    def test_zero_division(self):
        e = pakdo("x = १ / ०\n")
        self.assertEqual(truti.hindi_sandesh(e), "शून्य से भाग संभव नहीं")

    def test_type_error_operands(self):
        e = pakdo("x = १ + 'अ'\n")
        self.assertIn("समर्थित नहीं", truti.hindi_sandesh(e))

    def test_key_error(self):
        e = pakdo("d = {}\nx = d['चाबी']\n")
        self.assertEqual(truti.hindi_sandesh(e), "कुंजी 'चाबी' नहीं मिली")

    def test_index_error(self):
        e = pakdo("x = [१][५]\n")
        self.assertEqual(truti.hindi_sandesh(e), "सूची अनुक्रमणिका सीमा से बाहर है")

    def test_unknown_message_falls_back_verbatim(self):
        e = ValueError("एकदम नया अनोखा संदेश xyz")
        self.assertEqual(truti.hindi_sandesh(e), "एकदम नया अनोखा संदेश xyz")


class TracebackTests(unittest.TestCase):
    def test_traceback_structure(self):
        e = pakdo("कार्य भाग(अ, ब):\n    वापस अ / ब\nछापो(भाग(१०, ०))\n")
        text = "".join(truti.format_hindi_exception(type(e), e, e.__traceback__))
        self.assertIn("अनुरेखण (सबसे हालिया कॉल अंतिम):", text)
        self.assertIn("पंक्ति", text)
        self.assertIn("कार्य 'भाग'", text)
        self.assertIn("<मुख्य स्तर>", text)
        self.assertIn("शून्य से भाग त्रुटि (ZeroDivisionError)", text)

    def test_chained_exception(self):
        # `raise X from Y` is written with से: उठाओ मान_त्रुटि('...') से मूल
        e = pakdo(
            "कोशिश:\n"
            "    x = १ / ०\n"
            "पकड़ो शून्य_भाग_त्रुटि जैसा मूल:\n"
            "    उठाओ मान_त्रुटि('आगे भेजा') से मूल\n"
        )
        text = "".join(truti.format_hindi_exception(type(e), e, e.__traceback__))
        self.assertIn("प्रत्यक्ष कारण", text)
        self.assertIn("मान त्रुटि (ValueError)", text)
        self.assertIn("शून्य से भाग त्रुटि (ZeroDivisionError)", text)


class SyntaxTests(unittest.TestCase):
    def test_english_keyword_suggestion(self):
        try:
            shilp_se_python("while सत्य:\n    छोड़ो\n", "<t>")
        except SyntaxError as e:
            self.assertIn("जब_तक", str(e))
        else:
            self.fail("SyntaxError अपेक्षित थी")

    def test_python_syntax_error_gets_hindi_line(self):
        src = "अगर सत्य\n    छोड़ो\n"  # missing colon
        py = shilp_se_python(src, "<t>")
        try:
            compile(py, "<t>", "exec")
        except SyntaxError as e:
            truti.sudharit_syntax(e, src)
            self.assertIn("अगर", e.text)
            rendered = "".join(truti.format_hindi_exception(type(e), e, None))
            self.assertIn("वाक्यविन्यास त्रुटि (SyntaxError)", rendered)
        else:
            self.fail("SyntaxError अपेक्षित थी")

    def test_keyword_requoted_in_messages(self):
        # "expected an indented block after 'if' statement on line 1"
        src = "अगर सत्य:\nx = १\n"
        py = shilp_se_python(src, "<t>")
        try:
            compile(py, "<t>", "exec")
        except (SyntaxError, IndentationError) as e:
            rendered = "".join(truti.format_hindi_exception(type(e), e, None))
            self.assertIn("'अगर'", rendered)
        else:
            self.fail("IndentationError अपेक्षित थी")


def syntax_truti(src: str) -> SyntaxError:
    try:
        compile(shilp_se_python(src, "<t>"), "<t>", "exec")
    except SyntaxError as e:
        return truti.sudharit_syntax(e, src)
    raise AssertionError("SyntaxError अपेक्षित थी")


class CaretTests(unittest.TestCase):
    """The ^ marker must point at the Hindi source, not the generated Python."""

    def chihnit(self, src: str) -> str:
        e = syntax_truti(src)
        # tokenizer errors carry an empty range; the marker is then one wide
        return e.text[e.offset - 1 : max(e.end_offset - 1, e.offset)]

    def test_after_keywords(self):
        self.assertEqual(self.chihnit("अगर सत्य और नहीं १ + :\n    छोड़ो\n"), ":")

    def test_after_much_longer_keywords(self):
        self.assertEqual(self.chihnit("जब_तक असत्य और असत्य )\n"), ")")

    def test_range_ending_in_a_keyword(self):
        self.assertEqual(self.chihnit("x = १ अगर सत्य\n"), "१ अगर सत्य")

    def test_second_line_and_indentation(self):
        self.assertEqual(self.chihnit("अगर सत्य:\n    x = नहीं १ + )\n"), ")")

    def test_rendered_marker_lines_up(self):
        e = syntax_truti("हिन्दी_गिनती = नहीं १ + )\n")
        rekha, chihn = truti._syntax_lines(e)[1:]
        pehle = rekha[: rekha.index(")")]
        # matras such as ि take a cell; virama and anusvara do not
        cells = sum(unicodedata.category(c) not in ("Mn", "Me", "Cf") for c in pehle)
        self.assertEqual(chihn, " " * cells + "^\n")


if __name__ == "__main__":
    unittest.main()
