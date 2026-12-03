// D5XSlicer (D5X-TC) - identity of the fork as seen by the D5X hooks in OrcaSlicer code.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

namespace Slic3r {
namespace D5X {

// PRELIMINARY NAME: "D5XSlicer" is a working name (project decision D2); the final name follows later.
//
// It is used for one thing only: the name of the user data folder
//   Windows: %APPDATA%\D5XSlicer
//   macOS:   ~/Library/Application Support/D5XSlicer
//   Linux:   $XDG_CONFIG_HOME/D5XSlicer (or ~/.config/D5XSlicer)
// so that a D5XSlicer build never reads or overwrites the settings, presets and logs of an
// installed OrcaSlicer. Display name, icon, translation catalogue and 3MF metadata are left
// unchanged on purpose (they all use SLIC3R_APP_NAME / SLIC3R_APP_KEY); branding is AP3.
//
// Hooks that use it (all guarded by #ifdef D5X_ENABLE, see docs/d5x/UPSTREAM.md):
//   src/slic3r/GUI/GUI_App.cpp  GUI_App::init_app_config()  -> wxApp::SetAppName()
//   src/libslic3r/utils.cpp     default_data_dir() (Linux)  -> xdg_config_dir()
inline constexpr char DATA_DIR_NAME[] = "D5XSlicer";

// Name in the title bar of the main window (AP3). Preliminary as well, change it here and in
// src/d5x/theme/platform/D5XSlicer.rc.in and the logo files in resources/d5x/images.
inline constexpr char DISPLAY_NAME[] = "D5XSlicer";

} // namespace D5X
} // namespace Slic3r
