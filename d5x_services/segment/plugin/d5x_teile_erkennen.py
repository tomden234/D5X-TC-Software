# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy"]
#
# [tool.orcaslicer.plugin]
# name = "D5X Teile erkennen"
# description = "KI-Teileerkennung fuer den D5X-TC: Klick aufs Teil oder Teile vorschlagen, benennen, Werkzeug T0-T7 zuweisen und als Farbbemalung uebernehmen (lokal, ohne Cloud)."
# author = "D5X-TC (Hendrik Schuster, Tom Denner)"
# version = "0.1.0"
# ///
# D5X: AP5 KI-Teileerkennung - OrcaSlicer 2.5 script plugin (entry file).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Plugin window "D5X Teile erkennen".

Ships as a plugin folder: this entry file plus ``d5x_segment-<version>-py3-none-any.whl`` next to
it (OrcaSlicer extracts the wheel and puts it on sys.path). The heavy work runs in a child
process (``python -m d5x_segment serve``, interface I2 over 127.0.0.1) so that a slow or crashing
model never blocks or kills the slicer. Writing the colours needs the D5X build of the slicer
(``orca.host.d5x.apply_segment_labels``, C++ hook); without it the window explains that and can
only show the result.

Settings (G10) are this capability's config in Plugins -> Config: quality fast|normal|high,
device auto|cpu|cuda, backend auto|cgal_sdf|geosam2, max_parts, prepare_on_open.
"""
import json
import os
import sys
import threading

import orca

try:
    import numpy as np
    from d5x_segment import plugin_logic as pl
    from d5x_segment import setup_env
    _IMPORT_ERROR = None
except Exception as exc:  # pragma: no cover - shown in the window
    np = None
    pl = None
    setup_env = None
    _IMPORT_ERROR = f"{type(exc).__name__}: {exc}"


def _host_d5x():
    d5x = getattr(orca.host, "d5x", None)
    if d5x is None:
        return None
    try:
        return d5x if int(d5x.api_version()) >= 1 else None
    except Exception:
        return None


def _filament_colours():
    try:
        raw = orca.host.preset_bundle().full_config_value("filament_colour") or ""
        cols = [c.strip().strip('"') for c in str(raw).split(";") if c.strip()]
    except Exception:
        cols = []
    default = ["#D2B563", "#BA8246", "#A1AAB4", "#181818", "#C0392B", "#2E86C1", "#27AE60", "#F1C40F"]
    return (cols + default[len(cols):])[:8]


PAGE = r"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8">
<style>
:root{--bg:var(--orca-bg,#fbf8f3);--fg:var(--orca-fg,#2a241d);--muted:var(--orca-muted,#7a6f63);
--border:var(--orca-border,#e2d8cb);--accent:var(--orca-accent,#ba8246);--accent-fg:var(--orca-accent-fg,#fff);
--ui:var(--orca-font,'Source Sans 3',system-ui,'Segoe UI',sans-serif)}
*{box-sizing:border-box}body{margin:0;height:100vh;display:flex;flex-direction:column;background:var(--bg);color:var(--fg);font:13px/1.4 var(--ui)}
header{display:flex;gap:8px;align-items:center;padding:8px 12px;border-bottom:1px solid var(--border);flex-wrap:wrap}
header h1{font-size:15px;margin:0 8px 0 0}select,input{font:inherit;color:var(--fg);background:var(--bg);border:1px solid var(--border);border-radius:6px;padding:3px 6px}
button{font:inherit;padding:4px 12px;border-radius:6px;cursor:pointer;background:var(--accent);color:var(--accent-fg);border:1px solid var(--accent)}
button.sec{background:transparent;color:var(--fg);border-color:var(--border)}button:disabled{opacity:.5;cursor:default}
main{flex:1;display:flex;min-height:0}#view{flex:1;position:relative;min-width:0}canvas{width:100%;height:100%;display:block;cursor:crosshair}
#hint{position:absolute;left:10px;bottom:8px;color:var(--muted);font-size:12px;pointer-events:none}
aside{width:330px;border-left:1px solid var(--border);display:flex;flex-direction:column}
#parts{flex:1;overflow:auto;padding:8px}.part{display:flex;gap:6px;align-items:center;padding:4px;border-radius:6px}
.part.sel{background:var(--border)}.sw{width:14px;height:14px;border-radius:3px;border:1px solid var(--border);flex:none}
.part input{flex:1;min-width:0}.part select{width:64px}.x{padding:2px 7px}
#foot{border-top:1px solid var(--border);padding:8px;display:flex;flex-direction:column;gap:6px}
#status{color:var(--muted);font-size:12px;white-space:pre-wrap;max-height:90px;overflow:auto}
.row{display:flex;gap:6px;flex-wrap:wrap}.badge{border:1px solid var(--border);border-radius:999px;padding:1px 8px;font-size:11px;color:var(--muted)}
progress{width:100%}
</style></head><body>
<header><h1>Teile erkennen</h1>
<select id="obj"></select>
<button id="auto">Teile vorschlagen</button>
<span class="badge" id="ki">KI: …</span><span class="badge" id="q"></span>
<button class="sec" id="setup" style="display:none">KI einrichten</button>
<span style="flex:1"></span><button class="sec" onclick="orca.close()">Schließen</button></header>
<main><div id="view"><canvas id="cv"></canvas>
<div id="hint">Klick = neues Teil · Umschalt+Klick = zum letzten Teil hinzufügen · Alt+Klick = aus dem letzten Teil entfernen · Ziehen = drehen · Rad = zoomen</div></div>
<aside><div id="parts"></div><div id="foot">
<div class="row"><button class="sec" id="tools">Werkzeuge automatisch</button><button class="sec" id="clear">Alle Teile löschen</button></div>
<button id="apply">Übernehmen (Bemalung)</button>
<progress id="prog" max="1" value="0" style="display:none"></progress>
<div id="status"></div></div></aside></main>
<script>
'use strict';
const $=id=>document.getElementById(id);
const S={mesh:null,parts:[],assign:null,colors:[],sel:0,busy:false};
const cv=$('cv');const gl=cv.getContext('webgl',{antialias:true,preserveDrawingBuffer:false});
function status(t){$('status').textContent=t}
function b64f32(s){const b=atob(s);const u=new Uint8Array(b.length);for(let i=0;i<b.length;i++)u[i]=b.charCodeAt(i);return new Float32Array(u.buffer)}
function b64i32(s){const b=atob(s);const u=new Uint8Array(b.length);for(let i=0;i<b.length;i++)u[i]=b.charCodeAt(i);return new Int32Array(u.buffer)}
function hex(c){c=(c||'#999999').replace('#','');return [parseInt(c.substr(0,2),16)/255,parseInt(c.substr(2,2),16)/255,parseInt(c.substr(4,2),16)/255]}
function partColor(p){if(p.tool!==null&&p.tool!==undefined)return hex(S.colors[p.tool]);const h=(p.id*137.5)%360/360;const f=(n)=>{const k=(n+h*12)%12;return .55-.25*Math.max(-1,Math.min(k-3,9-k,1))};return [f(0),f(8),f(4)]}
// ---------------------------------------------------------------- WebGL
const VS='attribute vec3 p;attribute vec3 c;attribute vec3 n;uniform mat4 m;varying vec3 vc;varying float l;void main(){gl_Position=m*vec4(p,1.);vc=c;l=.35+.65*abs(dot(normalize(n),normalize(vec3(.3,-.5,.8))));}';
const FS='precision mediump float;varying vec3 vc;varying float l;uniform float pick;void main(){gl_FragColor=vec4(pick>.5?vc:vc*l,1.);}';
function sh(t,s){const o=gl.createShader(t);gl.shaderSource(o,s);gl.compileShader(o);return o}
const prog=gl.createProgram();gl.attachShader(prog,sh(gl.VERTEX_SHADER,VS));gl.attachShader(prog,sh(gl.FRAGMENT_SHADER,FS));gl.linkProgram(prog);gl.useProgram(prog);
const loc={p:gl.getAttribLocation(prog,'p'),c:gl.getAttribLocation(prog,'c'),n:gl.getAttribLocation(prog,'n'),m:gl.getUniformLocation(prog,'m'),pick:gl.getUniformLocation(prog,'pick')};
const buf={p:gl.createBuffer(),c:gl.createBuffer(),n:gl.createBuffer(),id:gl.createBuffer()};
const cam={yaw:-0.6,pitch:0.45,dist:3,ctr:[0,0,0],r:1};
function setMesh(V,F){const m=F.length/3;const P=new Float32Array(m*9),N=new Float32Array(m*9),I=new Float32Array(m*9);
 let lo=[1e9,1e9,1e9],hi=[-1e9,-1e9,-1e9];for(let i=0;i<V.length;i+=3)for(let k=0;k<3;k++){lo[k]=Math.min(lo[k],V[i+k]);hi[k]=Math.max(hi[k],V[i+k])}
 for(let f=0;f<m;f++){const a=F[3*f]*3,b=F[3*f+1]*3,c=F[3*f+2]*3;const ux=V[b]-V[a],uy=V[b+1]-V[a+1],uz=V[b+2]-V[a+2],vx=V[c]-V[a],vy=V[c+1]-V[a+1],vz=V[c+2]-V[a+2];
  const nx=uy*vz-uz*vy,ny=uz*vx-ux*vz,nz=ux*vy-uy*vx;const id=f+1;const r=(id&255)/255,g=((id>>8)&255)/255,bb=((id>>16)&255)/255;
  [a,b,c].forEach((v,j)=>{const o=f*9+j*3;P[o]=V[v];P[o+1]=V[v+1];P[o+2]=V[v+2];N[o]=nx;N[o+1]=ny;N[o+2]=nz;I[o]=r;I[o+1]=g;I[o+2]=bb})}
 S.mesh={V,F,m,P};cam.ctr=[(lo[0]+hi[0])/2,(lo[1]+hi[1])/2,(lo[2]+hi[2])/2];cam.r=Math.hypot(hi[0]-lo[0],hi[1]-lo[1],hi[2]-lo[2])/2||1;cam.dist=cam.r*2.8;
 gl.bindBuffer(gl.ARRAY_BUFFER,buf.p);gl.bufferData(gl.ARRAY_BUFFER,P,gl.STATIC_DRAW);gl.bindBuffer(gl.ARRAY_BUFFER,buf.n);gl.bufferData(gl.ARRAY_BUFFER,N,gl.STATIC_DRAW);
 gl.bindBuffer(gl.ARRAY_BUFFER,buf.id);gl.bufferData(gl.ARRAY_BUFFER,I,gl.STATIC_DRAW);S.assign=new Int32Array(m);recolor()}
function recolor(){if(!S.mesh)return;const m=S.mesh.m;const C=new Float32Array(m*9);const byId={};S.parts.forEach(p=>byId[p.id]=partColor(p));
 for(let f=0;f<m;f++){const pid=S.assign[f];let c=pid?byId[pid]:null;if(!c)c=[.78,.76,.72];if(pid&&pid===S.sel)c=c.map(x=>Math.min(1,x*1.25+.08));for(let j=0;j<3;j++){C[f*9+j*3]=c[0];C[f*9+j*3+1]=c[1];C[f*9+j*3+2]=c[2]}}
 gl.bindBuffer(gl.ARRAY_BUFFER,buf.c);gl.bufferData(gl.ARRAY_BUFFER,C,gl.DYNAMIC_DRAW);draw()}
function mat(){const w=cv.clientWidth||1,h=cv.clientHeight||1;const f=1/Math.tan(0.35),near=cam.dist/100,far=cam.dist*10;
 const ey=[cam.ctr[0]+cam.dist*Math.cos(cam.pitch)*Math.cos(cam.yaw),cam.ctr[1]+cam.dist*Math.cos(cam.pitch)*Math.sin(cam.yaw),cam.ctr[2]+cam.dist*Math.sin(cam.pitch)];
 let z=[ey[0]-cam.ctr[0],ey[1]-cam.ctr[1],ey[2]-cam.ctr[2]];let l=Math.hypot(...z);z=z.map(v=>v/l);let x=[-z[1],z[0],0];l=Math.hypot(...x)||1;x=x.map(v=>v/l);const y=[z[1]*x[2]-z[2]*x[1],z[2]*x[0]-z[0]*x[2],z[0]*x[1]-z[1]*x[0]];
 const V=[x[0],y[0],z[0],0,x[1],y[1],z[1],0,x[2],y[2],z[2],0,-(x[0]*ey[0]+x[1]*ey[1]+x[2]*ey[2]),-(y[0]*ey[0]+y[1]*ey[1]+y[2]*ey[2]),-(z[0]*ey[0]+z[1]*ey[1]+z[2]*ey[2]),1];
 const P=[f*h/w,0,0,0,0,f,0,0,0,0,(far+near)/(near-far),-1,0,0,2*far*near/(near-far),0];const M=new Float32Array(16);
 for(let i=0;i<4;i++)for(let j=0;j<4;j++){let s=0;for(let k=0;k<4;k++)s+=P[k*4+j]*V[i*4+k];M[i*4+j]=s}return {M,ey}}
function bind(a,b){gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.enableVertexAttribArray(a);gl.vertexAttribPointer(a,3,gl.FLOAT,false,0,0)}
function draw(pickMode){const w=cv.clientWidth*devicePixelRatio,h=cv.clientHeight*devicePixelRatio;if(cv.width!==w||cv.height!==h){cv.width=w;cv.height=h}
 gl.viewport(0,0,cv.width,cv.height);const bg=pickMode?[0,0,0]:hex(getComputedStyle(document.body).getPropertyValue('--bg').trim()||'#fbf8f3');
 gl.clearColor(bg[0],bg[1],bg[2],1);gl.enable(gl.DEPTH_TEST);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);if(!S.mesh)return;
 gl.uniformMatrix4fv(loc.m,false,mat().M);gl.uniform1f(loc.pick,pickMode?1:0);bind(loc.p,buf.p);bind(loc.n,buf.n);bind(loc.c,pickMode?buf.id:buf.c);gl.drawArrays(gl.TRIANGLES,0,S.mesh.m*3)}
function pick(cx,cy){if(!S.mesh)return -1;gl.disable(gl.BLEND);draw(true);const px=new Uint8Array(4);gl.readPixels(Math.round(cx*devicePixelRatio),Math.round(cv.height-cy*devicePixelRatio),1,1,gl.RGBA,gl.UNSIGNED_BYTE,px);draw();return (px[0]|(px[1]<<8)|(px[2]<<16))-1}
let drag=null;cv.addEventListener('mousedown',e=>{drag={x:e.offsetX,y:e.offsetY,moved:false,b:e.button}});
window.addEventListener('mouseup',e=>{if(drag&&!drag.moved&&drag.b===0&&e.target===cv){const f=pick(e.offsetX,e.offsetY);if(f>=0)click(f,e)}drag=null});
cv.addEventListener('mousemove',e=>{if(!drag)return;const dx=e.offsetX-drag.x,dy=e.offsetY-drag.y;if(Math.abs(dx)+Math.abs(dy)>3)drag.moved=true;if(!drag.moved)return;
 cam.yaw-=dx*0.01;cam.pitch=Math.max(-1.5,Math.min(1.5,cam.pitch+dy*0.01));drag.x=e.offsetX;drag.y=e.offsetY;draw()});
cv.addEventListener('wheel',e=>{e.preventDefault();cam.dist*=Math.exp(e.deltaY*0.001);draw()},{passive:false});window.addEventListener('resize',()=>draw());
function click(f,e){if(S.busy){status('Bitte warten …');return}const F=S.mesh.F,V=S.mesh.V;const pt=[0,1,2].map(k=>(V[F[3*f]*3+k]+V[F[3*f+1]*3+k]+V[F[3*f+2]*3+k])/3);
 const kind=e.shiftKey?'add':(e.altKey?'remove':'new');busy(true,'Erkenne Teil …');orca.postMessage({command:'click',face:f,point:pt,kind})}
// ---------------------------------------------------------------- part list
function renderParts(){const html=S.parts.map(p=>'<div class="part'+(p.id===S.sel?' sel':'')+'" data-id="'+p.id+'"><span class="sw" style="background:rgb('+partColor(p).map(v=>Math.round(v*255)).join(',')+')"></span>'+
 '<input value="'+p.name.replace(/"/g,'&quot;')+'" data-act="name" title="Name ('+p.name_source+')"><select data-act="tool"><option value="">–</option>'+[0,1,2,3,4,5,6,7].map(t=>'<option value="'+t+'"'+(p.tool===t?' selected':'')+'>T'+t+'</option>').join('')+
 '</select><button class="sec x" data-act="del" title="Teil löschen">×</button></div>').join('')||'<p style="color:var(--muted)">Noch keine Teile. Klicke auf das Modell oder „Teile vorschlagen“.</p>';$('parts').innerHTML=html}
$('parts').addEventListener('click',e=>{const row=e.target.closest('.part');if(!row)return;const id=+row.dataset.id;if(e.target.dataset.act==='del'){orca.postMessage({command:'remove',id});return}S.sel=id;renderParts();recolor()});
$('parts').addEventListener('change',e=>{const row=e.target.closest('.part');if(!row)return;const id=+row.dataset.id;
 if(e.target.dataset.act==='name')orca.postMessage({command:'rename',id,name:e.target.value});
 if(e.target.dataset.act==='tool')orca.postMessage({command:'tool',id,tool:e.target.value===''?null:+e.target.value})});
function busy(b,t){S.busy=b;['auto','apply','tools','clear'].forEach(i=>$(i).disabled=b);$('prog').style.display=b?'block':'none';if(b)$('prog').removeAttribute('value');if(t)status(t)}
$('auto').onclick=()=>{busy(true,'Schlage Teile vor …');orca.postMessage({command:'auto'})};
$('apply').onclick=()=>orca.postMessage({command:'apply'});$('tools').onclick=()=>orca.postMessage({command:'auto_tools'});
$('clear').onclick=()=>orca.postMessage({command:'clear'});$('setup').onclick=()=>{busy(true,'Richte KI ein …');orca.postMessage({command:'setup'})};
$('obj').onchange=()=>{const [o,v]=$('obj').value.split(':').map(Number);busy(true,'Lade Modell …');orca.postMessage({command:'load',object:o,volume:v})};
// ---------------------------------------------------------------- messages
orca.onMessage(msg=>{if(!msg||!msg.command)return;
 if(msg.command==='init'){S.colors=msg.colors;$('obj').innerHTML=msg.objects.map(o=>'<option value="'+o.object+':'+o.volume+'">'+o.label+'</option>').join('');if(msg.selected)$('obj').value=msg.selected;
  $('q').textContent='Qualität: '+msg.config.quality;status(msg.message||'');if(msg.objects.length)$('obj').onchange();}
 else if(msg.command==='mesh'){setMesh(b64f32(msg.vertices),b64i32(msg.faces));S.parts=[];renderParts();busy(false,msg.message||'')}
 else if(msg.command==='parts'){S.parts=msg.parts;if(msg.assign)S.assign=b64i32(msg.assign);if(msg.selected)S.sel=msg.selected;renderParts();recolor();busy(false,msg.message||'')}
 else if(msg.command==='ki'){$('ki').textContent='KI: '+msg.text;$('setup').style.display=msg.can_setup?'inline-block':'none'}
 else if(msg.command==='progress'){$('prog').style.display='block';if(msg.fraction>=0)$('prog').value=msg.fraction;status(msg.text)}
 else if(msg.command==='done'){busy(false,msg.message||'')}
 else if(msg.command==='error'){busy(false,'⚠ '+msg.message)}});
renderParts();orca.postMessage({command:'ready'});
</script></body></html>"""


