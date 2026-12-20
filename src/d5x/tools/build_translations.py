#!/usr/bin/env python3
# D5XSlicer (DTC) - compiles the translation catalogs without gettext and adds the German D5X texts.
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
"""
Usage (from the repository root):
    python src/d5x/tools/build_translations.py            # writes resources/i18n/<language>/OrcaSlicer.mo
    python src/d5x/tools/build_translations.py --check    # only checks that every D5X text has a German one
    python src/d5x/tools/build_translations.py --lenient  # as the first, exit code 0 also with missing texts (CMake)

OrcaSlicer's .mo files are build results (ignored by git) and normally need gettext's msgfmt. The D5X texts
live in resources/d5x/i18n/de.json, so no file of OrcaSlicer changes. Texts that OrcaSlicer already translates
do not have to be repeated there.
"""
import argparse
import ast
import json
import re
import struct
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
LITERAL = r'"(?:[^"\\]|\\.)*"'
CALL = re.compile(r'\b(?:_L|_u8L|L)\(\s*((?:' + LITERAL + r'\s*)+)\)')
PLACEHOLDER = re.compile(r'%[-+#0]*\d*(?:\.\d+)?[a-zA-Z%]')


def read_po(path: Path) -> dict:
    """msgid -> msgstr in .mo notation (context before \\x04, plural forms separated by \\0); fuzzy entries are skipped."""
    out, entry, field, fuzzy = {}, {}, None, False

    def flush():
        nonlocal entry, field, fuzzy
        if "msgid" in entry and not fuzzy:
            key = entry["msgid"]
            if "msgid_plural" in entry:
                key += "\0" + entry["msgid_plural"]
                forms = [entry[k] for k in sorted((k for k in entry if k.startswith("msgstr[")), key=lambda k: int(k[7:-1]))]
                value = "\0".join(forms) if all(forms) else ""
            else:
                value = entry.get("msgstr", "")
            if "msgctxt" in entry:
                key = entry["msgctxt"] + "\x04" + key
            if value:
                out[key] = value
        entry, field, fuzzy = {}, None, False

    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("#"):
            if field and field.startswith("msgstr"):
                flush()
            if line.startswith("#,") and "fuzzy" in line:
                fuzzy = True
            continue
        m = re.match(r'(msgctxt|msgid_plural|msgid|msgstr(?:\[\d+\])?)\s+(".*")$', line)
        if m:
            if m.group(1) in ("msgctxt", "msgid") and field and field.startswith("msgstr"):
                flush()
            field = m.group(1)
            entry[field] = ast.literal_eval(m.group(2))
        elif line.startswith('"') and field:
            entry[field] += ast.literal_eval(line)
    flush()
    return out


def write_mo(path: Path, texts: dict):
    items = sorted((k.encode("utf-8"), v.encode("utf-8")) for k, v in texts.items())
    n, ids, strs, keys, values = len(items), b"", b"", [], []
    for k, v in items:
        keys.append((len(k), len(ids)))
        values.append((len(v), len(strs)))
        ids += k + b"\0"
        strs += v + b"\0"
    start = 28 + 16 * n
    data = struct.pack("<7I", 0x950412DE, 0, n, 28, 28 + 8 * n, 0, start)
    data += b"".join(struct.pack("<2I", length, start + off) for length, off in keys)
    data += b"".join(struct.pack("<2I", length, start + len(ids) + off) for length, off in values)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data + ids + strs)


def d5x_texts() -> dict:
    """Translatable texts of src/d5x -> first file; the printer hub has its own table (HubText.cpp)."""
    found = {}
    for path in sorted((REPO / "src" / "d5x").rglob("*.cpp")):
        if "printer_hub" in path.parts or "tests" in path.parts:
            continue
        for m in CALL.finditer(path.read_text(encoding="utf-8")):
            text = "".join(ast.literal_eval(s) for s in re.findall(LITERAL, m.group(1)))
            found.setdefault(text, path.name)
    return found


def check(orca: dict, german: dict) -> list:
    errors = [f"{name}: no German text for {text!r}" for text, name in d5x_texts().items()
              if text.strip() and text not in german and text not in orca]
    for text, translation in german.items():
        if PLACEHOLDER.findall(text) != PLACEHOLDER.findall(translation):
            errors.append(f"placeholders differ: {text!r} -> {translation!r}")
    return errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--lenient", action="store_true", help="report missing German texts but do not fail (build step)")
    args = ap.parse_args()
    german = json.loads((REPO / "resources" / "d5x" / "i18n" / "de.json").read_text(encoding="utf-8"))
    i18n = REPO / "localization" / "i18n"
    errors = check(read_po(i18n / "de" / "OrcaSlicer_de.po"), german)
    for e in errors:
        print(e, file=sys.stderr)
    if not args.check:
        for po in sorted(i18n.glob("*/OrcaSlicer*.po")):
            texts = read_po(po)
            if po.parent.name == "de":
                texts = {**german, **texts}  # OrcaSlicer's own wording wins for shared texts
            write_mo(REPO / "resources" / "i18n" / po.parent.name / "OrcaSlicer.mo", texts)
            print(f"{po.parent.name}: {len(texts)} texts")
    print(f"German D5X texts: {len(german)}, {len(errors)} error(s)")
    return 1 if errors and not args.lenient else 0


if __name__ == "__main__":
    sys.exit(main())
