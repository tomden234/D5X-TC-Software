"""Vergleicht zwei G-Codes: je Schicht und Werkzeug dieselben Druckbewegungen (X, Y, E) in beliebiger Reihenfolge?"""
import sys,re
from collections import Counter
T=re.compile(r'^T(\d+)\s*$'); PS=re.compile(r' TOOL=(\d+)')
def lesen(p):
    out=[];d={};cur=None;n=0;x=y=''
    for l in open(p,errors='replace'):
        c=l[0]
        if c=='G' and l[1]=='1' :
            nx=ny=e=None
            for w in l.split(';')[0].split()[1:]:
                if w[0]=='X': nx=w
                elif w[0]=='Y': ny=w
                elif w[0]=='E': e=w
            ox,oy=x,y
            if nx: x=nx
            if ny: y=ny
            if e and e[1]!='-' and (nx or ny): d[cur]=d.get(cur,0)+hash((ox,oy,x,y,e)); n+=1
        elif c==';' and l.startswith(';LAYER_CHANGE'): out.append(d); d={}
        elif c=='T' and (m:=T.match(l)): cur=int(m[1])
        elif c=='P' and l.startswith('PRINT_START'): cur=int(PS.search(l)[1])
    out.append(d); return out,n
a,na=lesen(sys.argv[1]); b,nb=lesen(sys.argv[2])
bad=[(i,t) for i,(p,q) in enumerate(zip(a,b)) for t in set(p)|set(q) if p.get(t)!=q.get(t)]
print(sys.argv[1],'Druckbewegungen',na,nb,'| Schichten',len(a),len(b),'| Schicht/Werkzeug-Paare',sum(map(len,a)),'davon verschieden',len(bad),bad[:6])
