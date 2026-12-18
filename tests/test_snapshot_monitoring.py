import copy
import threading
import unittest
from datetime import datetime,timedelta,timezone
from insurflow.lifecycle import generate_book
from insurflow.linked import generate_linked
from insurflow.snapshot import MemorySource,HttpSource,import_snapshot,manifest_for
from insurflow.integration import make_server
from insurflow.ingestion import IngestionError
from insurflow.monitoring import monitor,screen

class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.book=generate_book(300)
        self.source=MemorySource(self.book)
    def test_verified_content_and_pagination(self):
        for limit in (17,100,500):
            rows,counts,evidence=import_snapshot(self.source.get,limit)
            self.assertEqual(rows,self.book)
            self.assertEqual(evidence["snapshot_id"],manifest_for(self.book)["snapshot_id"])
            self.assertEqual(evidence["status"],"verified")
            self.assertEqual(counts["customers"]["received"],300)
    def test_source_isolated_from_caller_mutation(self):
        original=copy.deepcopy(self.book)
        self.book["policies"][0]["annual_premium_pence"]+=100
        page=self.source.get("/v1/policies?limit=1")
        page["items"][0]["annual_premium_pence"]+=50
        self.assertEqual(import_snapshot(self.source.get)[0],original)
    def test_content_changed_with_valid_counts(self):
        def get(path):
            page=self.source.get(path)
            if path.startswith("/v1/policies?") and page["items"]:
                page["items"][0]["annual_premium_pence"]+=1
            return page
        with self.assertRaisesRegex(IngestionError,"Content digest mismatch"):
            import_snapshot(get)
    def test_changed_revision(self):
        def get(path):
            page=self.source.get(path)
            if path.startswith("/v1/payments?"):
                page["snapshot_id"]="0"*64
            return page
        with self.assertRaisesRegex(IngestionError,"revision changed"):
            import_snapshot(get)
    def test_final_manifest_changed(self):
        new=MemorySource(generate_book(300,43))
        calls=0
        def get(path):
            nonlocal calls
            if path=="/v1/snapshot":
                calls+=1
                if calls==2:
                    return new.get(path)
            return self.source.get(path)
        with self.assertRaisesRegex(IngestionError,"Source changed"):
            import_snapshot(get)
    def test_manifest_tampering(self):
        def get(path):
            p=self.source.get(path)
            if path=="/v1/snapshot":
                p["tables"]["customers"]["count"]+=1
            return p
        with self.assertRaisesRegex(IngestionError,"Manifest fingerprint mismatch"):
            import_snapshot(get)
    def test_unexpected_page_count(self):
        def get(path):
            p=self.source.get(path)
            if path.startswith("/v1/customers?"):
                p["total"]+=1
            return p
        with self.assertRaisesRegex(IngestionError,"total differs"):
            import_snapshot(get)
    def test_empty_and_http(self):
        self.assertEqual(import_snapshot(MemorySource(generate_book(0)).get)[0],generate_book(0))
        with make_server(self.book,0) as server:
            thread=threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                self.assertEqual(import_snapshot(HttpSource(server.server_port).get,100)[0],self.book)
            finally:
                server.shutdown()
                thread.join()
    def test_large_snapshot(self):
        book=generate_book(10000)
        imported,counts,snapshot=import_snapshot(MemorySource(book).get,500)
        self.assertEqual(imported,book)
        self.assertEqual(counts["customers"]["received"],10000)
        self.assertEqual(len(snapshot["tables"]),8)

