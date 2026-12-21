#!/usr/bin/env python3
# D5XSlicer (DTC) - Stichproben-Profil eines Threads unter Windows (x64), ohne Zusatzprogramme.
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
"""
Wozu: Wenn der Slicer auf einem Rechner zaeh ist (Reiterwechsel, Ziehen der Seitenleiste), zeigt dieses Skript,
in welchen Funktionen der Oberflaechen-Thread steckt. Es haelt den Thread alle 30 ms kurz an, liest den Aufrufstapel
(dbghelp.dll von Windows) und zaehlt die Funktionen. Der Slicer laeuft dabei weiter.

Braucht: Python 3 fuer Windows (nur Standardbibliothek, fuer Modulnamen ohne Symbole zusaetzlich pywin32) und die
Symboldatei OrcaSlicer.pdb neben OrcaSlicer.dll (liegt nach dem Bau in build-d5x\\src\\Release).

Aufruf:
    python stichprobe.py <pid> <thread-id> [anzahl] [symbolpfad]
    python stichprobe.py --slicer [anzahl]        sucht den laufenden Slicer und seinen Oberflaechen-Thread selbst

Beispiel (Tom klickt 15 s lang zwischen "Struktur" und "Stuetzen" hin und her):
    python src\\d5x\\tools\\stichprobe.py --slicer 500 > profil.txt
Die Liste "nur Funktionen des Slicers" am Ende von profil.txt sagt, wo die Zeit bleibt.
"""
import collections
import ctypes
import ctypes.wintypes as wt
import sys
import time

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
dbg = ctypes.WinDLL("dbghelp", use_last_error=True)
QW = ctypes.c_uint64


class ADDRESS64(ctypes.Structure):
    _fields_ = [("Offset", QW), ("Segment", wt.WORD), ("Mode", ctypes.c_int)]


class KDHELP64(ctypes.Structure):
    _fields_ = [("Thread", QW), ("ThCallbackStack", wt.DWORD), ("ThCallbackBStore", wt.DWORD), ("NextCallback", wt.DWORD),
                ("FramePointer", wt.DWORD), ("KiCallUserMode", QW), ("KeUserCallbackDispatcher", QW), ("SystemRangeStart", QW),
                ("KiUserExceptionDispatcher", QW), ("StackBase", QW), ("StackLimit", QW), ("BuildVersion", wt.DWORD),
                ("RetpolineStubFunctionTableSize", wt.DWORD), ("RetpolineStubFunctionTable", QW), ("RetpolineStubOffset", wt.DWORD),
                ("RetpolineStubSize", wt.DWORD), ("Reserved0", QW * 2)]


class STACKFRAME64(ctypes.Structure):
    _fields_ = [("AddrPC", ADDRESS64), ("AddrReturn", ADDRESS64), ("AddrFrame", ADDRESS64), ("AddrStack", ADDRESS64), ("AddrBStore", ADDRESS64),
                ("FuncTableEntry", ctypes.c_void_p), ("Params", QW * 4), ("Far", wt.BOOL), ("Virtual", wt.BOOL), ("Reserved", QW * 3), ("KdHelp", KDHELP64)]


class SYMBOL_INFOW(ctypes.Structure):
    _fields_ = [("SizeOfStruct", wt.ULONG), ("TypeIndex", wt.ULONG), ("Reserved", QW * 2), ("Index", wt.ULONG), ("Size", wt.ULONG), ("ModBase", QW),
                ("Flags", wt.ULONG), ("Value", QW), ("Address", QW), ("Register", wt.ULONG), ("Scope", wt.ULONG), ("Tag", wt.ULONG),
                ("NameLen", wt.ULONG), ("MaxNameLen", wt.ULONG), ("Name", ctypes.c_wchar * 512)]


