"""Leitungslaengen aus der CAD-Geometrie v23: Weg ueber feste Punkte, 10 % Zuschlag + 0,25 m im Schrank"""
D=(225,380,1145); S=(205,442,906); U=(-130,442,300)   # Durchfuehrung oben, Schrank oben, Schrank unten
def weg(*p): return sum(sum(abs(a-b) for a,b in zip(p[i],p[i+1])) for i in range(len(p)-1))/1000
def L(p,oben=True,extra=0.0):
    w=weg(p,(p[0],p[1],1200),(225,p[1],1200),D,(225,400,1145),(225,400,916),S) if oben else weg(p,(p[0],p[1],-15),(-130,p[1],-15),(-130,372,-15),(-130,372,247),(-130,442,247),U)
    return round((w*1.1+0.25+extra)*10+0.4999)/10
P=dict(Motor_A=((-177,-143,1200),1),Motor_B=((177,-143,1200),1),Motor_C=((16,210,1200),1),End_A=((-290,-162,1157),1),End_B=((290,-162,1157),1),End_C=((-20,312,1157),1),K1=((147,297,1190),1),K4=((-250,-340,635),1),K2=((255,-250,190),1),K3=((-75,316,10),0),
 Bett=((60,45,-12),0),Panda=((70,340,20),0),Station=((-100,-226,0),0),Schranke=((-198,-150,-60),0),Tuer_u=((250,-367,535),1),Tuer_o=((250,-367,1180),1),Dock=((225,-329,580),1),Kammer_o=((-120,327,1072),1),Kammer_u=((-196,262,25),0),LD=((210,-343,535),1),LR_L=((-268,121,560),1),LR_R=((268,121,560),1),LDecke=((-70,-8,1180),1),CPAP=((-240,146,1205),1),Lichtsch=((-198,-150,-60),0))
if __name__=="__main__":
    import math
    for k,(p,o) in P.items(): print(k,L(p,bool(o)))
    kopf=weg((276,313,1247),(235,365,1247),(235,365,1145))+math.dist((235,365,1145),(150,90,1165))/1000+math.dist((150,90,1165),(-148,-148,200))/1000
    print("Link: Box-Dach bis Kopf unten", round(kopf,2))
