"""The page for spectators (Issue 147, point 22): shows, commands nothing, and nothing else can be reached through it.

Real listeners, a Moonraker that writes down every request, and a copy of the tailscale program. No link is ever made."""

import http.client
import io
import json
import pathlib
import re
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

pytest.importorskip("cryptography")
pytest.importorskip("segno")
Image = pytest.importorskip("PIL.Image")
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "deploy/d5x/watch"))
import dtc_zuschauer as Z  # noqa: E402

FAKE = r"""#!%s
import json, pathlib, sys
f = pathlib.Path(%r)
s = json.loads(f.read_text())
a = sys.argv[1:]
s["rufe"].append(a)
key = "drucker.beispiel.ts.net:8443"
if a[:2] == ["status", "--json"]:
    print(json.dumps({"Self": {"DNSName": "drucker.beispiel.ts.net."}}))
elif a[:3] == ["funnel", "status", "--json"]:
    print(json.dumps(s["cfg"]))
elif a[:2] == ["funnel", "--bg"]:
    if s.get("kaputt"):
        print("Funnel not available", file=sys.stderr); sys.exit(1)
    s["cfg"].setdefault("Web", {})[key] = {"Handlers": {"/": {"Proxy": a[3]}}}
    s["cfg"].setdefault("AllowFunnel", {})[key] = True
    if s.get("auch443"):
        s["cfg"]["AllowFunnel"]["drucker.beispiel.ts.net:443"] = True
elif a[0] == "funnel" and a[-1] == "off":
    if s.get("haengt"):
        sys.exit(1)
    s["cfg"].get("Web", {}).pop(key, None); s["cfg"].get("AllowFunnel", {}).pop(key, None)
f.write_text(json.dumps(s))
"""
SERVE = {"Web": {"drucker.beispiel.ts.net:443": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:80"}}}}}  # fmt: skip


@pytest.fixture
def page(tmp_path, monkeypatch):
    asked, night = [], {}

    class Moonraker(BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append(self.command + " " + self.path)
            if self.path.startswith("/server/d5x/restzeit"):
                out = {"rest": 2700.4}
            elif self.path == "/server/d5x/nacht":
                out = night
            else:
                out = {"status": {"webhooks": {"state": "ready"}, "print_stats": {"state": "printing", "filename": "geheimer_name.gcode", "print_duration": 900.0}, "virtual_sdcard": {"progress": 0.25}}}  # fmt: skip
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"result": out}).encode())

        do_POST = do_DELETE = do_GET

        def log_message(self, *a):
            pass

    moon = ThreadingHTTPServer(("127.0.0.1", 0), Moonraker)
    threading.Thread(
        target=moon.serve_forever, args=(0.02,), daemon=True
    ).start()

    def call(path, timeout=5):
        c = http.client.HTTPConnection(*moon.server_address, timeout=timeout)
        c.request("GET", path)
        return json.loads(c.getresponse().read())["result"]

    jpeg = io.BytesIO()
    Image.new("RGB", (1920, 1080), (90, 40, 10)).save(jpeg, "JPEG")

    state = tmp_path / "tailscale.json"
    state.write_text(json.dumps({"rufe": [], "cfg": json.loads(json.dumps(SERVE))}))  # fmt: skip
    exe = tmp_path / "bin/tailscale"
    exe.parent.mkdir()
    exe.write_text(FAKE % (sys.executable, str(state)))
    exe.chmod(0o755)
    monkeypatch.setenv("PATH", str(exe.parent))
    monkeypatch.setattr(Z, "simulation", lambda: False)
    p = Z.Spectators(call, lambda url: jpeg.getvalue(), lambda: {"K1": "x"}, home=("127.0.0.1", 0), public=("127.0.0.1", 0))  # fmt: skip
    for s in (p.home, p.public):
        threading.Thread(
            target=s.serve_forever, args=(0.02,), daemon=True
        ).start()
    p.asked, p.ts, p.night = asked, state, night
    yield p
    for s in (p.home, p.public, moon):
        s.shutdown()
        s.server_close()


