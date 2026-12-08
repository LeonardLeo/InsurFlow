import argparse,json
from .model import generate,write_jsonl
from .metrics import analyse
p=argparse.ArgumentParser(description='Synthetic policy servicing baseline')
p.add_argument('--cases',type=int,default=1000)
p.add_argument('--seed',type=int,default=42)
p.add_argument('--events',default='events.jsonl')
a=p.parse_args()
events=list(generate(a.cases,a.seed))
write_jsonl(events,a.events)
print(json.dumps(analyse(events),indent=2))
