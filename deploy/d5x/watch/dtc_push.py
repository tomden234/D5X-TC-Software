"""DTC (5X): messages to the phone app as Web Push (RFC 8030, 8188, 8291, 8292). Part of dtc_watch.py.

Printer PC -> push service of the phone's browser -> phone, also while the app is closed. The text is encrypted for the
one phone; the push service cannot read it. The camera picture is not sent: the message carries its address and the
phone fetches it from the printer. Keys, paired phones and their switches live in DTC_DATA/push (never in the repo).

Everything a phone may do hangs on a random secret: the pairing code (once, 10 minutes), the secret of the phone,
the code of one button (only as long as that pause lasts), the name of one picture.

In the simulation (virtual boards) events are only delivered to a push service on this machine, never to a real phone.
Only the test message, which somebody has to ask for, is.
"""

import base64
import hashlib
import hmac
import io
import ipaddress
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zoneinfo
from datetime import datetime

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import (
    decode_dss_signature,
)
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from PIL import Image

# event -> switched on when a phone is new (Tom 22.12., choice 2B)
EVENTS = {
    "complete": True,
    "error": True,
    "paused": True,
    "erste_schicht": True,
    "runout": True,
    "fehlererkennung": True,
    "stoss": True,
    "gestartet": False,
    "cancelled": False,
    "offline": False,
    "wartung": False,
}
TITLES = {
    "complete": "Druck fertig",
    "error": "Druckfehler",
    "paused": "Druck pausiert",
    "erste_schicht": "Erste Schicht fertig",
    "runout": "Filament leer",
    "fehlererkennung": "Fehler erkannt",
    "stoss": "Stoß gespürt",
    "gestartet": "Druck gestartet",
    "cancelled": "Druck abgebrochen",
    "offline": "Drucker nicht erreichbar",
    "wartung": "Wartung fällig",
    "test": "Testmeldung",
}
PAIR_SECONDS = 600
CODE_SECONDS = 12 * 3600
SHORT_LIVED = (
    "erste_schicht",
    "gestartet",
)  # pointless hours later: the push service drops them
OFFLINE_AFTER = 30.0  # a normal restart of Klipper takes less
HINT_WAIT = (
    2.5  # a macro's text may be the reason of the pause that follows at once
)
SAME_STOP = (
    120.0  # a pause this soon after its cause (runout, camera) is no news
)
KEEP_PICTURES = 20
# Clients that Moonraker trusts too (moonraker.conf). Not Tailscale (100.64.0.0/10, fd7a:...): those must show a login.
HOME_NETS = [
    ipaddress.ip_network(n)
    for n in (
        "127.0.0.0/8",
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
        "::1/128",
    )
]


def b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def unb64(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


# --- Web Push --------------------------------------------------------------
def public_bytes(key):
    return key.public_key().public_bytes(
        serialization.Encoding.X962,
        serialization.PublicFormat.UncompressedPoint,
    )


def encrypt(text, p256dh, auth, private=None, salt=None):
    """Body of a push message, content encoding aes128gcm (RFC 8291, one record)."""
    private = private or ec.generate_private_key(ec.SECP256R1())
    salt = salt or os.urandom(16)
    phone = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), p256dh)
    own = public_bytes(private)

    def hkdf(salt, key, info, length):
        return HKDF(hashes.SHA256(), length, salt, info).derive(key)

    secret = hkdf(
        auth,
        private.exchange(ec.ECDH(), phone),
        b"WebPush: info\0" + p256dh + own,
        32,
    )
    key = hkdf(salt, secret, b"Content-Encoding: aes128gcm\0", 16)
    nonce = hkdf(salt, secret, b"Content-Encoding: nonce\0", 12)
    head = salt + (4096).to_bytes(4, "big") + bytes([len(own)]) + own
    return head + AESGCM(key).encrypt(nonce, text + b"\x02", None)