def ask(server, path, method="GET", body=None, headers=None, timeout=20):
    c = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=timeout)  # fmt: skip
    c.request(method, path, body, headers or {})
    r = c.getresponse()
    return r.status, r.read(), r


def eventually(check, seconds=30):
    """as long as a busy computer needs, but not longer"""
    end = time.monotonic() + seconds
    while not check():
        assert time.monotonic() < end
        time.sleep(0.02)


def ts(page, **change):
    s = json.loads(page.ts.read_text())
    if change:
        page.ts.write_text(json.dumps({**s, **change}))
    return s


def test_shows_picture_progress_and_time_left(page):
    code, body, r = ask(page.home, "/")
    assert code == 200 and b"Kammer" not in body and b"DTC (5X)" in body
    assert "default-src 'none'" in r.headers["Content-Security-Policy"]
    assert json.loads(ask(page.home, "/status")[1]) == {"zustand": "printing", "prozent": 25, "rest": 2700}  # fmt: skip
    page.night["fertig"] = time.time() + 5000  # quiet tonight: takes longer
    page.state.at = float("-inf")
    assert abs(json.loads(ask(page.home, "/status")[1])["rest"] - 5000) < 3
    code, body, r = ask(page.home, "/bild?1")
    assert code == 200 and Image.open(io.BytesIO(body)).size == (960, 540)


# what somebody would try: Moonraker, the interface, the watcher service, files, tricks with the address
TRIES = [
    "/printer/gcode/script?script=M112",
    "/printer/emergency_stop",
    "/printer/print/start?filename=a.gcode",
    "/printer/objects/query?print_stats",
    "/server/info",
    "/server/files/config/moonraker.conf",
    "/machine/shutdown",
    "/access/login",
    "/api/version",
    "/websocket",
    "/instant/zuschauer/an",
    "/zuschauer/an",
    "/abort",
    "/stop",
    "/push/geraete",
    "/index.html",
    "/dtc/",
    "/../dtc_watch.py",
    "/%2e%2e/%2e%2e/etc/passwd",
    "//etc/passwd",
    "/status/../printer/info",
    "/status/",
    "/bild/x",
    "/STATUS",
    "http://127.0.0.1:7125/printer/info",
]
METHODS = ["POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS", "CONNECT", "TRACE", "PROPFIND"]  # fmt: skip


@pytest.mark.parametrize("which", ["home", "public"])
def test_no_command_and_no_other_page(page, which):
    if which == "public":
        page.open()
    server = getattr(page, which)
    base = "/" + page.code if which == "public" else ""
    for path in TRIES:
        for p in {path, base + path if path[0] == "/" else path}:
            assert ask(server, p)[:2] == (404, b""), p
    for method in METHODS:
        for p in ["", "/status", "/bild", "/printer/emergency_stop"]:
            code, body, _ = ask(server, base + p or "/", method, b'{"script": "M112"}')  # fmt: skip
            assert (code, body) == (405, b""), (method, p)
    # a WebSocket is not opened either
    up = {"Connection": "Upgrade", "Upgrade": "websocket", "Sec-WebSocket-Key": "eA==", "Sec-WebSocket-Version": "13"}  # fmt: skip
    assert ask(server, base + "/status", headers=up)[0] == 200
    assert ask(server, base + "/websocket", headers=up)[0] == 404
    # the three addresses still work, and Moonraker only ever got our own three questions
    for p in ["", "/status?script=M112", "/bild"]:
        assert ask(server, base + p or "/")[0] == 200
    assert set(page.asked) <= {
        "GET /printer/objects/query?print_stats&webhooks&virtual_sdcard&display_status",
        "GET /server/d5x/nacht",
        "GET /server/d5x/restzeit",
    }


def test_nothing_private_is_told(page):
    page.open()
    text = b"".join(ask(page.public, f"/{page.code}{p}")[1] + str(ask(page.public, f"/{page.code}{p}")[2].headers).encode() for p in ("", "/status"))  # fmt: skip
    for word in (b"geheimer_name", b"127.0.0.1", b"7125", b"Python", b"ts.net", page.code.encode()):  # fmt: skip
        assert word not in text


