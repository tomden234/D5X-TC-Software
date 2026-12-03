// D5XSlicer (D5X-TC) - the D5X-TC printer is always installed and is the default printer.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Tom 2026-12-03: "the printer should be there by default, and I can still pick it at any time".
// Called once at start-up before the PresetUpdater installs the enabled vendor bundles from resources:
//  - the model D5X-TC (vendor D5X, 0.4 nozzle) is enabled when it is missing, so its profiles are
//    copied into the data folder and the printer list always offers it;
//  - when it had to be enabled, it also becomes the selected printer (round delta bed instead of
//    Orca's default rectangular printer). A printer the user picked later is left alone.
#pragma once

#include "libslic3r/AppConfig.hpp"

#include <cstdio>
#include <string>

namespace Slic3r { namespace D5X {

inline constexpr const char *VENDOR        = "D5X";
inline constexpr const char *MODEL         = "D5X-TC";
inline constexpr const char *VARIANT       = "0.4";
inline constexpr const char *DEFAULT_PRESET = "D5X-TC 0.4 nozzle";
inline constexpr const char *DEFAULT_PROCESS  = "0.20mm Standard @D5X-TC";
inline constexpr const char *DEFAULT_FILAMENT = "Generic PLA @D5X-TC";
inline constexpr int         TOOL_COUNT       = 8;

// Returns true when the D5X-TC was added (and selected).
inline bool ensure_default_printer(AppConfig &config)
{
    if (config.get_variant(VENDOR, MODEL, VARIANT))
        return false;
    config.set_variant(VENDOR, MODEL, VARIANT, true);
    config.set("presets", "machine", DEFAULT_PRESET);
    // the D5X filaments are offered in the filament lists (Orca keeps the installed ones in "filaments")
    for (const char *f : {"Generic PLA @D5X-TC", "Generic PETG @D5X-TC", "Generic ABS @D5X-TC", "Generic ASA @D5X-TC",
                          "Generic PA-CF @D5X-TC"})
        config.set("filaments", f, "true");
    // Start values: standard process and PLA in all 8 tools (Orca would take the first compatible
    // filament otherwise). Only when the printer has no remembered selection yet.
    if (!config.has_printer_settings(DEFAULT_PRESET)) {
        config.set_printer_setting(DEFAULT_PRESET, "process", DEFAULT_PROCESS);
        config.set_printer_setting(DEFAULT_PRESET, "filament", DEFAULT_FILAMENT);
        for (int i = 1; i < TOOL_COUNT; ++i) {
            char key[16];
            std::snprintf(key, sizeof(key), "filament_%02d", i);
            config.set_printer_setting(DEFAULT_PRESET, key, DEFAULT_FILAMENT);
        }
    }
    return true;
}

}} // namespace Slic3r::D5X
