# Phantom printer API for the hub page (piece C, branch `hub`)

Test instance: **http://127.0.0.1:7127** (running, started from the worktree `C:/dev/wt/twin-hub`). All data is
simulation. Camera pictures: see CAMERAS.md. Calibration results persist in `C:/dev/d5x-twin-data/test7127` (they survive a
restart of the instance, so cameras/tools may already show as calibrated; use action "reset" for a camera).
Restart (PowerShell):
```
$env:D5X_TWIN_CACHE='C:/dev/d5x-twin-cache'; $env:D5X_TWIN_DATA='C:/dev/d5x-twin-data/test7127'
Start-Process C:/dev/venvs/d5x/Scripts/pythonw.exe -ArgumentList '-m','d5x_soak','phantom','--port','7127','--dir','C:/dev/d5x-twin-data/phantom7127' -WorkingDirectory C:/dev/wt/twin-hub -WindowStyle Hidden
```

Answers are Moonraker shapes (`{"result": ...}`); errors are HTTP 4xx `{"error":{"code":400,"message":"..."}}`.

## Detect simulation
* `GET /server/info` -> `result.d5x_simulation == true` (real printers do not have the key). Also `klippy_state`
  "ready" | "shutdown".
* `GET /server/webcams/list` -> `webcams[i].extra_data.d5x_simulation == true`, `extra_data.d5x_role`.
  `stream_url` / `snapshot_url` are absolute.
* `GET /printer/info` -> `{state, state_message, hostname:"d5x-phantom", software_version}`.

## Printer objects (POST /printer/objects/query {"objects":{name:null}})
`webhooks{state,state_message}`, `print_stats{filename,total_duration,print_duration,filament_used,
state:standby|printing|paused|complete|cancelled|error,message,info:{total_layer,current_layer}}` (durations are
simulated printer seconds), `virtual_sdcard{progress 0..1,is_active,file_path,file_position,file_size}`,
`display_status{progress,message}`, `pause_resume{is_paused}`, `idle_timeout{state}`,
`toolhead{position[x,y,z,e,..],homed_axes:"xyz"|"",extruder:"extruder"|"extruder3",max_velocity,max_accel,
axis_minimum,axis_maximum}`, `gcode_move{speed_factor,extrude_factor,speed,homing_origin,gcode_position,
absolute_coordinates}`, `motion_report{live_position,live_velocity}`,
`extruder, extruder1..extruder7 {temperature,target,power,can_extrude}`, `heater_bed`,
`heater_generic bed_outer`, `heater_generic chamber` (max 55), `heaters{available_heaters}`, `fan{speed 0..1,rpm:null}`,
`output_pin light_station|light_cam_k1|light_cam_k2|light_chamber {value 0..1}`, `gcode_macro DX_LIGHT_SCENE{scene}`,
`save_variables{variables:{}}` (no taught docks -> CAD v15), `d5x_kinematics{tool: carried tool or -1,carriage_z,...}`,
`d5x_tool_offsets`, `d5x_phantom{simulated,step:text|null,phase,time_scale,manual_motion:bool}`.

## G-code (POST /printer/gcode/script {"script":"..."})
Supported: M104/M109 (T=), M140/M190, M141/M191, SET_HEATER_TEMPERATURE, TURN_OFF_HEATERS, M105, G28, G90/G91,
M82/M83, G0/G1 (X Y Z E F), G92 E, G4, T0..T7, M106/M107, SET_PIN PIN=light_* VALUE=, D5X_LIGHT, D5X_LIGHT_SCENE
NAME=normal|wipe|camera|off, M117, M114, M115, M220, M221, M204, SET_VELOCITY_LIMIT, SET_GCODE_OFFSET,
SAVE/RESTORE_GCODE_STATE, PAUSE, RESUME, CANCEL_PRINT, M84, M112, FIRMWARE_RESTART, RESTART, STATUS, HELP,
RESPOND, D5X_SELFTEST, D5X_PRIME_STATION (=D5X_WIPE_PURGE) [TOOL= MM3=], DX_CAL_TOOLS TOOLS=0,1 (also
D5X_CAL_TOOLS), DX_CAL_ONE.
* Unknown command: HTTP ok, console line `// Unknown command:"FOO"` (like Klipper).
* Errors (400, console `!! text`): "Must home axis first" (after FIRMWARE_RESTART/M84: send G28),
  "Move out of range: ...", "Requested temperature (...) out of range (0.0:300.0)", "Extrude below minimum temp",
  "Printer is shutdown", motion while printing or paused ("während des Drucks gesperrt (Simulation)").
* Motions return AT ONCE and then run visibly (at most 4x real time). Do not wait for the response to mean
  "finished": watch `d5x_phantom.manual_motion` / `toolhead.position`. M109/M190 do not wait.

* A print started while a manual motion runs: the motion is completed first (jump), the print begins there.

## Print and stop
`POST /printer/print/start {filename}` (404 unknown, 409 already printing or calibration running, 400 shutdown),
`/printer/print/pause|resume|cancel`, `/printer/emergency_stop` (klippy_state "shutdown", heaters off, motions
and calibrations aborted), `/printer/firmware_restart` (ready, not homed). All `{"result":"ok"}`.

