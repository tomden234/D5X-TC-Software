// D5XSlicer (DTC (5X)) - the DTC (5X) printer is always installed and is the default printer.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Tom 2026-12-03: "the printer should be there by default, and I can still pick it at any time".
// Called once at start-up before the PresetUpdater installs the enabled vendor bundles from resources:
//  - the model DTC (5X) (vendor D5X, mixed nozzles) is enabled when it is missing, so its profiles are
//    copied into the data folder and the printer list always offers it;
//  - when it had to be enabled, it also becomes the selected printer (round delta bed instead of
//    Orca's default rectangular printer). A printer the user picked later is left alone.
#pragma once

#include "libslic3r/AppConfig.hpp"

#include <cstdio>
#include <string>

namespace Slic3r { namespace D5X {

inline constexpr const char *VENDOR        = "D5X";
inline constexpr const char *MODEL         = "DTC (5X)";
inline constexpr const char *VARIANT       = "0.25+0.5+0.5+0.5+0.5+0.5+0.5+1";   // "Mixed nozzles", the only selectable one
inline constexpr const char *DEFAULT_PRESET = "DTC (5X) Mixed nozzles";
inline constexpr const char *DEFAULT_PROCESS  = "0.25mm Standard 0.5 nozzle @DTC (5X)";
inline constexpr const char *DEFAULT_FILAMENT = "Generic PLA @DTC (5X)";
inline constexpr int         TOOL_COUNT       = 8;

// Returns true when the DTC (5X) was added (and selected).
inline bool ensure_default_printer(AppConfig &config)
{
    if (config.get_variant(VENDOR, MODEL, VARIANT))
        return false;
    config.set_variant(VENDOR, MODEL, VARIANT, true);
    config.set("presets", "machine", DEFAULT_PRESET);
    // the D5X filaments are offered in the filament lists (Orca keeps the installed ones in "filaments")
    for (const char *f : {"Generic PLA @DTC (5X)", "Generic PETG @DTC (5X)", "Generic ABS @DTC (5X)", "Generic ASA @DTC (5X)",
                          "Generic PA-CF @DTC (5X)"})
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
