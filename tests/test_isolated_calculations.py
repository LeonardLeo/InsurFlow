"""Actual subprocess parity, admission, failure and authenticated write boundaries."""
import copy
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from threading import Event,Thread
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from unittest.mock import patch
import unittest

from insurflow.calculation_worker import dispatch
from insurflow.isolated_calculations import IsolatedCalculations,CalculationDeadline,CalculationUnavailable
from insurflow.computation import CalculationBusy,CalculationCache
from insurflow.lifecycle import generate_book
from insurflow.linked import generate_linked
from insurflow.connected_workforce import example_inputs
from insurflow.investigation import build
from insurflow.audit import dataset_identity
from insurflow.security import Access
from insurflow.workspace import make_server
from test_workforce import fixture
from test_investment_evidence import example_plan
from test_security import config,PASSWORD


class IsolatedCalculationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book=generate_book(1000)
        cls.records=generate_linked(cls.book,1000)

    def test_all_six_operations_match_parent_evidence(self):
        x=example_inputs();x["demand"]["contacts"]=30
        plan=build(self.book,self.records,x,"combined",stress=.2,runs=20,seed=42)
        w=fixture();w["demand"]["contacts"]=30
        s=example_plan();s["demand"]["contacts"]=30
        cases=[
            ("investigation",{"inputs":x,"strategy":"combined","stress":.2}),
            ("roster-search",{"inputs":x,"strategy":"combined","stress":.2,"budget":2}),
            ("plan-sensitivity",{"plan":plan,"scenario":"base"}),
            ("connected-workforce",x),
            ("workforce",w),
            ("stress-search",{"plan":s,"agents":[8],"stress":.2,"dataset_id":dataset_identity(self.book,self.records)})]
        runner=IsolatedCalculations()
        for operation,inputs in cases:
            with self.subTest(operation=operation):
                expected=json.loads(json.dumps(dispatch(operation,self.book,self.records,42,inputs),allow_nan=False))
                result=runner.run(operation,self.book,self.records,42,inputs)
                self.assertEqual(result,expected)
        self.assertEqual(runner.stats()["completed"],6)
        self.assertEqual(runner.stats()["active"],0)

    def test_environment_does_not_inherit_secrets_or_python_overrides(self):
        from insurflow.worker_limits import child_environment
        values={"PATH":"/bin","LANG":"C","SYSTEMROOT":"C:/Windows","AWS_SECRET_ACCESS_KEY":"fictional",
                "PYTHONPATH":"/unexpected","PYTHONHOME":"/unexpected","INSURFLOW_AUDIT_KEY":"fictional"}
        self.assertEqual(child_environment(values),{"PATH":"/bin","LANG":"C","SYSTEMROOT":"C:/Windows"})
        runner=IsolatedCalculations(workers=1)
        original=subprocess.run
        def inspect(command,**kwargs):
            self.assertIn("-E",command)
            self.assertIn("-s",command)
            self.assertNotIn("INSURFLOW_AUDIT_KEY",kwargs["env"])
            return original(command,**kwargs)
        import os
        with patch.dict(os.environ,{"INSURFLOW_AUDIT_KEY":"fictional"}):
            with patch("insurflow.isolated_calculations.subprocess.run",side_effect=inspect):
                x=fixture();x["demand"]["contacts"]=10
                self.assertIsInstance(runner.run("workforce",{},[],42,x),dict)

    @unittest.skipUnless(sys.platform.startswith("linux"),"Linux process resource limits")
    def test_linux_child_limits_are_enforced_and_parent_unchanged(self):
        import resource
        before=resource.getrlimit(resource.RLIMIT_AS)
        script="""import resource, tempfile
from insurflow.worker_limits import apply_limits, MEMORY_BYTES
assert apply_limits(3,4096)
assert 0 < resource.getrlimit(resource.RLIMIT_AS)[0] <= MEMORY_BYTES
assert resource.getrlimit(resource.RLIMIT_CPU)[0] <= 3
assert resource.getrlimit(resource.RLIMIT_FSIZE)[0] <= 4096
assert resource.getrlimit(resource.RLIMIT_CORE)[0] == 0
try:
    bytearray(MEMORY_BYTES+1)
except MemoryError:
    pass
else:
    raise AssertionError('memory budget not enforced')
with tempfile.TemporaryFile(buffering=0) as f:
    try:
        n=f.write(b'x'*8192)
    except OSError:
        pass
    else:
        assert n<=4096
"""
        r=subprocess.run([sys.executable,"-c",script],capture_output=True,timeout=15)
        self.assertEqual(r.returncode,0,r.stderr.decode(errors="replace"))
        self.assertEqual(resource.getrlimit(resource.RLIMIT_AS),before)

    def test_actual_child_deadline_and_recovery(self):
        runner=IsolatedCalculations(workers=1,deadline=.2)
        original=subprocess.run
        # Deliberately slow test child; production command stays fixed.
        def slow(command,**kwargs):
            return original([sys.executable,"-c","import time;time.sleep(10)"],**kwargs)
        with patch("insurflow.isolated_calculations.subprocess.run",side_effect=slow):
            with self.assertRaises(CalculationDeadline):
                runner.run("workforce",{},[],42,fixture())
        self.assertEqual(runner.stats()["active"],0)
        self.assertEqual(runner.stats()["expired"],1)
        runner.deadline=90
        x=fixture();x["demand"]["contacts"]=10
        self.assertEqual(runner.run("workforce",{},[],42,x),json.loads(json.dumps(dispatch("workforce",{},[],42,x),allow_nan=False)))
        self.assertEqual(runner.stats()["completed"],1)

    def test_crash_and_corrupt_envelope_fail_closed(self):
        runner=IsolatedCalculations(workers=1)
        original=subprocess.run
        for command in ("raise SystemExit(7)","print('not-json')","print('{}')"):
            def broken(args,**kwargs):
                return original([sys.executable,"-c",command],**kwargs)
            with patch("insurflow.isolated_calculations.subprocess.run",side_effect=broken):
                with self.assertRaises(CalculationUnavailable):
                    runner.run("workforce",{},[],42,fixture())
            self.assertEqual(runner.stats()["active"],0)
        self.assertEqual(runner.stats()["failed"],3)

    def test_no_queue_and_readily_released_slot(self):
        runner=IsolatedCalculations(workers=1)
        entered,release=Event(),Event()
        original=subprocess.run
        def gated(command,**kwargs):
            entered.set()
            if not release.wait(10):raise RuntimeError("test gate expired")
            return original(command,**kwargs)
        x=fixture();x["demand"]["contacts"]=10
        with patch("insurflow.isolated_calculations.subprocess.run",side_effect=gated):
            with ThreadPoolExecutor(max_workers=2) as pool:
                job=pool.submit(runner.run,"workforce",{},[],42,x)
                try:
                    self.assertTrue(entered.wait(5))
                    with self.assertRaises(CalculationBusy):runner.run("workforce",{},[],42,x)
                    self.assertEqual(runner.stats()["active"],1)
                finally:release.set()
                self.assertIsInstance(job.result(20),dict)
        self.assertEqual(runner.stats()["peak"],1)
        self.assertEqual(runner.stats()["rejected"],1)
        self.assertEqual(runner.stats()["active"],0)

    def test_validation_and_cache_failure_recovery(self):
        runner=IsolatedCalculations()
        cache=CalculationCache()
        x=fixture();x["demand"]["contacts"]=-1
        with self.assertRaises(ValueError):
            cache.calculate("workforce",x,lambda q:runner.run("workforce",{},[],42,q))
        self.assertEqual(cache.stats()["entries"],0)
        self.assertEqual(runner.stats()["invalid"],1)
        x["demand"]["contacts"]=10
        compute=lambda q:runner.run("workforce",{},[],42,q)
        first=cache.calculate("workforce",x,compute)
        self.assertEqual(first,cache.calculate("workforce",x,compute))
        self.assertEqual(runner.stats()["completed"],1)
        self.assertEqual(cache.stats()["hits"],1)
        with self.assertRaises(ValueError):runner.run("unknown",{},[],42,{})
        for workers,deadline in ((0,1),(True,1),(5,1),(1,float("nan")),(1,0)):
            with self.assertRaises(ValueError):IsolatedCalculations(workers,deadline)


