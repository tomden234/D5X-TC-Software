"""Messages to the phone (deploy/d5x/watch/dtc_push.py) without printer, network or phone.

The whole way, from the printer state to the notification in a real browser, is tested by handy-app/test/test_meldungen.py
(branch arbeitsstand)."""

import json
import pathlib
import sys
import time
from datetime import datetime, timezone

import pytest

pytest.importorskip("cryptography")
pytest.importorskip("PIL")
WATCH = pathlib.Path(__file__).resolve().parents[2] / "deploy/d5x/watch"
sys.path.insert(0, str(WATCH))
import dtc_push as P  # noqa: E402


def test_encryption_example_of_rfc_8291():
    """Appendix A of RFC 8291: same keys and salt must give exactly the published message."""
    private = P.ec.derive_private_key(
        int.from_bytes(
            P.unb64("yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw"), "big"
        ),
        P.ec.SECP256R1(),
    )
    body = P.encrypt(
        b"When I grow up, I want to be a watermelon",
        P.unb64(
            "BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4"
        ),
        P.unb64("BTBZMqHH6r4Tts7J_aSIgg"),
        private,
        P.unb64("DGv6ra1nlYgDCS1FRnbzlw"),
    )
    assert P.b64(body) == (
        "DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A_yl95bQpu6cVPTpK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN"
    )


@pytest.mark.parametrize(
    "hour, event, expected",
    [
        (23, "paused", False),
        (6, "paused", False),
        (7, "paused", True),
        (12, "paused", True),
        (23, "error", True),  # errors also at night
        (12, "cancelled", False),  # off by default
    ],
)
def test_switches_and_quiet_hours(hour, event, expected):
    s = P.clean_settings({"ruhe": True, "von": "22:00", "bis": "07:00"})
    now = datetime(2026, 12, 23, hour - 1, 30, tzinfo=timezone.utc)  # Berlin
    assert P.wants(s, event, now) is expected


def test_settings_from_the_phone_are_cleaned():
    s = P.clean_settings(
        {"an": {"paused": False, "x": True}, "von": "99:99", "zone": "Mars/X"}
    )
    assert set(s["an"]) == set(P.EVENTS) and s["an"]["paused"] is False
    assert s["von"] == "22:00"
    assert P.wants(dict(s, ruhe=True), "complete") in (True, False)


def test_reason_in_plain_words():
    text, todo = P.explain(
        "!! D5X station: bin full (200 pellets). Empty it, then"
    )
    assert text == "Auffangbehälter ist voll" and "leeren" in todo
    text, _ = P.explain(
        "Error evaluating 'gcode_macro T4:gcode': klippy.gcode.CommandError: DTC: T4 ist leer"
    )
    assert text == "DTC: T4 ist leer"
    assert P.explain("Werkzeug T1 nicht gegriffen")[1].startswith("Dock T1")


class Http:
    """Moonraker that knows one token."""

    def __call__(self, path, body=None, method=None, timeout=15, headers=None):
        assert path == "/access/user"
        assert headers["X-Real-IP"] == "192.0.2.1"
        if headers["Authorization"] != "Bearer gut":
            raise OSError("401")
        return {}


@pytest.fixture
def push(tmp_path):
    return P.Push(Http(), None, lambda u: b"", dict, str(tmp_path / "push"))


@pytest.mark.parametrize(
    "headers, expected",
    [
        ({}, True),
        ({"X-Real-IP": "192.168.1.5"}, True),
        ({"X-Real-IP": "100.101.102.103"}, False),
        ({"X-Forwarded-For": "192.168.1.5, 100.101.102.103"}, False),
        ({"X-Real-IP": "fd7a:115c:a1e0::1"}, False),
        ({"X-Real-IP": "Quatsch"}, False),
        ({"X-Real-IP": "100.1.1.1", "Authorization": "Bearer gut"}, True),
        ({"X-Real-IP": "100.1.1.1", "Authorization": "Bearer x"}, False),
    ],
)
def test_who_may_control(push, headers, expected):
    assert push.allowed(headers) is expected


def test_keys_stay_private_and_survive_a_restart(push, tmp_path):
    f = tmp_path / "push" / "push.json"
    assert f.stat().st_mode & 0o077 == 0
    again = P.Push(Http(), None, lambda u: b"", dict, str(tmp_path / "push"))
    assert P.public_bytes(again.key) == P.public_bytes(push.key)


