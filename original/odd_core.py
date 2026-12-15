"""Exact independent odd-cycle transversal experiment. Python 3.10+, no dependencies.
F is a bit mask of vertices forbidden to take colour 0. Graphs are simple undirected.
The small exhaustive solver is exponential. No access to production systems.
"""
from itertools import combinations, product
from collections import Counter
import json

def bits(mask):
    while mask:
        b=mask&-mask
        yield b.bit_length()-1
        mask-=b

def graph(n,edges):
    g=[0]*n
    for u,v in edges:
        g[u]|=1<<v
        g[v]|=1<<u
    return g

def bip(g,S):
    sides=[0,0]
    while S:
        todo=S&-S
        sides[0]|=todo
        S^=todo
        while todo:
            b=todo&-todo
            todo^=b
            i=int(bool(sides[1]&b))
            nbr=g[b.bit_length()-1]
            if nbr&sides[i]:return False
            fresh=S&nbr
            sides[1-i]|=fresh
            S^=fresh
            todo|=fresh
    return True

def odd_core(g):
    """Tarjan edge stack. Keep all vertices in non-bipartite blocks."""
    depth=[0]*len(g)
    low=depth.copy()
    stack=[]
    core=0
    def visit(u,parent,t):
        nonlocal core
        depth[u]=low[u]=t
        for v in bits(g[u]):
            if not depth[v]:
                stack.append((u,v))
                visit(v,u,t+1)
                low[u]=min(low[u],low[v])
                if low[v]>=depth[u]:
                    block=0
                    while True:
                        a,b=stack.pop()
                        block|=(1<<a)|(1<<b)
                        if (a,b)==(u,v):break
                    if not bip(g,block):core|=block
            elif v!=parent and depth[v]<depth[u]:
                stack.append((u,v))
                low[u]=min(low[u],depth[v])
    for u in range(len(g)):
        if not depth[u]:visit(u,-1,1)
    return core

def feasible_masks(g,core):
    # Enumerate candidate first-colour sets only on the core.
    # Each bit in the returned integer represents one F, including F=0.
    accepted=0
    I=core
    while True:
        if all(not(g[i]&I) for i in bits(I)) and bip(g,core^I):
            accepted|=1<<(((1<<len(g))-1)^I)
        if I==0:break
        I=(I-1)&core
    return downward(accepted,len(g))

def downward(v,n):
    for i in range(n):
        step=1<<i
        v|=(v&upper[n,i])>>step
    return v

upper={(n,i):sum(1<<f for f in range(1<<n) if f>>i&1)
       for n in range(1,7) for i in range(n)}

def oracle(n,edges):
    # Independent approach. Enumerate all 3^n assignments and remove
    # assignments with a monochromatic edge. No graph decomposition.
    allc=list(product(range(3),repeat=n))
    good=[sum(1<<j for j,c in enumerate(allc) if c[u]!=c[v]) for u,v in edges]
    zeros=[sum(1<<j for j,c in enumerate(allc) if c[i]==0) for i in range(n)]
    def evaluate(e):
        valid=(1<<len(allc))-1
        for i in bits(e):valid&=good[i]
        a=[valid]
        for z in zeros:a.extend([v&~z for v in a])
        return sum(1<<f for f,v in enumerate(a) if v)
    return evaluate

def exercise(n):
    edges=list(combinations(range(n),2))
    check=oracle(n,edges)
    eligible=Counter()
    yes=unrestricted=keys=0
    for e in range(1<<len(edges)):
        g=graph(n,(edges[i] for i in bits(e)))
        core=odd_core(g)
        eligible[core.bit_count()]+=1
        keys+=1<<core.bit_count()
        ans=feasible_masks(g,core)
        if ans!=check(e):raise RuntimeError((n,e,core,ans,check(e)))
        yes+=ans.bit_count()
        unrestricted+=ans&1
    return dict(vertices=n,graphs=1<<len(edges),colourable_without_restrictions=unrestricted,
                cases=1<<(len(edges)+n),yes=yes,no=(1<<(len(edges)+n))-yes,
                projected_keys=keys,core_size_histogram=dict(sorted(eligible.items())),mismatches=0)

def bridge_control():
    triangles=[(0,1),(1,2),(2,0),(3,4),(4,5),(5,3)]
    f=sum(1<<i for i in (1,2,4,5))
    r=[]
    for edges in (triangles,triangles+[(0,3)]):
        g=graph(6,edges)
        r.append(bool(feasible_masks(g,odd_core(g))>>f&1))
    if r!=[True,False]:raise RuntimeError(r)
    return dict(forbidden=[1,2,4,5],without_bridge=r[0],with_bridge=r[1])

if __name__=='__main__':
    print(json.dumps(dict(bridge_control=bridge_control(),tests=[exercise(n) for n in range(1,7)]),indent=2))
