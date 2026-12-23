// D5XSlicer (DTC) - tab "Zeichnen" (see DrawPanel.hpp). License: AGPL-3.0.
#include "DrawPanel.hpp"
#include "HubConnection.hpp"
#include "HubText.hpp"
#include "d5x/printer_hub/DrawJob.hpp"
#include "d5x/printer_hub/HttpTransport.hpp"
#include "libslic3r/Utils.hpp"
#include "slic3r/GUI/GUI.hpp"
#include "slic3r/GUI/GUI_App.hpp"
#include "slic3r/GUI/MsgDialog.hpp"
#include "slic3r/GUI/Notebook.hpp"
#include "slic3r/GUI/Widgets/WebView.hpp"
#include "slic3r/Utils/Http.hpp"
#include <boost/beast/core/detail/base64.hpp>
#include <boost/filesystem.hpp>
#include <boost/log/trivial.hpp>
#include <boost/nowide/fstream.hpp>
#include <nlohmann/json.hpp>
#include <wx/filedlg.h>
#include <wx/msgdlg.h>
#include <wx/sizer.h>
#include <wx/stattext.h>
#include <wx/weakref.h>
#include <wx/webview.h>
#include <algorithm>
#include <cctype>
#include <cmath>
#include <iterator>
#include <sstream>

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
    for (std::thread *job : {&m_job, &m_send_job, &m_stop_job, &m_status_job})
        if (job->joinable())
            job->join();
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
    if (cmd == "ready") {
        push_theme();
        // the settings of the page are kept between starts of the slicer (saved at every change)
        const std::string saved = GUI::wxGetApp().app_config->get("d5x_zeichnen_settings");
        run("window.D5XDraw && D5XDraw.settings(" + nlohmann::json(saved).dump() + ");");
    } else if (cmd == "settings" && msg.contains("data") && msg["data"].is_string()) {
        GUI::wxGetApp().app_config->set("d5x_zeichnen_settings", msg["data"].get<std::string>());
        GUI::wxGetApp().app_config->save();
    }
    else if (cmd == "kameras")
        fetch_cameras();
    else if (cmd == "import")
        import_image();
    else if (cmd == "save" && msg.contains("gcode") && msg["gcode"].is_string())
        save(msg.value("name", "zeichnung.gcode"), msg["gcode"].get<std::string>());
    else if (cmd == "send" && msg.contains("gcode") && msg["gcode"].is_string())
        send(msg.value("name", "zeichnung.gcode"), msg["gcode"].get<std::string>(), msg.value("confirmed", false));
    else if (cmd == "status")
        fetch_status();
    else if (cmd == "steuern")
        control(msg.value("was", ""));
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

