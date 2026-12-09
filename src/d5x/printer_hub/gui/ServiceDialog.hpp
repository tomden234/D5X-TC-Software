// D5XSlicer (DTC) - local service pages inside the slicer (AP14 cameras, DT3 endurance run).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// D2-F7: HTML in the embedded browser. The pages come from local Python services on 127.0.0.1
// (repository d5x-twin: d5x_camera, d5x_soak). "Start service" runs the Python of the D5X
// environment (D5X_PYTHON, else the app setting d5x_python, else C:\dev\venvs\d5x).
#pragma once

#include <wx/dialog.h>

class wxWebView;

namespace Slic3r {
namespace D5X {
namespace hub {
namespace gui {

class ServiceDialog : public wxDialog
{
public:
    ServiceDialog(wxWindow *parent, const wxString &title, const wxString &module, int port);

    // Non-modal: the slicer stays usable while the page is open.
    static void open_cameras(wxWindow *parent);
    static void open_soak(wxWindow *parent);

private:
    void       start_service();
    // Themed page while the service starts or is not running (no white web view in dark mode).
    static wxString placeholder_page(bool dark, const wxString &text, const wxString &url);
    wxString   m_module, m_url;
    int        m_port;
    wxWebView *m_web{nullptr};
};

} // namespace gui
} // namespace hub
} // namespace D5X
} // namespace Slic3r
