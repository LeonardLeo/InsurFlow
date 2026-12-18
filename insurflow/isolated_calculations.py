"""Bounded process execution for selected pure model operations.

One fresh Python process per cache miss. No shell, arbitrary callables, or
credentials/audit handles in the request. The child is not an OS security sandbox.
"""
import json
import math
import subprocess
import sys
from tempfile import TemporaryFile
from threading import BoundedSemaphore,Lock
from .computation import CalculationBusy
from .worker_limits import child_environment,resource_policy
from .calculation_worker import SCHEMA,OPERATIONS,INPUT_LIMIT,OUTPUT_LIMIT,encode

class CalculationUnavailable(RuntimeError):
    """Worker failed; no calculation result is available."""

class CalculationDeadline(CalculationUnavailable):
    """The child exceeded its wall-clock execution budget."""

class IsolatedCalculations:
    def __init__(self,workers=2,deadline=90):
        if type(workers) is not int or not 1<=workers<=4:
            raise ValueError("Calculation workers must be 1..4")
        if type(deadline) not in (int,float) or not math.isfinite(deadline) or not .01<=deadline<=300:
            raise ValueError("Calculation deadline must be 0.01..300 seconds")
        self.workers=workers
        self.deadline=deadline
        self._slots=BoundedSemaphore(workers)
        self._lock=Lock()
        self._counts=dict(active=0,peak=0,started=0,completed=0,rejected=0,invalid=0,failed=0,expired=0)

    def stats(self):
        with self._lock:return dict(self._counts,limit=self.workers,deadline=self.deadline,resource_policy=resource_policy())

    def _count(self,name):
        with self._lock:self._counts[name]+=1

    def run(self,operation,book,records,seed,inputs):
        if not isinstance(operation,str) or operation not in OPERATIONS:
            raise ValueError("Unknown calculation operation")
        if not self._slots.acquire(blocking=False):
            self._count("rejected")
            raise CalculationBusy("Calculation workers are busy; retry later")
        with self._lock:
            self._counts["active"]+=1
            self._counts["peak"]=max(self._counts["peak"],self._counts["active"])
        try:
            raw=encode({"schema":SCHEMA,"operation":operation,"book":book,"records":records,"seed":seed,"inputs":inputs})
            if len(raw)>INPUT_LIMIT:
                self._count("invalid")
                raise ValueError("Calculation input exceeds worker limit")
            # Anonymous temporary files avoid pipe deadlocks and retain no named
            # evidence artefacts. They contain fictional data only.
            with TemporaryFile(mode="w+b") as incoming, TemporaryFile(mode="w+b") as outgoing:
                incoming.write(raw);incoming.seek(0)
                self._count("started")
                try:
                    proc=subprocess.run([sys.executable,"-E","-s","-m","insurflow.calculation_worker",str(math.ceil(self.deadline)+1)],
                                        stdin=incoming,stdout=outgoing,stderr=subprocess.DEVNULL,
                                        timeout=self.deadline,check=False,shell=False,env=child_environment())
                except subprocess.TimeoutExpired as exc:
                    # subprocess.run kills and waits for the child before returning.
                    self._count("expired")
                    raise CalculationDeadline("Calculation deadline exceeded; no result retained") from exc
                except OSError as exc:
                    self._count("failed")
                    raise CalculationUnavailable("Calculation worker could not start") from exc
                if proc.returncode!=0:
                    self._count("failed")
                    raise CalculationUnavailable("Calculation worker exited without a result")
                outgoing.seek(0)
                response=outgoing.read(OUTPUT_LIMIT+1)
            if len(response)>OUTPUT_LIMIT:
                self._count("failed")
                raise CalculationUnavailable("Calculation response exceeds limit")
            try:
                result=json.loads(response)
                if not isinstance(result,dict) or result.get("schema")!=SCHEMA:
                    raise ValueError("Invalid response envelope")
                status=result.get("status")
                if status=="ok" and set(result)=={"schema","status","result"} and isinstance(result["result"],dict):
                    self._count("completed")
                    return result["result"]
                if status=="invalid" and set(result)=={"schema","status","error"} and isinstance(result["error"],str):
                    self._count("invalid")
                    raise _InvalidInput(result["error"])
                if status=="unavailable" and set(result)=={"schema","status","error"}:
                    raise ValueError("Worker unavailable")
                raise ValueError("Invalid response envelope")
            except _InvalidInput as exc:
                raise ValueError(str(exc)) from exc
            except (ValueError,TypeError,RecursionError) as exc:
                self._count("failed")
                raise CalculationUnavailable("Calculation worker returned no valid result") from exc
        finally:
            with self._lock:self._counts["active"]-=1
            self._slots.release()

class _InvalidInput(ValueError):
    pass
