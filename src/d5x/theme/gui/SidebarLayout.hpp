// D5XSlicer (D5X-TC) - AP3: layout "V3 Luftig" of the left sidebar (cards and a slim icon rail).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

#include <vector>

class wxPanel;
class wxSizer;
class wxWindow;

namespace Slic3r { namespace D5X { namespace Theme {

// Width of the rail in device independent pixels. The sidebar pane is made wider by this amount.
constexpr int RAIL_WIDTH = 48;

// Called once at the end of the Sidebar constructor. `titles` are the title bars of the sections in their
// order (printer, filament, process); each one starts a new card. Nothing is re-parented except the place of
// `scrolled` in `sidebar_sizer`, so Orca's own show/hide and layout code keeps working.
void setup_sidebar(wxWindow *sidebar, wxSizer *sidebar_sizer, wxPanel *scrolled, wxSizer *scrolled_sizer,
                   const std::vector<wxWindow *> &titles);

}}} // namespace Slic3r::D5X::Theme
