#!/usr/bin/env python3
"""Neue Test-G-Codes fuer DTC (5X) aus dem echten Druckerprofil (Messprotokoll 15.12.2026, Punkt 3).

Rendert machine_start_gcode / machine_end_gcode / change_filament_gcode aus
resources/profiles/D5X/machine/fdm_machine_d5x_common.json (Orca-Platzhalter {..}, {if ..}{endif}),
so dass Startparameter (BED/CHAMBER/EXTRUDER/TOOL/TOOLS), Duesendurchmesser und Werkzeugnummern
aus EINER Quelle kommen. Werkzeuge (Tom 15.12.2026): T0 0.25, T1-T3 0.5, T4 leer, T5 Stift, T6-T8 0.5, T9 1.0.
Das ist KEIN Slicer-Lauf: die Bahnen sind ein kleiner Wuerfel, Linienbreite/Foerdermenge nach Duese des Werkzeugs.

Aufruf: python make_testgcode.py [ausgabeordner]   (Standard: docs/d5x/testgcode)
"""
import json
import math
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
PROFILE = os.path.join(ROOT, 'resources', 'profiles', 'D5X', 'machine', 'fdm_machine_d5x_common.json')
MIXED = os.path.join(ROOT, 'resources', 'profiles', 'D5X', 'machine', 'DTC (5X) Mixed nozzles.json')


DOCKS = (0, 1, 2, 3, 6, 7, 8, 9)


def render(tpl, env):
    """Orca-Platzhalter: {if cond}..{endif}, {ausdruck}. Nur was die D5X-Profile nutzen."""
    def ev(expr):
        e = expr.strip().replace(' and ', ' and ').replace(' or ', ' or ')
        e = re.sub(r'\bnot\b', 'not', e)
        return eval(e, {'min': min, 'max': max}, env)
    out, pos = [], 0
    stack = []
    seen_else = []
    for m in re.finditer(r'\{([^{}]*)\}', tpl):
        out.append(tpl[pos:m.start()] if all(stack) else '')
        pos = m.end()
        t = m.group(1).strip()
        if t.startswith('if '):
            stack.append(all(stack) and bool(ev(t[3:])))
            seen_else.append(False)
        elif t == 'else':
            if not stack or seen_else[-1]:
                raise ValueError('unexpected else')
            seen_else[-1] = True
            stack[-1] = not stack[-1]
        elif t == 'endif':
            if not stack:
                raise ValueError('unexpected endif')
            stack.pop()
            seen_else.pop()
        elif all(stack):
            v = ev(t)
            out.append(('%g' % v) if isinstance(v, float) else str(v))
    if stack:
        raise ValueError('missing endif')
    out.append(tpl[pos:])
    return ''.join(out)


def make(name, tools, used, bed, chamber, temps, nozzles, d, outdir, layers=3):
    """tools, used und nozzles verwenden nullbasierte Extruder-Indizes, keine Docknummern."""
    initial = tools[0]
    env = dict(
        bed_temperature_initial_layer_single=bed, overall_chamber_temperature=chamber,
        initial_tool=initial, first_layer_temperature=temps, temperature=temps,
        is_extruder_used=[k in used for k in range(8)], total_layer_count=layers,
        first_layer_print_min=[-10.0, -10.0], first_layer_print_max=[10.0, 10.0],
        year=2026, month=12, day=23,
        filament_minimal_purge_on_wipe_tower=[15.0] * 10, filament_type=['PLA'] * 10)
    lines = ['; DTC (5X) Test-G-Code "%s" (make_testgcode.py, Profil D5X, Messprotokoll 15.12.2026)' % name,
             '; Duesen: ' + ', '.join('T%d %.2f' % (DOCKS[i], n) for i, n in enumerate(nozzles)),
             'T%d ; Orca waehlt den ersten Kopf vor dem Start-G-Code' % DOCKS[initial]]
    lines += render(d['machine_start_gcode'], env).splitlines()
    lines += ['G90', 'M83']
    cur = initial
    for layer in range(layers):
        z = round(0.2 * (layer + 1), 3)
        t = tools[layer % len(tools)]
        lines += [';LAYER_CHANGE', ';Z:%g' % z]
        if t != cur:
            env.update(previous_extruder=cur, next_extruder=t, layer_num=layer, toolchange_z=z)
            lines += render(d['change_filament_gcode'], env).splitlines()
            cur = t
        w = nozzles[cur] * 1.125                                   # Linienbreite nach Duese des Werkzeugs
        e = w * 0.2 * 20 / 1.75 ** 2 / math.pi * 4                 # grobe Foerdermenge (mm Filament) fuer 20 mm
        lines += ['G1 Z%g F600' % z, 'G1 X-10 Y-10 F6000', 'G1 X10 Y-10 E%.4f F3000' % e, 'G1 X10 Y10 E%.4f' % e]
    lines += render(d['machine_end_gcode'], env).splitlines()
    path = os.path.join(outdir, name + '.gcode')
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(l for l in lines if l.strip() != '') + '\n')
    return path


def main():
    outdir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'docs', 'd5x', 'testgcode')
    os.makedirs(outdir, exist_ok=True)
    d = json.load(open(PROFILE, encoding='utf-8'))
    nozzles = [float(x) for x in json.load(open(MIXED, encoding='utf-8'))['nozzle_diameter']]
    if nozzles != [0.25] + [0.5] * 6 + [1.0]:
        raise ValueError('Mixed nozzle profile does not match dock layout')
    temps = [215.0] * 8
    made = [
        make('test_T0_einfarbig', [0], [0], 60, 0, temps, nozzles, d, outdir),
        make('test_T0_T1_zweifarbig', [0, 1], [0, 1], 60, 0, temps, nozzles, d, outdir),
        # Keep the old fixture name for consumers. T7 now has a standard 0.5 mm nozzle.
        make('test_T3_T7_fein', [3, 5], [3, 5], 60, 0, temps, nozzles, d, outdir),
        make('test_T3_T0_fein', [3, 0], [3, 0], 60, 0, temps, nozzles, d, outdir),
        make('test_T9_T6_grob', [7, 4], [7, 4], 60, 0, temps, nozzles, d, outdir),
    ]
    for p in made:
        print(p)


if __name__ == '__main__':
    main()
