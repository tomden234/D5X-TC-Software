import json
from itertools import combinations
from rechnung import optimum, simple_bound
S=[frozenset(l['tools']) for l in json.load(open('schichten/maske_platte1_8farben.json')) if l['tools']]
N=['schwarz','gelb','weiss','lila','rot','gruen','orange','blau']
res=[]
def bew(m): 
    return sum(len({m[t] for t in s})-1 for s in S)
pairs=list(combinations(range(8),2))
seen=set()
for a in pairs:
    for b in pairs:
        if a>=b: continue
        m=list(range(8)); 
        ra,rb=m[a[1]],m[a[0]]; m=[rb if x==ra else x for x in m]
        ra,rb=m[b[1]],m[b[0]]; m=[rb if x==ra else x for x in m]
        k=tuple(m)
        if len(set(m))!=6 or k in seen: continue
        seen.add(k); res.append((bew(m),k))
res.sort()
print(len(res),'Zusammenlegungen; kleinste',res[0][0],'groesste',res[-1][0])
f=lambda k:' + '.join('/'.join(N[i] for i in range(8) if k[i]==g) for g in sorted(set(k)) if sum(x==g for x in k)>1)
for w in (2579,2708,2770): print(w,[ (c,f(k)) for c,k in sorted(res,key=lambda r:abs(r[0]-w))[:4]])
for c,k in res[:3]: print(c,f(k))