def vapid(endpoint, private):
    """Authorization header (RFC 8292): proves that all messages come from the same printer."""
    parts = urllib.parse.urlsplit(endpoint)
    claims = {
        "aud": "%s://%s" % (parts.scheme, parts.netloc),
        "exp": int(time.time()) + 12 * 3600,
        "sub": "mailto:dtc-control@example.com",
    }
    text = ".".join(
        b64(json.dumps(x, separators=(",", ":")).encode())
        for x in ({"typ": "JWT", "alg": "ES256"}, claims)
    )
    r, s = decode_dss_signature(
        private.sign(text.encode(), ec.ECDSA(hashes.SHA256()))
    )
    sig = b64(r.to_bytes(32, "big") + s.to_bytes(32, "big"))
    return "vapid t=%s.%s, k=%s" % (text, sig, b64(public_bytes(private)))


def is_local(endpoint):
    return urllib.parse.urlsplit(endpoint).hostname in (
        "127.0.0.1",
        "localhost",
    )


def simulation():
    return (
        os.environ.get("DTC_SIMULATION") == "1"
        or os.path.exists("/tmp/klipper_sim_octopus")
        or os.path.exists("/tmp/klipper_sim_kraken")
    )


def wants(settings, event, now=None):
    """Does this phone want this event now? Its switches and its quiet hours (in its own time zone); errors always pass."""
    if event == "test":
        return True
    if not (settings.get("an") or {}).get(event, EVENTS[event]):
        return False
    if event == "error" or not settings.get("ruhe"):
        return True
    try:
        zone = zoneinfo.ZoneInfo(settings.get("zone") or "Europe/Berlin")
    except (zoneinfo.ZoneInfoNotFoundError, ValueError):
        zone = None
    now = (now or datetime.now().astimezone()).astimezone(zone)

    def minutes(text):
        h, m = str(text).split(":")[:2]
        return int(h) * 60 + int(m)

    n = now.hour * 60 + now.minute
    a, b = (
        minutes(settings.get("von") or "22:00"),
        minutes(settings.get("bis") or "07:00"),
    )
    quiet = a <= n < b if a <= b else n >= a or n < b
    return not quiet


def clean_settings(s):
    """Only what the app may set, in the expected form."""
    s = s if isinstance(s, dict) else {}
    on = s.get("an") if isinstance(s.get("an"), dict) else {}
    out = {"an": {e: bool(on.get(e, EVENTS[e])) for e in EVENTS}}
    out["ruhe"] = bool(s.get("ruhe"))
    for k, default in (("von", "22:00"), ("bis", "07:00")):
        v = str(s.get(k) or "")
        out[k] = v if re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", v) else default
    out["zone"] = str(s.get("zone") or "Europe/Berlin")[:64]
    return out


def clean_subscription(s):
    """The browser's subscription, checked: a bad one must fail when pairing, not when the first message is due."""
    if not s:
        return None
    url, keys = str(s.get("endpoint") or ""), s.get("keys") or {}
    p256dh, auth = str(keys.get("p256dh") or ""), str(keys.get("auth") or "")
    allowed = url.startswith("https://") or (simulation() and is_local(url))
    if not allowed or len(url) > 2000:
        raise ValueError("Adresse des Push-Dienstes ungültig")
    ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), unb64(p256dh))
    if len(unb64(auth)) != 16:
        raise ValueError("Schlüssel des Handys ungültig")
    return {"endpoint": url, "keys": {"p256dh": p256dh, "auth": auth}}


# --- what to say -----------------------------------------------------------
# (found in the reason, reason in plain words or None = as it is, what to do)
HINTS = [
    (
        r"bin full",
        "Auffangbehälter ist voll",
        "Behälter leeren und am Drucker bestätigen, dann „Weiter“.",
    ),
    (
        r"filament|runout|spule",
        None,
        "Neue Spule einlegen, dann „Weiter“.",
    ),
    (
        r"\bT(\d)\b.*(gegriffen|dock)|(gegriffen|dock).*\bT(\d)\b",
        None,
        "Dock T%s prüfen, dann „Weiter“.",
    ),
    (r"t(ü|ue)r", None, "Tür schließen, dann „Weiter“."),
]


def explain(reason):
    """(reason in plain words, what to do)"""
    reason = re.sub(r"^(!!|//)\s*", "", (reason or "").strip()).split("\n")[0]
    reason = re.sub(r"^Error evaluating '[^']*': ([\w.]+: )?", "", reason)
    for pattern, plain, todo in HINTS:
        m = re.search(pattern, reason, re.IGNORECASE)
        if m:
            if "%s" in todo:
                todo = todo % next(g for g in m.groups() if g and g.isdigit())
            return plain or reason, todo
    return reason, "Am Drucker nachsehen, dann „Weiter“."