def known_drift():
    book=generate_book(1000)
    customers={r["id"]:r for r in book["customers"]}
    policies=[p for p in book["policies"] if p["start"]<="2024-04-01" and p["end"]>"2024-05-26"][:60]
    assert len(policies)==60
    records=[]
    for period,day in enumerate(("2024-04-01","2024-05-26")):
        for i,p in enumerate(policies):
            case=f"FIX-{period}-{i}"
            t=datetime.fromisoformat(day+"T10:00:00+00:00")
            fail=i<(6 if period==0 else 30)
            activities=[("request_received","web",0,None)]
            if fail:
                activities.extend([("digital_incomplete","web",1,"address_lookup"),("contact_received","phone",10,None)])
            if period==0 or i>=6:
                activities.append(("resolved","system",0,None))
            for j,(activity,channel,duration,reason) in enumerate(activities):
                records.append(dict(event_id=f"{case}-{j}",case_id=case,policy_id=p["id"],customer_id=p["customer_id"],
                   product=p["product"],timestamp=t.isoformat(),activity=activity,channel=channel,
                   duration_minutes=duration,support_required=customers[p["customer_id"]]["support_required"],
                   failure_reason=reason,source="synthetic"))
                t+=timedelta(minutes=duration+1)
    return book,records

class MonitoringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book,cls.records=known_drift()
    def test_known_deterioration(self):
        r=monitor(self.book,self.records)
        self.assertEqual((r["start"],r["split"],r["end_exclusive"]),("2024-04-01","2024-04-29","2024-05-27"))
        self.assertAlmostEqual(r["signals"][0]["change_pp"],40)
        self.assertAlmostEqual(r["signals"][1]["change_pp"],-10)
        self.assertEqual([s["status"] for s in r["signals"]],["investigate","investigate"])
        self.assertEqual(r["drivers"][0]["case_change"],24)
        self.assertEqual(r["current"]["fallback_minutes"],300)
    def test_weekly_reconciliation(self):
        r=monitor(self.book,self.records)
        for k in ("cases","digital_starts","incomplete","resolved","fallback_minutes"):
            self.assertEqual(sum(w[k] for w in r["weekly"]),r["previous"][k]+r["current"][k])
        self.assertEqual(len(r["weekly"]),8)
    def test_product_and_cohort_reconciliation(self):
        r=monitor(self.book,self.records)
        for groups,kw in ((("home","motor"),"product"),(("support","other"),"cohort")):
            parts=[monitor(self.book,self.records,**{kw:g}) for g in groups]
            for period in ("previous","current"):
                self.assertEqual(sum(p[period]["cases"] for p in parts),r[period]["cases"])
    def test_distinct_policy_floor(self):
        a={"incomplete_rate":.1,"digital_policies":1}
        b={"incomplete_rate":.9,"digital_policies":1}
        self.assertEqual(screen(a,b,"incomplete_rate")["status"],"insufficient_evidence")
    def test_threshold_boundary_and_improvement(self):
        a={"incomplete_rate":.2,"digital_policies":100}
        b={"incomplete_rate":.25,"digital_policies":100}
        self.assertEqual(screen(a,b,"incomplete_rate")["status"],"investigate")
        self.assertEqual(screen(b,a,"incomplete_rate")["status"],"improved")
    def test_incomplete_history_and_empty(self):
        r=monitor(self.book,self.records,56)
        self.assertFalse(r["history_spans_windows"])
        self.assertTrue(all(s["status"]=="insufficient_evidence" for s in r["signals"]))
        empty=monitor(generate_book(0),[])
        self.assertIsNone(empty["current"]["incomplete_rate"])
        self.assertTrue(all(s["status"]=="insufficient_evidence" for s in empty["signals"]))
    def test_filters_and_end_date(self):
        for kwargs in ({"days":7},{"product":"travel"},{"cohort":"unknown"},{"end":"2030-01-01"},{"end":"bad"}):
            with self.assertRaises(ValueError):
                monitor(self.book,self.records,**kwargs)
        r=monitor(self.book,self.records,end="2024-05-01")
        self.assertEqual(r["end_exclusive"],"2024-05-01")
        self.assertEqual(r["current"]["cases"],0)
    def test_reproducible_generated_data(self):
        book=generate_book(1000)
        rows=generate_linked(book,1000)
        self.assertEqual(monitor(book,rows),monitor(book,list(reversed(rows))))
