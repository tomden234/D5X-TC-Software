# SPDX-License-Identifier: AGPL-3.0-or-later
# DTC digital twin - command line: d5x-twin <command>
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

DEFAULT_PROJECT = Path(r"C:\Users\tomde\Nextcloud\Projektarbeit")


def _project_file(args, rel):
    base = Path(args.project) if args.project else DEFAULT_PROJECT
    return base / rel


def cmd_export_machine(a):
    from .machine import validate
    from .machine_v12 import build_machine_dict

    d = build_machine_dict()
    validate(d)
    Path(a.out).write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"written {a.out}")


def cmd_export_openapi(a):
    from .service import create_app

    Path(a.out).write_text(json.dumps(create_app().openapi(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"written {a.out}")


def cmd_convert(a):
    from .cad_import import convert

    rep = convert(a.step_dir, a.cache, lin=a.deflection)
    print(json.dumps({k: rep.get(k) for k in ("seconds", "reference_check", "print_surface_z")}, indent=1))


def cmd_update_bom(a):
    from .bom import update_bom
    from .cad_import import default_cache_dir
    from .kinematics import Kinematics
    from .machine import Machine, default_machine_path

    machine = Path(a.machine) if a.machine else default_machine_path()
    parts = Path(a.cache or default_cache_dir()) / "parts.json"
    rep = update_bom(a.bom, machine, parts if parts.exists() else None, a.out, lambda d: Kinematics(Machine(d)))
    print(json.dumps({"changes": rep["changes"], "results": rep["results"]}, indent=1, ensure_ascii=False, default=float))


def cmd_reach(a):
    from . import Kinematics, Reachability, load_machine

    kin = Kinematics(load_machine(a.machine))
    sc = None
    if a.collision:
        from .geometry import Scene
        sc = Scene(kin, a.cache)
    r = Reachability(kin, sc).reachable(a.point, a.normal, tuple(a.bed), a.tool, collision=a.collision)
    print(json.dumps(r.to_json(), indent=1, ensure_ascii=False, default=float))


def cmd_tilt_map(a):
    from . import Kinematics, Reachability, load_machine

    kin = Kinematics(load_machine(a.machine))
    sc = None
    if a.collision:
        from .geometry import Scene
        sc = Scene(kin, a.cache)
        sc.distances_default = False
    res = Reachability(kin, sc).tilt_map(az_step=a.step, dir_step=a.step, collision=a.collision)
    Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")
    for r in res["rows"]:
        print(f"h {r['height']:5.0f}  r {r['radius']:5.0f}  min {r['min']:5.1f}  median {r['median']:5.1f}  Soll {r['target']:4.1f}")


def cmd_simulate(a):
    from . import Kinematics, Reachability, load_machine
    from .simulate import animate, parse_gcode, simulate

    kin = Kinematics(load_machine(a.machine))
    src = Path(a.input).read_text(encoding="utf-8")
    path = json.loads(src) if a.input.lower().endswith(".json") else parse_gcode(src)
    sc = None
    if a.collision:
        from .geometry import Scene
        sc = Scene(kin, a.cache)
        sc.distances_default = False
    res = simulate(Reachability(kin, sc), path, collision=a.collision, opts={"dt": a.dt})
    Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("duration_s", "violations", "ok")}, indent=1))
    if a.gif:
        animate(kin, res, a.gif, every=max(1, len(res["samples"]) // 120))
        print(f"animation {a.gif}")


def cmd_serve(a):
    from .service import main

    main(a.host, a.port, allow_dry_run_send=a.allow_dry_run_send)


# ---------------------------------------------------------------------- DT2
def _load_path(fn: str):
    from .simulate import parse_gcode

    src = Path(fn).read_text(encoding="utf-8")
    return json.loads(src) if fn.lower().endswith(".json") else parse_gcode(src)


def _write_json(fn, d):
    Path(fn).write_bytes((json.dumps(d, indent=1, ensure_ascii=False, default=float) + "\n").encode("utf-8"))


def cmd_mass_props(a):
    from .machine import load_machine
    from .massprops import load_mass_model

    m = load_machine(a.machine)
    mm = load_mass_model(m, a.cache)
    d = mm.to_json()
    if a.write:
        from importlib import resources

        if mm.source.get("kind") != "cad":
            raise SystemExit("no converted CAD (parts.json) found - nothing to write")
        d["source"]["file"] = "parts.json (geometry cache of d5x-twin convert-cad)"
        d["source"]["note"] = "written by `d5x-twin mass-props --write`; used when no converted CAD is available"
        out = Path(str(resources.files("d5x_twin") / "data" / "mass_v12.json"))
        _write_json(out, d)
        print(f"written {out}")
    if a.out:
        _write_json(a.out, d)
    print(json.dumps(d["totals"], indent=1))


def cmd_dynamics(a):
    from . import Kinematics, load_machine
    from .dynamics import Dynamics, run

    kin = Kinematics(load_machine(a.machine))
    dyn = Dynamics(kin, cache=a.cache)
    payload = {"mass": a.payload[0], "com_bed": a.payload[1:]} if a.payload else None
    res = run(kin, _load_path(a.input), {"dt": a.dt}, dyn, payload=payload, series=not a.summary)
    _write_json(a.out, res)
    print(json.dumps({k: res[k] for k in ("duration_s", "ok", "violations", "first_violation_t")}, indent=1))
    for k in ("head.utilisation", "head.arm_tension_carriage", "head.arm_tension_effector", "head.belt_force",
              "bed.screw_force", "bed.utilisation"):
        p = res["peaks"].get(k)
        if p:
            print(f"{k:28s} min {p['min']:9.3f} (t {p['t_min']})  max {p['max']:9.3f} (t {p['t_max']})")


def cmd_preview(a):
    from . import Kinematics, Reachability, load_machine
    from .preview import build_html
    from .simulate import simulate

    kin = Kinematics(load_machine(a.machine))
    path = _load_path(a.input)
    sc = None
    if a.collision:
        from .geometry import Scene
        sc = Scene(kin, a.cache)
        sc.distances_default = False
    sim = simulate(Reachability(kin, sc), path, collision=a.collision, opts={"dt": a.dt})
    dyn = None
    if not a.no_dynamics:
        from .dynamics import Dynamics, run
        dyn = run(kin, path, {"dt": a.dt}, Dynamics(kin, cache=a.cache))
    out = build_html(kin, sim, a.out, dyn=dyn, cache=a.cache, max_frames=a.frames, title=a.title)
    print(f"written {out} ({out.stat().st_size / 1e6:.1f} MB); kinematics {sim['violations']}" + (f"; dynamics {dyn['violations']}" if dyn else ""))


def cmd_mock(a):
    from .moonraker_mock import main

    main(a.port, a.time_scale)


def cmd_live(a):
    import time

    from . import Kinematics, load_machine
    from .live import LiveTwin

    kin = Kinematics(load_machine(a.machine))
    lt = LiveTwin(kin, a.url).connect(websocket=not a.no_ws)
    t_end = time.time() + a.seconds
    try:
        while True:
            s = lt.state()
            tw = s.get("twin", {})
            print(f"{s.get('source', '-'):9s} {str(s.get('printer', {}).get('state')):6s} bed {tw.get('point_bed')} "
                  f"a/b {tw.get('bed_angles')} tilt {tw.get('head_tilt')} ok {tw.get('ok')} {','.join(tw.get('reasons', []))}", flush=True)
            if time.time() >= t_end:
                break
            time.sleep(a.interval)
    finally:
        lt.close()


def cmd_dry_run(a):
    from . import Kinematics, load_machine
    from .live import DryRunCommander, LiveTwin

    kin = Kinematics(load_machine(a.machine))
    lt = LiveTwin(kin, a.url).connect(websocket=False)
    rep = DryRunCommander(lt, allow_send=a.send).execute(Path(a.gcode).read_text(encoding="utf-8"), send=a.send)
    print(json.dumps(rep, indent=1, ensure_ascii=False, default=float))


def cmd_tuev(a):
    from . import load_machine, tuev

    m = load_machine(a.machine)
    rows = tuev.pruefen(m)
    raum = tuev.druckraum(m)
    print(tuev.text(rows, raum))
    if a.html:
        Path(a.html).write_text(tuev.bericht(m, rows, raum), encoding="utf-8")
        print(f"Bericht: {a.html}")
    return 1 if any(q["ampel"] == "rot" for q in rows) else 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="d5x-twin", description="DTC digital twin")
    p.add_argument("--machine", default=None, help="machine JSON (default: packaged d5x_machine.json)")
    p.add_argument("--cache", default=None, help="geometry cache folder (default: %%LOCALAPPDATA%%/d5x_twin/geometry/v12)")
    p.add_argument("--project", default=None, help="Nextcloud project folder (default C:\\Users\\tomde\\Nextcloud\\Projektarbeit)")
    s = p.add_subparsers(dest="cmd", required=True)
    x = s.add_parser("export-machine"); x.add_argument("--out", default="d5x_machine.json"); x.set_defaults(f=cmd_export_machine)
    x = s.add_parser("tuev", help="CAD check: does the head reach every dock, and what has to change")
    x.add_argument("--html", default=None, help="write the report as one HTML page"); x.set_defaults(f=cmd_tuev)
    x = s.add_parser("export-openapi"); x.add_argument("--out", default="openapi.json"); x.set_defaults(f=cmd_export_openapi)
    x = s.add_parser("convert-cad", help="STEP -> meshes per body"); x.add_argument("step_dir"); x.add_argument("--deflection", type=float, default=0.3); x.set_defaults(f=cmd_convert)
    x = s.add_parser("update-bom", help="read BOM, update drives, recompute"); x.add_argument("bom"); x.add_argument("--out", default="bom_derived.json"); x.set_defaults(f=cmd_update_bom)
    x = s.add_parser("reach"); x.add_argument("point", type=float, nargs=3); x.add_argument("--normal", type=float, nargs=3, default=[0, 0, 1])
    x.add_argument("--bed", type=float, nargs=2, default=[0, 0]); x.add_argument("--tool", type=int, default=3); x.add_argument("--collision", action="store_true"); x.set_defaults(f=cmd_reach)
    x = s.add_parser("tilt-map"); x.add_argument("--out", default="tilt_map.json"); x.add_argument("--step", type=float, default=30.0); x.add_argument("--collision", action="store_true"); x.set_defaults(f=cmd_tilt_map)
    x = s.add_parser("simulate"); x.add_argument("input", help=".gcode or .json path list"); x.add_argument("--out", default="simulation.json")
    x.add_argument("--gif", default=None); x.add_argument("--dt", type=float, default=0.05); x.add_argument("--collision", action="store_true"); x.set_defaults(f=cmd_simulate)
    x = s.add_parser("serve"); x.add_argument("--host", default="127.0.0.1"); x.add_argument("--port", type=int, default=8765)
    x.add_argument("--allow-dry-run-send", action="store_true", help="POST /live/dry_run may send checked dry-run moves to the printer")
    x.set_defaults(f=cmd_serve)
    x = s.add_parser("mass-props", help="mass properties of the moving bodies (CAD + BOM densities)")
    x.add_argument("--out", default=None); x.add_argument("--write", action="store_true", help="update the packaged data/mass_v12.json"); x.set_defaults(f=cmd_mass_props)
    x = s.add_parser("dynamics", help="Klipper-like planning + inverse dynamics (forces, motor torques)")
    x.add_argument("input", help=".gcode or .json path list"); x.add_argument("--out", default="dynamics.json"); x.add_argument("--dt", type=float, default=0.02)
    x.add_argument("--payload", type=float, nargs=4, metavar=("KG", "X", "Y", "Z"), help="load on the bed, COM in bed coordinates")
    x.add_argument("--summary", action="store_true", help="no time series in the output"); x.set_defaults(f=cmd_dynamics)
    x = s.add_parser("preview", help="interactive 3D preview as one HTML file (no installation needed to open)")
    x.add_argument("input"); x.add_argument("--out", default="vorschau.html"); x.add_argument("--dt", type=float, default=0.05)
    x.add_argument("--frames", type=int, default=300); x.add_argument("--title", default="DTC (5X) Vorschau")
    x.add_argument("--collision", action="store_true"); x.add_argument("--no-dynamics", action="store_true"); x.set_defaults(f=cmd_preview)
    x = s.add_parser("moonraker-mock", help="local Moonraker test server (mock printer) on 127.0.0.1")
    x.add_argument("--port", type=int, default=7125); x.add_argument("--time-scale", type=float, default=1.0); x.set_defaults(f=cmd_mock)
    x = s.add_parser("live", help="show the live state of the printer in the twin (read-only)")
    x.add_argument("--url", default="http://127.0.0.1:7125"); x.add_argument("--seconds", type=float, default=10.0)
    x.add_argument("--interval", type=float, default=0.5); x.add_argument("--no-ws", action="store_true"); x.set_defaults(f=cmd_live)
    x = s.add_parser("dry-run", help="check moves in the twin and (with --send) send them as a dry run (no heating, no extrusion)")
    x.add_argument("gcode"); x.add_argument("--url", default="http://127.0.0.1:7125"); x.add_argument("--send", action="store_true"); x.set_defaults(f=cmd_dry_run)
    a = p.parse_args(argv)
    a.f(a)


if __name__ == "__main__":
    sys.exit(main())
