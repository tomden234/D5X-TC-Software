"use strict";
const assert = require("node:assert/strict");
const test = require("node:test");
const P = require("../png2plot.js");
const S = require("../stile.js");

function bild(w, h, helligkeit) {
  const g = Float32Array.from({ length: w * h }, (_, i) => helligkeit(i % w, Math.floor(i / w)));
  return { w, h, g };
}

function rechnen(stil, img, zusatz = {}) {
  const o = { ...S.optionen(stil, S.DICHTE_STANDARD), ...zusatz };
  if (o.schwauto) delete o.schwelle;
  return P.linienPlus(img, o);
}

function segmente(linien, f) {
  for (const linie of linien) {
    for (let i = 1; i < linie.length; i++) {
      const [x, y] = linie[i - 1], [xx, yy] = linie[i];
      f(x, y, xx, yy, Math.hypot(xx - x, yy - y));
    }
  }
}

test("Fotostile lassen weißes Papier frei und staffeln die Tonwerte", () => {
  const weiss = bild(240, 180, () => 1);
  const flaechen = bild(240, 180, x => x < 80 ? 0.87 : x < 160 ? 0.48 : 0.12);
  for (const { id, preset } of S.STILE) {
    if (!preset) continue;
    assert.deepEqual(rechnen(id, weiss, { tonk: -45 }), [], id);
    if (id === "strich") continue;

    const linien = rechnen(id, flaechen);
    for (const linie of linien) {
      assert(linie.every(([x, y]) => x >= 0 && x < flaechen.w && y >= 0 && y < flaechen.h), id);
    }
    const weg = [0, 0, 0];
    segmente(linien, (x, y, xx, yy, len) => {
      const mitte = (x + xx) / 2;
      if (mitte % 80 > 12 && mitte % 80 < 68 && Math.min(y, yy) > 10 && Math.max(y, yy) < 170) {
        weg[Math.floor(mitte / 80)] += len;
      }
    });
    assert(weg[0] < weg[1] && weg[1] < weg[2], id + " " + weg);
  }
});

test("Meisterzeichnung beruhigt eine unscharfe Hintergrundkante ohne Modellmaske", () => {
  const foto = bild(560, 400, (x, y) => {
    if (Math.hypot((x - 307) / 120, (y - 255) / 95) < 1) {
      const streifen = (x + y) % 23;
      return streifen >= 7 && streifen <= 15 ? 0.35 : 0.69;
    }
    const abstand = (y - 55 - 0.11 * x) / 9;
    return 0.82 - 0.61 * Math.exp(-0.5 * abstand * abstand);
  });
  const linien = rechnen("meister", foto, { detail: foto.w });
  let hintergrund = 0, motiv = 0;
  segmente(linien, (x, y, xx, yy, len) => {
    const mx = (x + xx) / 2, my = (y + yy) / 2;
    if (my < 131) hintergrund += len;
    if (mx > 220 && mx < 405 && my > 188 && my < 320) motiv += len;
  });
  assert(motiv > foto.w * 5, "Die scharfen Streifen bleiben lesbar");
  assert(hintergrund < motiv / 10, "Die weiche Kante tritt zurück");
});

test("Meisterzeichnung hält Kartenlinien getrennt und dämpft schwache Hintergrundlinien", () => {
  const weiss = bild(190, 130, () => 1);
  const karte = bild(190, 130, (x, y) => y > 18 && y < 112 && [50, 54, 152].includes(x) ? 0.44 : 1);
  const maske = bild(190, 130, x => x < 96 ? 1 : 0);
  for (const skal of [1, 2]) {
    const linien = rechnen("meister", weiss, { linienkarte: karte.g, maske, skal });
    const lang = linien.filter(l => Math.abs(l[0][1] - l.at(-1)[1]) > 75);
    assert.equal(lang.length, 2);
    assert(lang.some(l => l.every(([x]) => Math.abs(x - 50) < 1)));
    assert(lang.some(l => l.every(([x]) => Math.abs(x - 54) < 1)));
    assert(linien.every(l => l.every(([x]) => x < 96)));
  }
  assert.deepEqual(rechnen("meister", weiss, { linienkarte: karte.g.subarray(1), maske }), []);
});

