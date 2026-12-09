// D5XSlicer (DTC) - local service pages inside the slicer. License: AGPL-3.0, see LICENSE.txt.
#include "ServiceDialog.hpp"
#include "HubText.hpp"

#include "libslic3r/AppConfig.hpp"
#include "slic3r/GUI/GUI_App.hpp"
#include "slic3r/GUI/Widgets/WebView.hpp"

#include <wx/button.h>
#include <wx/filename.h>
#include <wx/msgdlg.h>
#include <wx/sizer.h>
#include <wx/stattext.h>
#include <wx/timer.h>
#include <wx/utils.h>
#include <wx/webview.h>

namespace Slic3r {
namespace D5X {
namespace hub {
namespace gui {

ServiceDialog::ServiceDialog(wxWindow *parent, const wxString &title, const wxString &module, int port)
    : wxDialog(parent, wxID_ANY, title, wxDefaultPosition, wxDefaultSize, wxDEFAULT_DIALOG_STYLE | wxRESIZE_BORDER | wxMAXIMIZE_BOX)
    , m_module(module), m_url(wxString::Format("http://127.0.0.1:%d/", port)), m_port(port)
{
    auto *root  = new wxBoxSizer(wxVERTICAL);
    auto *bar   = new wxBoxSizer(wxHORIZONTAL);
    auto *start = new wxButton(this, wxID_ANY, tr("Start service"));
    auto *load  = new wxButton(this, wxID_ANY, tr("Reload"));
    auto *ext   = new wxButton(this, wxID_ANY, tr("Open in browser"));
    bar->Add(start, 0, wxRIGHT, 6);
    bar->Add(load, 0, wxRIGHT, 6);
    bar->Add(ext, 0, wxRIGHT, 12);
    bar->Add(new wxStaticText(this, wxID_ANY, m_url), 0, wxALIGN_CENTER_VERTICAL);
    root->Add(bar, 0, wxALL, 8);
    // 1.1 (12-09) "weißer Dialog": the web view used to start on a white page while the service was still coming up,
    // and the dialog itself was never given Orca's dark colours. Now: themed placeholder page first, then the service.
    m_web = WebView::CreateWebView(this, wxString());
    if (m_web != nullptr) {
        const bool dark = GUI::wxGetApp().dark_mode();
        m_web->SetBackgroundColour(dark ? wxColour(0x2D, 0x2D, 0x31) : wxColour(0xFA, 0xFB, 0xFA));
        m_web->SetPage(placeholder_page(dark, tr("Waiting for the service ..."), m_url), wxString());
        root->Add(m_web, 1, wxEXPAND);
        CallAfter([this]() { if (m_web) m_web->LoadURL(m_url); });
        // A service that is not running yet: the error page of the web view would be white again.
        m_web->Bind(wxEVT_WEBVIEW_ERROR, [this](wxWebViewEvent &) {
            if (m_web)
                m_web->SetPage(placeholder_page(GUI::wxGetApp().dark_mode(), tr("The service is not running. Start it with \"Start service\"."), m_url),
                               wxString());
        });
    }
    SetSizer(root);
    SetSize(FromDIP(wxSize(1280, 860)));
    GUI::wxGetApp().UpdateDlgDarkUI(this);
    CentreOnParent();
    start->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { start_service(); });
    load->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { if (m_web) m_web->LoadURL(m_url); });
    ext->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { wxLaunchDefaultBrowser(m_url); });
    Bind(wxEVT_CLOSE_WINDOW, [this](wxCloseEvent &) { Destroy(); });
}

wxString ServiceDialog::placeholder_page(bool dark, const wxString &text, const wxString &url)
{
    const char *bg = dark ? "#2D2D31" : "#FAFBFA", *fg = dark ? "#E6E8E8" : "#1D2122", *ac = "#0F6E78";
    return wxString::Format("<!doctype html><html><head><meta charset=\"utf-8\"><style>html,body{margin:0;height:100%%;background:%s;color:%s;"
                            "font:15px 'Segoe UI',sans-serif}div{display:flex;height:100%%;align-items:center;justify-content:center;"
                            "flex-direction:column;gap:8px}small{color:%s}</style></head><body><div><b>%s</b><small>%s</small></div></body></html>",
                            bg, fg, ac, text, url);
}

void ServiceDialog::start_service()
{
    wxString py;
    if (!wxGetEnv("D5X_PYTHON", &py) || py.empty())
        py = wxString::FromUTF8(GUI::wxGetApp().app_config->get("d5x_python"));
    if (py.empty())
        py = "C:\\dev\\venvs\\d5x\\Scripts\\python.exe";
    if (!wxFileName::FileExists(py)) {
        wxMessageBox(tr("Python of the D5X environment not found") + ":\n" + py, GetTitle(), wxOK | wxICON_INFORMATION, this);
        return;
    }
    // Only d5x_twin is installed as a package, d5x_soak and d5x_camera run from the twin repository.
    wxString dir;
    if (!wxGetEnv("D5X_TWIN_DIR", &dir) || dir.empty())
        dir = wxString::FromUTF8(GUI::wxGetApp().app_config->get("d5x_twin_dir"));
    if (dir.empty())
        dir = "C:\\dev\\d5x-twin";
    if (!wxFileName::DirExists(dir + "/" + m_module)) {
        wxMessageBox(tr("Folder of the digital twin not found") + ":\n" + dir, GetTitle(), wxOK | wxICON_INFORMATION, this);
        return;
    }
    wxExecuteEnv env;
    env.cwd = dir;
    wxGetEnvMap(&env.env);
    // A second start finds the port in use and exits by itself.
    if (wxExecute(wxString::Format("\"%s\" -m %s serve --port %d", py, m_module, m_port), wxEXEC_ASYNC | wxEXEC_HIDE_CONSOLE, nullptr, &env) == 0)
        wxMessageBox(tr("The service could not be started."), GetTitle(), wxOK | wxICON_WARNING, this);
    else
        CallAfter([this]() {
            auto *t = new wxTimer(this);
            Bind(wxEVT_TIMER, [this, t](wxTimerEvent &) { if (m_web) m_web->LoadURL(m_url); t->Stop(); }, t->GetId());
            t->StartOnce(4000);
        });
}

void ServiceDialog::open_cameras(wxWindow *parent) { (new ServiceDialog(parent, tr("Set up cameras"), "d5x_camera", 8767))->Show(); }
void ServiceDialog::open_soak(wxWindow *parent) { (new ServiceDialog(parent, tr("Endurance run (simulation only)"), "d5x_soak", 8766))->Show(); }

} // namespace gui
} // namespace hub
} // namespace D5X
} // namespace Slic3r
