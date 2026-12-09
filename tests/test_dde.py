import unittest
from slideforge.dde import DDEValidationError, build_design_brief, WEIGHTS
from slideforge.dde.catalog import STYLES


def make_input():
    scores = {}
    for sid in STYLES:
        scores[sid] = {
            "topic_fit": 3,
            "purpose_fit": 3,
            "audience_fit": 3,
            "content_shape_fit": 3,
            "delivery_brand_fit": 3,
            "notes": {"overall": f"Assessment note for {sid}"},
        }
    scores["SF-02"] = {"topic_fit": 5, "purpose_fit": 5, "audience_fit": 5, "content_shape_fit": 5, "delivery_brand_fit": 4,
                       "notes": {"topic_fit": "Academic topic", "purpose_fit": "Explains concepts", "overall": "Best fit"}}
    scores["SF-10"] = {"topic_fit": 4.5, "purpose_fit": 5, "audience_fit": 5, "content_shape_fit": 4, "delivery_brand_fit": 4,
                       "notes": {"overall": "Useful action-led accent"}}
    return {
        "project_title": "Sample academic deck",
        "topic": "Economics lesson",
        "purpose": "Explain concepts and compare roles",
        "audience": "Grade 10 students",
        "delivery_context": "Classroom projector",
        "language": "vi-VN",
        "allow_secondary": True,
        "style_scores": scores,
    }


class DDETests(unittest.TestCase):
    def test_all_ten_styles_are_scored_and_weights_sum_to_one(self):
        brief = build_design_brief(make_input())
        self.assertEqual(len(brief["design_decision"]["all_style_scores"]), 10)
        self.assertAlmostEqual(sum(WEIGHTS.values()), 1.0)

    def test_primary_style_and_reason_are_returned(self):
        brief = build_design_brief(make_input())
        self.assertEqual(brief["design_decision"]["primary_style"]["style_id"], "SF-02")
        self.assertTrue(brief["design_decision"]["primary_style"]["selection_rationale"])

    def test_secondary_style_requires_compatibility_and_close_score(self):
        brief = build_design_brief(make_input())
        self.assertEqual(brief["design_decision"]["secondary_style"]["style_id"], "SF-10")

    def test_user_requested_style_is_preserved(self):
        data = make_input(); data["requested_style"] = "SF-07"
        brief = build_design_brief(data)
        self.assertEqual(brief["design_decision"]["primary_style"]["style_id"], "SF-07")
        self.assertEqual(brief["design_decision"]["primary_style"]["selection_source"], "user_override")

    def test_missing_audience_reduces_confidence_and_records_assumption(self):
        data = make_input(); data["audience"] = None
        brief = build_design_brief(data)
        self.assertEqual(brief["design_decision"]["confidence"], "medium")
        self.assertTrue(any("audience missing" in x for x in brief["assumptions"]))

    def test_rejects_missing_style(self):
        data = make_input(); del data["style_scores"]["SF-04"]
        with self.assertRaises(DDEValidationError):
            build_design_brief(data)

    def test_rejects_out_of_range_score(self):
        data = make_input(); data["style_scores"]["SF-01"]["topic_fit"] = 6
        with self.assertRaises(DDEValidationError):
            build_design_brief(data)

    def test_rejects_missing_topic(self):
        data = make_input(); data["topic"] = " "
        with self.assertRaises(DDEValidationError):
            build_design_brief(data)

if __name__ == "__main__":
    unittest.main()