def test_many_visitors_are_one_question(page, monkeypatch):
    monkeypatch.setattr(Z, "FRESH", 600.0)
    monkeypatch.setattr(Z, "KEEP", 600.0)
    threads = [threading.Thread(target=ask, args=(page.home, "/status")) for _ in range(20)]  # fmt: skip
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(page.asked) == 3


def test_silent_connections_do_not_pile_up(page):
    def busy():
        return sum("process_request_thread" in t.name for t in threading.enumerate())  # fmt: skip

    socks = [socket.create_connection(page.home.server_address) for _ in range(Z.VISITORS + 10)]  # fmt: skip
    eventually(lambda: busy() == Z.VISITORS)
    time.sleep(0.2)
    assert busy() == Z.VISITORS
    [s.close() for s in socks]
    eventually(lambda: busy() == 0)
    assert ask(page.home, "/status")[0] == 200


def test_home_page_is_not_for_strangers(page, monkeypatch):
    # through a proxy on this PC (somebody points a Funnel at the wrong port)
    assert ask(page.home, "/", headers={"X-Forwarded-For": "203.0.113.5"})[0] == 404  # fmt: skip
    monkeypatch.setattr(Z, "HOME_NETS", [Z.ipaddress.ip_network("10.0.0.0/8")])
    assert ask(page.home, "/")[0] == 404


def test_public_is_off_at_first_and_needs_the_code(page):
    for p in ("/", "/status", "/bild", "//", "/None", "//status"):
        assert ask(page.public, p)[0] == 404
    assert page.overview()["link"] == ""
    assert ts(page)["cfg"] == SERVE
    page.open()
    link = page.overview()["link"]
    assert re.fullmatch(r"https://drucker\.beispiel\.ts\.net:8443/[\w-]{32}", link)  # fmt: skip
    assert ask(page.public, "/" + page.code)[0] == 200
    assert ask(page.public, "/" + page.code + "/")[0] == 200
    for wrong in ("/", "/status", "/" + page.code[:-1], "/" + page.code + "x/status", "/%C3%A4/status"):  # fmt: skip
        assert ask(page.public, wrong)[0] == 404
    # only our own port became public, the interface on 443 stayed in the tailnet
    public, there = page.funnels()
    assert list(public) == ["drucker.beispiel.ts.net:8443"]
    assert there == {"/": {"Proxy": page.target}}
    old = page.code
    page.close()
    assert ask(page.public, "/" + old)[0] == 404
    assert page.funnels() == ({}, None)
    page.open()
    assert page.code != old


def test_off_after_24_hours(page, monkeypatch):
    page.open()
    code, now = page.code, time.time()
    monkeypatch.setattr(Z.time, "time", lambda: now + 24 * 3600 - 60)
    page.tick()
    assert ask(page.public, "/" + code)[0] == 200
    monkeypatch.setattr(Z.time, "time", lambda: now + 24 * 3600 + 1)
    # locked at once, even before the Funnel itself is switched off
    assert ask(page.public, "/" + code)[0] == 404
    ts(page, haengt=True)
    page.tick()
    assert "Tailscale meldet" in page.overview()["warnung"]
    ts(page, haengt=False)
    page.tick()
    assert page.funnels()[0] == {} and page.overview()["warnung"] == ""


def test_never_together_with_a_public_interface(page):
    """Funnel on 443 would show the interface and Moonraker to everybody: warn, and do not add a link"""
    cfg = {**SERVE, "AllowFunnel": {"drucker.beispiel.ts.net:443": True}}
    ts(page, cfg=cfg)
    with pytest.raises(ValueError, match="--https=443 off"):
        page.open()
    assert "schon öffentlich" in page.overview()["warnung"]
    assert not page.code
    ts(page, cfg=json.loads(json.dumps(SERVE)), auch443=True)
    with pytest.raises(ValueError, match="wieder aus"):
        page.open()
    assert not page.code and page.overview()["link"] == ""