def test_simulation_never_reaches_a_real_phone(push, monkeypatch):
    sent = []

    class Answer:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

        def read(self):
            return b""

    monkeypatch.setattr(
        P.urllib.request,
        "urlopen",
        lambda req, timeout: (sent.append(req.full_url), Answer())[1],
    )
    key = P.ec.generate_private_key(P.ec.SECP256R1())
    sub = {
        "endpoint": "https://push.example.invalid/x",
        "keys": {
            "p256dh": P.b64(P.public_bytes(key)),
            "auth": P.b64(b"0" * 16),
        },
    }
    assert P.clean_subscription(sub) == sub
    push.data["geraete"]["a"] = {"name": "echt", "sub": sub, "einst": {}}
    message = {"ereignis": "paused", "titel": "Druck pausiert"}
    monkeypatch.setenv("DTC_SIMULATION", "1")
    push.deliver("a", sub, message)
    assert sent == [] and not push.data["geraete"]["a"]["letzt"]["ok"]
    push.deliver("a", sub, dict(message, ereignis="test"))  # asked for by hand
    assert len(sent) == 1
    monkeypatch.setenv("DTC_SIMULATION", "0")
    monkeypatch.setattr(P.os.path, "exists", lambda p: False)
    push.deliver("a", sub, message)
    assert len(sent) == 2 and push.data["geraete"]["a"]["letzt"]["ok"]


def test_button_of_an_old_message_does_nothing(push):
    push.state, code = "paused", push.button("weiter")
    push.epoch += 1  # the print went on and stopped again since
    assert push.act(code)[0] == 409
    assert push.act("erfunden")[0] == 409


def test_pairing_code_expires(push):
    push.pair_codes["alt"] = time.time() - 1
    code, _, body = push.http("POST", "anmelden", {}, b'{"code": "alt"}')
    assert code == 403 and "abgelaufen" in json.loads(body)["fehler"]


def test_address_must_be_https(push, monkeypatch):
    monkeypatch.delenv("DTC_APP_URL", raising=False)
    with pytest.raises(ValueError):
        push.set_address("http://drucker/dtc/")
    push.set_address("https://drucker.netz.ts.net")
    assert push.address() == "https://drucker.netz.ts.net/dtc/"


def printer(state, alert=None):
    return {
        "print_stats": {"state": state, "filename": "teil.gcode", "info": {}},
        "webhooks": {"state": "ready"},
        "display_status": {"progress": 0.5},
        "d5x_ace": {"alert": alert or {}},
    }


def test_ace_problem_and_its_pause_are_one_message(push, monkeypatch):
    push.data["geraete"]["a"] = {
        "name": "h",
        "sub": {"endpoint": "x", "keys": {}},
        "einst": {},
    }
    got = []
    monkeypatch.setattr(push, "deliver", lambda p, s, m: got.append(m))
    monkeypatch.setattr(push, "last_error", lambda: "")
    steps = [printer("standby"), printer("printing")]
    alert = {
        "reason": "ace_error",
        "head": 3,
        "message": "T3: Filament klemmt. Druck pausiert.",
        "pause": True,
        "time": 1.0,
    }
    steps += [printer("printing", alert), printer("paused", alert)]
    steps += [printer("printing", alert), printer("paused", alert)]
    for s in steps:
        monkeypatch.setattr(push, "query", lambda s=s: s)
        push.step()
        time.sleep(0.05)
    assert [m["titel"] for m in got] == [
        "Filament: bitte nachsehen",
        "Druck pausiert",  # after resuming: a new pause is news again
    ]
    assert "klemmt" in got[0]["text"] and got[0]["knopf"] == "weiter"


def test_pause_button_goes_through_moonraker(push, monkeypatch):
    # Klipper itself holds at once and reads "paused" (d5x_instant); a d5x/hold past it left the job "printing",
    # and the "Weiter" of the message was then refused
    calls = []
    monkeypatch.setattr(push, "call", lambda path, *a, **k: calls.append(path))
    push.state = "printing"
    assert push.act(push.button("pause"))[0] == 200
    assert calls == ["/printer/print/pause"]


def test_impact_is_told_once_and_the_print_goes_on(push, monkeypatch):
    push.data["geraete"]["a"] = {
        "name": "h",
        "sub": {"endpoint": "x", "keys": {}},
        "einst": {},
    }
    got = []
    monkeypatch.setattr(push, "deliver", lambda p, s, m: got.append(m))
    alert = {
        "zeit": "2026-12-23 22:00:00",
        "nummer": 1,
        "message": "Stoß gespürt: T1, 889 g. Der Druck läuft weiter.",
    }
    before = dict(printer("printing"), d5x_anstoss={"alert": None})
    after = dict(printer("printing"), d5x_anstoss={"alert": alert})
    for s in [before, before, after, after]:
        monkeypatch.setattr(push, "query", lambda s=s: s)
        push.step()
        time.sleep(0.05)
    assert [m["titel"] for m in got] == ["Stoß gespürt"]
    assert "läuft weiter" in got[0]["text"]
    assert push.issue is None  # no window over the app: nobody has to act
