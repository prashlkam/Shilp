"""रूपांतरक परीक्षण — keyword remapping, digits, strings, positions."""

import ast
import unittest

from shilp.transpiler import AdhuraSrotTruti, python_se_shilp, shilp_se_python


class KeywordTests(unittest.TestCase):
    def test_all_hard_keywords_roundtrip(self):
        from shilp.shabdkosh import KEYWORDS

        for hindi, angrezi in KEYWORDS.items():
            py = shilp_se_python(f"{hindi}\n")
            self.assertEqual(py.strip(), angrezi, f"{hindi} → {angrezi}")

    def test_basic_program(self):
        src = 'अगर सत्य:\n    x = 1\nअन्यथा:\n    x = 2\n'
        self.assertEqual(shilp_se_python(src), "if True:\n    x = 1\nelse:\n    x = 2\n")

    def test_soft_keywords(self):
        src = "मिलान x:\n    मामला 1:\n        छोड़ो\n"
        py = shilp_se_python(src)
        ast.parse(py)  # valid python
        self.assertIn("match x:", py)
        self.assertIn("case 1:", py)

    def test_lazy_soft_keyword(self):
        py = shilp_se_python("विलंबित आयात json\nविलंबित से os आयात path\n")
        self.assertEqual(py, "lazy import json\nlazy from os import path\n")
        # soft keyword: still usable as an identifier, like in python
        self.assertEqual(shilp_se_python("विलंबित = 1\n"), "lazy = 1\n")

    def test_is_not_and_not_in(self):
        py = shilp_se_python("अगर x है नहीं रिक्त और y नहीं में z:\n    छोड़ो\n")
        self.assertEqual(py, "if x is not None and y not in z:\n    pass\n")

    def test_line_numbers_preserved(self):
        src = "\n\nकार्य f():\n    वापस १\n\n\nx = f()\n"
        py = shilp_se_python(src)
        self.assertEqual(src.count("\n"), py.count("\n"))
        tree = ast.parse(py)
        func = tree.body[0]
        self.assertEqual(func.lineno, 3)

    def test_english_keyword_rejected_with_hint(self):
        with self.assertRaises(SyntaxError) as cm:
            shilp_se_python("if x:\n    छोड़ो\n")
        self.assertIn("अगर", str(cm.exception))
        self.assertNotIsInstance(cm.exception, AdhuraSrotTruti)

    def test_hindi_keyword_names_not_touched_in_attributes(self):
        # attribute access uses NAME tokens too — Hindi keyword remap applies,
        # but ordinary Hindi identifiers pass through unchanged
        py = shilp_se_python("वस्तु.गुण = 5\n")
        self.assertEqual(py, "वस्तु.गुण = 5\n")


class VartaniTests(unittest.TestCase):
    """Words that look identical but are stored as different code points."""

    def test_precomposed_nukta_keywords(self):
        # ड़ typed as the single character U+095C instead of ड + nukta
        for hindi, angrezi in (("तो\u095cो", "break"), ("छो\u095cो", "pass"), ("पक\u095cो", "except")):
            self.assertEqual(shilp_se_python(f"{hindi}\n").strip(), angrezi)

    def test_joiners_inside_keywords_ignored(self):
        shabd = "अन्\u200dयथा"
        if not shabd.isidentifier():
            self.skipTest("इस पायथन में नामों में ZWJ मान्य नहीं")
        self.assertEqual(shilp_se_python(f"{shabd}\n").strip(), "else")

    def test_ordinary_names_keep_their_spelling(self):
        src = "ल\u095cका = 1\n"
        self.assertEqual(shilp_se_python(src), src)


class StringTests(unittest.TestCase):
    def test_keywords_inside_strings_untouched(self):
        src = 'x = "अगर और नहीं"\ny = \'\'\'कार्य\nवापस\'\'\'\n'
        py = shilp_se_python(src)
        self.assertIn('"अगर और नहीं"', py)
        self.assertIn("कार्य\nवापस", py)

    def test_fstring_expression_translated_literal_not(self):
        src = 'z = f"अगर {1 अगर सत्य अन्यथा 2} अन्यथा"\n'
        py = shilp_se_python(src)
        self.assertIn("{1 if True else 2}", py)
        self.assertIn("अगर", py)  # the literal text stays Hindi
        ns: dict = {}
        exec(compile(py, "<t>", "exec"), ns)
        self.assertEqual(ns["z"], "अगर 1 अन्यथा")

    def test_comments_untouched(self):
        py = shilp_se_python("x = 1  # अगर यह टिप्पणी है १२३\n")
        self.assertIn("# अगर यह टिप्पणी है १२३", py)


class DigitTests(unittest.TestCase):
    def test_devanagari_int_float_exponent(self):
        py = shilp_se_python("a = १२\nb = १२.५\nc = १e३\nd = ०.५\n")
        ns: dict = {}
        exec(compile(py, "<t>", "exec"), ns)
        self.assertEqual((ns["a"], ns["b"], ns["c"], ns["d"]), (12, 12.5, 1e3, 0.5))

    def test_digits_in_strings_preserved(self):
        py = shilp_se_python('s = "१२३"\n')
        ns: dict = {}
        exec(compile(py, "<t>", "exec"), ns)
        self.assertEqual(ns["s"], "१२३")

    def test_digits_in_fstring_expression_converted(self):
        py = shilp_se_python('s = f"{१ + १}"\n')
        ns: dict = {}
        exec(compile(py, "<t>", "exec"), ns)
        self.assertEqual(ns["s"], "2")


class ReverseTests(unittest.TestCase):
    def test_python_to_shilp_roundtrip(self):
        py_src = (
            "def f(n):\n"
            "    total = 0\n"
            "    for i in range(n):\n"
            "        if i % 2 == 0 and i is not None:\n"
            "            total += i\n"
            "        elif i == 3:\n"
            "            continue\n"
            "        else:\n"
            "            pass\n"
            "    return total\n"
        )
        shilp_src = python_se_shilp(py_src)
        back = shilp_se_python(shilp_src)
        self.assertEqual(ast.dump(ast.parse(back)), ast.dump(ast.parse(py_src)))

    def test_name_that_is_a_shilp_keyword_is_reported(self):
        # as Shilp, `हर = 1` would come back as the broken python `for = 1`
        for naam in ("हर", "तो\u095cो", "मिलान"):
            with self.subTest(naam), self.assertRaises(SyntaxError) as cm:
                python_se_shilp(f"x = 0\n{naam} = 1\n", "<t>")
            self.assertIn(naam, cm.exception.msg)
            self.assertEqual((cm.exception.lineno, cm.exception.offset), (2, 1))

    def test_keyword_text_in_strings_is_not_a_clash(self):
        self.assertEqual(python_se_shilp('x = "हर"  # हर\n'), 'x = "हर"  # हर\n')

    def test_incomplete_source_marker(self):
        with self.assertRaises(AdhuraSrotTruti):
            shilp_se_python('x = """अधूरा\n')


if __name__ == "__main__":
    unittest.main()
