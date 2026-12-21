"""Build guard (Tom 21.12., Issue 43): files of the GUI module must not include libslic3r/I18N.hpp.

The GUI module is compiled with SLIC3R_CURRENTLY_COMPILING_GUI_MODULE; there libslic3r/I18N.hpp stops the
build with #error (only GUI_App.cpp may, with SLIC3R_ALLOW_LIBSLIC3R_I18N_IN_SLIC3R). PR 38 had this line in
src/d5x/toolheads/gui/ErrorHelp.cpp and the merged slicer branch did not build on Tom's PC."""
import pathlib, re

ROOT = pathlib.Path(__file__).resolve().parents[2]
GUI_DIRS = [ROOT / "src" / "d5x", ROOT / "src" / "slic3r"]


def gui_files():
    for d in GUI_DIRS:
        for p in d.rglob("*"):
            if p.suffix in (".cpp", ".hpp", ".h") and (d.name == "slic3r" or "gui" in p.parts):
                yield p


def test_no_libslic3r_i18n_in_gui_module():
    bad = []
    for p in gui_files():
        text = p.read_text(encoding="utf-8", errors="replace")
        if re.search(r'#\s*include\s*[<"]libslic3r/I18N\.hpp[>"]', text) and "SLIC3R_ALLOW_LIBSLIC3R_I18N_IN_SLIC3R" not in text:
            bad.append(str(p.relative_to(ROOT)))
    assert not bad, "libslic3r/I18N.hpp in GUI files (build stops with #error): " + ", ".join(bad)


def test_error_help_uses_gui_translation():
    text = (ROOT / "src" / "d5x" / "toolheads" / "gui" / "ErrorHelp.cpp").read_text(encoding="utf-8")
    assert "GUI::I18N::translate_utf8(msgid)" in text


# Windows headers (rpcndr.h, windef.h) define these as macros; as a variable name in a GUI file they break the build
# with MSVC only (Tom 21.12.: "small" in ErrorHelp.cpp).
WINDOWS_MACROS = ("small", "near", "far", "hyper")


def test_no_windows_macro_names_as_variables_in_d5x_gui():
    bad = []
    for p in gui_files():
        if "d5x" not in p.parts:
            continue
        for no, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            code = re.sub(r'"(?:[^"\\]|\\.)*"', '""', line.split("//")[0])
            for m in WINDOWS_MACROS:
                if re.search(r"\b(?:bool|int|double|float|auto|char|const)\s+(?:&\s*)?" + m + r"\b", code):
                    bad.append(f"{p.relative_to(ROOT)}:{no}: {m}")
    assert not bad, "Windows macro names used as variables: " + ", ".join(bad)
