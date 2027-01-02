"""Static checks for bilingual Pine scripts."""
import re
import unittest
from pathlib import Path

PINE = Path(__file__).resolve().parents[1] / "pine"
TEXT = re.compile(r'"((?:[^"\\]|\\.)*)"')
CJK = re.compile(r"[\u3000-\u303f\u3400-\u9fff\uff01-\uff60]")
TOKEN = re.compile(r"{{[^}]+}}")

def shape(line):
    code = TEXT.sub('""', line)
    return code if code.startswith("//@") else code.split("//", 1)[0].rstrip()

class EnglishPine(unittest.TestCase):
    def test_ui_variants(self):
        for name, label, version in (
            ("trend", "Trend Following", "4.4"),
            ("macd", "MACD", "2.3"),
        ):
            stem = f"tideturn-{name}-v{version}"
            title = f"TideTurn {label} V{version}"
            src, dst = [
                (PINE / f"{stem}.{lang}.pine").read_text(encoding="utf-8").splitlines()
                for lang in ("zh-CN", "en")
            ]
            for lines in (src, dst):
                self.assertTrue(lines[1].startswith(f'indicator("{title}",'), stem)
                if name == "trend":
                    self.assertEqual(sum(f'"{title} · ' in line for line in lines), 11)
            self.assertEqual(len(src), len(dst))
            mapping = {}
            for n, (a, b) in enumerate(zip(src, dst), 1):
                at = f"{name}, line {n}"
                self.assertEqual(shape(a), shape(b), at)
                self.assertNotRegex(b, CJK, at)
                self.assertNotRegex(b, r"localhost|https?://", at)
                left, right = TEXT.findall(a), TEXT.findall(b)
                self.assertEqual(len(left), len(right), at)
                for x, y in zip(left, right):
                    self.assertEqual(mapping.setdefault(x, y), y, at)
                    if not CJK.search(x):
                        self.assertEqual(x, y, at)
                    self.assertEqual(TOKEN.findall(x), TOKEN.findall(y), at)
                    self.assertEqual(x.count(r"\n"), y.count(r"\n"), at)
                    self.assertEqual(bool(x.strip()), bool(y.strip()), at)
            for x, y in zip(src, dst):
                if "options=[" in x:
                    options = TEXT.findall(y.split("options=[")[1].split("]")[0])
                    self.assertEqual(len(options), len(set(options)))
                    self.assertIn(TEXT.findall(y)[0], options)
            self.assertEqual(len(re.findall(r"^alertcondition\(", "\n".join(dst), re.M)),
                             10 if name == "trend" else 0)

if __name__ == "__main__":
    unittest.main()
