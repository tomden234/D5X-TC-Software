#!/usr/bin/env python3
# DTC: run I3 G-code through the Kalico host simulator (batch mode) and
# reconstruct the stepper positions from the generated MCU step commands
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
#
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Linux only (klippy). Usage, from the repository root:

    python scripts/d5x/run_sim.py <gcode> <dictionary> <out_dir>
        [--config test/klippy/d5x.cfg]

Writes to out_dir: <name>.log (klippy log incl. G-code responses),
<name>.serial (MCU byte stream), <name>.decoded (parsedump),
<name>.trapq.jsonl (toolhead trapq incl. the D5X axes, D5X_DUMP_TRAPQ),
<name>.steps.json (per stepper: [clock, step position, direction] at the
last step of every queue_step block, step distance, GET_POSITION results).
The comparison against the twin runs elsewhere (scripts/d5x/compare_sim.py).
"""

import argparse
import configparser
import json
import os
import re
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def read_steppers(cfg_path):
    cp = configparser.RawConfigParser(
        strict=False, inline_comment_prefixes=("#", ";")
    )
    cp.read(cfg_path)
    out = {}
    for sec in cp.sections():
        if not (sec.startswith("stepper_") or sec == "extruder"):
            continue
        pin = cp.get(sec, "step_pin").strip().lstrip("!^~")
        rot = float(cp.get(sec, "rotation_distance"))
        micro = int(cp.get(sec, "microsteps"))
        full = int(cp.get(sec, "full_steps_per_rotation", fallback="200"))
        out[pin] = {"name": sec, "step_dist": rot / (full * micro)}
    return out


def reconstruct(decoded_lines, pins):
    """Step positions and 64-bit step clocks from the decoded MCU commands.

    The MCU clock is 32 bit (atmega2560: wraps after 268 s), the host
    (stepcompress) works with 64-bit clocks: queue_step intervals are exact
    differences, so summing them gives the 64-bit clock, except for a single
    "far" step (stepper idle for 2**32 ticks or more, or the first step after
    reset_step_clock), whose interval is truncated to 32 bit. Such a step is
    unwrapped against the newest step block of all steppers (the message
    stream is time-ordered within far less than 2**31 ticks). Not detectable:
    all steppers idle for 2**32 ticks or more (e.g. G4 of > 268 s).
    reset_step_clock sets the absolute host clock (stepcompress_reset); Kalico
    sends it only with clock=0 after homing on a real MCU, not in batch mode.
    """
    oid_name, state, samples = {}, {}, {}
    newest = 0  # newest first-step clock of all steppers so far
    for line in decoded_lines:
        line = line.strip()
        if line.startswith("config_stepper "):
            kv = dict(re.findall(r"(\w+)=(\S+)", line))
            pin = kv["step_pin"]
            info = pins.get(pin)
            if info is None:
                continue
            oid_name[kv["oid"]] = info["name"]
            state[kv["oid"]] = {"clock": 0, "pos": 0, "dir": 1}
            samples[info["name"]] = []
        elif line.startswith("reset_step_clock "):
            kv = dict(re.findall(r"(\w+)=(\S+)", line))
            if kv["oid"] in state:
                # absolute host clock (stepcompress_reset); the following
                # far step is unwrapped in queue_step below
                state[kv["oid"]]["clock"] = int(kv["clock"])
        elif line.startswith("set_next_step_dir "):
            kv = dict(re.findall(r"(\w+)=(\S+)", line))
            if kv["oid"] in state:
                state[kv["oid"]]["dir"] = 1 if int(kv["dir"]) else -1
        elif line.startswith("queue_step "):
            kv = dict(re.findall(r"(\w+)=(\S+)", line))
            st = state.get(kv["oid"])
            if st is None:
                continue
            interval, count, add = (
                int(kv["interval"]),
                int(kv["count"]),
                int(kv["add"]),
            )
            # steps at first, first + interval + add, ... (MCU stepper.c)
            first = st["clock"] + interval
            while first < newest - (1 << 31):
                first += 1 << 32  # truncated 32-bit interval of a far step
            newest = max(newest, first)
            clock = (
                first + (count - 1) * interval + add * count * (count - 1) // 2
            )
            st["clock"] = clock
            st["pos"] += st["dir"] * count
            samples[oid_name[kv["oid"]]].append([clock, st["pos"], st["dir"]])
    return samples


def parse_get_position(log_text):
    res = []
    for block in re.findall(r"mcu: (.*?)\n.*?stepper: (.*?)\n", log_text, re.S):
        mcu = dict(
            (k, int(v)) for k, v in re.findall(r"(\w+):(-?\d+)\b", block[0])
        )
        stp = dict(
            (k, float(v)) for k, v in re.findall(r"(\w+):(-?[\d.]+)", block[1])
        )
        res.append({"mcu": mcu, "stepper": stp})
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("gcode")
    ap.add_argument("dictionary")
    ap.add_argument("out_dir")
    ap.add_argument(
        "--config", default=os.path.join(ROOT, "test", "klippy", "d5x.cfg")
    )
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    name = os.path.splitext(os.path.basename(a.gcode))[0]

    def out(ext):
        return os.path.abspath(os.path.join(a.out_dir, name + ext))

    for ext in (".trapq.jsonl", ".log"):
        if os.path.exists(out(ext)):
            os.remove(out(ext))
    cfg = out(".cfg")
    with open(cfg, "w") as f:
        f.write(
            "[include %s]\n\n[d5x_kinematics]\ndebug_trapq_dump: %s\n"
            "head_hull_file: %s\n"
            % (
                os.path.abspath(a.config),
                out(".trapq.jsonl"),
                os.path.join(ROOT, "config", "d5x", "head_hull_v12.json"),
            )
        )
    cmd = [
        sys.executable,
        "-m",
        "klippy",
        cfg,
        "-i",
        os.path.abspath(a.gcode),
        "-o",
        out(".serial"),
        "-v",
        "-d",
        os.path.abspath(a.dictionary),
        "-l",
        out(".log"),
    ]
    r = subprocess.run(cmd, cwd=ROOT)
    dec = subprocess.run(
        [
            sys.executable,
            "-m",
            "klippy.parsedump",
            os.path.abspath(a.dictionary),
            out(".serial"),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    with open(out(".decoded"), "w") as f:
        f.write(dec.stdout)
    pins = read_steppers(os.path.abspath(a.config))
    samples = reconstruct(dec.stdout.splitlines(), pins)
    log_text = open(out(".log")).read()
    res = {
        "klippy_exit": r.returncode,
        "clock_freq": int(re.search(r"CLOCK_FREQ=(\d+)", log_text).group(1)),
        "step_dist": {v["name"]: v["step_dist"] for v in pins.values()},
        "samples": samples,
        "get_position": parse_get_position(log_text),
        "errors": re.findall(
            r"(?:!! |Move out of range|D5X pose check failed)[^\n]*", log_text
        ),
    }
    with open(out(".steps.json"), "w") as f:
        json.dump(res, f)
    print(
        name,
        "exit",
        r.returncode,
        {k: len(v) for k, v in samples.items()},
        "errors",
        len(res["errors"]),
    )


if __name__ == "__main__":
    main()
