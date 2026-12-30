"""Independent behavior checks on synthetic preferences and proposed styles."""
from pathlib import Path
import unittest
from preferences import read, resolve, verify

ASSETS = Path(__file__).resolve().parents[1]/"assets"


class PreferenceTests(unittest.TestCase):
    def setUp(self):
        self.demo = read(ASSETS/"example.json")
        self.proposal = read(ASSETS/"proposal.json")
        self.events = self.demo["events"]

    def test_empty_stays_unknown(self):
        result = resolve(read(ASSETS/"empty.json"))
        self.assertEqual(result["confirmed"], {})
        self.assertEqual(result["applied"], {"width_mm":140})
        self.assertEqual(verify(result, self.proposal)["status"], "inconclusive")

    def test_local_and_overall_do_not_vote_for_attributes(self):
        self.demo["events"] = self.events[:2]
        result = resolve(self.demo)
        self.assertEqual(result["confirmed"], {})
        self.assertEqual(result["context_only"], ["r1","v1"])

    def test_scoped_learning(self):
        p = resolve(self.demo)
        self.assertEqual(p["confirmed"]["grid"], {"value":"light","evidence":["a1"]})
        self.assertEqual(p["applied"]["stroke_pt"],1.2)
        self.assertEqual(p["origins"]["width_mm"],"default")
        self.assertEqual(verify(p,self.proposal)["status"], "matched")
        self.assertEqual(verify(p,{"grid":"none"})["different"],["font_pt","grid","stroke_pt"])

    def test_more_specific_and_current(self):
        self.events.append(dict(self.events[3], id="d3", kind="*", revision=9, value=3))
        self.assertEqual(resolve(self.demo)["applied"]["stroke_pt"],1.2)
        self.demo["required"]["stroke_pt"] = 1.5
        p = resolve(self.demo)
        self.assertEqual(p["confirmed"]["stroke_pt"]["value"],1.2)
        self.assertEqual(p["applied"]["stroke_pt"],1.5)

    def test_direct_statement_and_latest(self):
        self.events.append(dict(self.events[3], id="new", revision=6, value=1.5))
        self.events.append(dict(self.events[3], id="grid", field="grid", kind="*", value="none"))
        p = resolve(self.demo)
        self.assertEqual(p["applied"]["stroke_pt"],1.5)
        self.assertEqual(p["applied"]["grid"],"none")

    def test_conflict(self):
        self.events.append(dict(self.events[3], id="same", value=2))
        p = resolve(self.demo)
        self.assertNotIn("stroke_pt",p["confirmed"])
        self.assertEqual(verify(p,self.proposal)["pending"],["stroke_pt"])
        self.demo["required"]["stroke_pt"] = 1.2
        self.assertEqual(verify(resolve(self.demo),self.proposal)["status"],"matched")

    def test_reject_confounding_choice(self):
        self.events[2]["options"]["A"]["stroke_pt"] = 1.4
        with self.assertRaises(ValueError):
            resolve(self.demo)

    def test_reject_invalid_region(self):
        self.events[1]["points"] = [[1.2,0.4]]
        with self.assertRaises(ValueError):
            resolve(self.demo)

    def test_reject_duplicate(self):
        self.events.append(self.events[2])
        with self.assertRaises(ValueError):
            resolve(self.demo)

    def test_reject_non_style_or_invalid_value(self):
        for style in ({"sample_size":1},{"font_pt":False},{"width_mm":-1},{"palette":["orange"]}):
            self.demo["defaults"] = style
            with self.assertRaises(ValueError):
                resolve(self.demo)


if __name__ == "__main__":
    unittest.main()
