# DTC (5X) - virtuelle Anycubic ACE 2 Pro (Mock / Simulator)
#
# Spricht auf Byte-Ebene dasselbe ACE-2-Protokoll wie das echte Geraet
# (Rahmen FF AA ... CRC16-Kermit FE, Nutzdaten Protobuf), so wie es der
# multiACE+-Codec (d5x_multiace/ace_protocol_v2.py) sendet und erwartet.
# Damit laeuft der echte Treiberpfad (Codec -> Transport -> Antwort) auch
# ohne Geraet: in pytest und in der Klipper-VM.
#
# Was simuliert wird (je Geraet 4 Faecher):
#   - Spule mit Restlaenge (mm); Sensor am Einlass meldet "leer", sobald
#     die Restlaenge 0 ist (Filament-Ende hat den Sensor passiert)
#   - Vorschub (feed), Rueckzug (rollback), Nachfoerderung (assist)
#   - Fehlerzustaende je Fach (z. B. 'stuck_error') zum Testen
#   - Trockner (Solltemperatur / Dauer), Temperatur, Feuchte
# Nicht simuliert: RFID-Inhalte, Firmware-Update, Daisy-Chain.
#
# Lizenz: GNU GPL v3 (nutzt Konstanten und Hilfsfunktionen aus multiACE+).
import time

from .d5x_multiace import ace_protocol_v2 as P

SLOT_READY, SLOT_FEEDING, SLOT_ROLLBACK, SLOT_ASSIST = 0, 1, 2, 3
SLOT_ERRORS = {
    "feed_error": 129,
    "rollback_error": 130,
    "assist_error": 131,
    "stuck_error": 133,
    "tangled_error": 134,
    "motor_error": 135,
}
FIL_EMPTY, FIL_UNKNOWN, FIL_IDENTIFIED = 0, 1, 2


def pb_bytes(field, data):
    return P.pb_varint((field << 3) | 2) + P.pb_varint(len(data)) + bytes(data)


def pb_str(field, text):
    return pb_bytes(field, text.encode("utf-8"))


def frame(flags, seq, cmd, payload):
    inner = bytearray(
        [flags, seq & 0xFF, (seq >> 8) & 0xFF, cmd & 0xFF, len(payload) & 0xFF]
    )
    inner.extend(payload)
    crc = P.crc16_kermit(bytes(inner))
    return (
        bytes(P.PREAMBLE)
        + bytes(inner)
        + bytes([crc & 0xFF, (crc >> 8) & 0xFF, P.END_MARKER])
    )


class VirtualSlot(object):
    def __init__(
        self, index, remain_mm=330000.0, material="PLA", color=(255, 255, 255)
    ):
        self.index = index
        self.remain_mm = float(
            remain_mm
        )  # Filament auf der Spule vor dem Sensor
        self.material = material
        self.color = tuple(color)
        self.state = SLOT_READY
        self.error = None  # Name aus SLOT_ERRORS oder None
        self.job_left = 0.0  # Restweg der laufenden Fahrt
        self.speed = 0.0
        self.fed_total = 0.0  # Summe aus dem Geraet heraus (mm)

    @property
    def present(self):
        return self.remain_mm > 0.0

    def status_code(self):
        if self.error:
            return SLOT_ERRORS[self.error]
        return self.state


