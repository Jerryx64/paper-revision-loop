import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


SKILL = Path(__file__).resolve().parents[1] / "skills" / "paper-revision-loop"
SCRIPT = SKILL / "scripts" / "feedback.py"
SHA = "1234567890abcdef" * 2 + "12345678"


class FeedbackTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "反馈 #1" / "rules.sqlite3"

    def cli(self, *args, ok=True, path=None):
        proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPT), "--ledger", str(path or self.path), *args],
            capture_output=True, encoding="utf-8", timeout=20,
        )
        self.assertEqual(proc.stderr, "")
        result = json.loads(proc.stdout)
        self.assertEqual(proc.returncode, 0 if ok else 2, result)
        self.assertIs(result["ok"], ok)
        self.assertIs(type(result["pending"]), int)
        self.assertIs(result["ready"], result["pending"] >= 3)
        return result

    def add(self, key, source="来源甲", lesson=None, test="通读一遍", baseline=False, **kw):
        return self.cli("add", "--key", key, "--source", source, "--lesson",
                        lesson if lesson is not None else f"规则 {key}", "--test", test,
                        *(["--baseline"] if baseline else []), **kw)

    def test_absent_and_partial_batches(self):
        self.assertEqual(self.cli("batch")["records"], [])
        self.assertEqual(self.cli("status", "--all")["records"], [])
        self.assertFalse(self.path.exists())
        for key in ("one", "two"):
            self.assertTrue(self.add(key)["counted"])
        self.assertEqual(self.cli("batch")["records"], [])
        self.cli("close", "--keys", "one", "two", "three", "--commit", SHA, ok=False)
        self.assertEqual(self.cli("status")["pending"], 2)

    def test_baseline_aliases_and_original_evidence(self):
        result = self.add("first", lesson="ＡＰ  变化。", baseline=True)
        self.assertTrue(result["added"])
        self.assertFalse(result["counted"])
        result = self.add("alias", "来源乙", " ap 变化. ", "替换验收")
        self.assertTrue(result["duplicate"])
        self.assertEqual(result["key"], "first")
        self.add("alias", "来源丙", "同义表达")
        self.add("third", "来源丙", "同义表达")
        status = self.cli("status", "--all")
        self.assertEqual(status["pending"], 0)
        self.assertEqual(status["records"], [dict(
            key="first", source="来源甲", lesson="ＡＰ  变化。", test="通读一遍",
            state="baseline", commit=None, aliases=["alias", "third"],
            sources=["来源甲", "来源乙", "来源丙"],
        )])

    def test_fifo_and_post_close_duplicates(self):
        for key in ("a", "b", "c", "d"):
            self.add(key)
        self.assertEqual(self.add("a", baseline=True)["pending"], 4)
        self.assertEqual(self.cli("status")["records"], [])
        self.assertEqual([r["key"] for r in self.cli("batch")["records"]], ["a", "b", "c"])
        for keys, sha in ((["b", "c", "d"], SHA), (["b", "a", "c"], SHA),
                          (["a", "b", "c"], "invalid"), (["a", "b", "c"], "0" * 40)):
            failed = self.cli("close", "--keys", *keys, "--commit", sha, ok=False)
            self.assertEqual(failed["pending"], 4)
        result = self.cli("close", "--keys", "a", "b", "c", "--commit", SHA.upper())
        self.assertEqual(result["pending"], 1)
        self.assertFalse(self.add("a", "新增出处")["counted"])
        rows = self.cli("status", "--all")["records"]
        self.assertEqual(rows[0]["sources"], ["来源甲", "新增出处"])
        self.assertEqual([row["commit"] for row in rows], [SHA, SHA, SHA, None])
        self.assertEqual([row["state"] for row in rows], ["closed"] * 3 + ["pending"])
        self.assertEqual(self.cli("batch")["records"], [])

    def test_conflict_and_private_errors(self):
        self.add("alpha")
        self.add("beta")
        for key, lesson in (("Upper", "有效"), ("a--b", "有效"), ("x", "  "),
                            ("alpha", "规则 beta")):
            failed = self.add(key, "敏感来源", lesson, ok=False)
            self.assertNotIn("敏感来源", str(failed))
        self.cli("add", "--unknown", "敏感来源", ok=False)
        self.assertEqual(self.cli("status")["pending"], 2)

    def test_reject_skill_and_unrelated_db(self):
        self.add("a", path=SKILL / "scripts" / "private.sqlite3", ok=False)
        self.path.parent.mkdir()
        with sqlite3.connect(self.path) as db:
            db.execute("CREATE TABLE other(name TEXT)")
        db.close()
        before = self.path.read_bytes()
        self.add("a", ok=False)
        self.assertEqual(self.path.read_bytes(), before)

    def test_concurrent_writes_count_once(self):
        with ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(lambda n: self.add("rule", f"来源{n}"), range(3)))
        self.assertEqual(sum(row["counted"] for row in results), 1)
        self.assertEqual(len(self.cli("status", "--all")["records"][0]["sources"]), 3)


if __name__ == "__main__":
    unittest.main()
