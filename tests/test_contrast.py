import contextlib
import importlib.util
import io
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1] / "skills" / "paper-revision-loop"
SCRIPT = ROOT / "scripts" / "check_contrast.py"
spec = importlib.util.spec_from_file_location("check_contrast", SCRIPT)
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


def sample():
    return json.loads((ROOT / "assets" / "contrast.json").read_text(encoding="utf-8"))


def run(data):
    raw = data if isinstance(data, str) else json.dumps(data)
    stdout, stderr = io.StringIO(), io.StringIO()
    with patch.object(sys, "argv", [str(SCRIPT), "test.json"]), \
            patch.object(Path, "read_text", return_value=raw), \
            contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        status = tool.main()
    return status, stdout.getvalue(), stderr.getvalue()


class ContrastTests(unittest.TestCase):
    def rejected(self, data):
        status, out, err = run(data)
        self.assertNotEqual(status, 0)
        self.assertEqual(out, "")
        self.assertTrue(err)

    def test_example(self):
        status, out, err = run(sample())
        self.assertEqual((status, err), (0, ""))
        for text in ["+1.50 个百分点", "+2.50%", "-4 个", "+12.50%", "包含零",
                     "不含零", "未提供区间", "多项改动"]:
            self.assertIn(text, out)

    def test_protocol(self):
        for key in ["dataset", "split", "protocol", "false_positives", "timing"]:
            with self.subTest(key=key):
                data = sample()
                data["candidate"][key] = 41 if key == "false_positives" else "other"
                self.rejected(data)

    def test_wrong_arithmetic(self):
        for key in ["ap_pp", "hits", "ap_relative_pct", "latency_ms", "latency_relative_pct"]:
            with self.subTest(key=key):
                data = sample()
                data["reported"][key] *= -1
                self.rejected(data)
        for gain, loss in [(1, 2), (None, 4), (5, False), (900, 904)]:
            self.rejected(dict(sample(), gained=gain, lost=loss))

    def test_interval(self):
        for pair in [[], [2, 1], [-101, 3], [1, "2"], [1, True], [0, float("nan")]]:
            self.rejected(dict(sample(), ci95={"ap_pp": pair}))
        for pair in [[-1, 0], [0, 2]]:
            status, out, _ = run(dict(sample(), ci95={"hits": pair}))
            self.assertEqual(status, 0)
            self.assertIn("包含零", out)

    def test_zero_and_optional_fields(self):
        data = sample()
        for key in ("ci95", "gained", "lost", "reported"):
            del data[key]
        data["baseline"]["ap_pct"] = 0
        status, out, err = run(data)
        self.assertEqual((status, err), (0, ""))
        self.assertIn("未定义", out)
        self.assertEqual(out.count("未提供区间"), 3)
        self.rejected(dict(data, reported={"ap_relative_pct": 0}))

    def test_invalid_keys_and_types(self):
        self.rejected('{"baseline": 1, "baseline": 2}')
        self.rejected(dict(sample(), changes=[]))
        self.rejected(dict(sample(), reported={"ap": 1.50}))
        for key, value in [("hits", True), ("false_positives", -1), ("latency_ms", 0),
                           ("ap_pct", 120), ("ap_pct", float("inf")), ("split", "")]:
            data = sample()
            data["baseline"][key] = value
            self.rejected(data)


if __name__ == "__main__":
    unittest.main()
