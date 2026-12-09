"""Versioned portable exponential sampling for evaluation calculations.

Legacy fingerprints are not normalised or rewritten. The portable sampler
retains the original uniform draws, rate arithmetic and arrival ordering,
replacing only the platform libm logarithm with a fixed decimal context.
"""
from decimal import Context,Decimal,ROUND_HALF_EVEN,localcontext
import random
from .staffing import Demand,arrival_minute

LEGACY="legacy-libm-v1"
PORTABLE="decimal-log-v1"

def exponential(rng,rate):
    u=1.0-rng.random()
    with localcontext(Context(prec=64,rounding=ROUND_HALF_EVEN)):
        logged=float(Decimal.from_float(u).ln())
    return -logged/rate

def portable_arrivals(d,seed):
    rng=random.Random(seed)
    demand=Demand(contacts=d["contacts"],profile=d["profile"])
    events=[]
    for i in range(d["contacts"]):
        at=arrival_minute(rng.random(),demand)
        skill="home" if rng.random()<d["home_share"] else "motor"
        duration=exponential(rng,1/d[skill+"_handle"])
        patience=exponential(rng,1/d["patience"])
        events.append((at,i,skill,duration,patience))
    return sorted(events)

def arrival_engine(profile):
    if profile==LEGACY:
        from .workforce import generate
        return generate
    if profile==PORTABLE:return portable_arrivals
    raise ValueError("Unknown numerical profile")
