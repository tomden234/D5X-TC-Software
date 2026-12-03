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

#include <string>

namespace Slic3r { namespace D5X {

inline constexpr const char *VENDOR        = "D5X";
inline constexpr const char *MODEL         = "D5X-TC";
inline constexpr const char *VARIANT       = "0.4";
inline constexpr const char *DEFAULT_PRESET = "D5X-TC 0.4 nozzle";

// Returns true when the D5X-TC was added (and selected).
inline bool ensure_default_printer(AppConfig &config)
{
    if (config.get_variant(VENDOR, MODEL, VARIANT))
        return false;
    config.set_variant(VENDOR, MODEL, VARIANT, true);
    config.set("presets", "machine", DEFAULT_PRESET);
    return true;
}

}} // namespace Slic3r::D5X
