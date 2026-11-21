"""चालन परीक्षण — differential execution: Shilp output == Python output."""

import contextlib
import io
import sys
import unittest

from shilp import nidhi
from shilp.transpiler import python_se_shilp, shilp_se_python

nidhi.sthapit_karo()


def chalao(shilp_src: str) -> str:
    py = shilp_se_python(shilp_src)
    out = io.StringIO()
    ns = {"__name__": "__main__"}
    with contextlib.redirect_stdout(out):
        exec(compile(py, "<परीक्षण>", "exec"), ns)
    return out.getvalue()


def py_chalao(py_src: str) -> str:
    out = io.StringIO()
    ns = {"__name__": "__main__"}
    with contextlib.redirect_stdout(out):
        exec(compile(py_src, "<ref>", "exec"), ns)
    return out.getvalue()


class DifferentialTests(unittest.TestCase):
    """Machine-convert reference Python to Shilp, run both, diff the output."""

    CORPUS = [
        # loops, conditions, arithmetic
        "total = 0\nfor i in range(10):\n    if i % 2:\n        total += i\nprint(total)\n",
        # while/break/continue
        "i = 0\nwhile True:\n    i += 1\n    if i == 3:\n        continue\n    if i > 5:\n        break\nprint(i)\n",
        # functions, defaults, *args
        "def f(a, b=2, *rest):\n    return a + b + sum(rest)\nprint(f(1), f(1, 5), f(1, 2, 3, 4))\n",
        # classes, inheritance, super
        "class A:\n    def go(self):\n        return 'A'\nclass B(A):\n    def go(self):\n        return super().go() + 'B'\nprint(B().go())\n",
        # exceptions with else/finally
        "try:\n    x = 1 / 0\nexcept ZeroDivisionError as e:\n    print('caught')\nelse:\n    print('no')\nfinally:\n    print('done')\n",
        # generators and yield
        "def gen(n):\n    for i in range(n):\n        yield i * i\nprint(list(gen(4)))\n",
        # comprehensions, lambda, sorting
        "xs = [3, 1, 2]\nprint(sorted(xs, key=lambda v: -v), [v * 2 for v in xs if v > 1])\n",
        # dicts, sets, unpacking
        "d = {'a': 1, 'b': 2}\nk, v = max(d.items(), key=lambda kv: kv[1])\nprint(k, v, {x for x in 'aabb'} == {'a', 'b'})\n",
        # with statement
        "import io\nwith io.StringIO('hello') as f:\n    print(f.read())\n",
        # match statement
        "def kind(x):\n    match x:\n        case 0:\n            return 'zero'\n        case [a, b]:\n            return f'pair {a}{b}'\n        case _:\n            return 'other'\nprint(kind(0), kind([1, 2]), kind('x'))\n",
        # decorators
        "def twice(fn):\n    def w(*a):\n        return fn(*a) * 2\n    return w\n@twice\ndef three():\n    return 3\nprint(three())\n",
        # walrus and ternary
        "print(y := 10, 'big' if y > 5 else 'small')\n",
        # string methods stay English
        "s = 'नमस्ते दुनिया'\nprint(s.split(), s.upper() == s)\n",
    ]

    def test_corpus(self):
        for py_src in self.CORPUS:
            with self.subTest(src=py_src.splitlines()[0]):
                shilp_src = python_se_shilp(py_src)
                self.assertEqual(chalao(shilp_src), py_chalao(py_src))


class HindiBuiltinTests(unittest.TestCase):
    def test_hindi_builtins(self):
        out = chalao(
            "छापो(लंबाई([१, २, ३]), योग(श्रेणी(५)), अधिकतम(४, ९), पूर्णांक('१२'))\n"
        )
        self.assertEqual(out, "3 10 9 12\n")

    def test_hindi_types_and_isinstance(self):
        out = chalao(
            "छापो(उदाहरण_है(५, पूर्णांक), प्रकार('अ') है पाठ, सूची('अब'))\n"
        )
        self.assertEqual(out, "True True ['अ', 'ब']\n")

    def test_hindi_exception_aliases(self):
        out = chalao(
            "कोशिश:\n"
            "    उठाओ मान_त्रुटि('ग़लत')\n"
            "पकड़ो मान_त्रुटि जैसा त:\n"
            "    छापो('पकड़ा:', त)\n"
        )
        self.assertEqual(out, "पकड़ा: ग़लत\n")

    def test_shadowing_works_like_python(self):
        out = chalao("लंबाई = लैम्ब्डा x: 99\nछापो(लंबाई('अब'))\n")
        self.assertEqual(out, "99\n")

    def test_async_await(self):
        out = chalao(
            "आयात asyncio\n"
            "असिंक कार्य काम():\n"
            "    प्रतीक्षा asyncio.sleep(0)\n"
            "    वापस ४२\n"
            "छापो(asyncio.run(काम()))\n"
        )
        self.assertEqual(out, "42\n")

    @unittest.skipUnless(sys.version_info >= (3, 15), "पायथन ३.१५+ आवश्यक")
    def test_lazy_import_and_frozendict(self):
        out = chalao(
            "विलंबित आयात json\n"
            "द = स्थिर_शब्दकोश(क=1)\n"
            "छापो(json.dumps(शब्दकोश(द)), प्रकार(द).__name__)\n"
        )
        self.assertEqual(out, '{"\\u0915": 1} frozendict\n')

    @unittest.skipUnless(sys.version_info >= (3, 15), "पायथन ३.१५+ आवश्यक")
    def test_lazy_import_error_in_hindi(self):
        from shilp.truti import format_hindi_exception

        py = shilp_se_python("कार्य f():\n    विलंबित आयात json\n")
        with self.assertRaises(SyntaxError) as cm:
            compile(py, "<x>", "exec")
        e = cm.exception
        rendered = "".join(format_hindi_exception(type(e), e, None))
        self.assertIn("कार्य के भीतर अनुमत नहीं", rendered)


if __name__ == "__main__":
    unittest.main()
