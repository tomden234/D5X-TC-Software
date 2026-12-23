# SPDX-License-Identifier: AGPL-3.0-or-later
"""Renderer for the camera pictures when no device page is open.

The camera pictures are drawn by the 3D scene of the device page. When somebody asks for a picture and no page
delivers one, the phantom printer starts the installed Edge (or Chrome) without a window on its own page in the
mode "?renderer=kameras" (only the cameras are drawn) and ends it again when nobody asks any more.
Local only, nothing is downloaded. On Windows the browser is tied to this process (job object), so it never stays
behind."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

CANDIDATES = (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe")


def browser_exe() -> str | None:
    env = os.environ.get("D5X_RENDER_BROWSER")
    if env:
        return env if os.path.isfile(env) else None
    return next((p for p in CANDIDATES if os.path.isfile(p)), None) or shutil.which("chromium") or shutil.which("google-chrome")


def _kill_with_parent(proc: subprocess.Popen):
    """Windows job object with kill-on-close: if this process dies, the browser and its children die too."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes as w

    class Basic(ctypes.Structure):
        _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("LimitFlags", w.DWORD), ("c", ctypes.c_size_t), ("d", ctypes.c_size_t),
                    ("e", w.DWORD), ("f", ctypes.c_size_t), ("g", w.DWORD), ("h", w.DWORD)]

    class Extended(ctypes.Structure):
        _fields_ = [("basic", Basic), ("io", ctypes.c_uint64 * 6), ("m1", ctypes.c_size_t), ("m2", ctypes.c_size_t),
                    ("m3", ctypes.c_size_t), ("m4", ctypes.c_size_t)]

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateJobObjectW.restype = w.HANDLE
    k.CreateJobObjectW.argtypes = [ctypes.c_void_p, w.LPCWSTR]
    k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
    k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    k.CloseHandle.argtypes = [w.HANDLE]
    job = k.CreateJobObjectW(None, None)
    info = Extended()
    info.basic.LimitFlags = 0x2000                      # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    k.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info))
    k.AssignProcessToJobObject(job, int(proc._handle))
    return lambda: k.CloseHandle(job)


class Renderer:
    """feeds: phantom.CameraFeeds. url: the phantom's own address (always 127.0.0.1)."""

    IDLE_STOP = 120.0           # s without a request: the browser is ended
    STALE = 4.0                 # s without a new picture while somebody asks: start one
    GIVE_UP = 45.0              # s without a single picture from a started browser: start it again

    def __init__(self, feeds, profile: Path):
        self.feeds, self.profile = feeds, Path(profile)
        self.url: str | None = None
        self.exe = browser_exe()
        self.proc: subprocess.Popen | None = None
        self.release = None
        self.started = 0.0
        self.since = 0.0                      # since when pictures are asked for without a break
        self.error: str | None = None if self.exe else "weder Edge noch Chrome gefunden"
        self.closed = threading.Event()
        self.lock = threading.Lock()
        self.thread = threading.Thread(target=self._watch, daemon=True)
        self.thread.start()

    def running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def _newest(self) -> float:
        return max((f[1] for f in list(self.feeds.frames.values())), default=0.0)

    def _watch(self):
        while not self.closed.wait(0.3):
            try:
                self.step()
            except Exception as e:                    # never take the printer down
                self.error = f"{type(e).__name__}: {e}"[:200]
                time.sleep(5.0)

    def step(self):
        now = time.time()
        wanted = self.feeds.wanted()
        if not wanted:
            self.since = 0.0
        elif not self.since:
            self.since = now
        with self.lock:
            if self.running():
                asked = self.feeds.last_asked() if hasattr(self.feeds, "last_asked") else self.feeds.asked
                if now - asked > self.IDLE_STOP or (wanted and now - max(self._newest(), self.started) > self.GIVE_UP):
                    self._stop()
                return
            # an open device page delivers by itself; give it a moment before a browser is started
            if wanted and self.url and self.exe and now - self.since > 1.0 and now - self._newest() > self.STALE and now - self.started > 10.0:
                self._start()

    def _start(self):
        port = self.url.rstrip("/").rsplit(":", 1)[-1]
        profile = self.profile.with_name(f"{self.profile.name}-{port}")     # two services never share a browser
        profile.mkdir(parents=True, exist_ok=True)
        args = [self.exe, "--headless=new", f"--user-data-dir={profile}", "--no-first-run", "--no-default-browser-check", "--enable-gpu",
                "--use-angle=d3d11", "--ignore-gpu-blocklist", "--mute-audio", "--disable-extensions", "--disable-background-networking",
                "--disable-component-update", "--disable-sync", "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
                "--remote-debugging-port=0", "--window-size=800,600", self.url.rstrip("/") + "/?renderer=kameras"]
        if sys.platform == "win32" and Path(self.exe).name.casefold() == "msedge.exe":
            # Keep Edge from replacing the process tracked by the Windows job object.
            args.insert(1, "--edge-skip-compat-layer-relaunch")
        # no graphics card: the CPU draws (slow). d3d11 exists only on Windows: elsewhere the browser never delivered a
        # picture with it (cloud, 22.12.), so the CPU draws there unless D5X_RENDER_SOFTWARE=0 asks for the graphics card
        if os.environ.get("D5X_RENDER_SOFTWARE", "0" if sys.platform == "win32" else "1") == "1":
            args[args.index("--enable-gpu"):args.index("--ignore-gpu-blocklist") + 1] = [
                "--disable-gpu", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
        elif sys.platform != "win32":
            args.remove("--use-angle=d3d11")
        self.started = time.time()
        self.proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.release = _kill_with_parent(self.proc)
        self.error = None

    def _stop(self):
        p, self.proc = self.proc, None
        if p is None:
            return
        if self.release:
            self.release()                              # ends the whole process tree of our own browser
            self.release = None
        if p.poll() is None:
            p.terminate()
        try:
            p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            p.kill()

    def close(self):
        self.closed.set()
        self.thread.join(timeout=3)
        with self.lock:
            self._stop()

    def info(self) -> dict:
        return {"available": self.exe is not None, "running": self.running(), "error": self.error}
