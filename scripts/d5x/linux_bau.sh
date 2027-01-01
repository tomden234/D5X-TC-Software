#!/usr/bin/env bash
# D5X: baut den Slicer (D5X_ENABLE=ON) unter Ubuntu 24.04, auch dort, wo nur GitHub, Ubuntu und
# nixos.org erreichbar sind (Cloud-Container). Nutzt build_linux.sh für die Abhängigkeiten.
#
#   scripts/d5x/linux_bau.sh pakete            Systempakete per apt (einmalig, braucht sudo)
#   scripts/d5x/linux_bau.sh deps              Abhängigkeiten nach deps/build (nur einmal nötig,
#                                              für einen Cache reicht deps/build/OrcaSlicer_dep)
#   scripts/d5x/linux_bau.sh konfigurieren     nur der cmake-Schritt für build/
#   scripts/d5x/linux_bau.sh slicer            Programm build/src/Release/orca-slicer
#   scripts/d5x/linux_bau.sh tests             alle d5x_-Tests und fff_print/libslic3r bauen
#   scripts/d5x/linux_bau.sh pruefen           ctest -R "^d5x_"
#   scripts/d5x/linux_bau.sh alles             alles nacheinander
#
# Mehrere Schritte dürfen in einem Aufruf stehen, z. B. "deps tests pruefen".
# Umgebung: JOBS=N (Standard: alle Kerne), CMAKE_EXTRA="-D..." (zusätzliche cmake-Schalter).
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")/../.."

JOBS=${JOBS:-$(nproc)}
export CMAKE_POLICY_VERSION_MINIMUM=3.5   # wie build_linux.sh, für cmake 4.x
if command -v ccache >/dev/null; then
    export CMAKE_C_COMPILER_LAUNCHER=ccache CMAKE_CXX_COMPILER_LAUNCHER=ccache
    export CCACHE_SLOPPINESS=${CCACHE_SLOPPINESS:-pch_defines,time_macros,include_file_mtime,include_file_ctime}
    export CCACHE_DEPEND=1
fi

pakete() {
    ./build_linux.sh -ur
    sudo DEBIAN_FRONTEND=noninteractive apt-get install -y ccache xvfb xz-utils bzip2
}

# lade <Datei> <SHA256> <Befehl...>: der Befehl schreibt nach stdout. Nur mit passender Prüfsumme
# (derselben wie in deps/) wird die Datei übernommen, sonst lädt cmake sie von der Originaladresse.
lade() {
    local datei=$1 summe=$2; shift 2
    [[ -f $datei ]] && sha256sum --status -c <<<"$summe  $datei" && return 0
    mkdir -p "$(dirname "$datei")"
    if "$@" >"$datei.teil" && sha256sum --status -c <<<"$summe  $datei.teil"; then
        mv "$datei.teil" "$datei"
        echo "Vorab geladen: $datei"
    else
        rm -f "$datei.teil"
        echo "Ersatzquelle für $(basename "$datei") passt nicht, cmake nimmt die Originaladresse."
    fi
}

mpfr_aus_ubuntu() { # Ubuntu packt dasselbe tar mit xz; bzip2 -9 ergibt wieder die Originaldatei
    curl -fsSL https://archive.ubuntu.com/ubuntu/pool/main/m/mpfr4/mpfr4_4.2.2.orig.tar.xz | xz -dc | bzip2 -9
}

vorabladen() {
    local dl=deps/DL_CACHE
    lade $dl/GMP/gmp-6.3.0.tar.xz a3c2b80201b89e68616f4ad30bc66aee4927c3ce50e33929ca819d5c43538898 \
        curl -fsSL https://github.com/SoftFever/OrcaSlicer_deps/releases/download/gmp-6.3.0/gmp-6.3.0.tar.xz
    lade $dl/MPFR/mpfr-4.2.2.tar.bz2 9ad62c7dc910303cd384ff8f1f4767a655124980bb6d8650fe62c815a231bb7b mpfr_aus_ubuntu
    lade $dl/python3/Python-3.12.13.tar.xz c08bc65a81971c1dd5783182826503369466c7e67374d1646519adf05207b684 \
        curl -fsSL https://tarballs.nixos.org/sha256/c08bc65a81971c1dd5783182826503369466c7e67374d1646519adf05207b684
}

deps() {
    vorabladen
    ./build_linux.sh -d -r -j "$JOBS" -J 2
}

konfigurieren() {
    # shellcheck disable=SC2086
    cmake -S . -B build -G "Ninja Multi-Config" -DD5X_ENABLE=ON -DBUILD_TESTS=ON -DORCA_TOOLS=OFF ${CMAKE_EXTRA:-}
}

bau() { cmake --build build --config Release -j "$JOBS" --target "$@"; }

slicer() { konfigurieren; bau OrcaSlicer; }

tests() {
    konfigurieren
    bau src/d5x/all tests/d5x/multinozzle/all tests/d5x/speed/all fff_print_tests libslic3r_tests
}

pruefen() { ctest --test-dir build -C Release -R "^d5x_" --output-on-failure --no-tests=error -j "$JOBS"; }

alles() { pakete; deps; slicer; tests; pruefen; }

[[ $# -gt 0 ]] || { sed -n '2,17p' "$0"; exit 1; }
for schritt in "$@"; do
    case $schritt in
        pakete|deps|konfigurieren|slicer|tests|pruefen|alles) "$schritt" ;;
        *) echo "Unbekannter Schritt: $schritt" >&2; exit 1 ;;
    esac
done