class Push:
    """Paired phones, sending, and the printer state that messages are made of."""

    def __init__(self, call, klippy_call, picture, cameras, folder, due=None):
        self.call, self.klippy_call = call, klippy_call
        self.picture, self.cameras, self.due = picture, cameras, due
        self.file = os.path.join(folder, "push.json")
        self.pictures = os.path.join(folder, "bilder")
        os.makedirs(self.pictures, exist_ok=True)
        os.chmod(folder, 0o700)
        self.lock = threading.RLock()
        self.data = {"geraete": {}, "adresse": ""}
        if os.path.exists(self.file):
            with open(self.file) as f:
                self.data.update(json.load(f))
        if not self.data.get("schluessel"):
            key = ec.generate_private_key(ec.SECP256R1())
            self.data["schluessel"] = b64(
                key.private_numbers().private_value.to_bytes(32, "big")
            )
            self.save()
        self.key = ec.derive_private_key(
            int.from_bytes(unb64(self.data["schluessel"]), "big"),
            ec.SECP256R1(),
        )
        self.pair_codes = {}  # code -> valid until
        self.codes = {}  # button code -> (what, epoch, valid until)
        self.epoch = 0  # counts up whenever a pause or a print is over: older buttons do nothing any more
        self.state, self.job, self.layer = None, "", None
        self.gone_since, self.gone_told = None, False
        self.ace_seen = self.detect_seen = self.knock_seen = None
        self.hints = []  # [time, level, text] handed over by d5x_komfort (macros)
        self.issue = None  # what the app shows in its window
        self.told = {}  # event -> (time, epoch, phones): a pause caused by a told event is not told twice

    def save(self):
        with self.lock:
            tmp = self.file + ".neu"
            with open(
                os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w"
            ) as f:
                json.dump(self.data, f, indent=1)
            os.replace(tmp, self.file)

    # --- sending
    def snapshot(self):
        """Picture of the overview camera; a slow camera must not hold up the message."""
        out = []

        def fetch():
            try:
                urls = self.cameras()
                if urls:
                    out.append(
                        self.picture(
                            urls.get("K1") or next(iter(urls.values()))
                        )
                    )
            except Exception as e:
                print("Meldung ohne Bild:", e, flush=True)

        t = threading.Thread(target=fetch, daemon=True)
        t.start()
        t.join(2.0)
        return out[0] if out else None

    def store_picture(self, jpeg):
        try:
            img = Image.open(io.BytesIO(jpeg)).convert("RGB")
        except Exception as e:
            print("Meldung ohne Bild:", e, flush=True)
            return ""
        img.thumbnail((960, 720))
        name = secrets.token_urlsafe(18) + ".jpg"
        img.save(os.path.join(self.pictures, name), "JPEG", quality=78)
        files = [
            os.path.join(self.pictures, f) for f in os.listdir(self.pictures)
        ]
        for old in sorted(files, key=os.path.getmtime)[:-KEEP_PICTURES]:
            os.remove(old)
        return "/instant/push/bild/" + name

    def button(self, what):
        with self.lock:
            now = time.time()
            self.codes = {k: v for k, v in self.codes.items() if v[2] > now}
            code = secrets.token_urlsafe(16)
            self.codes[code] = (what, self.epoch, now + CODE_SECONDS)
            return code

    def send(
        self,
        event,
        text="",
        button=None,
        jpeg=None,
        todo="",
        title=None,
        instead=(),
        only=None,
    ):
        """Tell every phone that wants this event. instead: phones that were just told one of these events are left out."""
        now = time.time()
        with self.lock:
            skip = set()
            for e in instead:
                t, epoch, ids = self.told.get(e, (0, -1, ()))
                if epoch == self.epoch and now - t < SAME_STOP:
                    skip.update(ids)
            phones = [
                (i, dict(g))
                for i, g in self.data["geraete"].items()
                if g.get("sub")
                and i not in skip
                and (only is None or i == only)
                and wants(g.get("einst") or {}, event)
            ]
            self.told[event] = (now, self.epoch, {i for i, _ in phones})
        jpeg = jpeg or self.snapshot()
        message = {
            "ereignis": event,
            "titel": title or TITLES[event],
            "text": text,
            "tun": todo,
            "bild": self.store_picture(jpeg) if jpeg else "",
            "zeit": now,
            # one place on the phone for everything about the same stop: the newer message replaces the older one
            "tag": "halt"
            if event in ("paused", "runout", "fehlererkennung")
            else event,
            "knopf": button or "",
            "code": self.button(button) if button else "",
        }
        for i, g in phones:
            threading.Thread(
                target=self.deliver, args=(i, g["sub"], message), daemon=True
            ).start()
        return message, len(phones)

    def deliver(self, phone, sub, message):
        event, url = message["ereignis"], sub["endpoint"]
        if simulation() and not is_local(url) and event != "test":
            return self.note(
                phone, False, "Simulation: nicht ans Handy geschickt"
            )
        body = encrypt(
            json.dumps(message, ensure_ascii=False).encode(),
            unb64(sub["keys"]["p256dh"]),
            unb64(sub["keys"]["auth"]),
        )
        error = ""
        for wait in (0, 2, 10, 30):
            time.sleep(wait)
            req = urllib.request.Request(
                url,
                data=body,
                method="POST",
                headers={
                    "Content-Type": "application/octet-stream",
                    "Content-Encoding": "aes128gcm",
                    "TTL": "900" if event in SHORT_LIVED else "43200",
                    "Urgency": "high",
                    "Authorization": vapid(url, self.key),
                },
            )
            try:
                with urllib.request.urlopen(req, timeout=15) as r:
                    r.read()
                return self.note(phone, True, message["titel"])
            except urllib.error.HTTPError as e:
                error = "Push-Dienst: %d" % e.code
                if e.code in (404, 410):  # the phone gave up this subscription
                    with self.lock:
                        g = self.data["geraete"].get(phone)
                        if g and (g.get("sub") or {}).get("endpoint") == url:
                            g["sub"] = None
                    return self.note(
                        phone,
                        False,
                        "Meldungen am Handy abgelaufen: App einmal öffnen",
                    )
                if e.code != 429 and e.code < 500:
                    break
            except OSError as e:
                error = "Kein Internet: %s" % e
        print("push:", error, flush=True)
        self.note(phone, False, error)

    def note(self, phone, ok, text):
        with self.lock:
            g = self.data["geraete"].get(phone)
            if g:
                g["letzt"] = {"t": time.time(), "ok": ok, "text": text}
                self.save()

    # --- printer state -> messages
    def run(self):
        while True:
            try:
                self.step()
            except Exception as e:
                print("Meldungen:", repr(e), flush=True)
            time.sleep(1)

    def query(self):
        """State of the printer, None while Moonraker or Klipper is away."""
        try:
            return self.call(
                "/printer/objects/query?print_stats&webhooks&virtual_sdcard&display_status&d5x_ace&d5x_fehlererkennung&d5x_anstoss",
                timeout=5,
            )["status"]
        except (OSError, ValueError, KeyError):
            return None

    def step(self):
        st = self.query()
        host = ((st or {}).get("webhooks") or {}).get("state")
        if st is None or host in ("startup", "error"):
            return self.away()
        self.gone_since, self.gone_told = None, False
        ps = st.get("print_stats") or {}
        state, job = ps.get("state") or "standby", ps.get("filename") or ""
        reason = ps.get("message") or ""
        if host == "shutdown":
            state, reason = (
                "shutdown",
                st["webhooks"].get("state_message") or "",
            )
        old, self.state = self.state, state
        layer = (ps.get("info") or {}).get("current_layer")
        progress = (st.get("display_status") or {}).get("progress")
        if progress is None:
            progress = (st.get("virtual_sdcard") or {}).get("progress") or 0
        self.job = os.path.splitext(os.path.basename(job))[0] or self.job
        if old is None:  # just started: only take note of how things are
            self.layer = layer
            self.ace_seen = ((st.get("d5x_ace") or {}).get("alert") or {}).get(
                "time"
            )
            self.detect_seen = (st.get("d5x_fehlererkennung") or {}).get(
                "last_event"
            )
            self.knock_seen = self.knock(st)[0]
            return
        if state != old and (old == "paused" or state != "paused"):
            with self.lock:
                self.epoch += 1  # buttons of older messages stop working
            self.issue = None
        self.events(st, old, state, reason, layer, round(progress * 100))
        self.layer = layer if state in ("printing", "paused") else None

    def away(self):
        now = time.time()
        self.gone_since = self.gone_since or now
        if (
            self.state is not None
            and not self.gone_told
            and now - self.gone_since >= OFFLINE_AFTER
        ):
            self.gone_told = True
            busy = self.state in ("printing", "paused")
            self.send(
                "offline",
                "Klipper antwortet nicht"
                + (", ein Druck lief gerade." if busy else "."),
            )

    def events(self, st, old, state, reason, layer, percent):
        running = {"printing": "pause", "paused": "weiter"}.get(state)
        at = " · %d %%" % percent
        with self.lock:
            hints, self.hints = self.hints, []
        # causes first, then the pause they lead to
        alert = (st.get("d5x_ace") or {}).get("alert") or {}
        if alert.get("time") != self.ace_seen:
            self.ace_seen = alert.get("time")
            why = str(alert.get("reason") or "")
            text = alert.get("message") or "Werkzeug T%s" % alert.get("head")
            # d5x_ace: alert.pause says that the print stops for this and somebody has to come
            if re.search("runout|swap", why):
                self.tell(
                    "runout",
                    text + at,
                    running,
                    todo=""
                    if "pause" in alert
                    else "Neue Spule einlegen, dann „Weiter“.",
                    instead=["paused"],
                )
            elif why and alert.get("pause"):  # jammed, ACE silent, slot empty
                self.tell(
                    "paused",
                    text + (at if running else ""),
                    running and "weiter",
                    title="Filament: bitte nachsehen",
                )
                self.told["ace"] = self.told["paused"]
        seen = (st.get("d5x_fehlererkennung") or {}).get("last_event")
        if seen != self.detect_seen:
            self.detect_seen = seen
            if seen:
                self.tell(
                    "fehlererkennung",
                    str(seen) + at,
                    running,
                    todo="Bild ansehen, dann entscheiden.",
                )
        seen, text = self.knock(st)
        if seen != self.knock_seen:
            self.knock_seen = seen
            if seen:  # the print goes on, so no window in the app: send() instead of tell()
                self.send("stoss", text + at, running, todo="Bild ansehen.")
        if state != old:
            text = next((h[2] for h in reversed(hints)), "") or reason
            if state == "paused":
                plain, todo = explain(text or self.last_error())
                self.tell(
                    "paused",
                    (plain or self.job) + at,
                    "weiter",
                    todo=todo,
                    instead=["runout", "fehlererkennung", "ace"],
                )
                hints = []
            elif state in ("error", "shutdown"):
                self.tell(
                    "error",
                    explain(text)[0] or self.job,
                    title="Not-Aus / Drucker gestoppt"
                    if state == "shutdown"
                    else None,
                    todo="Am Drucker nachsehen. Fortsetzen geht nicht.",
                )
                hints = []
            elif state == "complete":
                self.send("complete", self.job)
                names = self.due() if self.due else []
                if names:
                    self.send("wartung", ", ".join(names))
            elif state == "cancelled":
                self.send("cancelled", self.job + at)
            elif state == "printing" and old != "paused":
                self.send("gestartet", self.job, "pause")
        elif (
            state == "printing"
            and layer
            and layer >= 2
            and (self.layer or 0) < 2
        ):
            self.send("erste_schicht", self.job + at, "pause")
        # texts of macros that did not lead to a pause or an error
        for h in hints:
            if time.time() - h[0] < HINT_WAIT:
                with self.lock:
                    self.hints.insert(0, h)
                continue
            event = (
                "runout"
                if re.search("spule|filament", h[2], re.IGNORECASE)
                else "error"
                if h[1] == "error"
                else "paused"
            )
            self.send(event, h[2], running, title="Bitte nachsehen")

    @staticmethod
    def knock(st):
        """(which one, text) of the last warning of the impact watch d5x_anstoss, (None, "") without one"""
        alert = (st.get("d5x_anstoss") or {}).get("alert") or {}
        if not alert:
            return None, ""
        return (alert.get("zeit"), alert.get("nummer")), alert.get(
            "message", ""
        )

    def tell(
        self,
        event,
        text,
        button=None,
        todo="",
        title=None,
        instead=(),
        jpeg=None,
    ):
        """send() and keep it for the window in the app."""
        message, _ = self.send(event, text, button, jpeg, todo, title, instead)
        if (
            self.issue
            and event == "paused"
            and instead
            and time.time() - self.issue["zeit"] < SAME_STOP
        ):
            return  # the cause is already there and says more
        self.issue = {
            k: message[k]
            for k in ("ereignis", "titel", "text", "tun", "bild", "zeit")
        }

    def last_error(self):
        """The error that a macro printed just before it paused."""
        try:
            store = self.call("/server/gcode_store?count=30", timeout=3)[
                "gcode_store"
            ]
        except (OSError, ValueError, KeyError):
            return ""
        for line in reversed(store):
            if (
                line["message"].startswith("!!")
                and time.time() - line["time"] < 60
            ):
                return line["message"]
        return ""

    def alarm(self, cam, jpeg, pauses):
        """The camera watcher saw a failed print. Called before it pauses: that can take a whole tool change."""
        self.tell(
            "fehlererkennung",
            "Kamera %s sieht einen Fehldruck. %s"
            % (
                cam,
                "Der Druck wird pausiert."
                if pauses
                else "Der Druck läuft weiter.",
            ),
            "weiter" if pauses else "pause",
            todo="Bild ansehen. Sieht es gut aus: „Weiter“."
            if pauses
            else "Bild ansehen, dann entscheiden.",
            jpeg=jpeg,
        )

    # --- buttons of a message
    def act(self, code):
        with self.lock:
            what, epoch, until = self.codes.get(code, ("", -1, 0))
            if epoch != self.epoch or until < time.time():
                return 409, {
                    "fehler": "Diese Meldung ist überholt. Bitte die App öffnen."
                }
            wanted = "paused" if what == "weiter" else "printing"
            if self.state != wanted:
                return 409, {
                    "fehler": "Der Druck ist noch nicht pausiert. Gleich noch einmal versuchen."
                    if what == "weiter"
                    else "Der Druck läuft gerade nicht."
                }
            del self.codes[code]  # one tap, one command
        out = []

        def work():
            try:
                # "pause" too: Klipper holds at once itself (also during the start macro) and then reads "paused",
                # so the next message offers "Weiter". A hold past Moonraker would leave the job "printing".
                self.call(
                    "/printer/print/"
                    + ("resume" if what == "weiter" else "pause"),
                    {},
                    "POST",
                    900,
                )
                out.append("")
            except Exception as e:
                text = str(e)
                if isinstance(e, urllib.error.HTTPError):
                    try:
                        text = json.loads(e.read())["error"]["message"]
                    except (ValueError, KeyError, TypeError):
                        pass
                if text in (
                    "",
                    "Unknown",
                ):  # Klipper's reason is only in the console
                    text = explain(self.last_error())[0] or "unbekannt"
                out.append(text)
                if done.is_set():  # the phone was already told "started"
                    self.send(
                        "paused",
                        "Fortsetzen hat nicht geklappt: " + out[0][:200],
                        "weiter",
                    )

        done = threading.Event()
        t = threading.Thread(target=work, daemon=True)
        t.start()
        t.join(
            3.0
        )  # heating up takes minutes; an immediate refusal is reported at once
        if out and out[0]:
            return 502, {"fehler": "Hat nicht geklappt: " + out[0][:200]}
        done.set()
        return 200, {
            "ok": True,
            "text": "Der Druck wird fortgesetzt."
            if what == "weiter"
            else "Der Druck hält an.",
        }

    # --- pairing
    def address(self):
        """HTTPS address of the app: set by hand, or what Tailscale serves on this PC."""
        fixed = os.environ.get("DTC_APP_URL") or self.data.get("adresse")
        if fixed or not shutil.which("tailscale"):
            return fixed or ""
        try:

            def ask(*args):
                return json.loads(
                    subprocess.run(
                        ["tailscale", *args, "--json"],
                        capture_output=True,
                        timeout=3,
                    ).stdout
                    or b"{}"
                )

            name = ask("status")["Self"]["DNSName"].rstrip(".")
            return (
                "https://%s/dtc/" % name
                if name and ask("serve", "status").get("Web")
                else ""
            )
        except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
            return ""

    def set_address(self, url):
        url = str(url or "").strip()
        parts = urllib.parse.urlsplit(url)
        if url and not (
            parts.hostname
            and (
                parts.scheme == "https"
                or (parts.scheme == "http" and is_local(url))
            )
        ):
            raise ValueError("Die Adresse muss mit https:// beginnen")
        if url and parts.path in ("", "/"):
            url = url.rstrip("/") + "/dtc/"
        with self.lock:
            self.data["adresse"] = (
                url if url.endswith("/") or not url else url + "/"
            )
            self.save()

    def pair_start(self):
        import segno

        address = self.address()
        if not address:
            raise ValueError("Die HTTPS-Adresse der App fehlt")
        code, now = secrets.token_urlsafe(16), time.time()
        with self.lock:
            self.pair_codes = {
                k: v for k, v in self.pair_codes.items() if v > now
            }
            self.pair_codes[code] = now + PAIR_SECONDS
        url = address + "#koppeln=" + code
        qr = segno.make(url, error="m", micro=False).svg_data_uri(
            scale=8, border=4, light="#fff", dark="#000"
        )
        return {"url": url, "qr": qr, "sekunden": PAIR_SECONDS}

    def pair(self, body):
        """The phone brings the code of the QR picture. It gets an account of its own at Moonraker, so nobody has to
        type a password and "Trennen" really takes the access away."""
        code = str(body.get("code") or "")
        sub = clean_subscription(body.get("sub"))
        with self.lock:
            if self.pair_codes.get(code, 0) < time.time():
                raise PermissionError(
                    "Der QR-Code ist abgelaufen oder schon benutzt. Bitte einen neuen anzeigen."
                )
            del self.pair_codes[code]
        phone, secret, password = (
            secrets.token_hex(4),
            secrets.token_urlsafe(24),
            secrets.token_urlsafe(24),
        )
        account = self.call(
            "/access/user",
            {"username": "handy-" + phone, "password": password},
            "POST",
        )
        old = body.get("alt") or {}
        if self.known(old):  # the same phone scanned again
            self.remove(old["id"])
        with self.lock:
            self.data["geraete"][phone] = {
                "name": re.sub(r"\s+", " ", str(body.get("name") or "Handy"))[
                    :40
                ],
                "seit": time.time(),
                "geheim": hashlib.sha256(secret.encode()).hexdigest(),
                "einst": clean_settings(body.get("einst")),
                "sub": sub,
            }
            self.save()
        return {
            "id": phone,
            "geheim": secret,
            "user": account["username"],
            "pass": password,
            "refresh": account["refresh_token"],
        }

    def known(self, body):
        g = self.data["geraete"].get(str(body.get("id") or ""))
        given = hashlib.sha256(
            str(body.get("geheim") or "").encode()
        ).hexdigest()
        return bool(g) and hmac.compare_digest(g["geheim"], given)

    def change(self, body):
        if not self.known(body):
            raise PermissionError("Dieses Handy ist nicht mehr verbunden")
        sub = clean_subscription(body.get("sub"))
        with self.lock:
            g = self.data["geraete"][body["id"]]
            if "sub" in body:
                g["sub"] = sub
            if "einst" in body:
                g["einst"] = clean_settings(body["einst"])
            self.save()
        return {"ok": True}

    def remove(self, phone):
        with self.lock:
            if not self.data["geraete"].pop(phone, None):
                return
            self.save()
        try:
            self.call(
                "/access/user?username=handy-" + urllib.parse.quote(phone),
                method="DELETE",
            )
        except urllib.error.HTTPError as e:
            if e.code != 400:  # 400: this account is already gone
                raise

    def overview(self):
        return {
            "adresse": self.address(),
            "simulation": simulation(),
            "geraete": [
                {
                    "id": i,
                    "name": g["name"],
                    "seit": g["seit"],
                    "meldungen": bool(g.get("sub")),
                    "letzt": g.get("letzt"),
                }
                for i, g in self.data["geraete"].items()
            ],
        }

    # --- web server (nginx: /instant/push/... -> /push/...)
    OPEN = (
        "schluessel",
        "bild",
        "anmelden",
        "aendern",
        "abmelden",
        "aktion",
    )  # these bring their own secret

    def allowed(self, headers):
        """Like Moonraker: the home network is trusted, everybody else (Tailscale) has to be logged in.
        A proxy on this PC does not make its visitors local."""
        ip = (
            headers.get("X-Real-IP")
            or (headers.get("X-Forwarded-For") or "").split(",")[-1].strip()
        )
        if not ip:
            return True  # from this PC, not through nginx
        try:
            if any(ipaddress.ip_address(ip) in n for n in HOME_NETS):
                return True
        except ValueError:
            return False
        token = headers.get("Authorization") or ""
        if not token.startswith("Bearer "):
            return False
        try:
            # ask Moonraker as a stranger, so that only the token counts
            self.call(
                "/access/user",
                timeout=5,
                headers={"Authorization": token, "X-Real-IP": "192.0.2.1"},
            )
            return True
        except (OSError, ValueError, KeyError):
            return False

    def http(self, method, path, headers, body):
        """(status, content type, bytes)"""
        try:
            code, out = self.route(method, path, headers, body)
        except PermissionError as e:
            code, out = 403, {"fehler": str(e)}
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            code, out = 400, {"fehler": str(e)}
        except OSError as e:
            code, out = 502, {"fehler": "Moonraker: %s" % e}
        if isinstance(out, bytes):
            return code, "image/jpeg", out
        return (
            code,
            "application/json",
            json.dumps(out, ensure_ascii=False).encode(),
        )

    def route(self, method, path, headers, body):
        what, _, rest = path.partition("/")
        if what not in self.OPEN and not self.allowed(headers):
            return 401, {"fehler": "Anmeldung nötig"}
        if method == "GET":
            if what == "schluessel":
                return 200, {"schluessel": b64(public_bytes(self.key))}
            if what == "bild":
                if not re.fullmatch(
                    r"[A-Za-z0-9_-]{24}\.jpg", rest
                ) or not os.path.exists(os.path.join(self.pictures, rest)):
                    return 404, {"fehler": "Bild nicht mehr da"}
                with open(os.path.join(self.pictures, rest), "rb") as f:
                    return 200, f.read()
            if what == "geraete":
                return 200, self.overview()
            if what == "letzte":
                return 200, {"meldung": self.issue}
            return 404, {"fehler": "unbekannt"}
        # a foreign web page open in a browser at home must not be able to pair or remove phones
        origin = headers.get("Origin")
        if (
            what not in self.OPEN
            and origin
            and urllib.parse.urlsplit(origin).netloc != headers.get("Host")
        ):
            return 403, {"fehler": "fremde Seite"}
        data = json.loads(body or b"{}")
        if not isinstance(data, dict):
            raise ValueError("JSON-Objekt erwartet")
        if what == "anmelden":
            return 200, self.pair(data)
        if what == "aendern":
            return 200, self.change(data)
        if what == "abmelden":
            if self.known(data):
                self.remove(data["id"])
            return 200, {"ok": True}
        if what == "aktion":
            return self.act(str(data.get("code") or ""))
        if what == "koppeln":
            return 200, self.pair_start()
        if what == "adresse":
            self.set_address(data.get("url"))
            return 200, self.overview()
        if what == "trennen":
            self.remove(str(data.get("id") or ""))
            return 200, self.overview()
        if what == "test":
            text = "Das Handy ist verbunden." + (
                " (Simulation)" if simulation() else ""
            )
            _, n = self.send("test", text, only=data.get("id"))
            return 200, {"handys": n}
        if what == "senden":  # d5x_komfort hands over the texts of macros
            if headers.get("X-Real-IP") or headers.get("X-Forwarded-For"):
                return 403, {"fehler": "nur vom Drucker selbst"}
            level, text = (
                str(data.get("level")),
                str(data.get("message") or "")[:300],
            )
            if text and level in ("warn", "error"):
                with self.lock:
                    self.hints.append([time.time(), level, text])
            return 200, {"ok": True}
        return 404, {"fehler": "unbekannt"}
