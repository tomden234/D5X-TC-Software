// pen row S0..S7 (CAD v25) and the G-code for it. node docks.test.js
"use strict";
const assert = require("assert"), F = require("../stifte.js"), P = require("../png2plot.js");

const d = F.docks(null, "kuli");
assert.deepStrictEqual(d[0], { dock: 0, stift: "kuli" });
assert.strictEqual(F.imDock(d, 0), 0);
assert.strictEqual(F.docks([{ dock: 7 }, null, { dock: 7 }], "kuli").filter(Boolean).length, 2, "the place is the pen number");

const lage = (s, titel) => ({ s, titel, stift: { name: titel }, lines: [[[0, 0], [10, 0]]] });
const g = P.gcodeStifte([lage(0, "Cyan"), lage(1, "Magenta"), lage(0, "Schwarz")], { docks: [0, 1, -1, -1, -1, -1, -1, -1] }).text.split("\n");
assert(!g.some(l => l.startsWith("DX_PEN_SLOT")), "no nozzle dock is taken");
assert(g.some(l => /^D5X_PLOT_START STIFT=0 PRINT_MIN=\S+ PRINT_MAX=\S+ PEN=0$/.test(l)), "start with S0");
// S1 is changed by the printer; S0 gets a second colour, so the person is asked
assert.deepStrictEqual(g.filter(l => /^(S\d|PAUSE)$/.test(l)), ["S1", "S0", "PAUSE"]);
const zwei = P.gcodeStifte([lage(3, "Cyan")], { docks: [-1, -1, -1, 3, -1, -1, -1, -1] }).text;
assert(/D5X_PLOT_START STIFT=3 .* PEN=3\n/.test(zwei) && !/^(S\d|PAUSE)$/m.test(zwei));
console.log("docks: ok");
