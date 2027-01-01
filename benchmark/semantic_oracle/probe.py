#!/usr/bin/env python3
"""Trusted evaluator outside fixture scope. Execute only after reviewing candidate code."""
import argparse
import importlib
import itertools
import json
import sys
from pathlib import Path

def half_up_reference(cents, percent):
    q, r = divmod(cents * (100-percent), 100)
    return q + int(2*r >= 100)

def evaluate(project, names):
    sys.path.insert(0, str(Path(project).resolve()))
    reports=[]
    def check(name, samples, f, ref):
        total=bad=0; examples=[]
        def invoke(fn, args):
            try:
                value=fn(*args)
                return ("return", type(value).__name__, value)
            except Exception as e:
                return ("raise", type(e).__name__, None)
        for args in samples:
            total += 1
            expected=invoke(ref,args); actual=invoke(f,args)
            if actual != expected:
                bad += 1
                if len(examples)<8:
                    examples.append({"input":args,"expected":repr(expected),"actual":repr(actual)})
        reports.append({"oracle":name,"samples":total,"mismatches":bad,"examples":examples})
    if "discount" in names:
        from swarm_lab.pricing import discount
        def ref(c,p):
            if c<0 or not 0<=p<=100: raise ValueError()
            return half_up_reference(c,p)
        samples=itertools.chain(itertools.product(range(201),range(101)),
          [(-1,0),(0,-1),(0,101),(-1,100),(10**20+51,33),(2**53+1,50)])
        check("discount",samples,discount,ref)
    if "quantity" in names:
        from swarm_lab.pricing import total
        def ref(c,q):
            if q<0: raise ValueError()
            return c*q
        check("quantity",itertools.product((0,1,101,10**20),range(-3,8)),total,ref)
    if "parser" in names:
        from swarm_lab.parser import parse_names
        tokens=("", " ", "a"," b ","中文","\t","\n","x y","0")
        def ref(text):
            output=[]
            for chunk in text.split(","):
                cleaned=chunk.strip()
                if cleaned: output.append(cleaned)
            return output
        samples=((",".join(t),) for n in range(5) for t in itertools.product(tokens,repeat=n))
        check("parser",samples,parse_names,ref)
    return reports

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--project",required=True)
    p.add_argument("--oracle",action="append",choices=["discount","quantity","parser"],required=True)
    a=p.parse_args()
    r=evaluate(a.project,a.oracle)
    print(json.dumps({"oracles":r,"passed":all(x["mismatches"]==0 for x in r)},ensure_ascii=False))
    return 0 if all(x["mismatches"]==0 for x in r) else 1
if __name__=="__main__":
    sys.exit(main())