k32.OpenProcess.restype = wt.HANDLE; k32.OpenThread.restype = wt.HANDLE
dbg.SymInitializeW.argtypes = [wt.HANDLE, wt.LPCWSTR, wt.BOOL]
dbg.SymFromAddrW.argtypes = [wt.HANDLE, QW, ctypes.POINTER(QW), ctypes.POINTER(SYMBOL_INFOW)]
dbg.StackWalk64.argtypes = [wt.DWORD, wt.HANDLE, wt.HANDLE, ctypes.POINTER(STACKFRAME64), ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
dbg.SymFunctionTableAccess64.restype = ctypes.c_void_p; dbg.SymFunctionTableAccess64.argtypes = [wt.HANDLE, QW]
dbg.SymGetModuleBase64.restype = QW; dbg.SymGetModuleBase64.argtypes = [wt.HANDLE, QW]
k32.GetThreadContext.argtypes = [wt.HANDLE, ctypes.c_void_p]


def find_slicer():
    """Prozess und Oberflaechen-Thread des groessten sichtbaren Fensters von orca-slicer.exe; Symbolpfad = Ordner der exe."""
    u = ctypes.WinDLL("user32", use_last_error=True)
    found = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def each(h, _):
        if u.IsWindowVisible(h):
            pid = wt.DWORD(); tid = u.GetWindowThreadProcessId(h, ctypes.byref(pid))
            hp = k32.OpenProcess(0x1000, False, pid.value)
            if hp:
                buf = ctypes.create_unicode_buffer(1024); size = wt.DWORD(1024)
                if k32.QueryFullProcessImageNameW(hp, 0, buf, ctypes.byref(size)) and buf.value.lower().endswith("orca-slicer.exe"):
                    r = wt.RECT(); u.GetWindowRect(h, ctypes.byref(r))
                    found.append(((r.right - r.left) * (r.bottom - r.top), pid.value, tid, buf.value.rsplit("\\", 1)[0]))
                k32.CloseHandle(hp)
        return True

    u.EnumWindows(each, 0)
    if not found:
        raise SystemExit("kein laufender Slicer (orca-slicer.exe) gefunden")
    _, pid, tid, folder = max(found)
    return pid, tid, folder


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--slicer":
        pid, tid, path = find_slicer()
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 300
        print(f"Slicer: Prozess {pid}, Oberflaechen-Thread {tid}, Symbole aus {path}")
    else:
        pid, tid = int(sys.argv[1]), int(sys.argv[2])
        n = int(sys.argv[3]) if len(sys.argv) > 3 else 150
        path = sys.argv[4] if len(sys.argv) > 4 else None
    hp = k32.OpenProcess(0x1F0FFF, False, pid)
    dbg.SymSetOptions(0x2 | 0x4 | 0x10)                      # UNDNAME, DEFERRED_LOADS, LOAD_LINES
    if not dbg.SymInitializeW(hp, path, True):
        print("SymInitialize fehlgeschlagen", ctypes.get_last_error()); return
    ht = k32.OpenThread(0x0002 | 0x0008 | 0x0040, False, tid)   # SUSPEND_RESUME, GET_CONTEXT, QUERY_INFORMATION
    raw = ctypes.create_string_buffer(1232 + 32)
    base = ctypes.addressof(raw); ctx = (base + 15) & ~15
    stacks = []
    for _ in range(n):
        if k32.SuspendThread(ht) == 0xFFFFFFFF:
            print("SuspendThread fehlgeschlagen"); break
        try:
            ctypes.memset(ctx, 0, 1232)
            ctypes.c_uint32.from_address(ctx + 0x30).value = 0x10000B          # CONTEXT_FULL
            if not k32.GetThreadContext(ht, ctx):
                continue
            sf = STACKFRAME64()
            sf.AddrPC.Offset = QW.from_address(ctx + 0xF8).value; sf.AddrPC.Mode = 3
            sf.AddrStack.Offset = QW.from_address(ctx + 0x98).value; sf.AddrStack.Mode = 3
            sf.AddrFrame.Offset = QW.from_address(ctx + 0xA0).value; sf.AddrFrame.Mode = 3
            frames = []
            for _i in range(48):
                if not dbg.StackWalk64(0x8664, hp, ht, ctypes.byref(sf), ctx, None, dbg.SymFunctionTableAccess64, dbg.SymGetModuleBase64, None):
                    break
                if sf.AddrPC.Offset == 0:
                    break
                frames.append(sf.AddrPC.Offset)
            stacks.append(frames)
        finally:
            k32.ResumeThread(ht)
        time.sleep(0.03)
    cache = {}
    mods = []
    try:                                    # Modulnamen fuer Adressen ohne Symbol (nur mit pywin32)
        import os
        import win32process
        for h in win32process.EnumProcessModules(hp):
            mods.append((h, h + 0x4000000, os.path.basename(win32process.GetModuleFileNameEx(hp, h))))
        mods.sort()
        mods = [(m[0], min(m[1], mods[i + 1][0]) if i + 1 < len(mods) else m[1], m[2]) for i, m in enumerate(mods)]
    except Exception:                       # noqa: BLE001
        mods = []

    def name(a):
        if a not in cache:
            si = SYMBOL_INFOW(); si.SizeOfStruct = 88; si.MaxNameLen = 511
            d = QW(0)
            if dbg.SymFromAddrW(hp, a, ctypes.byref(d), ctypes.byref(si)):
                cache[a] = si.Name
            else:
                mod = next((m for m in mods if m[0] <= a < m[1]), None)
                cache[a] = (mod[2] + "+" + hex(a - mod[0])) if mod else hex(a)
        return cache[a]

    leaf = collections.Counter(); incl = collections.Counter()
    for fr in stacks:
        names = [name(a) for a in fr]
        if names:
            leaf[names[0]] += 1
        for nm in set(names):
            incl[nm] += 1
    print(f"{len(stacks)} Stichproben")
    print("-- oberste Funktion (wo der Thread gerade rechnet):")
    for nm, c in leaf.most_common(12):
        print(f"  {c * 100 // max(1, len(stacks)):3d} %  {nm[:150]}")
    print("-- irgendwo im Stapel (wer das ausgeloest hat):")
    for nm, c in incl.most_common(45):
        print(f"  {c * 100 // max(1, len(stacks)):3d} %  {nm[:150]}")
    print("-- nur Funktionen des Slicers (Slic3r, D5X, Aui):")
    for nm, c in incl.most_common(400):
        if any(k in nm for k in ("Slic3r", "D5X", "Aui", "lambda")) and c * 100 // max(1, len(stacks)) >= 2:
            print(f"  {c * 100 // max(1, len(stacks)):3d} %  {nm[:170]}")
    dbg.SymCleanup(hp)


if __name__ == "__main__":
    main()
