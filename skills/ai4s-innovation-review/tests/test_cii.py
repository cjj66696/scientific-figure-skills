import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from score import score


class ScoreTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "assets/review.example.json").read_text(encoding="utf-8"))
        self.rows = self.data["dimensions"]

    def test_example(self):
        result = score(self.data)
        self.assertEqual((result["cii"], result["band"]), ("2.25", "假说层"))

    def test_boundaries(self):
        for values, total, band in [
            ([0]*5, "0.00", "工具层"),
            ([1, 1, 1, 2, 3], "1.45", "工具层"),
            ([2, 2, 1, 1, 1], "1.50", "假说层"),
            ([3, 3, 2, 2, 2], "2.50", "范式内创新"),
            ([4, 4, 3, 3, 3], "3.50", "范式创造"),
            ([5]*5, "5.00", "范式创造"),
        ]:
            with self.subTest(total=total):
                for i, n in enumerate(values, 1):
                    self.rows[f"D{i}"]["score"] = n
                result = score(self.data)
                self.assertEqual((result["cii"], result["band"]), (total, band))

    def test_missing_evidence_withholds_total(self):
        self.rows["D5"] = {"score": None, "gap": "Missing transfer data"}
        result = score(self.data)
        self.assertEqual(result["pending"], ["D5"])
        self.assertIsNone(result["cii"])
        self.assertIsNone(result["band"])
        self.assertEqual(result["dimensions"]["D1"]["weighted"], "0.50")

    def test_invalid(self):
        for value in [True, -1, 6, 3.2, "3", None]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.rows["D1"]["score"] = value
                score(self.data)

    def test_blank_evidence(self):
        self.rows["D2"]["source"] = " "
        with self.assertRaises(ValueError):
            score(self.data)

    def test_absent_dimension(self):
        del self.rows["D3"]
        with self.assertRaises(ValueError):
            score(self.data)

    def test_ambiguous_json_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "input.json"
            path.write_text('{"a": 1, "a": 2}', encoding="utf-8")
            result = subprocess.run([sys.executable, "-B", "-X", "utf8",
                                     str(ROOT / "scripts/score.py"), str(path)],
                                    cwd=tmp, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("Duplicate", json.loads(result.stdout)["error"])


if __name__ == "__main__":
    unittest.main()