class TeileErkennen(orca.script.ScriptPluginCapabilityBase):
    win = None
    service = None

    def get_name(self):
        return "D5X Teile erkennen"

    def get_default_config(self):
        return dict(pl.DEFAULT_CONFIG) if pl else {}

    # ------------------------------------------------------------------ lifecycle
    def execute(self):
        if self.win is not None and self.win.is_open():
            self.win.close()
        self.state = {"object": None, "volume": None, "mesh": None, "parts": None, "last": None,
                      "clicks": []}
        self.win = orca.host.ui.create_window(title="D5X – Teile erkennen", html=PAGE, width=1180, height=760,
                                              on_message=self.on_message, on_close=self.on_close)
        return orca.ExecutionResult.success("Teile erkennen geöffnet")

    def on_close(self):
        svc, self.service = self.service, None
        if svc is not None:
            threading.Thread(target=svc.stop, daemon=True).start()

    def cfg(self):
        try:
            stored = self.get_config()
        except Exception:
            stored = "{}"
        return pl.effective_config(stored)

    def post(self, **msg):
        if self.win is not None:
            self.win.post(msg)

    def worker(self, fn, *args):
        def run():
            try:
                fn(*args)
            except Exception as exc:  # report every failure to the page
                self.post(command="error", message=f"{type(exc).__name__}: {exc}")
        threading.Thread(target=run, daemon=True).start()

    # ------------------------------------------------------------------ page messages (UI thread)
    def on_message(self, msg):
        msg = msg or {}
        cmd = msg.get("command")
        if pl is None:
            self.post(command="error", message="d5x_segment fehlt: " + str(_IMPORT_ERROR))
            return
        try:
            if cmd == "ready":
                self.send_init()
            elif cmd == "load":
                self.load_volume(int(msg["object"]), int(msg["volume"]))
            elif cmd == "auto":
                self.worker(self.run_segment, "auto", None, "new")
            elif cmd == "click":
                click = {"face": int(msg["face"]), "point": msg.get("point"), "positive": msg.get("kind") != "remove"}
                self.worker(self.run_segment, "click", click, msg.get("kind", "new"))
            elif cmd == "rename":
                self.state["parts"].rename(int(msg["id"]), msg.get("name", ""))
                self.send_parts()
            elif cmd == "tool":
                self.state["parts"].set_tool(int(msg["id"]), msg.get("tool"))
                self.send_parts()
            elif cmd == "remove":
                self.state["parts"].remove(int(msg["id"]))
                self.send_parts(with_assign=True)
            elif cmd == "clear":
                self.state["parts"] = pl.PartList(self.state["parts"].face_count)
                self.send_parts(with_assign=True)
            elif cmd == "auto_tools":
                self.state["parts"].auto_tools()
                self.send_parts()
            elif cmd == "apply":
                self.apply_paint()
            elif cmd == "setup":
                self.worker(self.run_setup)
        except pl.PluginError as exc:
            self.post(command="error", message=str(exc))
        except Exception as exc:
            self.post(command="error", message=f"{type(exc).__name__}: {exc}")

    # ------------------------------------------------------------------ steps
    def send_init(self):
        model = orca.host.model()
        objects = []
        for oi in range(model.object_count()):
            obj = model.object(oi)
            for vi in range(obj.volume_count()):
                vol = obj.volume(vi)
                if vol.is_model_part():
                    label = obj.name if obj.volume_count() == 1 else f"{obj.name} / {vol.name}"
                    objects.append({"object": oi, "volume": vi, "label": f"{label} ({vol.facets_count()} Dreiecke)"})
        selected = None
        d5x = _host_d5x()
        if d5x is not None:
            try:
                sel = d5x.selected_object()
                if sel:
                    vi = sel["volume_index"] if sel["volume_index"] >= 0 else next(
                        (o["volume"] for o in objects if o["object"] == sel["object_index"]), 0)
                    selected = f'{sel["object_index"]}:{vi}'
            except Exception:
                selected = None
        message = "" if objects else "Keine Objekte auf der Platte."
        if d5x is None:
            message += ("\nHinweis: Dieses Programm ist kein D5X-Build (orca.host.d5x fehlt). "
                        "Erkennen geht, „Übernehmen“ in die Bemalung erst mit dem D5X-Build.")
        self.post(command="init", objects=objects, selected=selected, colors=_filament_colours(),
                  config=self.cfg(), message=message.strip())
        self.worker(self.refresh_ki)

    def refresh_ki(self):
        svc = self.ensure_service()
        info = svc.backends()["backends"]
        gs = info.get("geosam2", {})
        if gs.get("available"):
            text = "GeoSAM2 bereit (" + ("CUDA" if "cuda" in gs.get("devices", []) else "CPU") + "), Rückfall CGAL-SDF"
            can = False
        else:
            text = "nur CGAL-SDF (GeoSAM2 nicht eingerichtet)"
            can = True
        self.post(command="ki", text=text, can_setup=can)

    _svc_lock = threading.Lock()

    def ensure_service(self):
        with self._svc_lock:   # page messages run worker threads in parallel
            if self.service is None:
                env_dir = str(setup_env.env_dir()) if setup_env.env_dir().exists() else None
                paths = [p for p in sys.path if p and os.path.isdir(p)]
                self.service = pl.ServiceProcess(setup_env.python_executable(), paths, env_dir=env_dir)
            return self.service.start()

    def load_volume(self, oi, vi):
        vol = orca.host.model().object(oi).volume(vi)
        mesh = vol.mesh()
        V = np.asarray(mesh.vertices(), dtype=np.float32).copy()
        F = np.asarray(mesh.triangles(), dtype=np.int32).copy()
        self.state.update(object=oi, volume=vi, mesh=(V, F), parts=pl.PartList(len(F)), clicks=[], last=None)
        enc = pl.encode_mesh(V, F)
        self.post(command="mesh", vertices=enc["vertices"]["data_b64"], faces=enc["faces"]["data_b64"],
                  message=f"{len(F)} Dreiecke geladen.")
        if self.cfg()["prepare_on_open"]:
            self.worker(self.prepare)

    def prepare(self):
        svc = self.ensure_service()
        V, F = self.state["mesh"]
        req = pl.build_request(pl.encode_mesh(V, F), "auto", self.cfg())
        self.post(command="progress", text="Bereite KI-Ansichten vor (CPU: ca. 2 min, einmal pro Modell) …", fraction=-1)
        res = svc.prepare(req)
        if res.get("status") == "ok":
            self.post(command="done", message=f"Bereit ({res.get('backend')}, {res['timing_s']['total']:.0f} s Vorbereitung).")
        else:
            self.post(command="done", message="Vorbereitung: " + res.get("error", {}).get("message", "?"))

    def run_segment(self, mode, click, kind):
        st = self.state
        if st["mesh"] is None:
            raise pl.PluginError("Kein Modell geladen")
        cfg = self.cfg()
        if mode == "click":
            if kind == "new" or st["last"] is None:
                st["clicks"] = [click]
            else:
                st["clicks"] = st["clicks"] + [click]
        svc = self.ensure_service()
        V, F = st["mesh"]
        req = pl.build_request(pl.encode_mesh(V, F), mode, cfg, clicks=st["clicks"] if mode == "click" else None)
        res = svc.segment(req)
        parts = st["parts"]
        if mode == "auto":
            parts.set_suggestions(res)
            st["last"] = None
            sel = None
        else:
            if kind != "new" and st["last"] is not None and st["last"] in parts.parts:
                parts.remove(st["last"])
            part = parts.add_click_result(res)
            st["last"] = part.id if part else None
            sel = st["last"]
        t = res.get("timing_s", {}).get("total", 0)
        warn = "\n".join(res.get("warnings", []))
        self.send_parts(with_assign=True, selected=sel,
                        message=f"{res.get('backend')} ({res.get('device')}), {t:.1f} s" + ("\n" + warn if warn else ""))

    def send_parts(self, with_assign=False, selected=None, message=""):
        parts = self.state["parts"]
        msg = {"command": "parts", "parts": parts.summary(), "message": message}
        if with_assign:
            msg["assign"] = pl.encode_int32(parts.assign)
        if selected:
            msg["selected"] = selected
        self.post(**msg)

    def apply_paint(self):
        st = self.state
        parts = st["parts"]
        if parts is None or not parts.parts:
            raise pl.PluginError("Keine Teile vorhanden")
        if not parts.used_tools():
            raise pl.PluginError("Kein Teil hat ein Werkzeug (T0–T7). „Werkzeuge automatisch“ oder je Teil wählen.")
        d5x = _host_d5x()
        if d5x is None:
            raise pl.PluginError("Übernehmen braucht den D5X-Build des Slicers (orca.host.d5x fehlt).")
        states = parts.facet_states()
        res = d5x.apply_segment_labels(st["object"], st["volume"], states.tolist(), False, "D5X: Teile erkennen")
        self.save_names()
        self.post(command="done", message=f"Bemalung übernommen: {res['painted']} Dreiecke, Werkzeuge "
                                          + ", ".join(f"T{t}" for t in parts.used_tools()))

    def save_names(self):
        """Keep the part names next to the project until the I4 3MF hook exists (see ERGEBNIS.md)."""
        st = self.state
        try:
            storage = orca.host.plugin.storage()
            project = orca.host.plater().project_path() or "<unsaved>"
            obj = orca.host.model().object(st["object"])
            vol = obj.volume(st["volume"])
            V, F = st["mesh"]
            entry = st["parts"].i4_entry(st["object"], obj.name, st["volume"], vol.name, pl.mesh_sha1(V, F))
            path = pl.sidecar_path(storage, project, obj.name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(entry, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    def run_setup(self):
        variant = "cuda" if self.cfg()["device"] == "cuda" else "cpu"
        setup_env.run_setup(variant, lambda text, frac: self.post(command="progress", text=text, fraction=frac))
        if self.service is not None:
            self.service.stop()
            self.service = None
        self.refresh_ki()
        self.post(command="done", message="KI eingerichtet.")


@orca.plugin
class D5XTeileErkennenPlugin(orca.base):
    def register_capabilities(self):
        orca.register_capability(TeileErkennen)
