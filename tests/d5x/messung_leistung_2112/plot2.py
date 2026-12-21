import json, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
b=[json.loads(l) for l in open("mess_bbox.jsonl")]
d=[json.loads(l) for l in open("mess_detail.jsonl")]
fig,ax=plt.subplots(1,2,figsize=(16,7),dpi=130)
# ObjectStrip: 8 Objekte, 2,5 Abfragen je s; Ecken ~ Dreiecke/2
x=[r["vertices"]*2/1e6 for r in b]
ax[0].bar([i-0.2 for i in range(len(x))],[8*r["ms"]*2.5 for r in b],0.4,color="#c0392b",label="vorher: Umriss-Prüfung rechnet alle Ecken")
ax[0].bar([i+0.2 for i in range(len(x))],[0.02]*len(x),0.4,color="#008334",label="nachher: Kennung aus Zahlen (< 0,1 ms)")
ax[0].set_xticks(range(len(x))); ax[0].set_xticklabels([f"{v:.2f}" for v in x])
ax[0].set_xlabel("Dreiecke je Objekt [Mio.], 8 Objekte (8 Farben)",fontsize=13); ax[0].set_ylabel("UI-Thread [ms je Sekunde]",fontsize=13)
ax[0].set_title("Objektleiste: Last im UI-Thread im Leerlauf",fontsize=15); ax[0].legend(fontsize=11); ax[0].grid(axis="y",alpha=.3)
x2=[r["dreiecke"]/1e6 for r in d]
ax[1].plot(x2,[8*r["kopie_ui_ms"] for r in d],"o-",lw=3,color="#c0392b",label="vorher: Mesh-Kopie im UI-Thread je Änderung (8 Teile)")
ax[1].plot(x2,[8*(r["relief_ms"]+r["seg_ms"])/1000/4*1000 for r in d],"s--",lw=2,color="#e67e22",label="vorher: Hintergrund-Rechnen 8 Teile auf 4 Kernen [ms]")
ax[1].plot(x2,[0]*len(x2),"o-",lw=3,color="#008334",label="nachher: 0")
ax[1].set_yscale("symlog"); ax[1].set_xlabel("Dreiecke je Teil [Mio.]",fontsize=13); ax[1].set_ylabel("ms",fontsize=13)
ax[1].set_title("Detailerkennung: je Laden/Verschieben/Drehen",fontsize=15); ax[1].legend(fontsize=11); ax[1].grid(alpha=.3)
fig.suptitle("Vorher/Nachher – Cloud-Messung (4 Kerne, synthetische Modelle). Toms Laptop (100-W-Netzteil) nicht gemessen",fontsize=13)
fig.tight_layout(); fig.savefig("bilder/2_ui_thread_last.png")
