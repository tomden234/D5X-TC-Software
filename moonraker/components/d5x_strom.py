# DTC (5X): energy per print from a plug with a meter (Issue 147, point 21)
#
# Reads a Shelly Plug M Gen3 in the home network (RPC of Gen2 and later) and keeps the kWh of every print.
# The plug also has a switch, and the printer PC hangs behind it. Therefore:
#   - this component has no command that switches the plug. Do not add the plug to [power] of Moonraker either.
#   - the button on the plug is detached from the relay, "auto off" is switched off, after a power cut the plug is on
#   - what else could switch it off by accident is reported: schedules, no password, load close to the limit
# Tom wants to switch it himself in the Shelly app or Home Assistant (24.12.2026). That cannot be locked from here,
# also not during a print.
#
#   GET /server/d5x/strom
#
# moonraker.conf:  [d5x_strom]
#                  address: 192.168.x.y                       # empty: no plug, everything else as before
#                  password: {secrets.shelly.password}        # moonraker.secrets, never in the repository
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
# SPDX-License-Identifier: GPL-3.0-or-later
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
import time
import urllib.error
import urllib.request

logger = logging.getLogger(__name__)

NAMESPACE = "d5x_strom"
LIMIT_W = 3000.0  # Shelly Plug M Gen3: 3000 W, 13 A, resistive load
WARN_W = 2850.0  # printer with both ACE: 2612 W, at 253 V in the grid 2790 W
POLL_S = 2.0
RETRY_S = 20.0
CHECK_S = 600.0  # is the plug still set up safely?
KEEP = 300  # prints

# Everything this component may ask the plug to do. Switch.Set and Switch.Toggle are missing on purpose.
ALLOWED = (
    "Shelly.GetDeviceInfo",
    "Switch.GetStatus",
    "Switch.GetConfig",
    "Switch.SetConfig",
    "PLUGS_UI.GetConfig",
    "PLUGS_UI.SetConfig",
    "Schedule.List",
)
SAFE = {"initial_state": "on", "auto_off": False}


def digest(header, user, password, method, uri, cnonce=None):
    """Authorization header for the challenge of the plug (RFC 7616, SHA-256)."""
    f = dict(re.findall(r'(\w+)="?([^",]+)"?', header.split(" ", 1)[1]))

    def h(text):
        return hashlib.sha256(text.encode()).hexdigest()

    cnonce = cnonce or os.urandom(8).hex()
    ha1 = h(f"{user}:{f['realm']}:{password}")
    ha2 = h(f"{method}:{uri}")
    r = h(f"{ha1}:{f['nonce']}:00000001:{cnonce}:auth:{ha2}")
    return (
        f'Digest username="{user}", realm="{f["realm"]}", nonce="{f["nonce"]}", uri="{uri}", '
        f'algorithm=SHA-256, qop=auth, nc=00000001, cnonce="{cnonce}", response="{r}"'
    )


