#!/bin/bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Chromium für die App-Tests unter Linux: Der Kamera-Renderer des Twin startet den Browser mit Windows-Einstellungen
# (Direct3D, Grafikkarte). Als root braucht Chromium außerdem --no-sandbox. Ohne beides kommt nie ein Kamerabild.
# Aufruf: D5X_RENDER_BROWSER=.../handy-app/test/chromium_linux.sh   (anderer Browser: CHROMIUM=/pfad/chrome)
args=()
for a in "$@"; do
  [ "$a" = "--enable-gpu" ] && continue
  [ "$a" = "--use-angle=d3d11" ] && a="--use-angle=swiftshader"
  args+=("$a")
done
exec "${CHROMIUM:-$(command -v chromium || echo /opt/pw-browsers/chromium)}" --no-sandbox --enable-unsafe-swiftshader --ozone-platform=headless "${args[@]}"
