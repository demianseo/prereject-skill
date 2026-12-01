import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "skills", "prereject-panel", "scripts"))
import merge  # noqa: E402


def rej(code, sev="medium", loc=None, ev="quote", fix="paste this"):
    r = {"code": code, "label": code, "evidence": ev, "severity": sev, "fix": fix}
    if loc:
        r["location"] = loc
    return r


def review(score, standing="borderline", rejections=(), criteria=None, claims=None, selection=None):
    r = {
        "programName": "Test", "lang": "en", "mode": "scored",
        "criteria": criteria or [{"name": "Impact", "score": score, "tier": "middle", "gapToWinner": "g%d" % score}],
        "rejections": [merge.normalize_rejection(x) for x in rejections],
        "topFixes": ["fix %d" % score],
        "verdict": {"improvementScore": score, "standing": standing, "honestNote": "note %d" % score},
    }
    if claims is not None:
        r["claims"] = claims
    if selection is not None:
        r["selection"] = selection
    return r


class Normalize(unittest.TestCase):
    def test_rejection_without_evidence_or_fix_is_dropped(self):
        self.assertIsNone(merge.normalize_rejection(rej("E7", ev="")))
        self.assertIsNone(merge.normalize_rejection(rej("E7", fix="")))
        self.assertIsNone(merge.normalize_rejection(rej("E9")))

    def test_severity_aliases_and_default(self):
        self.assertEqual(merge.normalize_rejection(rej("E5", sev="높음"))["severity"], "high")
        self.assertEqual(merge.normalize_rejection(rej("E5", sev="huge"))["severity"], "medium")

    def test_judge_score_clamped_and_name_unwrapped(self):
        j = merge.normalize_judge({"name": "「Feasibility」", "score": 140, "tier": "TOP"})
        self.assertEqual(j["score"], 100)
        self.assertEqual(j["name"], "Feasibility")
        self.assertEqual(j["tier"], "top")

    def test_judge_without_score_raises(self):
        with self.assertRaises(ValueError):
            merge.normalize_judge({"name": "x", "score": "n/a"})


class Rejections(unittest.TestCase):
    def test_same_code_and_location_merge_keeps_higher_severity(self):
        out = merge.merge_rejections([
            ("a", [merge.normalize_rejection(rej("E7", "medium", "Page 2", ev="low"))]),
            ("b", [merge.normalize_rejection(rej("E7", "high", "page 2", ev="high"))]),
        ])
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["severity"], "high")
        self.assertEqual(out[0]["evidence"], "high")
        self.assertEqual(out[0]["foundBy"], ["a", "b"])

    def test_capped_at_five_most_severe_first(self):
        items = [merge.normalize_rejection(rej("E%d" % i, "low", "p%d" % i)) for i in range(1, 7)]
        items.append(merge.normalize_rejection(rej("E8", "high", "p9")))
        out = merge.merge_rejections([("a", items)])
        self.assertEqual(len(out), 5)
        self.assertEqual(out[0]["code"], "E8")


class Assemble(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.dir, "judges"))

    def write(self, name, obj):
        with open(os.path.join(self.dir, name), "w", encoding="utf-8") as f:
            json.dump(obj, f)

    def test_points_weighted_score_and_computed_standing(self):
        self.write("program.json", {"programName": "P", "lang": "en", "mode": "scored",
                                    "criteria": [{"name": "A", "points": 30}, {"name": "B", "points": 10}]})
        self.write("judges/01-a.json", {"name": "A", "score": 90, "tier": "top"})
        self.write("judges/02-b.json", {"name": "B", "score": 50, "tier": "middle",
                                        "rejections": [rej("E7", "medium", "Page 1")]})
        self.write("hunter.json", {"rejections": [rej("E7", "low", "page 1")], "topFixes": ["x"], "honestNote": "n"})
        r = merge.assemble(self.dir)
        self.assertEqual(r["verdict"]["improvementScore"], 80)  # (90*30 + 50*10) / 40
        self.assertEqual(r["verdict"]["standing"], "top")
        self.assertEqual(len(r["rejections"]), 1)
        self.assertEqual(r["rejections"][0]["severity"], "medium")
        self.assertTrue(os.path.exists(os.path.join(self.dir, "review.json")))

    def test_serious_eligibility_issue_is_cut_risk_regardless_of_score(self):
        self.write("program.json", {"criteria": [{"name": "A", "points": None}]})
        self.write("judges/01-a.json", {"name": "A", "score": 95, "tier": "top"})
        self.write("hunter.json", {"rejections": [rej("E1", "high")]})
        self.assertEqual(merge.assemble(self.dir)["verdict"]["standing"], "cut-risk")

    def test_selection_mode_carries_selector_verdict(self):
        self.write("program.json", {"mode": "selection", "criteria": [{"name": "Team", "points": None}]})
        self.write("judges/01-team.json", {"name": "Team", "score": 70, "tier": "middle"})
        self.write("selection.json", {"verdict": "컷 밖", "reasons": ["no traction"]})
        r = merge.assemble(self.dir)
        self.assertEqual(r["selection"]["verdict"], "below")
        self.assertEqual(r["verdict"]["improvementScore"], 70)


class Worst(unittest.TestCase):
    def test_lower_score_and_worse_standing_win(self):
        out = merge.worst(review(78, "borderline"), review(55, "cut-risk"))
        self.assertEqual(out["verdict"]["improvementScore"], 55)
        self.assertEqual(out["verdict"]["standing"], "cut-risk")
        self.assertEqual(out["verdict"]["honestNote"], "note 55")
        self.assertEqual(out["spread"], 23)

    def test_rejections_union_and_agreement(self):
        out = merge.worst(review(70, rejections=[rej("E5", loc="Slide 2")]),
                          review(60, rejections=[rej("E5", loc="slide 2"), rej("E7", loc="Slide 4")]))
        self.assertEqual(len(out["rejections"]), 2)
        e5 = [r for r in out["rejections"] if r["code"] == "E5"][0]
        self.assertEqual(len(e5["foundBy"]), 2)

    def test_criteria_take_minimum_and_lower_gap(self):
        a = review(70, criteria=[{"name": "Impact", "score": 80, "tier": "top", "gapToWinner": "ga"}])
        b = review(60, criteria=[{"name": "impact", "score": 40, "tier": "middle", "gapToWinner": "gb"}])
        c = merge.worst(a, b)["criteria"][0]
        self.assertEqual((c["score"], c["tier"], c["gapToWinner"]), (40, "middle", "gb"))

    def test_claims_keep_weaker_proof_and_selection_worse_verdict(self):
        a = review(70, claims=[{"claim": "500 paying users", "proof": "present", "action": "keep"}],
                   selection={"verdict": "above", "reasons": ["r1"]})
        b = review(65, claims=[{"claim": "500 paying users", "proof": "none", "action": "export"}],
                   selection={"verdict": "borderline", "reasons": ["r2"]})
        out = merge.worst(a, b)
        self.assertEqual(out["claims"][0]["proof"], "none")
        self.assertEqual(out["selection"]["verdict"], "borderline")
        self.assertEqual(out["selection"]["reasons"][0], "r2")


class Report(unittest.TestCase):
    def test_renders_in_submission_language_with_footer(self):
        r = review(42, "cut-risk", rejections=[rej("E7", "high", "Page 3")])
        en = merge.render(r)
        self.assertIn("Unsupported number", en)
        self.assertIn("prereject.aithor.biz", en)
        r["lang"] = "ko"
        ko = merge.render(r)
        self.assertIn("근거 없는 숫자", ko)
        self.assertIn("컷 위험", ko)


if __name__ == "__main__":
    unittest.main()