test("Meisterzeichnung hält beide Diagonalen eines Kartenkreuzes durchgehend", () => {
  const weiss = bild(180, 180, () => 1);
  const karte = bild(180, 180, (x, y) => x >= 25 && x <= 155 && (x === y || x + y === 180) ? 0.18 : 1);
  for (const skal of [1, 2]) {
    const linien = rechnen("meister", weiss, { linienkarte: karte.g, maske: weiss.g, skal });
    const lang = linien.filter(l => Math.abs(l[0][0] - l.at(-1)[0]) > 120 && Math.abs(l[0][1] - l.at(-1)[1]) > 120);
    assert.equal(lang.length, 2);
    assert(lang.some(l => l.every(([x, y]) => Math.abs(x - y) < 1.5)));
    assert(lang.some(l => l.every(([x, y]) => Math.abs(x + y - 180) < 1.5)));
  }
});

test("Meisterzeichnung zeichnet helle, gekreuzte Streben aus dem Foto", () => {
  const imMotiv = (x, y) => x >= 38 && x <= 202 && y >= 38 && y <= 202;
  const foto = bild(240, 240, (x, y) => {
    if (!imMotiv(x, y)) return 0.6;
    return (x - y + 250) % 26 <= 2 || (x + y) % 26 <= 2 ? 0.83 : 0.23;
  });
  const maske = bild(240, 240, (x, y) => imMotiv(x, y) ? 1 : 0);
  const linien = rechnen("meister", foto, { maske, detail: 240, skal: 2 });
  const richtungen = [0, 0];
  for (const l of linien) {
    if (l.some(([x, y]) => x < 42 || x > 198 || y < 42 || y > 198)) continue;
    const dx = l.at(-1)[0] - l[0][0], dy = l.at(-1)[1] - l[0][1];
    if (l.length === 2 && Math.abs(dx) > 18 && Math.abs(Math.abs(dy / dx) - 1) < 0.09) richtungen[dx * dy > 0 ? 0 : 1]++;
  }
  assert(richtungen.every(n => n >= 3), richtungen.join(", "));
});

test("Meisterzeichnung füllt einen kleinen Fotokern und lässt sein Glanzlicht frei", () => {
  const foto = bild(520, 360, (x, y) => {
    const abstand = ((x - 260) / 4) ** 2 + ((y - 180) / 3) ** 2;
    if ((x - 261) ** 2 + (y - 179) ** 2 <= 1) return 0.93;
    return abstand < 1 ? 0.09 : abstand < 1.65 ? 0.40 : 0.74;
  });
  const karte = bild(foto.w, foto.h, () => 1);
  const linien = rechnen("meister", foto, { linienkarte: karte.g, maske: karte.g, detail: 520 });
  const kern = linien.filter(l => l.every(([x, y]) => ((x - 260) / 4) ** 2 + ((y - 180) / 3) ** 2 < 1.05));
  let weg = 0;
  segmente(kern, (x, y, xx, yy, len) => {
    for (let t = 0; t <= 1; t += 0.1) assert(Math.hypot(x + t * (xx - x) - 261, y + t * (yy - y) - 179) > 0.58);
    weg += len;
  });
  assert(weg > 10);
});

test("dunkle Kreuzstichflächen behalten alle Stiche in wenigen Linienzügen", () => {
  const c = 10;
  const linien = rechnen("kreuzstich", bild(91, 91, () => 0), { zelle: c, kstufen: 3 });
  let weg = 0;
  segmente(linien, (x, y, xx, yy, len) => { weg += len; });
  assert(Math.abs(weg - 9 * 9 * c * (2 * Math.SQRT2 + 1)) < 1e-6);
  assert(linien.length < 9 * 9);
  assert.deepEqual(P.vereinfachen([[0, 0], [4, 0], [1, 0]], 0.4), [[0, 0], [4, 0], [1, 0]]);
});

