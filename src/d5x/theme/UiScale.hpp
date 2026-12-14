// D5XSlicer (DTC) - size of the user interface (80 / 90 / 100 / 115 / 130 %), applied at start-up.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Orca derives its layout from the em unit of the window (GUI_Utils.hpp, update_em_unit) and its text
// from the fonts of the Label class (Widgets/Label.cpp, sysFont). Both are multiplied by this factor,
// which is read from the app setting "d5x_ui_scale" before the fonts are made; a change therefore
// needs a restart. Sizes given in FromDIP (icons, paddings) follow the Windows display scale only.
#pragma once

#include <cstdlib>
#include <string>

namespace Slic3r { namespace D5X {

inline constexpr const char *UI_SCALE_KEY = "d5x_ui_scale";
inline constexpr int         UI_SCALES[]  = {80, 90, 100, 115, 130};

// Percent for a stored setting; anything unknown is 100.
inline int ui_scale_percent_from(const std::string &stored)
{
    if (stored.empty())
        return 90; // compact like Bambu Studio by default (Tom 2026-12-14); a stored choice always wins
    const int value = std::atoi(stored.c_str());
    for (const int s : UI_SCALES)
        if (s == value)
            return s;
    return 100;
}

// The next larger (direction > 0) or smaller step, or `percent` at the end of the list.
inline int ui_scale_step(int percent, int direction)
{
    int best = percent;
    for (const int s : UI_SCALES)
        if (direction > 0 ? s > percent && (best == percent || s < best) : s < percent && (best == percent || s > best))
            best = s;
    return best;
}

// The percentage this run uses.
inline int &ui_scale_percent()
{
    static int percent = 100;
    return percent;
}

inline float ui_scale() { return float(ui_scale_percent()) / 100.f; }

}} // namespace Slic3r::D5X
