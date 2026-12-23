# Zahlen für die Ankreuzseite Runde 3, alle aus delta6.py bzw. einfachen Formeln
from delta6 import *
import math
print('== Idee 1: Rahmen wärmer'); 
for dT in (5,10): print(dT,'K ->',round(fehler([0,0,0],dh=[1135*23e-6*dT]*3,dR=225*23e-6*dT)[0][2],3),'mm; Arm CFK 35 K',round(465*35*.7e-6,3))
print('== Idee 3: Endschalter 0,1/0,2 mm, 3 Randpunkte bei 150 mm')
for t in range(3):
  for d in (.1,.2):
    dh=[0,0,0];dh[t]=d;P=[(0,0,0)]+[(150*np.cos(a),150*np.sin(a),0) for a in ANG]
    z=np.array([fehler(p,dh=dh)[0][2] for p in P]);print('Turm','ABC'[t],d,(z-z[0]).round(3)[1:],'Spanne',np.ptp(z).round(3))
weg=150+2*150*math.sqrt(3)+150; print('Zeit: Weg',round(weg),'mm bei 100 mm/s',round(weg/100,1),'s + 4 Punkte à 5 mm mit 2 mm/s + 1 s hoch',4*3.5,'s ->',round(weg/100+14,1),'s')
print('== Idee 14: zufällige Armfehler ±d in allen 6 Armen, Verzug NACH bester Anpassung (Verschieben, Drehen, Maßstab, Scherung)')
pts=[(r*np.cos(a),r*np.sin(a),0) for r in (0,90,180) for a in np.radians(range(0,360,45))][7:]
for d in (.1,.05,.02):
  rng=np.random.default_rng(1); res=[];tilt=[]   # gleiche Zufallssätze für jede Toleranz
  for _ in range(60):
    dl=rng.uniform(-d,d,6); dl=np.repeat(dl.reshape(3,2).mean(1),2)*0+(dl-np.repeat(dl.reshape(3,2).mean(1),2)) # Paarmittel wird beim Kalibrieren ausgeglichen
    F=[fehler(p,dL=dl) for p in pts]; X=np.array([[1,p[0],p[1]] for p in pts]); Y=np.array([f[0][:2] for f in F]); c=np.linalg.lstsq(X,Y,rcond=None)[0]
    res.append(np.hypot(*(Y-X@c).T).max()); tilt.append(np.ptp([f[1][:2] for f in F],axis=0).max())
  print(f'±{d}: Verzug max {max(res):.3f}, Mittel {np.mean(res):.3f} mm; Neigung ändert sich bis {max(tilt):.3f}°')
print('== Idee 7: freier Fall in 150 ms',round(.5*9.81*.15**2*1000),'mm (ohne Reibung, obere Grenze)')
g=lambda mm:mm*math.pi*1.75**2/4*1.24/1000
print('== Idee 2: PA 8x400 mm',round(g(3200),1),'g; PA+Tempo 8x750',round(g(6000),1),'g; Zeit',8*3.75,'min + 8 Wechsel',round(8*34.1/60,1))
print('== Idee 12: Maske 2581 Wechsel x 9,1 s',round(2581*9.1/3600,1),'h; je Nacht 8 h leise:',round(8-8*(43.5-2581*9.1/3600)/43.5,2),'h länger')
print('== Idee 5: 330 W x 6 h',.33*6,'kWh obere Grenze')
