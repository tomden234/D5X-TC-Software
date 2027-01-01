// DTC (5X): small PDF writer for the sheets (safety test, acceptance report). A4, Helvetica, lines and filled shapes.
// No library: the interface has to work without internet. All measures in mm from the top left corner.
"use strict";
const PDF_W = {
  F1: [278,278,355,556,556,889,667,191,333,333,389,584,278,333,278,278,556,556,556,556,556,556,556,556,556,556,278,278,584,584,584,556,1015,667,667,722,722,667,611,778,722,278,500,667,556,833,722,778,667,778,722,667,611,722,667,944,667,667,611,278,278,278,469,556,333,556,556,500,556,556,278,556,556,222,222,500,222,833,556,556,556,556,333,500,278,556,500,722,500,500,500,334,260,334,584,350,556,350,222,556,333,1000,556,556,333,1000,667,333,1000,350,611,350,350,222,222,333,333,350,556,1000,333,1000,500,333,944,350,500,667,278,333,556,556,556,556,260,556,333,737,370,556,584,333,737,333,400,584,333,333,333,556,537,278,333,333,365,556,834,834,834,611,667,667,667,667,667,667,1000,722,667,667,667,667,278,278,278,278,722,722,778,778,778,778,778,584,778,722,722,722,722,667,667,611,556,556,556,556,556,556,889,500,556,556,556,556,278,278,278,278,556,556,556,556,556,556,556,584,611,556,556,556,556,500,556,500],
  F2: [278,333,474,556,556,889,722,238,333,333,389,584,278,333,278,278,556,556,556,556,556,556,556,556,556,556,333,333,584,584,584,611,975,722,722,722,722,667,611,778,722,278,556,722,611,833,722,778,667,778,722,667,611,722,667,944,667,667,611,333,278,333,584,556,333,556,611,556,611,556,333,611,611,278,278,556,278,889,611,611,611,611,389,556,333,611,556,778,556,556,500,389,280,389,584,350,556,350,278,556,500,1000,556,556,333,1000,667,333,1000,350,611,350,350,278,278,500,500,350,556,1000,333,1000,556,333,944,350,500,667,278,333,556,556,556,556,280,556,333,737,370,556,584,333,737,333,400,584,333,333,333,611,556,278,333,333,365,556,834,834,834,611,722,722,722,722,722,722,1000,722,667,667,667,667,278,278,278,278,722,722,778,778,778,778,778,584,778,722,722,722,722,667,667,611,556,556,556,556,556,556,889,556,556,556,556,556,278,278,278,278,611,611,611,611,611,611,611,584,611,611,611,611,611,556,611,556],
};
// WinAnsi: what the built-in fonts of a PDF can show. Greek letters and comparison signs are written out.
const PDF_SPELL = {'Ω': 'Ohm', '≤': 'höchstens', '≥': 'mindestens', '−': '-', '✓': '', '\u202f': ' ', '\u00a0': ' ', '₂': '2', '→': '-'};
const PDF_HIGH = {'€': 128, '‚': 130, '„': 132, '…': 133, '‘': 145, '’': 146, '“': 147, '”': 148, '•': 149, '–': 150, '—': 151};
const pdfCodes = s => [...String(s ?? '').replace(/[Ω≤≥−✓\u202f\u00a0₂→]/g, c => PDF_SPELL[c])].map(c => {
  const n = c.codePointAt(0);
  return PDF_HIGH[c] || ((n >= 32 && n < 127) || (n >= 160 && n < 256) ? n : 63);
});
const PDF_MM = 72 / 25.4;

