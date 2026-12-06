// D5XSlicer (D5X-TC) - "Details" block in the Filament tab: pick a tool for each detected detail.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once
#include <wx/panel.h>

namespace Slic3r { namespace D5X { namespace Toolheads {

wxPanel *create_detail_panel(wxWindow *parent);

}}} // namespace Slic3r::D5X::Toolheads