class IsolatedWorkspaceTests(unittest.TestCase):
    def test_authorisation_fingerprints_timeout_and_recovery(self):
        access=Access(config())
        analyst=access.login("analyst",PASSWORD);viewer=access.login("viewer",PASSWORD)
        with make_server(customers=1000,port=0,access=access,isolated_calculations=True,calculation_workers=1) as server:
            thread=Thread(target=server.serve_forever,daemon=True);thread.start()
            base="http://127.0.0.1:"+str(server.server_port)
            def request(path,body=None,token=analyst,status=200):
                headers={"Cookie":"insurflow_session="+token}
                if body is not None:headers.update({"Origin":base,"Content-Type":"application/json"})
                req=Request(base+path,data=None if body is None else json.dumps(body).encode(),headers=headers)
                try:
                    with urlopen(req,timeout=40) as res:
                        self.assertEqual(res.status,status);return json.load(res)
                except HTTPError as exc:
                    with exc:
                        self.assertEqual(exc.code,status);return json.load(exc)
            try:
                x=example_inputs();x["demand"]["contacts"]=30
                req={"inputs":x,"strategy":"combined","stress":.2}
                path="/api/investigation-plan"
                request(path,req,viewer,403)
                self.assertEqual(server.calculation_executor.stats()["started"],0)
                plan=request(path,req)
                request(path,{**req,"evidence_id":"0"*64},status=422)
                saved=request(path,{**req,"evidence_id":plan["evidence_id"]},status=201)
                self.assertEqual(saved["audit"]["actor"],"analyst")
                self.assertEqual(server.calculation_executor.stats()["started"],1)
                recorded=request("/api/investigation?id="+str(saved["audit"]["id"]),token=viewer)
                self.assertEqual(recorded["plan"],plan)
                # A distinct computation times out, without writing evidence.
                different=copy.deepcopy(req);different["inputs"]["demand"]["contacts"]=31
                original=subprocess.run
                def slow(command,**kwargs):
                    return original([sys.executable,"-c","import time;time.sleep(10)"],**kwargs)
                server.calculation_executor.deadline=.2
                with patch("insurflow.isolated_calculations.subprocess.run",side_effect=slow):
                    request(path,different,status=504)
                self.assertEqual(server.calculation_executor.stats()["active"],0)
                self.assertEqual(server.calculation_executor.stats()["expired"],1)
                self.assertEqual(server.calculations.stats()["entries"],1)
                self.assertEqual(request("/api/overview",token=viewer)["record_counts"]["customers"],1000)
                server.calculation_executor.deadline=90
                retry=request(path,different)
                self.assertNotEqual(retry["evidence_id"],plan["evidence_id"])
                self.assertEqual(server.calculation_executor.stats()["completed"],2)
                # A direct workforce request occupies the worker; an unrelated
                # model must reject while a normal authenticated read still works.
                entered,release=Event(),Event()
                def gated(command,**kwargs):
                    entered.set()
                    if not release.wait(10):raise RuntimeError("test gate expired")
                    return original(command,**kwargs)
                w=fixture();w["demand"]["contacts"]=10
                with patch("insurflow.isolated_calculations.subprocess.run",side_effect=gated):
                    with ThreadPoolExecutor(max_workers=2) as pool:
                        job=pool.submit(request,"/api/workforce",w)
                        try:
                            self.assertTrue(entered.wait(5))
                            request("/api/connected-workforce",x,status=503)
                            self.assertEqual(request("/api/overview",token=viewer)["record_counts"]["customers"],1000)
                        finally:release.set()
                        self.assertIn("report_id",job.result(30))
                self.assertEqual(server.calculation_executor.stats()["rejected"],1)
                self.assertEqual(server.calculation_executor.stats()["active"],0)
            finally:server.shutdown();thread.join()
