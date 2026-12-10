// DTC Control: App-Dateien für die APK nach capacitor/www kopieren (ersetzt den Einzeiler in package.json).
// Aufgabe 1 (JETZT2): der alte Filter erkannte nur "/" als Trenner. Unter Windows (Toms Laptop) sind es "\",
// dann wurde capacitor/ mitkopiert -> Node bricht ab ("cannot copy to a subdirectory of self").
// Diese Fassung prüft nur die Namen der obersten Ordner und fügt die APK-Brücke in index.html ein.
// NICHT GETESTET: auf Hendriks PC ist kein Node installiert (Installation nur mit OK).
const fs = require('fs');
const path = require('path');

const quelle = path.resolve(__dirname, '..');
const ziel = path.resolve(__dirname, 'www');
const AUSLASSEN = new Set(['capacitor', 'test', 'deploy', 'node_modules', '.git']);

fs.rmSync(ziel, {recursive: true, force: true});
fs.mkdirSync(ziel, {recursive: true});
for (const name of fs.readdirSync(quelle)) {
  if (AUSLASSEN.has(name)) continue;
  fs.cpSync(path.join(quelle, name), path.join(ziel, name), {recursive: true});
}
fs.mkdirSync(path.join(ziel, 'capacitor'), {recursive: true});
fs.copyFileSync(path.join(__dirname, 'native-bruecke.js'), path.join(ziel, 'capacitor', 'native-bruecke.js'));

const index = path.join(ziel, 'index.html');
const html = fs.readFileSync(index, 'utf8');
const app = '<script type="module" src="js/app.js"></script>';
if (!html.includes('native-bruecke.js')) {
  if (!html.includes(app)) throw new Error('index.html: Zeile mit js/app.js nicht gefunden');
  fs.writeFileSync(index, html.replace(app, app + '\n<script type="module" src="capacitor/native-bruecke.js"></script>'));
}
console.log('www bereit:', ziel);