def test_failed_start_leaves_nothing_open(page):
    ts(page, kaputt=True)
    assert page.http("POST", "an", {})[0] == 502
    assert not page.valid() and page.funnels()[0] == {}
    other = {"Web": {"drucker.beispiel.ts.net:8443": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:3000"}}}}}  # fmt: skip
    ts(page, cfg=other, kaputt=False)
    assert "anders benutzt" in page.http("POST", "an", {})[1]["fehler"]
    page.close()
    assert ts(page)["cfg"] == other  # not ours, not touched


def test_simulation_never_opens_the_link(page, monkeypatch):
    monkeypatch.setattr(Z, "simulation", lambda: True)
    assert page.http("POST", "an", {})[0] == 502
    page.close()
    assert ts(page)["rufe"] == []


def test_switch_only_from_our_own_page(page):
    foreign = {"Origin": "https://boese.example", "Host": "drucker"}
    assert page.http("POST", "an", foreign)[0] == 403
    assert page.http("GET", "an", {})[0] == 404
    assert not page.valid()
    code, out = page.http("POST", "an", {"Origin": "http://drucker", "Host": "drucker"})  # fmt: skip
    assert code == 200 and out["link_qr"].startswith("data:image/svg+xml")
    assert page.http("POST", "aus", {})[1]["link"] == ""


def test_service_and_nginx_do_not_open_it_themselves():
    """nginx does not lead to the public listener, and nothing in the repository switches a Funnel on by itself"""
    assert "712" + "8" not in (ROOT / "deploy/d5x/nginx.conf").read_text()
    for f in ("deploy/d5x/install.sh", "deploy/d5x/watch/dtc_watch.py", "deploy/d5x/nginx.conf"):  # fmt: skip
        assert "funnel" not in (ROOT / f).read_text().lower(), f


def test_hanging_camera_does_not_stop_the_page(page, monkeypatch):
    """the camera hangs before there was ever a picture: visitors get "no picture" while it still hangs, and the rest
    goes on. No time is measured, so that a busy computer does not turn it red."""
    monkeypatch.setattr(Z, "WAIT", 0.2)
    go, asked, codes = threading.Event(), [], []

    def hang(url):
        asked.append(url)
        go.wait(120)
        raise OSError("timed out")

    page.camera = hang
    # half of the places, because a place is free only shortly after the answer
    threads = [threading.Thread(target=lambda: codes.append(ask(page.home, "/bild", timeout=60)[0])) for _ in range(Z.VISITORS // 2)]  # fmt: skip
    try:
        [t.start() for t in threads]
        eventually(lambda: not any(t.is_alive() for t in threads), 60)
        assert codes == [404] * len(threads) and len(asked) == 1
        assert ask(page.home, "/status", timeout=60)[0] == 200
        assert not go.is_set()  # all that while the camera was hanging
    finally:
        go.set()


def test_nothing_old_is_shown_as_live(page, monkeypatch):
    """nobody watched for hours, then the camera hangs: no picture instead of the old one"""
    monkeypatch.setattr(Z, "WAIT", 0.2)
    assert ask(page.home, "/bild")[0] == 200
    eventually(lambda: page.photo.asking is None)
    page.photo.at -= 3600
    go = threading.Event()
    page.camera = lambda url: go.wait(120)
    try:
        assert ask(page.home, "/bild", timeout=60)[0] == 404
    finally:
        go.set()


def test_picture_comes_back_after_a_failure(page, monkeypatch):
    monkeypatch.setattr(Z, "FRESH", 0.0)
    good = page.camera

    def broken(url):
        raise OSError("gone")

    eventually(lambda: ask(page.home, "/bild")[0] == 200)
    page.camera = broken
    eventually(lambda: ask(page.home, "/bild")[0] == 404)
    page.camera = good
    eventually(lambda: ask(page.home, "/bild")[0] == 200)