// upload the pen G-code to the selected printer (Moonraker) and start it; Klipper fetches T5 and draws, the twin shows it
void DrawPanel::send(const std::string &name, const std::string &gcode, bool confirmed)
{
    std::string file = boost::filesystem::path(name).filename().string();
    if (file.empty() || file == "." || file == "..")
        file = "zeichnung.gcode";
    std::string url, key, twin;
    HubConnection::address_from_app(url, key, twin);
    if (url.empty()) {
        sent(false, tr("No printer address is set."));
        return;
    }
    if (url.find("://") == std::string::npos)
        url = "http://" + url;
    const std::string base = Slic3r::D5X::hub::url_origin(url);
    if (base.empty()) {
        sent(false, tr("The printer address is invalid."));
        return;
    }
    if (m_sending.exchange(true)) {
        sent(false, tr("Please wait, the printer is still busy."));
        return;
    }
    // the page has shown the start window already; otherwise ask here
    if (!confirmed) {
        // same look as the other themed dialogs of the slicer: printer, file, tool, estimated time
        long seconds = 0;
        {
            double x = 0, y = 0, f = 3000, t = 0;
            std::istringstream in(gcode);
            std::string        line;
            while (std::getline(in, line)) {
                if (line.size() < 3 || line[0] != 'G' || (line[1] != '0' && line[1] != '1') || line[2] != ' ')
                    continue;
                double nx = x, ny = y;
                std::istringstream words(line);
                std::string        w;
                while (words >> w) {
                    if (w.size() < 2)
                        continue;
                    const double v = std::atof(w.c_str() + 1);
                    if (w[0] == 'X') nx = v;
                    else if (w[0] == 'Y') ny = v;
                    else if (w[0] == 'F' && v > 0) f = v;
                }
                t += std::hypot(nx - x, ny - y) / (f / 60.);
                x = nx;
                y = ny;
            }
            seconds = long(t + 0.5);
        }
        const wxString duration = seconds >= 3600 ? wxString::Format("%ld h %ld min", seconds / 3600, (seconds % 3600) / 60) :
                                  seconds >= 60   ? wxString::Format("%ld min", (seconds + 30) / 60) :
                                                    wxString::Format("%ld s", seconds);
        const wxString question = tr("Printer") + ": DTC (5X)\n" + tr("File") + ": " + wxString::FromUTF8(file) + "\n" + tr("Tool") + ": " +
                                  tr("Pen (T5)") + "\n" + tr("Estimated time") + ": " + tr("about") + " " + duration + "\n" + tr("Address") + ": " +
                                  wxString::FromUTF8(base) + "\n\n" + tr("The printer fetches the pen (T5) and draws.");
        {
            GUI::MessageDialog dlg(this, question, tr("Send the drawing to the printer and start it?"), wxYES_NO | wxICON_QUESTION);
            dlg.SetButtonLabel(wxID_YES, tr("Start drawing"));
            dlg.SetButtonLabel(wxID_NO, tr("Cancel"));
            if (dlg.ShowModal() != wxID_YES) {
                m_sending = false;
                return;
            }
        }
    }
    boost::system::error_code ec;
    const auto tmp = boost::filesystem::temp_directory_path(ec) / ("d5x_draw_" + file);
    {
        boost::nowide::ofstream out(tmp.string(), std::ios::binary);
        out << gcode;
        out.close();
        if (!out) {
            sent(false, tr("The G-code could not be saved."));
            m_sending = false;
            return;
        }
    }
    if (m_send_job.joinable())
        m_send_job.join();
    wxWeakRef<wxWindow> self(this);
    m_send_job = std::thread([self, this, base, key, file, tmp]() {
        unsigned    status = 0;
        std::string body;
        try {
            auto http = Slic3r::Http::post(base + "/server/files/upload");
            if (!key.empty())
                http.header("X-Api-Key", key);
            http.form_add("root", "gcodes")
                .form_add("print", "true")
                .form_add_file("file", tmp, file)
                .timeout_connect(3)
                .timeout_max(60)
                .on_complete([&](std::string b, unsigned s) { body = std::move(b); status = s; })
                .on_error([&](std::string b, std::string e, unsigned s) { body = e.empty() ? std::move(b) : std::move(e); status = s; })
                .perform_sync();
        } catch (const std::exception &e) {
            body = e.what();
        }
        boost::system::error_code ec2;
        boost::filesystem::remove(tmp, ec2);
        GUI::wxGetApp().CallAfter([self, this, status, body, file] {
            if (!self)
                return;
            if (status >= 200 && status < 300) {
                const auto reply = Slic3r::D5X::hub::draw_upload(body, file);
                using Result     = Slic3r::D5X::hub::DrawUpload::Result;
                if (reply.result == Result::queued)
                    sent(false, tr("The printer is busy: the drawing waits in the queue and does not start by itself."));
                else if (reply.result == Result::not_started)
                    sent(false, tr("The printer did not start the drawing."));
                else {
                    m_drawing = reply.path;
                    sent(true, tr("Sent and started") + ": " + wxString::FromUTF8(file));
                }
            } else
                sent(false, tr("The printer did not accept the drawing") + (status ? " (" + wxString::Format("%u", status) + ")" : wxString()) +
                                (body.empty() ? wxString() : ": " + wxString::FromUTF8(body.substr(0, 160))));
            m_sending = false;
        });
    });
}

// the page shows the view "while drawing" after a start, else the message
void DrawPanel::sent(bool ok, const wxString &text)
{
    run(std::string("window.D5XDraw && D5XDraw.gesendet(") + (ok ? "true" : "false") + "," + nlohmann::json(text.utf8_string()).dump() + ");");
}