class Pdf {
  constructor(title = '') { this.title = title; this.pages = []; this.page(); }
  page() { this.ops = []; this.pages.push(this.ops); return this; }
  // width of a text in mm
  width(s, size = 10, bold = false) { const w = PDF_W[bold ? 'F2' : 'F1']; return pdfCodes(s).reduce((a, c) => a + (w[c - 32] || 0), 0) / 1000 * size / PDF_MM; }
  // splits into lines that fit; a word that is too long on its own is cut
  wrap(s, max, size = 10, bold = false) {
    const lines = [];
    for (const part of String(s ?? '').split('\n')) {
      let line = '';
      for (let word of part.split(' ')) {
        while (this.width(word, size, bold) > max && word.length > 1) {
          if (line) { lines.push(line); line = ''; }
          let n = word.length - 1;
          while (n > 1 && this.width(word.slice(0, n), size, bold) > max) n--;
          lines.push(word.slice(0, n)); word = word.slice(n);
        }
        const next = line ? line + ' ' + word : word;
        if (line && this.width(next, size, bold) > max) { lines.push(line); line = word; } else line = next;
      }
      lines.push(line);
    }
    return lines;
  }
  static color(c, op) { const n = parseInt(c.slice(1), 16); return [n >> 16, n >> 8 & 255, n & 255].map(v => (v / 255).toFixed(3)).join(' ') + ' ' + op; }
  pt(x, y) { return (x * PDF_MM).toFixed(2) + ' ' + ((297 - y) * PDF_MM).toFixed(2); }
  // y is the base line; align: left, center, right (of x)
  text(x, y, s, {size = 10, bold = false, color = '#1d2223', align = 'left'} = {}) {
    const w = align === 'left' ? 0 : this.width(s, size, bold) / (align === 'center' ? 2 : 1);
    const hex = pdfCodes(s).map(c => c.toString(16).padStart(2, '0')).join('');
    this.ops.push(`BT ${Pdf.color(color, 'rg')} /${bold ? 'F2' : 'F1'} ${size} Tf ${this.pt(x - w, y)} Td <${hex}> Tj ET`);
    return this;
  }
  line(x1, y1, x2, y2, {color = '#1d2223', width = 0.2} = {}) { this.ops.push(`${Pdf.color(color, 'RG')} ${(width * PDF_MM).toFixed(2)} w ${this.pt(x1, y1)} m ${this.pt(x2, y2)} l S`); return this; }
  // points [[x, y], ...], closed; fill and/or stroke color
  shape(points, {fill = null, stroke = null, width = 0.2} = {}) {
    const d = points.map((p, i) => this.pt(...p) + (i ? ' l' : ' m')).join(' ') + ' h';
    this.ops.push([fill && Pdf.color(fill, 'rg'), stroke && Pdf.color(stroke, 'RG'), (width * PDF_MM).toFixed(2) + ' w', d, fill && stroke ? 'B' : fill ? 'f' : 'S'].filter(Boolean).join(' '));
    return this;
  }
  rect(x, y, w, h, opt) { return this.shape([[x, y], [x + w, y], [x + w, y + h], [x, y + h]], opt); }
  circle(x, y, r, opt) { return this.shape(Array.from({length: 48}, (_, i) => [x + r * Math.cos(i * Math.PI / 24), y + r * Math.sin(i * Math.PI / 24)]), opt); }
  // the whole file as text of single bytes
  toString() {
    const objs = [], add = s => objs.push(s), n = this.pages.length;
    const str = s => '(' + String.fromCharCode(...pdfCodes(s)).replace(/[()\\]/g, '\\$&') + ')';
    add('<< /Type /Catalog /Pages 2 0 R /Lang (de-DE) >>');
    add(`<< /Type /Pages /Count ${n} /Kids [${this.pages.map((_, i) => 6 + 2 * i + ' 0 R').join(' ')}] >>`);
    add('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>');
    add('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>');
    add(`<< /Title ${str(this.title)} /Producer (DTC 5X) >>`);
    this.pages.forEach((ops, i) => {
      add(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${(210 * PDF_MM).toFixed(2)} ${(297 * PDF_MM).toFixed(2)}] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents ${7 + 2 * i} 0 R >>`);
      const s = ops.join('\n');
      add(`<< /Length ${s.length} >>\nstream\n${s}\nendstream`);
    });
    let out = '%PDF-1.4\n%\xe2\xe3\xcf\xd3\n'; const at = [];
    objs.forEach((o, i) => { at.push(out.length); out += `${i + 1} 0 obj\n${o}\nendobj\n`; });
    const xref = out.length;
    out += `xref\n0 ${objs.length + 1}\n0000000000 65535 f \n` + at.map(a => String(a).padStart(10, '0') + ' 00000 n \n').join('');
    return out + `trailer\n<< /Size ${objs.length + 1} /Root 1 0 R /Info 5 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
  }
  bytes() { const s = this.toString(); return Uint8Array.from(s, c => c.charCodeAt(0)); }
  save(name) {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([this.bytes()], {type: 'application/pdf'})); a.download = name;
    document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 60000);
  }
}
if (typeof module !== 'undefined') module.exports = {Pdf};