class Plug:
    """The few calls that are needed. Blocking, runs in a thread."""

    def __init__(self, address, password=""):
        self.url, self.password = f"http://{address}/rpc", password

    def call(self, method, params=None):
        if method not in ALLOWED:
            raise PermissionError(f"{method} ist hier nicht erlaubt")
        body = json.dumps({"id": 1, "method": method, "params": params or {}})
        head = {"Content-Type": "application/json"}
        for _ in range(2):
            req = urllib.request.Request(self.url, body.encode(), head)
            try:
                with urllib.request.urlopen(req, timeout=5) as r:
                    out = json.loads(r.read())
                break
            except urllib.error.HTTPError as e:
                ask = e.headers.get("WWW-Authenticate")
                if e.code != 401 or not ask or "Authorization" in head:
                    if e.code == 401:
                        raise PermissionError("Passwort der Steckdose falsch") from None  # fmt: skip
                    raise
                head["Authorization"] = digest(
                    ask, "admin", self.password, "POST", "/rpc"
                )
        if "error" in out:
            raise RuntimeError(
                f"{method}: {out['error'].get('message', out['error'])}"
            )
        return out["result"]

    def status(self):
        return self.call("Switch.GetStatus", {"id": 0})

    def secure(self):
        """Close every way to switch off that can be closed, report the others. Returns the open points."""
        have = self.call("Switch.GetConfig", {"id": 0})
        want = {k: v for k, v in SAFE.items() if have.get(k) != v}
        if want:
            self.call("Switch.SetConfig", {"id": 0, "config": want})
        controls = {"switch:0": {"in_mode": "detached"}}
        ui = self.call("PLUGS_UI.GetConfig")
        if ui.get("controls") != controls:
            self.call("PLUGS_UI.SetConfig", {"config": {"controls": controls}})
        # believe only what the plug says afterwards
        now = self.call("Switch.GetConfig", {"id": 0})
        ui = self.call("PLUGS_UI.GetConfig")
        still = []
        if any(now.get(k) != v for k, v in SAFE.items()):
            still.append("Abschalt-Timer oder Zustand nach Stromausfall lassen sich nicht festlegen")  # fmt: skip
        if (ui.get("controls") or {}).get("switch:0", {}).get(
            "in_mode"
        ) != "detached":
            still.append("Taste an der Steckdose ist nicht gesperrt")
        if not self.call("Shelly.GetDeviceInfo").get("auth_en"):
            still.append("Steckdose hat kein Passwort: jeder im WLAN kann sie ausschalten")  # fmt: skip
        if any(j.get("enable") for j in self.call("Schedule.List")["jobs"]):
            still.append("In der Steckdose ist ein Zeitplan aktiv")
        return still


class Meter:
    """Energy of the running print from the counter of the plug. Knows nothing about Moonraker."""

    def __init__(self, stored=None):
        stored = stored or {}
        self.last = stored.get("last")  # Wh, counter of the plug
        self.job = stored.get("job")  # {datei, start, wh, luecke}
        self.done = list(stored.get("drucke", []))
        self.total = float(stored.get("gesamt", 0.0))

    def stored(self):
        return {
            "last": self.last,
            "job": self.job,
            "drucke": self.done,
            "gesamt": round(self.total, 3),
        }

    def count(self, wh):
        """The counter goes on while nobody looks (Moonraker restarted, WLAN away). It begins at 0 again when the plug
        was reset or replaced: then the part since the last look is unknown and only the new counter counts."""
        if self.last is not None:
            more = wh - self.last if wh >= self.last - 0.001 else wh
            if self.job is not None and more > 0.0:
                self.job["wh"] += more
            if wh < self.last - 0.001 and self.job is not None:
                self.job["luecke"] = True
        self.last = wh

    def begin(self, file, now, fresh):
        """fresh: the plug was read just now, otherwise the energy before the first reading would be missing"""
        self.job = {"datei": file, "start": now, "wh": 0.0, "luecke": not fresh}
        if not fresh:
            self.last = None

    def end(self, now, fresh):
        job, self.job = self.job, None
        if job is None:
            return
        job["luecke"] = job["luecke"] or not fresh
        job["ende"], job["wh"] = round(now), round(job["wh"], 1)
        job["start"] = round(job["start"])
        self.total += job["wh"]
        self.done = [*self.done, job][-KEEP:]