namespace {

// GET with short timeouts; body and HTTP status (0 = no answer)
std::pair<std::string, unsigned> http_get(const std::string &url, const std::string &api_key, long max_s = 5)
{
    std::pair<std::string, unsigned> out{"", 0};
    auto http = Slic3r::Http::get(url);
    if (!api_key.empty())
        http.header("X-Api-Key", api_key);
    http.timeout_connect(2)
        .timeout_max(max_s)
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

// pictures and camera models of K1 + K2 from one address (runs off the UI thread)
nlohmann::json camera_answer_from(std::string host, const std::string &api_key)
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
        // a real printer (Mainsail answers unknown paths with its start page): the bird's eye view needs the camera calibration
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
        // C1: the twin starts its camera renderer only when asked; the first picture can take up to about 10 s
        const auto pic = http_get(base + "/webcam/" + id + "/snapshot?wait=12&neu=1", api_key, 15);
        if (pic.second == 200 && pic.first.size() > 100)
            out["bilder"][id] = data_url(pic.first);
    }
    if (out["bilder"].empty())
        out["fehler"] = "Der Phantom-Drucker liefert noch keine Kamerabilder (der Kamera-Renderer des Twin startet noch).";
    return out;
}

// C1 (Tom 22.12.): the printer address is the Klipper VM; the sheet lies in the twin, which has its own address.
// Ask the printer first, then the twin; keep the first answer with pictures.
nlohmann::json camera_answer(const std::string &host, const std::string &api_key, const std::string &twin)
{
    nlohmann::json out = camera_answer_from(host, api_key);
    if (!out["bilder"].empty())
        return out;
    std::vector<std::string> twins{twin};
    // The cameras belong to the twin view (8766), the configured twin is the collision service (8765). Only for a
    // simulated printer on this PC: a real printer must never get a picture of the twin's bed.
    if (host.find("127.0.0.1") != std::string::npos || host.find("localhost") != std::string::npos)
        twins.push_back("http://127.0.0.1:8766");
    for (const std::string &t : twins) {
        if (t.empty() || t == host)
            continue;
        nlohmann::json from_twin = camera_answer_from(t, "");
        // no pictures but "phantom": the twin answers, its renderer is still starting: say that
        if (!from_twin["bilder"].empty() || from_twin.value("quelle", "") == "phantom")
            return from_twin;
    }
    return out;
}

// "http://host:port" of the printer of the app settings and its API key; empty if none or invalid
std::pair<std::string, std::string> printer_address()
{
    std::string url, key, twin;
    HubConnection::address_from_app(url, key, twin);
    if (!url.empty() && url.find("://") == std::string::npos)
        url = "http://" + url;
    return {url.empty() ? url : Slic3r::D5X::hub::url_origin(url), key};
}

// state of the running drawing for the page (runs off the UI thread)
nlohmann::json plot_status(const std::string &base, const std::string &api_key, const std::string &drawing)
{
    if (base.empty())
        return {{"fehler", "Keine Druckeradresse eingetragen."}};
    const auto res = http_get(base + "/printer/objects/query?print_stats&virtual_sdcard&display_status", api_key, 3);
    if (res.second != 200)
        return {{"fehler", "Der Drucker antwortet nicht."}};
    return Slic3r::D5X::hub::draw_status(res.first, drawing);
}

} // namespace

void DrawPanel::fetch_status()
{
    if (!IsShownOnScreen() || m_asking.exchange(true))
        return;
    if (m_status_job.joinable())
        m_status_job.join();
    const auto [base, key] = printer_address();
    wxWeakRef<wxWindow> self(this);
    m_status_job = std::thread([self, this, base = base, key = key, drawing = m_drawing]() {
        const std::string script = "window.D5XDraw && D5XDraw.status(" +
                                   plot_status(base, key, drawing).dump(-1, ' ', false, nlohmann::json::error_handler_t::replace) + ");";
        GUI::wxGetApp().CallAfter([self, this, script] {
            if (!self)
                return;
            run(script);
            m_asking = false;
        });
    });
}