test("einfarbige Kritzel sind durchgehend, weit getrennte Motive bleiben getrennt", () => {
  assert.equal(rechnen("kritzel", bild(240, 180, () => 0), { rand: 0 }).length, 1);
  const inseln = bild(240, 180, (x, y) => {
    const links = (x - 55) ** 2 + (y - 90) ** 2 < 45 ** 2;
    const rechts = (x - 185) ** 2 + (y - 90) ** 2 < 38 ** 2;
    return links || rechts ? 0 : 1;
  });
  const linien = rechnen("kritzel", inseln);
  assert(linien.some(l => l[0][0] < 102) && linien.some(l => l[0][0] > 145));
  assert(linien.every(l => l.every(([x]) => x < 108) || l.every(([x]) => x > 138)));
});

test("Strichvorlagen behalten Mittellinien und gefüllte Formen ihren Umriss", () => {
  const vorlage = bild(120, 120, (x, y) => x >= 58 && x <= 62 && y > 15 && y < 104 ? 0 : 1);
  const linien = rechnen("strich", vorlage);
  assert.equal(linien.length, 1);
  assert(linien[0].every(([x]) => Math.abs(x - 60) <= 1));

  const flaeche = bild(240, 180, (x, y) => x > 80 && x < 160 && y > 45 && y < 135 ? 0 : 1);
  const umriss = rechnen("strich", flaeche);
  assert(umriss.length > 0);
  assert(umriss.every(l => l.every(([x, y]) => x < 84 || x > 156 || y < 49 || y > 131)));
});

test("Wellen und Spiralen ziehen lange Bahnen durch ein helles Motiv", () => {
  const img = bild(320, 220, x => x > 72 && x < 248 ? 0.79 : 1);
  for (const id of ["wellen", "spirale"]) {
    const linien = rechnen(id, img, { auto: false });
    let lang = 0, gesamt = 0;
    for (const linie of linien) {
      let weg = 0;
      segmente([linie], (x, y, xx, yy, len) => {
        assert(x >= 69 && x <= 251 && xx >= 69 && xx <= 251, id);
        weg += len;
      });
      if (weg > 75) lang += weg;
      gesamt += weg;
    }
    assert(gesamt > 0 && lang / gesamt > 0.65, id);
  }
});

test("Schraffuren folgen einer gekrümmten Tonfläche", () => {
  const img = bild(320, 260, (x, y) => Math.min(0.96, 0.18 + Math.abs(Math.hypot(x - 160, y - 130) - 73) * 0.014));
  for (const [id, art] of [["schraffur", "schraffur"], ["kupfer", "fluss"]]) {
    const linien = rechnen(id, img, { auto: false, arten: [art] });
    let gekruemmt = 0;
    for (const linie of linien) {
      let weg = 0;
      segmente([linie], (x, y, xx, yy, len) => { weg += len; });
      const [x, y] = linie[0], [xx, yy] = linie.at(-1);
      if (weg - Math.hypot(xx - x, yy - y) > 0.5) gekruemmt++;
    }
    assert(gekruemmt > linien.length / 6, id);
  }
});

test("Strich erkennt Konturen in Schatten und entfernt einen geraden Bildrand", () => {
  const img = bild(280, 200, (x, y) => {
    if (x < 18) return 0.42;
    return (x - 147) ** 2 + (y - 104) ** 2 < 43 ** 2 ? 0.13 : 0.25;
  });
  const linien = rechnen("strich", img);
  let weg = 0;
  segmente(linien, (x, y, xx, yy, len) => {
    assert(x > 70 && xx > 70);
    weg += len;
  });
  assert(weg > 200);
});

