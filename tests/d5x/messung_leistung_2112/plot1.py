import json, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
d=[json.loads(l) for l in open("mess_detail.jsonl")]
x=[r["dreiecke"]/1e6 for r in d]
fig,ax=plt.subplots(1,2,figsize=(16,7),dpi=130)
ax[0].plot(x,[(r["relief_ms"]+r["seg_ms"])/1000 for r in d],"o-",lw=3,color="#c0392b",label="vorher: Detailerkennung an (je Teil und Platzierung)")
ax[0].plot(x,[0]*len(x),"o-",lw=3,color="#008334",label="nachher: aus = 0 s, kein Thread")
ax[0].set_xlabel("Dreiecke je Teil [Mio.]",fontsize=14); ax[0].set_ylabel("Rechenzeit je Teil [s] (1 Kern)",fontsize=14)
ax[0].set_title("Rechenzeit Relief + Zweck-Segmentierung",fontsize=16); ax[0].grid(alpha=.3); ax[0].legend(fontsize=12)
ax[1].plot(x,[r["zusatz_mb"] for r in d],"o-",lw=3,color="#c0392b",label="vorher: Zusatzspeicher je Teil")
ax[1].plot(x,[8*r["zusatz_mb"] for r in d],"s--",lw=2,color="#e67e22",label="vorher: 8 Teile gleichzeitig (8-Farben-Datei)")
ax[1].plot(x,[0]*len(x),"o-",lw=3,color="#008334",label="nachher: 0 MB")
ax[1].set_xlabel("Dreiecke je Teil [Mio.]",fontsize=14); ax[1].set_ylabel("Zusatzspeicher [MB]",fontsize=14)
ax[1].set_title("Speicher während der Erkennung",fontsize=16); ax[1].grid(alpha=.3); ax[1].legend(fontsize=12)
fig.suptitle("Detailerkennung vorher (an) / nachher (aus) – Cloud-Messung, synthetische Kugeln, 4 Kerne (nicht Toms Laptop, 100-W-Netzteil)",fontsize=14)
fig.tight_layout(); fig.savefig("bilder/1_detailerkennung_last.png")
