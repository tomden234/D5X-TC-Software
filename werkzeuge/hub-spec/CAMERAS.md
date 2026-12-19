# Camera pictures in the hub (piece C, phantom printer)

## What the web page has to do
Nothing special. No iframe, no hidden renderer in the page. Use plain `<img>` tags on the webcam URLs from
`GET /server/webcams/list` (bridge `state.webcams`):

* live: `<img src="{stream_url}">` (MJPEG, multipart/x-mixed-replace), e.g. `/webcam/K1/stream`
* single picture: `{snapshot_url}?t=<number>` (JPEG 640x360), e.g. `/webcam/K2/snapshot`
* K1 "as crop": do the crop with CSS (object-fit / object-position) on the same stream.

Rules for the page:
1. The first picture after a quiet phase takes about 3-6 s (the phantom starts its renderer). Show
   "Kamera startet ..." until the `<img>` fires `load` (for MJPEG some engines fire it only once; poll
   `naturalWidth > 0` if needed).
2. On `error` of the `<img>`, or if no picture after 15 s: set `src` again with a new `?t=` after 3 s.
3. A stream ends by itself after 90 s without a new frame. The `<img>` then keeps the last picture. The page can
   watch `GET /phantom/renderer` -> `age_s.K1` (seconds since the last frame, null = none yet) and re-set `src`
   when the age is small again but the picture was reset/broken. Re-setting `src` when the Kameras section is
   shown is enough in practice.
4. Remove `src` (or the element) when the section is not visible: that saves work and browser connections
   (a browser allows only 6 connections per host; 3 streams use 3 of them).
5. A snapshot answers 503 `{"error":{"message":...}}` if there is no picture younger than 10 s. It waits up to
   3 s by itself (`?wait=` 0..20 s). Old pictures are never handed out as current.
6. Label them as simulation: `webcams[i].extra_data.d5x_simulation == true`. They are 3D renderings of the twin
   with a simulated lens, not photographs.

## How it works (for A and Tom)
The pictures are drawn by the 3D scene of the device page (`d5x_soak/phantom_view.html`) and POSTed to
`/phantom/camera/{id}/frame`. If someone asks for a picture and no open device page delivers one for about a
second (and none for 4 s), the phantom service starts the installed Edge (else Chrome) without a window on
`http://127.0.0.1:<own port>/?renderer=kameras` and ends it 2 minutes after the last request
(`d5x_soak/camrender.py`). Nothing is downloaded, loopback only, own browser profile in
`<data dir>/kamera-renderer-<port>`; on Windows the browser is bound to the service process (job object).

* `GET /phantom/renderer` -> `{"headless":{"available":bool,"running":bool,"error":text|null},"wanted":bool,
  "age_s":{"K1":s|null,"K2":..,"K3":..}}`. `headless` is null if switched off (env `D5X_PHANTOM_HEADLESS=0`).
* Without Edge/Chrome: `headless.available=false`. Fallback the page may then use: a hidden iframe
  `<iframe src="{base}/?renderer=kameras" style="position:absolute;width:2px;height:2px;opacity:0">` while the
  Kameras section is visible (this mode runs on timers, not animation frames). Not needed on Tom's PC.

## Measured on Tom's PC (2026-12-05, port 7127)
All three cameras delivered without any device tab; K2 stream about 4 pictures per second while all three were
requested.