test("Die Kritzelkurve bleibt durchgehend und erzeugt wenige abrupte Kehrtwenden", () => {
  const linien = rechnen("kritzel", bild(240, 180, () => 0.15), { rand: 0 });
  assert.equal(linien.length, 1);
  const linie = linien[0];
  let kehren = 0;
  for (let i = 1; i < linie.length - 1; i++) {
    const [x, y] = linie[i - 1], [xx, yy] = linie[i], [xxx, yyy] = linie[i + 1];
    if ((xx - x) * (xxx - xx) + (yy - y) * (yyy - yy) < 0) kehren++;
  }
  assert(kehren < linie.length / 10);
});

test("Meisterzeichnung findet einen kleinen Dunkelkern in einer dunklen Umgebung", () => {
  const cx = 312, cy = 190;
  const foto = bild(620, 390, (x, y) => {
    const dx = x - cx, dy = y - cy;
    if ((dx - 2) ** 2 + (dy + 1) ** 2 <= 2) return 0.92;
    if ((dx / 6) ** 2 + (dy / 4) ** 2 < 1) return 0.095;
    if ((dx / 16) ** 2 + (dy / 10) ** 2 < 1) return 0.15;
    return 0.78;
  });
  const weiss = bild(foto.w, foto.h, () => 1).g;
  const linien = rechnen("meister", foto, { linienkarte: weiss, maske: weiss, detail: foto.w });
  let weg = 0;
  segmente(linien, (x, y, xx, yy, len) => {
    for (let schritt = 0; schritt < 20; schritt++) {
      const t = (schritt + 0.5) / 20;
      const dx = x + t * (xx - x) - cx, dy = y + t * (yy - y) - cy;
      assert(Math.hypot(dx - 2, dy + 1) > 0.9, "Das Glanzlicht bleibt frei");
      if ((dx / 5) ** 2 + (dy / 3) ** 2 < 1) weg += len / 20;
    }
  });
  assert(weg > 35, `Der Kern muss trotz des dunklen Umfelds gefüllt werden (${weg})`);
});

test("Meisterzeichnung füllt einen breiten Dunkelkern am Lid und hält den Glanzpunkt frei", () => {
  const cx = 315, cy = 176;
  const foto = bild(640, 460, (x, y) => {
    const dx = x - cx, dy = y - cy;
    if ((dx - 3) ** 2 + (dy + 3) ** 2 <= 5) return 0.89;
    if ((dx / 11) ** 2 + (dy / 6.7) ** 2 < 1) return 0.075;
    if (Math.abs(dx) <= 20 && Math.abs(dy + 4 - 0.0105 * dx ** 2) < 2.8) return 0.082;
    return (dx / 28) ** 2 + (dy / 14) ** 2 < 1 ? 0.25 : 0.69;
  });
  const weiss = bild(foto.w, foto.h, () => 1).g;
  for (const karten of [{}, { linienkarte: weiss, maske: weiss }]) {
    const linien = rechnen("meister", foto, { ...karten, detail: foto.w });
    let kernweg = 0;
    segmente(linien, (x, y, xx, yy, len) => {
      for (let schritt = 0; schritt < 20; schritt++) {
        const t = (schritt + 0.5) / 20;
        const dx = x + t * (xx - x) - cx, dy = y + t * (yy - y) - cy;
        const licht = Math.hypot(dx - 3, dy + 3);
        assert(licht > 1.4, "Der Glanzpunkt braucht Platz für die Stiftbreite");
        if ((dx / 8) ** 2 + (dy / 4.6) ** 2 < 1 && licht > 3.2) kernweg += len / 20;
      }
    });
    assert(kernweg > 96, `Die Pupille am Lid muss dunkel gefüllt werden (${kernweg})`);
  }
});

