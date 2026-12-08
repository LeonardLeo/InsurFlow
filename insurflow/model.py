from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone
import random
import json

@dataclass(frozen=True)
class Event:
    event_id: str
    case_id: str
    policy_id: str
    timestamp: str
    activity: str
    channel: str
    support_required: bool
    duration_minutes: int
    source: str = 'synthetic'


def generate(n=1000, seed=42):
    if n < 0: raise ValueError('n must be nonnegative')
    rng = random.Random(seed)
    base = datetime(2025, 1, 1, tzinfo=timezone.utc)
    for i in range(n):
        case = f'C{i:07d}'
        policy = f'P{i//2:07d}'
        t = base + timedelta(minutes=rng.randrange(60*24*90))
        support = rng.random() < .15
        channel = rng.choice(['web','phone'])
        activities = [('request_received',0,channel)]
        if channel == 'web' and rng.random() < (.40 if support else .18):
            activities += [('digital_incomplete',rng.randint(1,8),'web'),('contact_received',rng.randint(5,45),'phone')]
        activities += [('review',rng.randint(3,25),'phone' if support else channel)]
        if rng.random() < .12:
            activities += [('exception',rng.randint(2,15),'backoffice'),('review',rng.randint(4,30),'backoffice')]
        if rng.random() < .95:
            activities += [('resolved',0,'system')]
        for j,(activity,duration,ch) in enumerate(activities):
            yield Event(f'{case}-{j}',case,policy,t.isoformat(),activity,ch,support,duration)
            t += timedelta(minutes=duration+rng.randint(1,60))


def write_jsonl(events, path):
    with open(path,'w',encoding='utf-8') as f:
        for event in events: f.write(json.dumps(asdict(event))+'\n')
