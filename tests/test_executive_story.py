import copy
import unittest
from insurflow.executive_story import build_story,render_story,check_story,blockers
from insurflow.evidence import fingerprint

class ExecutiveStoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.story=build_story()
    def test_evidence_chain(self):
        s=self.story;check_story(s)
        self.assertEqual(s["story_id"],fingerprint({k:v for k,v in s.items() if k!="story_id"}))
        self.assertEqual(s["plan"]["dataset_id"],s["roster_search"]["dataset_id"])
        self.assertEqual(len(s["plan"]["scenarios"]),4)
        self.assertEqual(set(s["benchmark_fixtures"]),{"harm","small","no_benefit","safe"})
        self.assertEqual(sum(blockers(s["plan"]).values()),sum(v["status"]!="met" for q in s["plan"]["checks"] for v in q["checks"].values()))
    def test_no_deployment_or_fabricated_review(self):
        s=self.story
        self.assertEqual(s["decision"],"do_not_progress_to_deployment")
        self.assertEqual(s["review_status"],"external_review_not_performed")
        self.assertEqual(s["benchmark_fixtures"]["harm"]["decision_status"],"review_required")
        self.assertEqual(s["benchmark_fixtures"]["small"]["decision_status"],"review_required")
    def test_render_and_nested_tampering(self):
        s=self.story;html=render_story(s)
        self.assertIn(s["story_id"],html)
        self.assertIn("No independent operational review",html)
        self.assertIn("not measured pilot results",html)
        bad=copy.deepcopy(s);bad["roster_search"]["status"]="tampered"
        bad["story_id"]=fingerprint({k:v for k,v in bad.items() if k!="story_id"})
        with self.assertRaises(ValueError):render_story(bad)
    def test_scope_and_determinism(self):
        with self.assertRaises(ValueError):build_story(999)
        self.assertEqual(self.story,build_story())

    def test_export_table_semantics(self):
        html=render_story(self.story)
        self.assertEqual(html.count('tabindex="0" role="region"'),4)
        for name in ("Base investment alternatives","Selected proposal under adverse conditions","Roster alternatives evaluated","Constructed pilot verification fixtures"):
            self.assertIn('<caption>'+name+'</caption>',html)
        self.assertNotIn("<aside>",html)
        self.assertIn('scope="row"',html)
