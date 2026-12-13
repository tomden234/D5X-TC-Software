// D5XSlicer (DTC) - "Objects" block at the top of the Filament tab: a picture of every object,
// its filament, and a colour palette whose swatches are dragged onto an object.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once
#include <wx/panel.h>

namespace Slic3r { namespace D5X { namespace Toolheads {

wxPanel *create_object_strip(wxWindow *parent);

}}} // namespace Slic3r::D5X::Toolheads
