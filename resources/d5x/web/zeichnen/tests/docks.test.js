// pens in the docks (CAD v24, S0..S7) and the G-code for them. node docks.test.js
"use strict";
const assert = require("assert"), F = require("../stifte.js"), P = require("../png2plot.js");

const d = F.docks(null, "kuli");
assert.deepStrictEqual(d[0], { dock: 7, stift: "kuli" });
assert.strictEqual(F.imDock(d, 7), 0);
assert.strictEqual(F.docks([{ dock: 0 }, { dock: 4 }, { dock: 4 }], "kuli").filter(Boolean).length, 1, "dock 0 and a taken dock are dropped");

const lage = (s, titel) => ({ s, titel, stift: { name: titel }, lines: [[[0, 0], [10, 0]]] });
const g = P.gcodeStifte([lage(0, "Cyan"), lage(1, "Magenta"), lage(0, "Schwarz")], { docks: [7, 4, -1, -1, -1, -1, -1, -1] }).text.split("\n");
const slots = g.filter(l => l.startsWith("DX_PEN_SLOT"));
assert.strictEqual(slots.length, 8);
assert.deepStrictEqual(slots.slice(6).map(l => l.slice(0, 23)), ["DX_PEN_SLOT S=0 SLOT=7 ", "DX_PEN_SLOT S=1 SLOT=4 "]);
assert(g.some(l => /^D5X_PLOT_START STIFT=7 PRINT_MIN=\S+ PRINT_MAX=\S+ PEN=0$/.test(l)), "start with S0");
// S1 is changed by the printer; S0 gets a second colour, so the person is asked
assert.deepStrictEqual(g.filter(l => /^(S\d|PAUSE)$/.test(l)), ["S1", "S0", "PAUSE"]);
const zwei = P.gcodeStifte([lage(3, "Cyan")], { docks: [-1, -1, -1, 2, -1, -1, -1, -1] }).text;
assert(/D5X_PLOT_START STIFT=2 .* PEN=3\n/.test(zwei) && !/^(S\d|PAUSE)$/m.test(zwei));
console.log("docks: ok");