test("Meisterzeichnung zeichnet eine Falte im Gewebe mit ruhiger Tonlage", () => {
  const imStoff = (x, y) => x >= 60 && x <= 583 && y >= 132 && y <= 432;
  const zurFalte = (x, y) => y - 245 - 0.22 * (x - 140);
  const foto = bild(640, 460, (x, y) => {
    if (!imStoff(x, y)) return 0.85;
    const phase = 1.17 * x + 0.81 * y + 0.7 * Math.sin(0.056 * y + 0.025 * x);
    const korn = 0.12 * Math.sin(phase) +
      0.10 * Math.sin(1.11 * y - 0.94 * x + 0.73 * Math.sin(0.21 * phase)) +
      0.082 * Math.cos(1.57 * x - 0.29 * y);
    const schatten = 0.30 * Math.exp(-0.5 * ((zurFalte(x, y) + 8) / 8) ** 2);
    return Math.max(0.035, 0.48 - 0.15 * x / 640 + korn - schatten);
  });
  const maske = bild(foto.w, foto.h, (x, y) => Number(imStoff(x, y))).g;
  for (const karten of [{}, { maske }]) {
    let gewebeton = 0, falte = 0;
    segmente(rechnen("meister", foto, { ...karten, detail: foto.w }), (x, y, xx, yy, len) => {
      const mx = (x + xx) / 2, my = (y + yy) / 2;
      if (mx <= 92 || mx >= 555 || my <= 153 || my >= 404) return;
      const abstand = zurFalte(mx, my);
      if (abstand > -15 && abstand < -2) falte += len;
      if (Math.abs(abstand) > 40) gewebeton += len;
    });
    assert(gewebeton > 6000 && gewebeton < 18000, `Ruhige Schraffur im Gewebe (${gewebeton})`);
    assert(falte > 2050, `Die Falte bleibt dicht gezeichnet (${falte})`);
  }
});

test("Meisterzeichnung hält Fenster klar über einem ruhigen strukturierten Hang", () => {
  const fassadenhoehe = (x, y) => y - 0.18 * (x - 140);
  const foto = bild(640, 460, (x, y) => {
    const hoehe = fassadenhoehe(x, y);
    if (x >= 142 && x <= 492 && hoehe >= 119 && hoehe <= 309) {
      if ((hoehe - 119) % 47 < 4 || (x - 142) % 70 < 3 || x >= 490) return 0.18;
      const fensterX = (x - 146) % 70, fensterY = (hoehe - 125) % 47;
      return fensterX > 18 && fensterX < 29 && fensterY > 10 && fensterY < 29 ? 0.13 : 0.78;
    }
    const hang = Math.sin(x * 0.078 + y * 0.063) * Math.cos(y * 0.11 - x * 0.04);
    const textur = Math.sin(x * 0.27 + y * 0.11) * Math.cos(y * 0.25 - x * 0.078);
    return Math.max(0.07, 0.60 - Math.min(0.38, y / 460 * 0.42) * (0.63 + 0.7 * (hang + 0.36 * textur)));
  });
  const linien = rechnen("meister", foto, { detail: foto.w });
  let fassade = 0, hang = 0;
  const fenster = new Array(20).fill(0);
  segmente(linien, (x, y, xx, yy, len) => {
    for (let schritt = 0; schritt < 5; schritt++) {
      const t = (schritt + 0.5) / 5;
      const mx = x + (xx - x) * t, my = y + (yy - y) * t;
      const hoehe = fassadenhoehe(mx, my), weg = len / 5;
      if (mx > 138 && mx < 496 && hoehe > 115 && hoehe < 314) fassade += weg;
      if (my > 398 && mx > 100 && mx < 540) hang += weg;
      const spalte = Math.floor((mx - 146) / 70), zeile = Math.floor((hoehe - 125) / 47);
      const fensterX = (mx - 146) % 70, fensterY = (hoehe - 125) % 47;
      if (spalte >= 0 && spalte < 5 && zeile >= 0 && zeile < 4 &&
          fensterX >= 16 && fensterX <= 31 && fensterY >= 8 && fensterY <= 31) {
        fenster[zeile * 5 + spalte] += weg;
      }
    }
  });
  assert(fenster.every(weg => weg >= 36), "Alle Fenster bleiben sichtbar");
  assert(hang > 50 && hang < fassade * 0.18, "Der Hang trägt einen leichten Ton");
});
