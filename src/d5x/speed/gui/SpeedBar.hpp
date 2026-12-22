// D5XSlicer (DTC) - speed bar of the sidebar: three tiles "Silent | Standard | Sport" with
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

// The speed mode of the edited process (Mode as int, -1: values of its own) and a way to set it.
int  selected_speed_mode();
void set_speed_mode(int mode);

}}} // namespace Slic3r::D5X::speed
