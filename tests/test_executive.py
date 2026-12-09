import copy
import unittest
from test_investment_evidence import example_plan
from insurflow.lifecycle import generate_book
from insurflow.linked import generate_linked
from insurflow.investment_evidence import build_investment_evidence,assess_supplied_pilot,demo_csv
from insurflow.executive import render_brief
from insurflow.evidence import fingerprint

class ExecutiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        book=generate_book(1000)
        cls.investment=build_investment_evidence(book,generate_linked(book,1000),example_plan(),runs=3)
        cls.pilot=assess_supplied_pilot(cls.investment,demo_csv(cls.investment["plan_id"],"small"))
    def test_printable_report(self):
        html=render_brief(self.investment,self.pilot)
        for value in (self.investment["plan_id"],self.pilot["evidence_id"],self.pilot["observation_fingerprint"],"Investment alternatives","No deployment authorised","Insufficient evidence","40 supplied synthetic observations"):
            self.assertIn(value,html)
        self.assertNotIn("<script",html)
        self.assertEqual(html,render_brief(self.investment,self.pilot))
    def test_planning_only(self):
        self.assertIn("No separately supplied pilot is included",render_brief(self.investment))
    def test_tamper_and_cross_plan(self):
        wrong=copy.deepcopy(self.pilot)
        wrong["plan_id"]="a"*64
        with self.assertRaises(ValueError):render_brief(self.investment,wrong)
        wrong["evidence_id"]=fingerprint({k:v for k,v in wrong.items() if k!="evidence_id"})
        with self.assertRaisesRegex(ValueError,"different investment"):render_brief(self.investment,wrong)
    def test_escape_untrusted_text(self):
        report=copy.deepcopy(self.investment)
        report["limitations"].append("<script>alert(1)</script>")
        report["evidence_id"]=fingerprint({k:v for k,v in report.items() if k!="evidence_id"})
        html=render_brief(report)
        self.assertIn("&lt;script&gt;",html)
        self.assertNotIn("<script",html)

    def test_table_names_and_keyboard_regions(self):
        from insurflow.executive import table
        html=render_brief(self.investment,self.pilot)
        self.assertEqual(html.count('tabindex="0" role="region"'),4)
        for title in ("Investment alternatives","Planning decision checks","Supplied pilot cohort outcomes","Recorded model parameters"):
            self.assertIn('<caption>'+title+'</caption>',html)
        self.assertIn('scope="row"',html)
        self.assertIn('scope="col"',html)
        unsafe=table(["Name"],[["<script>"]],caption='a" <b>')
        self.assertIn('aria-label="a&quot; &lt;b&gt;"',unsafe)
        self.assertNotIn("<script>",unsafe)
