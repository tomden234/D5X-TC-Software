# New "Druckerzentrale" in D5XSlicer (Tom, 2026-12-05)

Tom's words: the slicer still shows the old hub; build the new one; "an der Seite auch einen Slot mit Kalibrieren
einrichten, wo ich dann alle Kameras kalibrieren kann, alle Tool-Changer-Slots".

## Design
`C:\Users\tomde\Nextcloud\Projektarbeit\Software\Druckerzentrale-Mockup\index.html` (single built file) and the
screenshots in `...\final\`. Tom's choice: Kameras V2 (all three equal size, K1 as crop), Werkzeuge V3,
Bewegung V3, Konsole V2, everything else V1. The mockup index.html already opens with this choice.
Sections in the left rail: Übersicht, Kameras, Druckstatus, Werkzeuge & Filament, Temperaturen, Bewegung,
Konsole, Verlauf, **Kalibrieren** (new), Einstellungen.
The hub lives INSIDE the slicer's existing "Druckerzentrale" tab: no own top bar, logo or Slicen button.
German UI, simple wording. Light and dark (the slicer tells which). Adapts to window sizes from 1100x700
to 1920x1080 without anything cut off. No fake data: unknown values show "–", missing features say why.
Never name a value as measured when it is simulated; show a small "Simulation" badge when connected to the
phantom (server/info or webcams tell; see twin).

## Pieces and owners
* A (C++): `C:\dev\D5XSlicer`, branch ui-hub. Hub tab = wxWebView + bridge.
* B (page): `C:\dev\wt\hub-web`, branch ui-hub-web. Only files under `resources/d5x/web/hub/`.
* C (twin/phantom): `C:\dev\wt\twin-hub`, branch hub (from v15-kameras). Python only.
Everyone commits on their own branch, nobody pushes or merges. Commit trailer:
`Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`

## Bridge protocol (page <-> slicer)
Page -> slicer: `window.wx.postMessage(JSON.stringify({d5x:"hub", cmd, ...}))`
Slicer -> page: `window.d5xHub.receive(msgObject)`
(Pattern: resources/d5x/web/toolheads.html + src/d5x/toolheads/gui/.)

Commands:
* `ready` (page repeats every 500 ms until the first `hello`)
* `request` {id:int, method:"GET"|"POST"|"DELETE", path:"/server/...", body?:object, timeoutMs?:int}
  -> `{type:"response", id, ok:bool, status:int, body: parsed JSON or string, error?:string}`
  Allowed path prefixes: /server/ /printer/ /d5x/ /phantom/ and GET /machine/system_info. Always the selected
  printer, never another host.
* `connect` {printer?:id}, `disconnect`, `select_printer` {id}
* `open` {what:"anteach"|"service"|"print_plate"|"print_file"|"toolheads_tab"|"device_tab"|"preferences", tool?:int}
* `set_option` {key, value}  (stored in app_config as d5x_hub_<key>; returned in hello.options)

Messages:
* `{type:"hello", dark:bool, base:"http://host:port", printers:[{id,name,address}], selected:id, options:{}}`
  (sent again when any of these change)
* `{type:"state", connected:bool, link:"text", klippy:"ready"|..., base, name, status:{ merged raw Moonraker
  printer objects }, webcams:[{name, stream_url (absolute), snapshot_url (absolute)}], twin, station,
  tools:[{index:0..7, colour:"#rrggbb", type:"PLA", preset:"name", nozzle:0.4, remainingG:number|null}]}`
  about 2 Hz, only when changed.
* `{type:"toast", kind:"ok"|"error"|"info", text}`

Camera pictures are plain `<img>` tags on the absolute webcam URLs.

## Printer API the page uses (Moonraker; the phantom must answer all of them)
GET /server/info, /printer/info, /printer/objects/list; POST /printer/objects/query
GET /server/webcams/list
POST /printer/gcode/script {"script": "..."} ; GET /server/gcode_store?count=200 ; GET /printer/gcode/help
GET /server/temperature_store
GET /server/history/list?limit=50&order=desc ; GET /server/history/totals
GET /server/files/list?root=gcodes ; GET /server/files/metadata?filename=
POST /printer/print/start {filename} | pause | resume | cancel ; POST /printer/emergency_stop ;
POST /printer/firmware_restart ; GET /machine/system_info
Response shapes are exactly Moonraker's ({"result": ...}).

## Calibration
Tool-changer slots (8): per slot show dock position (CAD v15: x=-175+50t, y=-281.5, z=520, or taught value),
offset, last calibration. Actions: "Dock anteachen" (open anteach, tool=t), "Werkzeugversatz messen" for the
selected tools / all: gcode `DX_CAL_TOOLS TOOLS=0,1,..` (macro in
Software\Slicer\02_ergebnisse\V15_KLIPPER\config\d5x\d5x_macros.cfg; touches bed centre, looks at K3, reports
`action:d5x_tool_offset T=n`). Progress and results come from /server/gcode_store lines and from the printer
object `d5x_tool_offsets` = {"tools": {"0": {"x":..,"y":..,"z":..,"time": unix}}, "running": bool,
"current": tool|-1} (phantom provides it; on a real printer it may be absent: then only the log).
Cameras (K1 overview, K2 docks and cleaning, K3 first layer; positions: twin GET /phantom/cameras):
basis is AP14 in the twin (`d5x_camera/`). HTTP contract:
* GET /d5x/cameras -> {"result":{"cameras":[{"id":"K1","role":..,"snapshot":url,"calibrated":bool,"time":unix|null,
  "error_px":number|null,"summary":"text"}]}}
* GET /d5x/cameras/{id} -> {"result":{"id", "state":"idle"|"running"|"done"|"failed", "step": text,
  "progress":0..1, "steps":[{"title","text","done":bool}], "result": {...}|null, "message": text}}
* POST /d5x/cameras/{id}/calibrate {"action":"start"|"next"|"cancel"|"reset"} -> same as GET {id}
If GET /d5x/cameras answers 404 the page says the camera service is not available on this printer.

Anything that moves the machine needs a confirmation in the page and is disabled while printing.
Emergency stop is always reachable.

## Rules
* No downloads or installs. No pushing. Delete nothing that you did not create.
* Never kill a running orca-slicer.exe (it may be Tom's). The service on 127.0.0.1:7125 is Tom's running
  phantom: read-only use is fine, never stop or restart it, and never send print/motion commands to it.
  Start your own test instances on other ports.
