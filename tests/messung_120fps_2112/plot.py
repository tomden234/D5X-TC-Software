import json, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
m=json.load(open("mess.json"))
fig,ax=plt.subplots(1,2,figsize=(16,7),dpi=130)
n=["vorher\n(ohne Grenze)","nachher\n(Grenze 120)","nachher\n60-Hz-Schirm"]; k=["vorher_ohne_grenze","nachher_120","nachher_60_schirm"]
b=ax[0].bar(n,[m[x]["fps_mittel"] for x in k],color=["#c0392b","#008334","#7f8c8d"])
for r,x in zip(b,k): ax[0].text(r.get_x()+r.get_width()/2,r.get_height()+4,f'{m[x]["fps_mittel"]:.0f} (min {m[x]["fps_min"]:.0f}, max {m[x]["fps_max"]:.0f})',ha="center",fontsize=12)
ax[0].axhline(120,ls="--",color="#008334"); ax[0].set_ylabel("Bilder/s (20 s Mittel)",fontsize=13)
ax[0].set_title("Gemessen: Twin-Seite, Chrome ohne Bildschirm-Takt",fontsize=15); ax[0].grid(axis="y",alpha=.3)
hz=[60,120,144,165,240]
ax[1].bar([str(h)+" Hz" for h in hz],[100]*5,color="#c0392b",alpha=.35,label="vorher: Zeichenarbeit (= Bildschirm-Hz)")
ax[1].bar([str(h)+" Hz" for h in hz],[100*min(h,120)/h for h in hz],color="#008334",label="nachher: min(Hz, 120)")
for i,h in enumerate(hz): ax[1].text(i,100*min(h,120)/h+2,f"{100*min(h,120)/h:.0f} %",ha="center",fontsize=13)
ax[1].set_ylabel("Zeichenarbeit je Sekunde [% von vorher]",fontsize=13); ax[1].set_title("Gerechnet: Ersparnis je Bildschirm (CPU+GPU fürs Zeichnen)",fontsize=15); ax[1].legend(fontsize=11); ax[1].set_ylim(0,115)
fig.suptitle("Twin 120-Bilder/s-Grenze – Cloud (SwiftShader, leichtes Modell). Toms Laptop RTX 4070, 100-W-Netzteil: nicht gemessen",fontsize=13)
fig.tight_layout(); fig.savefig("twin_120fps.png")