class VirtualAce2(object):
    """Eine virtuelle ACE 2 Pro. clock(): Zeitquelle in Sekunden."""

    def __init__(
        self,
        uid=(0x11, 0x22, 0x33),
        clock=time.monotonic,
        firmware="V1.1.34-mock",
    ):
        self.uid = uid
        self.clock = clock
        self.firmware = firmware
        self.slots = [VirtualSlot(i) for i in range(4)]
        self.t_last = clock()
        self.dry_temp = 0
        self.dry_left_min = 0
        self.temp = 24
        self.humidity = 38
        self.assist_count = 0
        self.log = []  # (Zeit, Befehl, Parameter) fuer Tests

    # ------------------------------------------------ Physik
    def advance(self):
        now = self.clock()
        dt = max(0.0, now - self.t_last)
        self.t_last = now
        for s in self.slots:
            if s.state in (SLOT_FEEDING, SLOT_ROLLBACK) and not s.error:
                step = min(s.job_left, s.speed * dt)
                s.job_left -= step
                if s.state == SLOT_FEEDING:
                    take = min(step, s.remain_mm)
                    s.remain_mm -= take
                    s.fed_total += take
                    if s.remain_mm <= 0.0:
                        s.job_left = 0.0
                else:
                    s.remain_mm += step
                    s.fed_total -= step
                if s.job_left <= 1e-9:
                    s.state = SLOT_READY
        if self.dry_left_min > 0:
            self.dry_left_min = max(0, self.dry_left_min - dt / 60.0)

    def consume(self, index, mm):
        """Der Druckkopf zieht mm Filament aus Fach index (Nachfoerderung)."""
        self.advance()
        s = self.slots[index]
        take = min(max(mm, 0.0), s.remain_mm)
        s.remain_mm -= take
        s.fed_total += take
        return take

    # ------------------------------------------------ Testhilfen
    def set_remaining(self, index, mm):
        self.slots[index].remain_mm = float(mm)

    def set_error(self, index, name):
        self.slots[index].error = name

    def refill(self, index, mm=330000.0, material=None, color=None):
        s = self.slots[index]
        s.remain_mm = float(mm)
        s.error = None
        s.state = SLOT_READY
        if material:
            s.material = material
        if color:
            s.color = tuple(color)

    # ------------------------------------------------ Protokoll
    def handle(self, cmd, payload):
        """Antwort-Nutzdaten auf eine Anfrage."""
        self.advance()
        f = P.pb_decode(payload) if payload else {}

        def v(n, d=0):
            return P._fval(f, n, d)

        self.log.append((self.clock(), cmd, {k: v(k) for k in f}))
        C = P.Cmd
        if cmd == C.DISCOVER_DEVICE:
            return (
                P.pb_uint32(1, self.uid[0])
                + P.pb_uint32(2, self.uid[1])
                + P.pb_uint32(3, self.uid[2])
            )
        if cmd == C.GET_INFO:
            return pb_str(1, self.firmware) + pb_str(2, "boot-mock")
        if cmd == C.GET_STATUS:
            out = b""
            if self.dry_left_min > 0:
                dry = (
                    P.pb_uint32(1, 2)
                    + P.pb_uint32(2, self.dry_temp)
                    + P.pb_uint32(3, 0)
                    + P.pb_uint32(4, int(self.dry_left_min))
                )
                out += pb_bytes(2, dry)
            out += P.pb_uint32(3, self.temp) + P.pb_uint32(4, self.humidity)
            out += P.pb_uint32(7, self.assist_count)
            for s in self.slots:
                fil = FIL_UNKNOWN if s.present else FIL_EMPTY
                sub = P.pb_uint32(1, s.status_code()) + P.pb_uint32(2, fil)
                out += pb_bytes(9, sub)
            return out
        if cmd == C.FEED_OR_ROLLBACK:
            idx, speed, length, mode = v(1), v(2), v(3), v(4)
            if not 0 <= idx < 4:
                return P.pb_uint32(1, 2)
            s = self.slots[idx]
            if s.error:
                return P.pb_uint32(1, 3)
            if mode == P.FEED_MODE_ASSIST:
                s.state = SLOT_ASSIST
                self.assist_count += 1
                return P.pb_uint32(1, 0)
            if mode == P.FEED_MODE_FEED and not s.present:
                return P.pb_uint32(1, 4)  # kein Filament
            s.state = (
                SLOT_FEEDING if mode == P.FEED_MODE_FEED else SLOT_ROLLBACK
            )
            s.speed = float(max(speed, 1))
            s.job_left = float(length)
            return P.pb_uint32(1, 0)
        if cmd == C.STOP_FEED_OR_ROLLBACK:
            idx = v(1)
            if 0 <= idx < 4:
                s = self.slots[idx]
                s.state = SLOT_READY
                s.job_left = 0.0
            return P.pb_uint32(1, 0)
        if cmd == C.UPDATE_SPEED:
            idx = v(1)
            if 0 <= idx < 4:
                self.slots[idx].speed = float(v(2))
            return P.pb_uint32(1, 0)
        if cmd == C.DRYING:
            self.dry_temp, self.dry_left_min = v(1), v(2)
            return P.pb_uint32(1, 0)
        return P.pb_uint32(1, 0)


class MockSerial(object):
    """pyserial-aehnliche Schnittstelle vor einer VirtualAce2."""

    def __init__(self, device):
        self.device = device
        self.rx = bytearray()  # Host -> Geraet
        self.tx = bytearray()  # Geraet -> Host
        self.is_open = True
        self.drop_replies = False  # Testhilfe: Geraet antwortet nicht

    def write(self, data):
        if not self.is_open:
            raise IOError("mock port closed")
        self.rx.extend(data)
        self._process()
        return len(data)

    def _process(self):
        while True:
            start = self.rx.find(P.PREAMBLE)
            if start < 0:
                del self.rx[:]
                return
            del self.rx[:start]
            if len(self.rx) < P.HEADER_LEN:
                return
            plen = self.rx[6]
            total = P.HEADER_LEN + plen + P.TRAILER_LEN
            if len(self.rx) < total:
                return
            seq = self.rx[3] | (self.rx[4] << 8)
            cmd = self.rx[5]
            payload = bytes(self.rx[P.HEADER_LEN : P.HEADER_LEN + plen])
            del self.rx[:total]
            reply = self.device.handle(cmd, payload)
            if not self.drop_replies:
                self.tx.extend(frame(P.FLAG_RESPONSE, seq, cmd, reply))

    @property
    def in_waiting(self):
        return len(self.tx)

    def read(self, n=1):
        n = min(n, len(self.tx))
        out = bytes(self.tx[:n])
        del self.tx[:n]
        return out

    def reset_input_buffer(self):
        del self.tx[:]

    def close(self):
        self.is_open = False
