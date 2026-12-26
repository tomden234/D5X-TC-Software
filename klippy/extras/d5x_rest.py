# "Rest ankleben": the layers above a chosen one as a print of their own
#
# Copyright (C) 2026  D5X-TC project (Hendrik Schuster, Tom Denner)
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# The file keeps the start block of the slicer (homing, mesh, heating, priming),
# then goes on with the lines from the chosen layer, moved down so that this
# layer lies on the bed. Only for an EMPTY bed. Used by d5x_resume.py.

import os
import re

MOVE = re.compile(r"\s*G[0-3](?![0-9])", re.I)
ZWORD = re.compile(r"(?<![A-Za-z_])([Zz])\s*(-?(?:\d+\.?\d*|\.\d+))")
XWORD = re.compile(r"(?<![A-Za-z_])[Xx]\s*(-?(?:\d+\.?\d*|\.\d+))")
YWORD = re.compile(r"(?<![A-Za-z_])[Yy]\s*(-?(?:\d+\.?\d*|\.\d+))")
LAYER = re.compile(
    r"(SET_PRINT_STATS_INFO\b.*?\b(CURRENT_LAYER|TOTAL_LAYER)=)(\d+)", re.I
)
BODY_STARTS = (";LAYER_CHANGE", "SET_PRINT_STATS_INFO CURRENT_LAYER=")
FIRST_LAYER_SPEED = 0.5  # of the speed factor, so the first layer sticks
PRIME_MM3 = 20.0
CHUNK = 5000  # lines between two pauses for the rest of Klipper


def _renumber(line, below):
    return LAYER.sub(
        lambda m: m.group(1) + str(max(1, int(m.group(3)) - below)), line
    )


def _down(line, shift, floor):
    """Z of a move lowered by shift, never below the first layer."""
    code, sep, note = line.partition(";")
    code = ZWORD.sub(
        lambda m: (
            "%s%.3f" % (m.group(1), max(floor, float(m.group(2)) - shift))
        ),
        code,
    )
    return code + sep + note


def _setup(mark, floor, xy, excluded):
    """The lines between the start block and the first line of the rest."""
    m = mark["m"]
    tool, temp = mark["tool"], mark["temps"].get("extruder", 0.0)
    out = ["; DTC Rest: state of the print at the chosen layer"]
    for name in excluded:
        out.append("EXCLUDE_OBJECT NAME=%s" % (name,))
    out.append("SET_PRINT_STATS_INFO CURRENT_LAYER=1")
    if tool is not None:
        if temp > 0.0 and tool != 8:
            out.append("M104 S%.0f" % (temp,))
        # the pen (8) has no T command
        out.append("_TOOLCHANGE T=8" if tool == 8 else "T%d" % (tool,))
        if temp > 0.0 and tool != 8:
            out.append("M109 S%.0f" % (temp,))
            out.append("DX_PRIME_STATION TOOL=%d MM3=%.0f" % (tool, PRIME_MM3))
    out.append(
        "SET_VELOCITY_LIMIT VELOCITY=%.3f ACCEL=%.3f"
        " SQUARE_CORNER_VELOCITY=%.3f" % tuple(m["vel"])
    )
    if m.get("pa") and m["pa"][0] is not None:
        out.append(
            "SET_PRESSURE_ADVANCE ADVANCE=%.6f SMOOTH_TIME=%.6f"
            % (m["pa"][0], m["pa"][1])
        )
    out.append("M106 S%.0f" % (255.0 * mark.get("fan", 0.0),))
    out.append("G90")
    # over the empty bed: first sideways at the height of the station, then down
    if xy is not None:
        out.append("G1 X%.3f Y%.3f F12000" % xy)
        out.append("G1 Z%.3f F1200" % (floor + 5.0,))
    r = min(mark.get("r", 0.0), 20.0)
    out.append("M83")
    if r > 0.0 and tool != 8:
        out.append("G1 E-%.4f F1800" % (r,))
    if m["abse"]:
        out.append("M82")
        out.append("G92 E%.5f" % (mark["pos"][3] - m["base"][3],))
    if not m["abs"]:
        out.append("G91")
    out.append("M221 S%.1f" % (100.0 * m["ef"],))
    # M220 is applied to the speed the file asks for
    out.append("M220 S%.1f" % (100.0 * m["sf"] * 60.0 * FIRST_LAYER_SPEED,))
    return out


def _scan(src, offset, yield_):
    """The start block of the file, the height of the layer at offset and the
    first XY place of the rest."""
    header, in_header, pos = [], True, 0
    z = height = None
    xy = [None, None]
    with open(src, "rb") as f:
        for n, raw in enumerate(f):
            if not n % CHUNK:
                yield_()
            line = raw.decode("utf-8", "replace").rstrip("\r\n")
            if pos < offset:
                if in_header and line.startswith(BODY_STARTS):
                    in_header = False
                if in_header:
                    header.append(line)
                elif line.startswith(";Z:"):
                    z = float(line[3:])
                elif line.startswith(";HEIGHT:"):
                    height = float(line[8:])
            else:
                if MOVE.match(line):
                    code = line.partition(";")[0]
                    for i, word in enumerate((XWORD, YWORD)):
                        hit = word.search(code)
                        if hit is not None and xy[i] is None:
                            xy[i] = float(hit.group(1))
                if None not in xy or n > 0 and pos > offset + 200000:
                    break
            pos += len(raw)
    return header, in_header, z, height, None if None in xy else tuple(xy)


def write_rest(src, dst, mark, excluded=(), yield_=lambda: None):
    """Write the rest of the print src from the layer of mark on into dst.
    mark: what d5x_resume noted when the file began that layer.
    Returns a dict with what the new print is."""
    offset, m = mark["off"], mark["m"]
    number, total = m["lay"]
    header, no_body, z, height, xy = _scan(src, offset, yield_)
    if no_body or number is None or number < 2:
        raise ValueError("Diese Schicht geht nicht einzeln zu drucken.")
    below = number - 1
    # top of the layers that stay away: where the chosen layer begins
    if z is not None and height is not None:
        shift, floor = z - height, height
    else:
        shift, floor = mark["zmax"], 0.2
    if shift <= 0.0:
        raise ValueError("Unter dieser Schicht liegt noch nichts.")
    tmp = dst + ".neu"
    absolute = m["abs"]
    slow = True
    with open(src, "rb") as f, open(tmp, "w", newline="\n") as out:
        out.write(
            "; DTC Rest-Druck: Schicht %d bis %s, um %.3f mm nach unten."
            " NUR AUF EIN LEERES BETT.\n" % (number, total, shift)
        )
        for line in header:
            out.write(_renumber(line, below) + "\n")
        for line in _setup(mark, floor, xy, excluded):
            out.write(line + "\n")
        f.seek(offset)
        for n, raw in enumerate(f):
            if not n % CHUNK:
                yield_()
            line = raw.decode("utf-8", "replace").rstrip("\r\n")
            word = line.lstrip()[:3].upper()
            if word == "G90":
                absolute = True
            elif word == "G91":
                absolute = False
            elif MOVE.match(line):
                if absolute:
                    line = _down(line, shift, floor)
            elif word == "SET":
                found = LAYER.search(line)
                if found is not None:
                    if slow and int(found.group(3)) > number:
                        slow = False
                        out.write("M220 S%.1f\n" % (100.0 * m["sf"] * 60.0,))
                    line = _renumber(line, below)
            out.write(line + "\n")
    os.replace(tmp, dst)
    return {"schicht": number, "schichten": total, "tiefer": round(shift, 3)}
