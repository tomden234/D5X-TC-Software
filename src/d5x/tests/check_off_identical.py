#!/usr/bin/env python3
# D5XSlicer (D5X-TC) - checks that every change to an Orca file vanishes when D5X_ENABLE is OFF.
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
"""
Usage:  python src/d5x/tests/check_off_identical.py <orca-base-ref> [<head-ref>]
        e.g. python src/d5x/tests/check_off_identical.py v2.5.3

For every file that differs between the Orca base and HEAD outside the D5X folders:
  * C/C++ sources: "#ifdef D5X_ENABLE ... [#else ...] #endif" blocks are resolved as if
    D5X_ENABLE were undefined; the result must equal the Orca base file.
  * CMake files: "if (D5X_ENABLE) ... endif ()" blocks, "option(D5X_ENABLE ...)" and
    "# D5X:" comment lines are removed; the result must equal the Orca base file.
  * New files are only allowed for .github/workflows/d5x_*.yml, the D5X-TC printer profile
    (resources/profiles/D5X.json, resources/profiles/D5X/...; data, not code, so it is present
    with D5X_ENABLE=OFF as well, see docs/d5x/UPSTREAM.md) and the D5X tests in tests/d5x/.
Anything else is reported. Exit code 0 = OFF build sources identical to Orca, 1 = not.
It is a text check, not a compiler: it cannot see #define tricks, and D5X hooks must keep to
the plain #ifdef / if() forms above (see docs/d5x/UPSTREAM.md).
"""
import re
import subprocess
import sys

D5X_DIRS = ("src/d5x/", "resources/d5x/", "d5x_services/", "docs/d5x/")
ALLOWED_NEW = re.compile(r"^(\.github/workflows/d5x_[A-Za-z0-9_.-]+\.yml"
                         r"|resources/profiles/D5X\.json"      # AP1: vendor bundle index
                         r"|resources/profiles/D5X/.+"         # AP1: printer, process, filament profiles
                         r"|tests/d5x/.+)$")                   # AP1: Python tests of D5X data
CPP_EXT = (".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp", ".hxx", ".mm", ".in")


def git(*args):
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout


def show(ref, path):
    try:
        return git("show", f"{ref}:{path}").replace("\r\n", "\n")
    except subprocess.CalledProcessError:
        return None


def code_views(lines):
    """Yield each line with comments removed, as the preprocessor sees it (block comments
    may span lines; string and character literals are respected)."""
    in_block = False
    for line in lines:
        out, i, quote = [], 0, None
        while i < len(line):
            two = line[i:i + 2]
            if in_block:
                if two == "*/":
                    in_block, i = False, i + 2
                    out.append(" ")
                else:
                    i += 1
                continue
            ch = line[i]
            if quote:
                out.append(ch)
                if ch == "\\":
                    out.append(line[i + 1:i + 2])
                    i += 2
                    continue
                if ch == quote:
                    quote = None
                i += 1
                continue
            if two == "/*":
                in_block, i = True, i + 2
                continue
            if two == "//":
                break
            if ch in "\"'":
                quote = ch
            out.append(ch)
            i += 1
        yield "".join(out)


def strip_cpp(text):
    out, stack = [], []  # stack entries: (is_d5x, keep_current_branch)
    lines = text.split("\n")
    for line, code in zip(lines, code_views(lines)):
        s = code.strip()
        m = re.match(r"#\s*(ifdef|ifndef|if|elif|else|endif)\b(.*)", s)
        directive = m.group(1) if m else None
        keeping = all(keep for _, keep in stack)
        if directive in ("ifdef", "ifndef", "if"):
            arg = re.split(r"//|/\*", m.group(2))[0].strip()
            is_d5x = directive == "ifdef" and arg == "D5X_ENABLE"
            if directive == "if" and "D5X_ENABLE" in arg:
                raise ValueError(f"unsupported D5X condition: {s}")
            if directive == "ifndef" and arg == "D5X_ENABLE":
                raise ValueError(f"unsupported D5X condition: {s}")
            stack.append((is_d5x, not is_d5x))
            if not is_d5x and keeping:
                out.append(line)
            continue
        if directive in ("elif", "else", "endif"):
            if not stack:
                raise ValueError(f"unbalanced {s}")
            is_d5x, keep = stack[-1]
            if directive == "endif":
                stack.pop()
                if not is_d5x and all(k for _, k in stack):
                    out.append(line)
                continue
            if is_d5x:
                if directive == "elif":
                    raise ValueError(f"unsupported #elif in a D5X block: {s}")
                stack[-1] = (True, True)  # the #else branch is the Orca original
                continue
            if all(k for _, k in stack):
                out.append(line)
            continue
        if keeping:
            out.append(line)
    if stack:
        raise ValueError("unterminated #if block")
    return "\n".join(out)


def strip_cmake(text):
    out, depth = [], 0  # depth > 0: inside if (D5X_ENABLE)
    for line in text.split("\n"):
        s = line.strip()
        low = s.lower().replace(" ", "")
        if depth:
            if low.startswith("if("):
                depth += 1
            elif low.startswith("endif("):
                depth -= 1
            continue
        if low.startswith("if(d5x_enable)"):
            depth = 1
            continue
        if low.startswith("option(d5x_enable") or s.startswith("# D5X:"):
            continue
        out.append(line)
    if depth:
        raise ValueError("unterminated if (D5X_ENABLE) block")
    return "\n".join(out)


def normalise(text):
    # Blank lines added around a hook are not a build difference.
    return "\n".join(line.rstrip() for line in text.split("\n") if line.strip())


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    base, head = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "HEAD")
    changed = [p for p in git("diff", "--name-only", base, head).split("\n") if p]
    problems, checked = [], 0
    for path in changed:
        if path.startswith(D5X_DIRS):
            continue
        new, old = show(head, path), show(base, path)
        if new is None:
            problems.append(f"{path}: deleted (D5X must not delete Orca files)")
            continue
        if old is None:
            if not ALLOWED_NEW.match(path):
                problems.append(f"{path}: new file outside the D5X folders")
            continue
        checked += 1
        try:
            if path.endswith(CPP_EXT):
                reduced = strip_cpp(new)
            elif path.endswith(("CMakeLists.txt", ".cmake")):
                reduced = strip_cmake(new)
            else:
                problems.append(f"{path}: changed, but no rule to strip D5X hooks from this file type")
                continue
        except ValueError as e:
            problems.append(f"{path}: {e}")
            continue
        if normalise(reduced) != normalise(old):
            problems.append(f"{path}: differs from {base} even with D5X_ENABLE=OFF")
    for p in problems:
        print("FAIL", p)
    print(f"{checked} changed Orca file(s) checked against {base}: "
          + ("OK, identical with D5X_ENABLE=OFF" if not problems else f"{len(problems)} problem(s)"))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
