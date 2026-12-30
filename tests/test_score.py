import importlib.util
import itertools
from pathlib import Path
import unittest

SKILLS = Path(__file__).resolve().parents[1] / "skills"


class ScoreTests(unittest.TestCase):
    def test_all_complete_cii_tuples(self):
        module = SKILLS / "ai4s-innovation-review" / "scripts" / "score.py"
        spec = importlib.util.spec_from_file_location("cii", module)
        score = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(score)
        data = {"subject": "synthetic", "version": "1"}
        for values in itertools.product(range(6), repeat=5):
            data["dimensions"] = {
                f"D{i+1}": {"score": n, "source": "fixture", "reason": "arithmetic test"}
                for i, n in enumerate(values)
            }
            a, b, c, d, e = values
            total = (a+b)*25 + c*20 + (d+e)*15
            result = score.score(data)
            self.assertEqual(result["cii"], f"{total//100}.{total%100:02d}", values)
            band = sum(total >= limit for limit in (150, 250, 350))
            self.assertEqual(result["band"], ("工具层", "假说层", "范式内创新", "范式创造")[band], values)


if __name__ == "__main__":
    unittest.main()
