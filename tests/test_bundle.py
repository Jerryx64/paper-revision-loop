"""Check that the skill can travel without the rest of the repository."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "paper-revision-loop"


class BundleTests(unittest.TestCase):
    def test_links(self):
        for doc in [ROOT / "README.md", *SKILL.rglob("*.md")]:
            for target in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf-8")):
                if target.startswith("https://"):
                    continue
                actual = (doc.parent / target.split("#")[0]).resolve()
                self.assertTrue(actual.is_relative_to(SKILL if doc.is_relative_to(SKILL) else ROOT), doc)
                self.assertTrue(actual.exists(), target)

    def test_package(self):
        self.assertEqual((SKILL / "LICENSE").read_bytes(), (ROOT / "LICENSE").read_bytes())
        self.assertIn("LicenseRef-MITNC-1.0", (SKILL / "LICENSE").read_text(encoding="utf-8"))
        self.assertIn("name: " + SKILL.name + "\n", (SKILL / "SKILL.md").read_text(encoding="utf-8"))
        self.assertIn("$" + SKILL.name, (SKILL / "agents/openai.yaml").read_text(encoding="utf-8"))
        for f in SKILL.rglob("*"):
            if f.is_file():
                self.assertFalse(f.is_symlink())
                self.assertNotRegex(f.name, r"(?i)\.(sqlite.*|db|jsonl|log|docx?|pdf|zip|env)$")

    def test_unambiguous_keys(self):
        keys = set()
        for name in ("lessons", "questions", "updates"):
            doc = (SKILL / "references" / (name + ".md")).read_text(encoding="utf-8")
            for line in doc.splitlines():
                if re.match(r"^\| [a-z]", line):
                    key, rule, test = [p.strip() for p in line.strip("|").split("|")]
                    self.assertRegex(key, r"^[a-z]+(-[a-z]+)*$")
                    self.assertNotIn(key, keys)
                    self.assertTrue(rule and test)
                    keys.add(key)
        self.assertTrue({"precise-advantage", "decision-delta", "one-question"}.issubset(keys))


if __name__ == "__main__":
    unittest.main()
