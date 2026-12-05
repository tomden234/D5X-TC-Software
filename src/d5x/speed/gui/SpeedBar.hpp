// D5XSlicer (D5X-TC) - speed bar of the sidebar: four tiles "Silent | Standard | Sport | Turbo" with
// their print times, a hint when the filament flow limits the speed, and a button to the Speed page of
// the process settings. The maths is in ../SpeedModes.hpp and ../TimeEstimate.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

#include <functional>

class wxWindow;

namespace Slic3r { namespace D5X { namespace speed {

struct SpeedBar
{
    wxWindow             *window;
    std::function<void()> rescale; // after a change of the DPI scale
};

// The caller adds `window` to its sizer.
SpeedBar make_speed_bar(wxWindow *parent);

}}} // namespace Slic3r::D5X::speed
