"""Bounded, process-local reuse of deterministic synthetic calculations.

No account state, raw pilot CSV, audit records or credentials enter this cache.
Each workspace owns its cache, so a source change requires a fresh instance.
"""
from collections import OrderedDict
from concurrent.futures import Future
import json
from threading import RLock

class CalculationBusy(RuntimeError):
    """Bounded admission rejected an expensive calculation."""

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)

class CalculationCache:
    def __init__(self,entries=16,byte_limit=8_000_000,active_limit=2,waiter_limit=12,enabled=True):
        if any(type(v) is not int or v<1 for v in (entries,byte_limit,active_limit,waiter_limit)) or type(enabled) is not bool:
            raise ValueError("Invalid calculation cache configuration")
        self.entries=entries;self.byte_limit=byte_limit;self.active_limit=active_limit;self.waiter_limit=waiter_limit;self.enabled=enabled
        self.lock=RLock();self.completed=OrderedDict();self.pending={};self.size=0
        self.counters=dict(computations=0,hits=0,joined=0,rejected=0,evictions=0,failures=0)
    def stats(self):
        with self.lock:
            return dict(self.counters,entries=len(self.completed),bytes=self.size,active=len(self.pending))
    def calculate(self,namespace,inputs,compute):
        # Canonical JSON preserves integer vs float and boolean vs integer.
        key=(namespace,canonical(inputs))
        if not self.enabled:
            with self.lock:self.counters["computations"]+=1
            return compute(json.loads(key[1]))
        with self.lock:
            if key in self.completed:
                self.counters["hits"]+=1
                self.completed.move_to_end(key)
                return json.loads(self.completed[key])
            if key in self.pending:
                state=self.pending[key]
                if state["waiters"]>=self.waiter_limit:
                    self.counters["rejected"]+=1
                    raise CalculationBusy("Calculation is busy; retry later")
                state["waiters"]+=1;self.counters["joined"]+=1;owner=False
            else:
                if len(self.pending)>=self.active_limit:
                    self.counters["rejected"]+=1
                    raise CalculationBusy("Too many distinct calculations; retry later")
                state={"future":Future(),"waiters":0}
                self.pending[key]=state;self.counters["computations"]+=1;owner=True
        if not owner:
            try:return json.loads(state["future"].result())
            finally:
                with self.lock:state["waiters"]-=1
        try:
            raw=json.dumps(compute(json.loads(key[1])),allow_nan=False,separators=(",",":")).encode("utf-8")
            with self.lock:
                if len(raw)<=self.byte_limit:
                    while self.completed and (len(self.completed)>=self.entries or self.size+len(raw)>self.byte_limit):
                        _,old=self.completed.popitem(last=False)
                        self.size-=len(old);self.counters["evictions"]+=1
                    self.completed[key]=raw;self.size+=len(raw)
                self.pending.pop(key)
                state["future"].set_result(raw)
            return json.loads(raw)
        except BaseException as exc:
            with self.lock:
                self.pending.pop(key,None)
                self.counters["failures"]+=1
                if not state["future"].done():state["future"].set_exception(exc)
            raise