## Lists
* `GET /printer/gcode/help` -> `{result:{CMD:"German help",...}}`
* `GET /server/gcode_store?count=200` -> `{result:{gcode_store:[{message,time,type:"command"|"response"}]}}`
* `GET /server/temperature_store` -> `{result:{"extruder":{temperatures:[],targets:[],powers:[]},...}}`
  1 sample/s since service start, newest last, max 1200.
* `GET /server/history/list?limit=50&order=desc` -> `{result:{count,jobs:[{job_id,filename,
  status:in_progress|completed|cancelled|error|klippy_shutdown,start_time,end_time|null,print_duration,
  total_duration,filament_used(mm),metadata:{size,estimated_time,filament_total,filament_type,d5x_sim_duration_s},
  exists,d5x_findings:n,d5x_simulation:true}]}}`
* `GET /server/history/totals` -> `{result:{job_totals:{total_jobs,total_time,total_print_time,
  total_filament_used,longest_job,longest_print},auxiliary_totals:[]}}`
* `GET /server/files/list?root=gcodes` -> `{result:[{path,modified,size,permissions}]}`
* `GET /server/files/metadata?filename=` -> `{result:{filename,size,modified,slicer?,slicer_version?,layer_height?,
  first_layer_height?,object_height?,nozzle_diameter?,filament_total?,filament_weight_total?,estimated_time?,
  layer_count?,filament_type?,filament_name?,filament_colors?,first_layer_extr_temp?,first_layer_bed_temp?,
  thumbnails?:[{width,height,size,relative_path}],print_start_time,job_id,d5x_sim_duration_s?}}` (keys only if the
  file says so). Thumbnail: `GET /server/files/gcodes/<relative_path>`.
* `GET /machine/system_info` -> `{result:{system_info:{cpu_info,distribution,service_state,d5x_simulation:true,...}}}`

## Tool offsets
Send `DX_CAL_TOOLS TOOLS=0,1,3` (head must be homed, not printing). About 9 s per tool at 4x.
`d5x_tool_offsets` = `{"tools":{"0":{"x":-0.008,"y":0.118,"z":0.086,"time":unix,"simulated":true}},
"running":bool,"current":tool|-1,"simulated":true}` (persisted; INVENTED values, label them "Simulation").
Console lines (type response):
```
// D5X Kalibrierung Werkzeugversatz (Simulation): T0, T1, T3
// D5X Kalibrierung T0 (Simulation): Werkzeug holen, Bettmitte antasten, vor Kamera K3 fahren
// action:d5x_tool_offset T=0
// D5X Kalibrierung T0 (Simulation): Versatz X-0.008 Y+0.118 Z+0.086 mm, simulierter Wert, nicht gemessen
// D5X Kalibrierung Werkzeugversatz (Simulation) fertig
```
Abort only by emergency stop / FIRMWARE_RESTART.

## Camera calibration
* `GET /d5x/cameras` -> `{result:{cameras:[{id,role,snapshot,stream,calibrated,time,error_px,summary,simulated:true}]}}`
* `GET /d5x/cameras/{id}` ->
```
{result:{id:"K1", state:"idle"|"running"|"done"|"failed", step:"Linse vermessen", progress:0..1,
 waiting:bool,          // EXTRA: true = enable "Weiter" (action next); false while computing
 simulated:true, steps:[{title,text,done}]  // 4: Livebild prüfen, Linse vermessen, Lage vermessen, Speichern
 message:"text to show", result:null | {
   simulated:true, error_px, summary, image:"http://.../d5x/cameras/K1/image",  // JPEG with found corners
   intrinsics:{rms_px,pictures,size,fx,fy,hfov_deg},
   extrinsics:{position_mm:[x,y,z],reprojection_px,delta_mm:[3],delta_deg,angles:{down_deg,yaw_deg,roll_deg},boards:[{board,corners}]},
   advice:["K1 10 mm tiefer setzen",...], image_checks:[{name,ok,text}]|null,
   simulation_check:{position_error_mm,angle_error_deg,text}}}}
```
* `POST /d5x/cameras/{id}/calibrate {"action":"start"|"next"|"cancel"|"reset"}` -> same as GET {id}.
  start -> (image check, up to 15 s) waiting; next -> lens (~3 s) waiting; next -> pose (~1 s) done and saved.
  `next` while computing is ignored. `start` while printing -> 409. `next` with nothing running -> 409.
  `cancel` keeps the old saved result; `reset` deletes it. Unknown camera 404.
* Honest wording: the 3D scene has no boards, the board pictures are computed (AP14 ray caster); only the first
  step looks at the live picture.

## Extra phantom routes (not Moonraker)
`/phantom/cameras`, `/phantom/renderer`, `/phantom/jobs`, `/phantom/speed?x=`, `/phantom/seek`, `/phantom/live`.
Upload a test file: `POST /server/files/upload` multipart (root=gcodes, print=false|true, file).
