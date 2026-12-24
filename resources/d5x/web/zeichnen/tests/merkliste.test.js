// Pens of "Meine Stifte" (tab Werkzeugköpfe) in the drawing tab. node merkliste.test.js
var assert = require("assert"), F = require("../stifte.js");
var basis = F.liste([]), l = F.mitMerkliste(basis, [{ name: "Kuli rot", colour: "#d02020" }, null, { colour: "#00ff00" }, { name: "Edding" }]);
assert.deepStrictEqual(l.slice(basis.length).map(function (p) { return [p.id, p.name, p.farbe]; }),
  [["merk1", "Kuli rot", "#d02020"], ["merk4", "Edding", "#1d1d24"]]);
assert.strictEqual(F.finde(l, "merk1").breite, basis[0].breite);
// width changed in the drawing tab stays, name and colour follow the list
var l2 = F.mitMerkliste(F.liste([{ id: "merk1", name: "alt", farbe: "#000000", breite: 0.8 }]), [{ name: "Kuli blau", colour: "#2040c0" }]);
assert.deepStrictEqual([F.finde(l2, "merk1").name, F.finde(l2, "merk1").farbe, F.finde(l2, "merk1").breite], ["Kuli blau", "#2040c0", 0.8]);
// an emptied entry disappears
assert.strictEqual(F.mitMerkliste(F.liste([{ id: "merk1", name: "alt" }]), []).length, basis.length);
assert.strictEqual(F.mitMerkliste(basis, "kaputt").length, basis.length);
console.log("ok");
