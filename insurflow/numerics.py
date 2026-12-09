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

# Fixed-coefficient inverse-normal approximation, central and tail rational
# polynomials (Peter J. Acklam's approximation). Evaluate in Decimal so
# elementary functions and intermediate precision do not depend on libm.
LOGNORMAL_PROFILE="decimal-normal-rational-v1"
_A=tuple(map(Decimal,("-39.69683028665376","220.9460984245205","-275.9285104469687","138.3577518672690","-30.66479806614716","2.506628277459239")))
_B=tuple(map(Decimal,("-54.47609879822406","161.5858368580409","-155.6989798598866","66.80131188771972","-13.28068155288572","1")))
_C=tuple(map(Decimal,("-0.007784894002430293","-0.3223964580411365","-2.400758277161838","-2.549732539343734","4.374664141464968","2.938163982698783")))
_D=tuple(map(Decimal,("0.007784695709041462","0.3224671290700398","2.445134137142996","3.754408661907416","1")))

def _poly(coeffs,x):
    value=coeffs[0]
    for coefficient in coeffs[1:]:value=value*x+coefficient
    return value

def _normal_quantile(u):
    # Caller supplies the fixed context and a probability strictly inside (0,1).
    cut=Decimal("0.02425")
    if u<cut:
        q=(-2*u.ln()).sqrt()
        return _poly(_C,q)/_poly(_D,q)
    if u>1-cut:
        q=(-2*(1-u).ln()).sqrt()
        return -_poly(_C,q)/_poly(_D,q)
    q=u-Decimal(".5");r=q*q
    return q*_poly(_A,r)/_poly(_B,r)

def portable_lognormal_factor(u):
    """Sigma=1 and population mean=1, using the original uniform draw."""
    if type(u) not in (int,float) or not 0<=u<=1:raise ValueError("Invalid uniform probability")
    with localcontext(Context(prec=64,rounding=ROUND_HALF_EVEN)):
        p=min(Decimal("0.999999999999999"),max(Decimal("0.000000000000001"),Decimal.from_float(float(u))))
        return float((_normal_quantile(p)-Decimal(".5")).exp())

def portable_lognormal_arrivals(d,seed):
    # Same draw order as portable_arrivals. Only the duration transformation
    # differs; patience is still the exact portable exponential calculation.
    rng=random.Random(seed)
    demand=Demand(contacts=d["contacts"],profile=d["profile"])
    events=[]
    for i in range(d["contacts"]):
        at=arrival_minute(rng.random(),demand)
        skill="home" if rng.random()<d["home_share"] else "motor"
        duration=d[skill+"_handle"]*portable_lognormal_factor(rng.random())
        patience=exponential(rng,1/d["patience"])
        events.append((at,i,skill,duration,patience))
    return sorted(events)
