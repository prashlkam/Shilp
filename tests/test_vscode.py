"""The VS Code extension's generated files must match the language packs."""

import subprocess
import sys
import unittest
from pathlib import Path

MOOL = Path(__file__).resolve().parent.parent


@unittest.skipUnless((MOOL / "tools" / "build_vscode.py").is_file(), "needs a repository checkout")
class TestVSCode(unittest.TestCase):
    def test_taaza(self):
        r = subprocess.run([sys.executable, "tools/build_vscode.py", "--check"], cwd=MOOL,
                           capture_output=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, f"run tools/build_vscode.py --package\n{r.stdout}{r.stderr}")


if __name__ == "__main__":
    unittest.main()
