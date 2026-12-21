// D5XSlicer (DTC) - the one switch for the detail detection (Tom, Issue 17, 2026-12-21).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// "Detailerkennung komplett aus, bis Tom 'wieder an' sagt": while the switch is off nothing of the
// detail detection is computed. No timer work, no background thread (std::async), no copy of the
// meshes, no relief/purpose/wall analysis, no overlay, no proposals. The code and all settings stay
// as they are; switching on again only needs the application setting
//
//     d5x_detail_on = 1        (OrcaSlicer.conf / D5XSlicer.conf, section [app])
//
// Missing or any other value means off. Every entry point of the detection asks this function first
// (see tests/d5x/test_detail_switch.py). The first "off" answer is written to the log once, so a log
// file shows that no detection was started.
#pragma once

#include "slic3r/GUI/GUI_App.hpp"
#include "libslic3r/AppConfig.hpp"

#include <boost/log/trivial.hpp>

namespace Slic3r { namespace D5X { namespace Toolheads {

inline constexpr const char *DETAIL_SWITCH_KEY = "d5x_detail_on";

inline bool detail_detection_on()
{
    static int last = -1; // -1 = not logged yet
    const AppConfig *cfg = GUI::wxGetApp().app_config;
    const int        on  = cfg != nullptr && cfg->get(DETAIL_SWITCH_KEY) == "1" ? 1 : 0;
    if (on != last) {
        last = on;
        BOOST_LOG_TRIVIAL(info) << (on ? "D5X: Detailerkennung AN (d5x_detail_on = 1)."
                                       : "D5X: Detailerkennung AUS (d5x_detail_on fehlt oder ist nicht 1): "
                                         "keine Analyse, kein Thread, keine Mesh-Kopie.");
    }
    return on == 1;
}

}}} // namespace Slic3r::D5X::Toolheads
