import sys
import random, time
from rechnung import *
def markov(n, tools, p, rnd):
    on = {t: rnd.random() < .6 for t in range(tools)}; out = []
    for _ in range(n):
        for t in on:
            if rnd.random() < p: on[t] = not on[t]
        s = {t for t in on if on[t]} or {0}
        out.append(s)
    return out
t0=time.time()
print('Werkzeuge  Wechselrate  Orca  optimal  Differenz (je 40 Zufallsdrucke, 200 Schichten)')
for tools in (2,3,4,5,6,8):
    for p in (.02,.1,.3):
        if tools == 8: continue
        rnd=random.Random(1); a=b=0
        for _ in range(40 if tools<6 else 6):
            s=markov(200,tools,p,rnd); a+=changes(orca(s)); b+=optimum(s)
        print(tools,p,a,b,f'{100*(a-b)/b:.2f} %'); 
        if time.time()-t0>70: sys.exit()
