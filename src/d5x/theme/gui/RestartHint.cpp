// D5XSlicer (D5X-TC) - AP3: hint after a theme change, see RestartHint.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "RestartHint.hpp"

#include "slic3r/GUI/GUI_App.hpp"
#include "slic3r/GUI/I18N.hpp"

#include <wx/sizer.h>
#include <wx/stattext.h>

namespace Slic3r { namespace D5X { namespace Theme {

void add_restart_hint(wxWindow *window)
{
#ifdef _WIN32
    auto *hint = new wxStaticText(window, wxID_ANY, _L("The theme was changed. Please restart the program so that this page is readable."));
    hint->SetFont(hint->GetFont().Bold());
    hint->Hide();
    window->GetSizer()->Insert(0, hint, 0, wxALL, window->FromDIP(8));
    const bool created_dark = GUI::wxGetApp().dark_mode();
    window->Bind(wxEVT_IDLE, [window, hint, created_dark](wxIdleEvent &e) {
        e.Skip();
        const bool changed = GUI::wxGetApp().dark_mode() != created_dark;
        if (changed != hint->IsShown()) {
            hint->Show(changed);
            window->Layout();
        }
    });
#else
    (void) window;
#endif
}

}}} // namespace Slic3r::D5X::Theme
