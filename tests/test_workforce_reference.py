"""Independent integer-minute oracle for the documented reservation policy.

The oracle enumerates every legal minute and measures paid/occupied minute
sets; it deliberately does not reuse the production scheduling arithmetic.
It is only a reference for integer arrivals/durations, not a real queue model.
"""
import itertools
import random
import unittest
from insurflow.workforce import Team,simulate,planned_coverage

def oracle(events,roster,target,hourly_cost):
    workers=[]
    for group,t in enumerate(roster):
        for _ in range(t.count):
            shift=set(range(t.start,t.end))
            pause=set(range(t.break_start,t.break_end))
            workers.append(dict(group=group,skill=t.skill,available=shift-pause,
                                paid=shift-pause,worked=set(),reservations=[],end=t.end,pause=pause))
    records=[]
    for arrival,identifier,skill,duration,patience in sorted(events):
        assigned=None
        for minute in range(arrival,min(479,arrival+patience)+1):
            for i in sorted(range(len(workers)),key=lambda i:(workers[i]["skill"]=="flex",i)):
                w=workers[i]
                if w["skill"] not in (skill,"flex") or minute not in w["available"]:continue
                if any(end>minute for _,end in w["reservations"]):continue
                assigned=(i,minute)
                break
            if assigned is not None:break
        if assigned is None:
            records.append((arrival,skill,None,None));continue
        i,minute=assigned
        w=workers[i]
        w["reservations"].append((minute,minute+duration))
        w["worked"].update(range(minute,minute+duration))
        records.append((arrival,skill,i,minute-arrival))
    def counts(rows):
        n=len(rows);served=sum(r[2] is not None for r in rows);within=sum(r[3] is not None and r[3]<=target for r in rows)
        return dict(offered=n,served=served,abandoned=n-served,within=within,
                    service_level=within/n if n else None,abandonment_rate=(n-served)/n if n else None)
    overall=counts(records)
    scheduled=sum(len(w["paid"]) for w in workers)
    missed=sum(len(w["worked"]&w["pause"]) for w in workers)
    overtime=sum(sum(m>=w["end"] for m in w["worked"]) for w in workers)
    paid=sum(len(w["paid"]|w["worked"]) for w in workers)
    waits=[r[3] for r in records if r[3] is not None]
    overall.update(scheduled_minutes=scheduled,missed_break_minutes=missed,overtime_minutes=overtime,
                   paid_minutes=paid,staff_cost=paid*hourly_cost/60,
                   utilisation=sum(len(w["worked"]) for w in workers)/paid,
                   mean_served_wait=sum(waits)/len(waits) if waits else None)
    groups=[]
    for g in range(len(roster)):
        ws=[w for w in workers if w["group"]==g]
        minutes=sum(len(w["paid"]|w["worked"]) for w in ws)
        groups.append(dict(served=sum(len(w["reservations"]) for w in ws),paid_minutes=minutes,
                           missed_break_minutes=sum(len(w["worked"]&w["pause"]) for w in ws),
                           overtime_minutes=sum(sum(m>=w["end"] for m in w["worked"]) for w in ws),
                           utilisation=sum(len(w["worked"]) for w in ws)/minutes))
    return dict(overall=overall,skills={s:counts([r for r in records if r[1]==s]) for s in ("home","motor")},
                intervals=[dict(minute=m,**counts([r for r in records if m<=r[0]<m+30])) for m in range(0,480,30)],teams=groups)

class ReferenceWorkforceTests(unittest.TestCase):
    def compare(self,events,roster,target=2):
        expected=oracle(events,roster,target,23)
        actual=simulate(events,roster,{"target":target,"hourly_cost":23})
        def walk(a,b):
            if isinstance(a,dict):
                self.assertEqual(set(a),set(b))
                for k in a:walk(a[k],b[k])
            elif isinstance(a,list):
                self.assertEqual(len(a),len(b))
                for x,y in zip(a,b):walk(x,y)
            elif isinstance(a,float):self.assertAlmostEqual(a,b,places=10)
            else:self.assertEqual(a,b)
        walk(expected,actual)
    def test_exhaustive_two_contact_boundaries(self):
        # 576 combinations: simultaneous, queued, break and closing boundaries.
        r=[Team("home",1,0,8,3,5),Team("flex",1,2,9,5,6)]
        for a,b,p,q in itertools.product((0,2,3,7),(1,3,5,8),(0,2,5),(1,3,6)):
            for skills in (("home","motor"),("motor","home"),("home","home"),("motor","motor")):
                self.compare([(a,0,skills[0],3,p),(b,1,skills[1],4,q)],r)
    def test_random_integer_cases(self):
        for seed in range(100):
            rng=random.Random(seed)
            roster=[]
            for skill in ("home","motor","flex"):
                start=rng.randrange(0,180);end=rng.randrange(start+60,481)
                b=rng.randrange(start,end);e=min(end,b+rng.randrange(0,30))
                roster.append(Team(skill,rng.randrange(1,4),start,end,b,e))
            events=[(rng.randrange(480),i,rng.choice(("home","motor")),rng.randrange(1,61),rng.randrange(0,61)) for i in range(80)]
            self.compare(events,roster,target=seed%6)
    def test_empty_and_closing(self):
        r=[Team("flex",1,470,480,470,470)]
        self.compare([],r)
        self.compare([(479,0,"home",120,0),(479,1,"motor",1,100)],r)
    def test_coverage_against_minute_counts(self):
        roster=[Team("home",3,17,211,60,83),Team("motor",2,28,474,188,211),Team("flex",1,4,400,200,200)]
        for row in planned_coverage(roster):
            for skill in ("home","motor","flex"):
                count=sum(t.count for minute in range(row["minute"],row["minute"]+30) for t in roster
                          if t.skill==skill and t.start<=minute<t.end and not t.break_start<=minute<t.break_end)
                self.assertAlmostEqual(row[skill],count/30)
