# 6-Arm-Delta DTC (5X), Maße aus config/d5x/d5x_cad_v23.cfg + printer_v15.cfg. Störung rein, Düsenfehler raus.
import numpy as np
def loese(f,x):   # Newton mit numerischer Ableitung
    x=np.array(x,float)
    for _ in range(50):
        r=np.array(f(x)); d=np.array([1e-4]*3+[1e-7]*3)
        Jm=np.array([(np.array(f(x+np.eye(6)[i]*d[i]))-np.array(f(x-np.eye(6)[i]*d[i])))/(2*d[i]) for i in range(6)]).T
        x=x-np.linalg.solve(Jm,r)
        if abs(r).max()<1e-10: return x
    raise SystemExit('keine Lösung')
ANG=np.radians([210,330,90]); C=np.array([0,-17.5]); R=225; EX=[0,0,5.5]; TO=40; L=465.; JH=164.
E=np.array([[-63.30127,39.641016],[-23.30127,-29.641016],[23.30127,-29.641016],[63.30127,39.641016],[40,80],[-40,80]])
def joints(dR=0,tw=(0,0,0),dphi=(0,0,0)):
    J=[]
    for k in range(3):
        a=ANG[k]+dphi[k]; u=np.array([np.cos(a),np.sin(a)]); t=np.array([-u[1],u[0]]); r=R+EX[k]+dR
        J+=[C+r*u-TO*t*s for s in (1,-1)]
    # Reihenfolge so, dass Armpaare parallel sind (nominal gleiche Richtung)
    J=np.array(J); out=[]
    for k in range(3):
        p=J[2*k:2*k+2]; e=E[2*k:2*k+2]
        d1=np.ptp(p-e,axis=0); d2=np.ptp(p[::-1]-e,axis=0); out+=list(p if (d1**2).sum()<(d2**2).sum() else p[::-1])
    return np.array(out)
J0=joints()
def inv(p):   # Wagenhöhen je Arm (nominal, Kopf waagrecht); je Turm gleich
    q=E+p[:2]; h=[p[2]+JH+np.sqrt(L*L-((q[i]-J0[i])**2).sum()) for i in range(6)]
    return np.array([(h[2*k]+h[2*k+1])/2 for k in range(3)]),np.array(h)
def rot(w):
    a,b,c=w; Rx=np.array([[1,0,0],[0,np.cos(a),-np.sin(a)],[0,np.sin(a),np.cos(a)]]);Ry=np.array([[np.cos(b),0,np.sin(b)],[0,1,0],[-np.sin(b),0,np.cos(b)]]);Rz=np.array([[np.cos(c),-np.sin(c),0],[np.sin(c),np.cos(c),0],[0,0,1]]);return Rz@Ry@Rx
def fwd(h3,J,LL,g):
    P=np.c_[E,np.full(6,JH)]
    f=lambda x:[np.linalg.norm(np.array([*J[i],h3[i//2]])-(rot(x[3:])@P[i]+x[:3]))-LL[i] for i in range(6)]
    return loese(f,[*g,0,0,0])
def fehler(p,dh=(0,0,0),dL=(0,)*6,**k):
    h,_=inv(np.array(p,float)); x=fwd(h+np.array(dh),joints(**k),L+np.array(dL),p); return x[:3]-p,np.degrees(x[3:])
if __name__=='__main__':
    h,hh=inv(np.zeros(3)); print('Paare gleich hoch?',np.round(hh-np.repeat(h,2),6)); print('Wagenhöhe Mitte',h.round(1))
    print('Kontrolle ohne Störung',fehler([0,0,0])[0].round(6))
    al=23e-6
    for dT in (10,20):
        dH=1135*al*dT; e=fehler([0,0,0],dh=[dH]*3,dR=(R+0)*al*dT)[0]; print(f'Rahmen {dT} K wärmer: Säule +{dH:.3f}, Düse Mitte z {e[2]:+.3f}')
    print('CFK-Arm 35 K:',[round(465*a*35*1e-6,4) for a in (-0.7,.1,2.1)],' Alu-Arm:',round(465*23e-6*35,3))
    P=[(0,0,0)]+[(150*np.cos(a),150*np.sin(a),0) for a in ANG]
    zz=lambda **k:np.array([fehler(p,**k)[0][2] for p in P])
    for n,k in dict(Endschalter_A_02=dict(dh=[.2,0,0]),Endschalter_A_01=dict(dh=[.1,0,0]),Turm_A_1mm_seitlich=dict(dphi=(1/225,0,0)),Arm1_01=dict(dL=[.1,0,0,0,0,0]),Paar1_01=dict(dL=[.1,.1,0,0,0,0])).items():
        z=zz(**k); print(n,'z Mitte,A,B,C',z.round(3),'nach Nullen in der Mitte',(z-z[0])[1:].round(3),'| Kippen Mitte °',fehler(P[0],**k)[1].round(3),'xy',fehler(P[0],**k)[0][:2].round(3))
