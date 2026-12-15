"""Projex X | Reproduce with Python 3.10+ using python Projex_X_residuals.py
Schrijver SG(2k+2,k). Independent sets must hit every odd cycle for
3-colourability. Branch on the first eligible hit to partition the search.
I contains selected vertices. F contains forbidden vertices. Graph subsets
use integer bit masks. Verification is separate from discovery.
Cache invariant: every neighbour of I belongs to F. A valid independent
odd-cycle transversal avoiding F can therefore be extended by union
with I, without losing independence or any cycle hit. Feasibility thus
depends on F alone. Rotations and reflections preserve all edges.
Only finished refutations can prune, never pending ancestor states.
The benchmark graphs are all negative instances. No polynomial bound.
"""
from collections import deque,Counter
from time import perf_counter
def solve(k,mode="symmetry"):
 start=perf_counter()
 fast=mode.startswith('indexed')
 mode=mode.removeprefix('indexed-')
 V=[i for i in range(1<<(2*k+2)) if i.bit_count()==k and not i&(i<<1|i>>(2*k+1))]
 n=len(V);U=(1<<n)-1
 N=[sum(1<<j for j,y in enumerate(V) if not x&y) for x in V]
 def bits(x):
  while x:
   yield (x&-x).bit_length()-1;x&=x-1
 def cycle(S):
  seen={}
  for s in bits(S):
   if s in seen:continue
   q=deque([s]);seen[s]=(0,1<<s)
   while q:
    a=q.popleft();d,p=seen[a]
    for b in bits(S&N[a]):
     if b not in seen:seen[b]=(1-d,p|1<<b);q.append(b)
     elif seen[b][0]==d:
      t=seen[b][1];common=p&t
      u=next(i for i in bits(common) if seen[i][1]==common)
      return (p^t)|(1<<u)
  return 0
 def orbit(C):
  l=2*k+2
  for _ in range(l):
   yield C
   C=sum(1<<V.index(((V[i]<<1)&((1<<l)-1))|(V[i]>>(l-1))) for i in bits(C))
 index=[0]*n;known=set()
 cuts=[];stats=Counter()

 # Permutations of the underlying circle preserve disjointness.
 def tables():
  m=2*k+2
  for sign in (1,-1):
   for shift in range(m):
    p=[1<<V.index(sum(1<<((shift+sign*j)%m) for j in bits(x))) for x in V]
    yield [[sum(p[i+j] for j in bits(b)) for b in range(1<<min(8,n-i))] for i in range(0,n,8)]
 T=list(tables()) if mode in ('symmetry','profile') else []
 def canonical(x):
  # Disjoint chunks; permutation is bijective, so sums equal bitwise OR.
  b=x.to_bytes((n+7)//8,'little')
  if len(b)==7:
   a,c,d,e,f,g,h=b
   return min(t[0][a]+t[1][c]+t[2][d]+t[3][e]+t[4][f]+t[5][g]+t[6][h] for t in T)
  return min(sum(t[j][v] for j,v in enumerate(b)) for t in T)
 done=set();raw=set()
 def search(I,F):
  stats['calls']+=1
  if mode=="baseline":return expand(I,F)
  key=canonical(F) if T else F
  if mode=="profile":raw.add(F)
  elif key in done:
   stats['hits']+=1
   return
  expand(I,F)
  # Only cache fully refuted subtrees. No heuristic hashes.
  done.add(key)
 def expand(I,F):
  stats['nodes']+=1
  best=U
  if fast:
   # Each bit is a cut ID. Keep exactly the cuts not yet hit.
   remaining=(1<<len(cuts))-1
   for i in bits(I):remaining &= ~index[i]
   allowed=U&~(I|F)
   # Parallel counting: zero eligible members gives a contradiction,
   # exactly one yields the first forced branch in original cut order.
   once=twice=0
   for i in bits(allowed):
    t=index[i];twice |= once&t;once |= t
   if remaining&~once:stats['reuse']+=1;return
   single=remaining&~twice
   if single:best=cuts[(single&-single).bit_length()-1]&~F
   else:
    for j in bits(remaining):
     b=cuts[j]&~F
     if b.bit_count()<best.bit_count():best=b
     if b.bit_count()==2:break
  else:
   for C in cuts:
    if C&I:continue
    b=C&~F
    if not b:stats['reuse']+=1;return
    if b.bit_count()<best.bit_count():best=b
  if best==U:
   stats['queries']+=1
   C=cycle(U^I)
   if not C:raise ValueError(I)
   for r in orbit(C):
    if fast:
     if r not in known:
      known.add(r)
      for j in bits(r):index[j]|=1<<len(cuts)
      cuts.append(r)
    elif r not in cuts: cuts.append(r)
   best=C&~F
   if not best:stats['dead']+=1;return
  for i in bits(best):
   search(I|1<<i,F|N[i]);F|=1<<i
 search(0,0)
 print(k,("indexed-" if fast else "")+mode,"cuts",len(cuts),stats,"keys",len(done),"raw",len(raw),"seconds",round(perf_counter()-start,4),flush=True)
 return N,cuts

def verify(N,cuts,expected):
 # Independently check each mask induces a non-bipartite subgraph.
 n=len(N)
 def members(mask):return {i for i in range(n) if mask>>i&1}
 def conflict(C):
  colour={}
  for i in members(C):
   if i in colour:continue
   stack=[i];colour[i]=0
   while stack:
    j=stack.pop()
    for h in members(N[j]&C):
     if h not in colour:colour[h]=1-colour[j];stack.append(h)
     elif colour[h]==colour[j]:return True
  return False
 if not all(map(conflict,cuts)):raise ValueError("Invalid obstruction")
 # Enumerate maximal independent sets via complement cliques.
 U=set(range(n));M=[U-members(x)-{i} for i,x in enumerate(N)]
 def enum(p,x,r):
  if not p and not x:yield r
  if p:
   u=max(p|x,key=lambda i:len(p&M[i]))
   for i in p-M[u]:
    yield from enum(p&M[i],x&M[i],r|1<<i)
    p.remove(i);x.add(i)
 count=0
 for I in enum(U.copy(),set(),0):
  if not any(C&I==0 for C in cuts):raise ValueError("Uncovered",I)
  count+=1
 if count!=expected:raise ValueError(count)
 print("Independent coverage check passed:",count,flush=True)



if __name__=="__main__":
 # Baseline and indexed must learn the identical ordered list.
 # Profile records canonical keys but disables pruning. Verification
 # runs after each timing and does not affect discovery.
 for k,count in enumerate([4,8,24,132,1484,23720],1):
  N,fast=solve(k,'indexed-baseline')
  verify(N,fast,count)
  _,sym=solve(k,'indexed-symmetry')
  verify(N,sym,count)
  _,original=solve(k,'baseline')
  if original!=fast:raise ValueError('Cut order mismatch')
  print("Identical baseline and indexed cuts",flush=True)
 solve(6,'indexed-profile')
 solve(6,'indexed-exact')