class D5XStrom:
    def __init__(self, config):
        self.server = config.get_server()
        self.eventloop = self.server.get_event_loop()
        self.db = self.server.lookup_component("database")
        address = config.get("address", "").strip()
        password = config.load_template("password", "").render().strip()
        self.plug = Plug(address, password) if address else None
        self.meter = Meter()
        self.state = {}
        self.now = {}  # last answer of the plug
        self.seen = 0.0  # when that was (monotonic)
        self.open, self.checked = [], None
        self.error = None
        self.saved = 0.0
        self.warned = set()
        self.lock = asyncio.Lock()
        self.turn = asyncio.Lock()  # begins and ends, one after the other
        self.task = None
        from ..common import RequestType

        self.server.register_endpoint(
            "/server/d5x/strom", RequestType.GET, self._handle
        )
        self.server.register_event_handler("server:klippy_ready", self._ready)
        for event in ("shutdown", "disconnect"):
            self.server.register_event_handler(
                "server:klippy_" + event, self._gone
            )

    async def component_init(self):
        self.meter = Meter(await self.db.get_item(NAMESPACE, "values", {}))
        if self.plug is not None:
            self.task = self.eventloop.create_task(self._run())

    async def close(self):
        if self.task is not None:
            self.task.cancel()
            self._keep()

    def _keep(self):
        self.saved = time.monotonic()
        self.db.insert_item(NAMESPACE, "values", self.meter.stored())

    async def _ready(self):
        if self.plug is None:
            return
        api = self.server.lookup_component("klippy_apis")
        try:
            state = await api.subscribe_objects(
                {"print_stats": ["state", "filename"]}, self._status
            )
        except self.server.error as e:
            logger.info(f"d5x_strom: {e}")
            return
        self._status(state, 0.0)

    def _gone(self):
        """Klipper stopped: the print is over. When only Moonraker goes down, it goes on."""
        if self.plug is not None and self.server.is_running():
            self._status({"print_stats": {"state": "error"}}, 0.0)

    def _status(self, status, eventtime):
        before = dict(self.state)
        self.state.update(status.get("print_stats", {}))
        if self.state != before:
            self.eventloop.create_task(
                self._changed(dict(self.state), time.time())
            )

    async def _changed(self, state, now):
        async with self.turn:
            await self._change(state, now)

    async def _change(self, state, now):
        """a print begins or ends: read the plug right now, so that the kWh fit to this print"""
        file, job = state.get("filename") or "", self.meter.job
        runs = state.get("state") in ("printing", "paused")
        if runs and job is not None and job["datei"] == file:
            return
        if not runs and job is None:
            return
        fresh = await self._read()
        if job is not None:
            self.meter.end(now, fresh)
        if runs:
            self.meter.begin(file, now, fresh)
        self._keep()

    async def _read(self):
        async with self.lock:
            try:
                s = await self.eventloop.run_in_thread(self.plug.status)
                self.meter.count(float(s["aenergy"]["total"]))
            except Exception as e:
                self.error = str(e) or type(e).__name__
                return False
            self.now, self.seen, self.error = s, time.monotonic(), None
            return True

    async def _run(self):
        while True:
            ok = await self._read()
            if ok:
                now = time.monotonic()
                if self.checked is None or now - self.checked > CHECK_S:
                    await self._secure()
                self._watch()
                if self.meter.job is not None and now - self.saved > 60.0:
                    self._keep()
            await asyncio.sleep(POLL_S if ok else RETRY_S)

    async def _secure(self):
        try:
            self.open = await self.eventloop.run_in_thread(self.plug.secure)
            self.checked = time.monotonic()
        except Exception as e:
            self.open = [f"Einstellungen der Steckdose nicht prüfbar: {e}"]
            self.checked = time.monotonic() - CHECK_S + 60.0
        if self.open:
            logger.info("d5x_strom: " + "; ".join(self.open))

    def _watch(self):
        """The plug switches off by itself above its limit: say so before that happens."""
        w = self.now.get("apower") or 0.0
        if w > WARN_W and "last" not in self.warned:
            self.warned.add("last")
            logger.warning(f"d5x_strom: {w:.0f} W, limit {LIMIT_W:.0f} W")
        elif w < WARN_W - 200.0:
            self.warned.discard("last")

    async def _handle(self, web_request):
        m, s = self.meter, self.now
        out = {
            "eingerichtet": self.plug is not None,
            "erreichbar": self.error is None and bool(s),
            "fehler": self.error,
            "drucke": m.done,
            "gesamt_wh": round(m.total, 1),
            "grenze_w": LIMIT_W,
        }
        if self.plug is None:
            return out
        w = s.get("apower") or 0.0
        out.update(
            watt=round(w, 1),
            an=s.get("output"),
            warnung=w > WARN_W,
            stoerung=s.get("errors") or [],
            offen=self.open,
            geprueft=self.checked is not None,
            druck=None
            if m.job is None
            else dict(m.job, wh=round(m.job["wh"], 1)),
        )
        return out


def load_component(config):
    return D5XStrom(config)
