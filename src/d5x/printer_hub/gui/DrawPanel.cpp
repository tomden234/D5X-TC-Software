// D5XSlicer (DTC) - tab "Zeichnen" (see DrawPanel.hpp). License: AGPL-3.0.
#include "DrawPanel.hpp"
#include "HubConnection.hpp"
#include "HubText.hpp"
#include "d5x/printer_hub/HttpTransport.hpp"
#include "libslic3r/Utils.hpp"
#include "slic3r/GUI/GUI.hpp"
#include "slic3r/GUI/GUI_App.hpp"
#include "slic3r/GUI/Notebook.hpp"
#include "slic3r/GUI/Widgets/WebView.hpp"
#include "slic3r/Utils/Http.hpp"
#include <boost/beast/core/detail/base64.hpp>
#include <boost/filesystem.hpp>
#include <boost/log/trivial.hpp>
#include <boost/nowide/fstream.hpp>
#include <nlohmann/json.hpp>
#include <wx/filedlg.h>
#include <wx/sizer.h>
#include <wx/stattext.h>
#include <wx/weakref.h>
#include <wx/webview.h>
#include <algorithm>

namespace Slic3r {
namespace D5X {
namespace hub {
namespace gui {

bool is_draw_page_url(const std::string &url)
{
    if (url.rfind("file:", 0) != 0)
        return false;
    const std::string path = url.substr(0, url.find_first_of("?#"));
    const std::string end  = "/d5x/web/zeichnen/index.html";
    return path.size() >= end.size() && path.compare(path.size() - end.size(), end.size(), end) == 0;
}

DrawPanel::DrawPanel(wxWindow *parent) : wxPanel(parent, wxID_ANY)
{
    auto *sizer = new wxBoxSizer(wxVERTICAL);
    m_notice    = new wxStaticText(this, wxID_ANY, "");
    m_notice->Hide();
    sizer->Add(m_notice, 0, wxALL, FromDIP(16));
    SetSizer(sizer);
    // built on the first visit, not at start-up
    Bind(wxEVT_SHOW, [this](wxShowEvent &e) {
        e.Skip();
        if (e.IsShown() && !m_tried) {
            m_tried = true;
            CallAfter([this] { create_view(); });
        }
    });
}

DrawPanel::~DrawPanel()
{
    if (m_job.joinable())
        m_job.join();
}

void DrawPanel::create_view()
{
    const auto page = boost::filesystem::path(resources_dir()) / "d5x" / "web" / "zeichnen" / "index.html";
    boost::system::error_code ec;
    wxString notice;
    if (!boost::filesystem::exists(page, ec))
        notice = tr("The drawing page is missing") + ":\n" + wxString::FromUTF8(page.string());
#if wxUSE_WEBVIEW_EDGE
    else if (!::WebView::CheckWebViewRuntime())
        notice = tr("The drawing page cannot be shown: the web view (Microsoft Edge WebView2) is not available.");
#endif
    else if ((m_view = ::WebView::CreateWebView(this, GUI::file_url_from_path(page))) == nullptr)
        notice = tr("The drawing page cannot be shown: the web view (Microsoft Edge WebView2) is not available.");
    if (!notice.empty()) {
        m_notice->SetLabel(notice);
        m_notice->Show();
        Layout();
        return;
    }
    m_view->Bind(wxEVT_WEBVIEW_SCRIPT_MESSAGE_RECEIVED, &DrawPanel::on_script_message, this);
    // only the drawing page itself; a dropped file must not replace it
    m_view->Bind(wxEVT_WEBVIEW_NAVIGATING, [](wxWebViewEvent &e) {
        const std::string url = e.GetURL().utf8_string();
        if (url.empty() || url == "about:blank" || is_draw_page_url(url))
            e.Skip();
        else {
            BOOST_LOG_TRIVIAL(warning) << "D5X draw tab: navigation refused";
            e.Veto();
        }
    });
    // light/dark changed: the view is not reloaded, it gets the new theme
    m_view->Bind(EVT_WEBVIEW_RECREATED, [this](wxCommandEvent &) { push_theme(); });
    GetSizer()->Add(m_view, 1, wxEXPAND);
    Layout();
}

void DrawPanel::on_script_message(wxWebViewEvent &event)
{
    if (m_view == nullptr || !is_draw_page_url(m_view->GetCurrentURL().utf8_string()))
        return;
    // handled after the web view's callback returned: saving opens a dialog
    const std::string   text = event.GetString().utf8_string();
    wxWeakRef<wxWindow> self(this);
    GUI::wxGetApp().CallAfter([self, this, text] {
        if (self)
            handle(text);
    });
}

void DrawPanel::handle(const std::string &text)
{
    const nlohmann::json msg = nlohmann::json::parse(text, nullptr, false);
    if (!msg.is_object() || msg.value("d5x", "") != "zeichnen")
        return;
    const std::string cmd = msg.value("cmd", "");
    if (cmd == "ready")
        push_theme();
    else if (cmd == "kameras")
        fetch_cameras();
    else if (cmd == "save" && msg.contains("gcode") && msg["gcode"].is_string())
        save(msg.value("name", "zeichnung.gcode"), msg["gcode"].get<std::string>());
}

void DrawPanel::save(const std::string &name, const std::string &gcode)
{
    // the name comes from the page: only its file name part is used
    std::string file = boost::filesystem::path(name).filename().string();
    if (file.empty() || file == "." || file == "..")
        file = "zeichnung.gcode";
    wxFileDialog dlg(this, tr("Save G-code"), "", wxString::FromUTF8(file), "G-code (*.gcode)|*.gcode", wxFD_SAVE | wxFD_OVERWRITE_PROMPT);
    if (dlg.ShowModal() != wxID_OK)
        return;
    const std::string path = dlg.GetPath().utf8_string();
    boost::nowide::ofstream out(path, std::ios::binary);
    out << gcode;
    out.close();
    if (!out) {
        toast(tr("The G-code could not be saved."));
        return;
    }
    toast(tr("G-code saved") + ": " + wxString::FromUTF8(boost::filesystem::path(path).filename().string()));
}

namespace {

// GET with short timeouts; body and HTTP status (0 = no answer)
std::pair<std::string, unsigned> http_get(const std::string &url, const std::string &api_key)
{
    std::pair<std::string, unsigned> out{"", 0};
    auto http = Slic3r::Http::get(url);
    if (!api_key.empty())
        http.header("X-Api-Key", api_key);
    http.timeout_connect(2)
        .timeout_max(5)
        .on_complete([&out](std::string body, unsigned status) { out = {std::move(body), status}; })
        .on_error([&out](std::string body, std::string, unsigned status) { out = {std::move(body), status}; })
        .perform_sync();
    return out;
}

std::string data_url(const std::string &jpeg)
{
    namespace b64 = boost::beast::detail::base64;
    std::string text(b64::encoded_size(jpeg.size()), '\0');
    text.resize(b64::encode(text.data(), jpeg.data(), jpeg.size()));
    return "data:image/jpeg;base64," + text;
}

// pictures and camera models of K1 + K2 (runs off the UI thread)
nlohmann::json camera_answer(std::string host, const std::string &api_key)
{
    nlohmann::json out = {{"quelle", ""}, {"kameras", nlohmann::json::array()}, {"bilder", nlohmann::json::object()}};
    if (host.empty()) {
        out["fehler"] = "Keine Druckeradresse eingetragen.";
        return out;
    }
    if (host.find("://") == std::string::npos)
        host = "http://" + host;
    const std::string base = Slic3r::D5X::hub::url_origin(host);
    if (base.empty()) {
        out["fehler"] = "Die Druckeradresse ist ungültig.";
        return out;
    }
    // phantom printer (digital twin): nominal camera poses, the pictures are rendered from exactly these poses
    const auto cams = http_get(base + "/phantom/cameras", api_key);
    if (cams.second == 0) {
        out["fehler"] = "Der Drucker antwortet nicht.";
        return out;
    }
    const nlohmann::json list = nlohmann::json::parse(cams.first, nullptr, false);
    if (cams.second != 200 || !list.is_array()) {
        // a real printer: the bird's eye view needs the camera calibration (d5x_camera), not reachable from here yet
        out["quelle"] = "drucker";
        out["fehler"] = "Für die Draufsicht fehlt die Kamera-Kalibrierung des Druckers.";
        return out;
    }
    out["quelle"] = "phantom";
    for (const auto &c : list) {
        const std::string id = c.value("id", "");
        if (id != "K1" && id != "K2")
            continue;
        out["kameras"].push_back(c);
        const auto pic = http_get(base + "/webcam/" + id + "/snapshot?wait=3", api_key);
        if (pic.second == 200 && pic.first.size() > 100)
            out["bilder"][id] = data_url(pic.first);
    }
    if (out["bilder"].empty())
        out["fehler"] = "Der Phantom-Drucker liefert noch keine Kamerabilder (die Geräte-Seite des Twin muss offen sein).";
    return out;
}

} // namespace

void DrawPanel::fetch_cameras()
{
    if (m_busy.exchange(true))
        return;
    if (m_job.joinable())
        m_job.join();
    std::string url, key, twin;
    HubConnection::address_from_app(url, key, twin);
    wxWeakRef<wxWindow> self(this);
    m_job = std::thread([self, this, url, key]() {
        nlohmann::json answer;
        try {
            answer = camera_answer(url, key);
        } catch (const std::exception &e) {
            answer = {{"fehler", e.what()}};
        }
        const std::string script = "window.D5XDraw && D5XDraw.kameras(" + answer.dump() + ");";
        GUI::wxGetApp().CallAfter([self, this, script] {
            if (!self)
                return;
            run(script);
            m_busy = false;
        });
    });
}

void DrawPanel::run(const std::string &script)
{
    if (m_view != nullptr)
        ::WebView::RunScript(m_view, wxString::FromUTF8(script));
}

void DrawPanel::push_theme()
{
    run(std::string("window.D5XDraw && D5XDraw.theme(") + (GUI::GUI_App::dark_mode() ? "true" : "false") + ");");
}

void DrawPanel::toast(const wxString &text)
{
    run("window.D5XDraw && D5XDraw.toast(" + nlohmann::json(text.utf8_string()).dump() + ");");
}

void add_draw_tab(::Notebook *book)
{
    if (book == nullptr)
        return;
    book->InsertPage(book->PositionAfter({"d5x_printer_hub", "monitor_web", "monitor", "preview"}), DrawPanel::TAB_ID, new DrawPanel(book),
                     tr("Draw"), "d5x_tab_draw");
}

} // namespace gui
} // namespace hub
} // namespace D5X
} // namespace Slic3r