// pause, resume or cancel of the running drawing (Moonraker). Only the drawing this tab started is touched. Stop has
// its own worker: it must not wait for a pause or resume that the printer has not answered yet.
void DrawPanel::control(const std::string &what)
{
    if (what != "pause" && what != "resume" && what != "cancel")
        return;
    const auto [base, key] = printer_address();
    if (base.empty()) {
        toast(tr("No printer address is set."));
        return;
    }
    const bool         stop = what == "cancel";
    std::atomic<bool> *busy = stop ? &m_stopping : &m_sending;
    std::thread       &job  = stop ? m_stop_job : m_send_job;
    if (busy->exchange(true)) {
        toast(tr("Please wait, the printer is still busy."));
        return;
    }
    if (job.joinable())
        job.join();
    wxWeakRef<wxWindow> self(this);
    job = std::thread([self, this, busy, base = base, key = key, what, drawing = m_drawing]() {
        unsigned   status = 0;
        const bool other  = plot_status(base, key, drawing).value("fremd", false);
        if (!other) {
            try {
                auto http = Slic3r::Http::post(base + "/printer/print/" + what);
                if (!key.empty())
                    http.header("X-Api-Key", key);
                // Klipper answers after the macro: resume heats and moves, this takes a while
                http.timeout_connect(3)
                    .timeout_max(60)
                    .on_complete([&status](std::string, unsigned s) { status = s; })
                    .on_error([&status](std::string, std::string, unsigned s) { status = s; })
                    .perform_sync();
            } catch (const std::exception &e) {
                BOOST_LOG_TRIVIAL(warning) << "D5X draw tab: " << what << " failed: " << e.what();
            }
        }
        GUI::wxGetApp().CallAfter([self, this, busy, status, other] {
            if (!self)
                return;
            if (other)
                toast(tr("The printer is busy with something else, it was left alone."));
            else if (status < 200 || status >= 300)
                toast(tr("The printer did not answer the command."));
            *busy = false;
        });
    });
}

void DrawPanel::import_image()
{
    wxFileDialog dlg(this, tr("Import a picture"), wxEmptyString, wxEmptyString,
                     "Images (*.png;*.jpg;*.jpeg;*.bmp;*.gif;*.webp;*.svg)|*.png;*.jpg;*.jpeg;*.bmp;*.gif;*.webp;*.svg", wxFD_OPEN | wxFD_FILE_MUST_EXIST);
    if (dlg.ShowModal() != wxID_OK)
        return;
    const boost::filesystem::path path(dlg.GetPath().utf8_string());
    boost::system::error_code     ec;
    const auto                    size = boost::filesystem::file_size(path, ec);
    if (ec || size == 0 || size > 40u * 1024u * 1024u) {
        toast(tr("The picture could not be read."));
        return;
    }
    boost::nowide::ifstream in(path.string(), std::ios::binary);
    const std::string       bytes{std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>()};
    std::string ext = path.extension().string();
    std::transform(ext.begin(), ext.end(), ext.begin(), [](unsigned char c) { return char(std::tolower(c)); });
    const std::string mime = ext == ".png" ? "image/png" : ext == ".bmp" ? "image/bmp" : ext == ".gif" ? "image/gif" : ext == ".webp" ? "image/webp" : ext == ".svg" ? "image/svg+xml" : "image/jpeg";
    namespace b64 = boost::beast::detail::base64;
    std::string text(b64::encoded_size(bytes.size()), '\0');
    text.resize(b64::encode(text.data(), bytes.data(), bytes.size()));
    const std::string url = "data:" + mime + ";base64," + text;
    run("window.D5XDraw && D5XDraw.bild(" + nlohmann::json(path.stem().string()).dump() + "," + nlohmann::json(url).dump() + ");");
}

bool draw_tab_import(::Notebook *book)
{
    if (book == nullptr || book->GetSelectedPageName() != DrawPanel::TAB_ID)
        return false;
    if (auto *panel = dynamic_cast<DrawPanel *>(book->GetPageByName(DrawPanel::TAB_ID))) {
        panel->import_image();
        return true;
    }
    return false;
}

void DrawPanel::fetch_cameras()
{
    // another tab is open: no snapshots (each one is rendered by the twin and sent as megabytes through the web view)
    if (!IsShownOnScreen()) {
        run("window.D5XDraw && D5XDraw.pause();");
        return;
    }
    if (m_busy.exchange(true))
        return;
    if (m_job.joinable())
        m_job.join();
    std::string url, key, twin;
    HubConnection::address_from_app(url, key, twin);
    wxWeakRef<wxWindow> self(this);
    m_job = std::thread([self, this, url, key, twin]() {
        nlohmann::json answer;
        try {
            answer = camera_answer(url, key, twin);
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
    book->InsertPage(book->PositionAfter({"monitor_web", "monitor", "preview"}), DrawPanel::TAB_ID, new DrawPanel(book),
                     tr("Draw"), "d5x_tab_draw");
}

} // namespace gui
} // namespace hub
} // namespace D5X
} // namespace Slic3r
