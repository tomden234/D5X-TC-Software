import json,sys
from rechnung import *
for f in sys.argv[1:]:
    P=[l['tools'] for l in json.load(open(f)) if l['tools']]; S=[set(p) for p in P]
    ist=changes(P); opt=optimum(S,P[0]); nb=orca(S,P[0])
    print(f, 'Schichten',len(P),'| Orca',ist,'| Nachbau',changes(nb),'gleich' if [list(x) for x in nb]==P else 'anders','| kleinstmoeglich',opt,'| ohne feste 1. Schicht',optimum(S),'| Summe(Farben-1)',simple_bound(S),'| ueber kleinstmoeglich %.2f %%'%(100*(ist/opt-1)), {n:sum(len(s)==n for s in S) for n in range(1,9)})
