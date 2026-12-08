import argparse,json
from .model import generate
from .scenario import Intervention,experiment

def main():
    p=argparse.ArgumentParser(description='Compare a fictional policy servicing intervention with baseline')
    p.add_argument('--cases',type=int,default=10000); p.add_argument('--runs',type=int,default=100); p.add_argument('--seed',type=int,default=42)
    for k,v in vars(Intervention()).items(): p.add_argument('--'+k.replace('_','-'),type=type(v),default=v)
    a=vars(p.parse_args()); cases=a.pop('cases'); runs=a.pop('runs'); seed=a.pop('seed')
    print(json.dumps(experiment(generate(cases,seed),Intervention(**a),runs,seed),indent=2))
if __name__=='__main__': main()
