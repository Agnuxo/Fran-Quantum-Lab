# Copyright (c) 2026 Francisco Angulo de Lafuente
# ORCID 0009-0001-1634-7063 | Fran Quantum Lab | SPDX-License-Identifier: MIT
# Preserve the copyright and permission notice in copies or substantial portions.
# Collaboration and citation: https://orcid.org/0009-0001-1634-7063

"""Search small XOR/AND circuits for the selected GF(8) inverse truth table."""
import argparse
import json
from pathlib import Path
import time
import z3


def fieldmul(x,y):
    p=0
    while y:
        if y&1:
            p ^= x
        x <<= 1
        if x&8:
            x ^= 0b1011
        y >>= 1
    return p


def search(n,seconds):
    s=z3.SolverFor("QF_BV")
    s.set(timeout=seconds*1000)
    bits=[sum(((x>>i)&1)<<x for x in range(16)) for i in range(4)]
    inv=[0]+[next(y for y in range(1,8) if fieldmul(x,y)==1) for x in range(1,8)]
    goal=[sum(((inv[x&7]>>i)&1)<<(x) for x in range(8,16)) for i in range(3)]
    word=[z3.BitVecVal(k,16) for k in bits]
    arms=[]

    def parity(xs, mask):
        y=z3.BitVecVal(0,16)
        for i,v in enumerate(xs):
            y ^= z3.If(z3.Extract(i,i,mask)==1,v,0)
        return y

    for j in range(n):
        size=len(word)
        a,b=[z3.BitVec(f"{prefix}{j}",size) for prefix in ("a","b")]
        # The three bases of a binary plane give products equal modulo a linear form.
        s.add(a!=0,z3.ULT(a,b),z3.ULT(b,a^b))
        value=z3.BitVec(f"g{j}",16)
        s.add(value == parity(word,a) & parity(word,b))
        word.append(value)
        arms.append((a,b))
    outs=[]
    for i,t in enumerate(goal):
        m=z3.BitVec(f"out{i}",len(word))
        s.add(parity(word,m)==t)
        outs.append(m)
    now=time.monotonic()
    status=s.check()
    rec={"AND_budget":n,"status":str(status),"elapsed_s":round(time.monotonic()-now,2)}
    if status==z3.sat:
        model=s.model()
        gates=[(model[a].as_long(),model[b].as_long()) for a,b in arms]
        masks=[model[x].as_long() for x in outs]
        for x in range(16):
            value=x
            for i,(l,r) in enumerate(gates):
                value |= (((l&value).bit_count() & (r&value).bit_count())&1)<<(4+i)
            y=sum(((m&value).bit_count()%2)<<j for j,m in enumerate(masks))
            if y!=(inv[x&7] if x&8 else 0):
                raise ValueError("Invalid synthesized truth table")
        rec.update(gates=gates,outputs=masks,verified_inputs=16)
    return rec


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--seconds",type=int,default=45)
    p.add_argument("--budgets",type=int,nargs="+",default=[4,5])
    a=p.parse_args()
    rows=[]
    for budget in a.budgets:
        rows.append(search(budget,a.seconds))
        a.out.write_text(json.dumps(rows,indent=2)+"\n")
        print(rows[-1],flush=True)
