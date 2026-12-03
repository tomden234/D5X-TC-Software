// D5XSlicer (D5X-TC) - printer hub (AP2): texts of the hub GUI in German and English.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Interim solution until AP3 brings a D5X translation catalogue: the hub keeps its own small
// English -> German table instead of editing Orca's .po files (merge conflicts on every Orca update).
// German is used when Orca's UI language is German; D5X_HUB_LANG=de|en overrides it.
#pragma once

#include <wx/string.h>

namespace Slic3r {
namespace D5X {
namespace hub {
namespace gui {

// Translated text for an English message id (UTF-8). Unknown ids are returned unchanged.
wxString tr(const char *english);
bool     german();

} // namespace gui
} // namespace hub
} // namespace D5X
} // namespace Slic3r
