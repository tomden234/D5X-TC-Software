# D5X: segmentation service (AP5, interface I2).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Local HTTP transport of interface I2 (standard library only, no web framework).

    GET  /health    -> {"status": "ok", "i2_version": "0.1", ...}
    GET  /backends  -> availability of cgal_sdf / geosam2 and the quality levels
    POST /segment   -> I2 request in, I2 response out (HTTP 200 also for status "error",
                       400 for unparsable JSON, 401 for a wrong token, 413 for oversized bodies)
    POST /shutdown  -> stops the service (used by the slicer plugin when it closes)

Security: binds to 127.0.0.1 only. The plugin starts the service with a random token
(``--token``) that every request must send in the header ``X-D5X-Token``; other local programs
cannot use the service without it. Nothing is sent to the internet (no cloud service).
"""
from __future__ import annotations

import hmac
import json
import socket
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__, api, backends, quality

MAX_BODY = 512 * 1024 * 1024   # 512 MB, enough for ~10 M triangles in binary form


class _Handler(BaseHTTPRequestHandler):
    server_version = f"d5x-segment/{__version__}"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # keep the slicer log clean
        if getattr(self.server, "verbose", False):
            super().log_message(fmt, *args)

    def _send(self, status: int, obj: dict) -> None:
        body = json.dumps(obj, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _authorised(self) -> bool:
        token = getattr(self.server, "token", None)
        if not token:
            return True
        got = self.headers.get("X-D5X-Token", "")
        if hmac.compare_digest(got.encode(), token.encode()):
            return True
        self._send(HTTPStatus.UNAUTHORIZED, {"i2_version": api.I2_VERSION, "status": "error",
                                             "error": {"code": "unauthorized", "message": "missing or wrong X-D5X-Token"}})
        return False

    def do_GET(self):  # noqa: N802
        if not self._authorised():
            return
        if self.path == "/health":
            self._send(HTTPStatus.OK, api.health())
        elif self.path == "/backends":
            self._send(HTTPStatus.OK, {"i2_version": api.I2_VERSION, "backends": backends.availability(),
                                       "quality_levels": list(quality.QUALITY_LEVELS),
                                       "quality_params": quality.PARAMS})
        else:
            self._send(HTTPStatus.NOT_FOUND, {"status": "error", "error": {"code": "invalid_request",
                                                                           "message": f"unknown path {self.path}"}})

    def do_POST(self):  # noqa: N802
        if not self._authorised():
            return
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length > MAX_BODY:
            self._send(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"i2_version": api.I2_VERSION, "status": "error",
                                                             "error": {"code": "invalid_request", "message": "body too large"}})
            return
        raw = self.rfile.read(length) if length else b""
        if self.path == "/shutdown":
            self._send(HTTPStatus.OK, {"status": "ok"})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        if self.path not in ("/segment", "/prepare"):
            self._send(HTTPStatus.NOT_FOUND, {"status": "error", "error": {"code": "invalid_request",
                                                                           "message": f"unknown path {self.path}"}})
            return
        try:
            req = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            self._send(HTTPStatus.BAD_REQUEST, {"i2_version": api.I2_VERSION, "status": "error",
                                                "error": {"code": "invalid_request", "message": f"invalid JSON: {exc}"}})
            return
        if self.path == "/prepare":
            self._send(HTTPStatus.OK, api.prepare(req))
        else:
            self._send(HTTPStatus.OK, api.segment(req, blocking=True))


def free_port(host: str = "127.0.0.1") -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((host, 0))
        return s.getsockname()[1]


def make_server(port: int = 0, token: str | None = None, host: str = "127.0.0.1",
                verbose: bool = False) -> ThreadingHTTPServer:
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("the segmentation service only listens on the local machine")
    srv = ThreadingHTTPServer((host, port), _Handler)
    srv.daemon_threads = True
    srv.token = token
    srv.verbose = verbose
    return srv


def serve(port: int = 0, token: str | None = None, preload: str | None = None, verbose: bool = False) -> None:
    srv = make_server(port, token, verbose=verbose)
    actual = srv.server_address[1]
    # the plugin waits for this line on stdout
    print(f"D5X_SEGMENT_READY port={actual}", flush=True)
    if preload:
        def _pre():
            try:
                backends.availability()
                if preload != "none":
                    backends.get_backend("geosam2").preload(preload)
            except Exception as exc:  # pragma: no cover - logged only
                print(f"preload failed: {exc}", file=sys.stderr, flush=True)
        threading.Thread(target=_pre, daemon=True).start()
    try:
        srv.serve_forever(poll_interval=0.2)
    finally:
        srv.server_close()
