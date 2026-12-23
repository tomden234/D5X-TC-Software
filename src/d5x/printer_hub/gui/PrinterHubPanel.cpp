// D5XSlicer (DTC) - printer hub tab "Druckerzentrale" (AP2).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "PrinterHubPanel.hpp"
#include "AnteachDialog.hpp"
#include "HubText.hpp"
#include "ServiceDialog.hpp"

#include "d5x/ToolDockIds.hpp"
#include "d5x/printer_hub/Station.hpp"
#include "d5x/toolheads/SpoolCheck.hpp"
#include "d5x/toolheads/gui/SpoolBooking.hpp"

#include "libslic3r/AppConfig.hpp"
#include "libslic3r/PresetBundle.hpp"
#include "libslic3r/PrintConfig.hpp"
#include "libslic3r/Utils.hpp"
#include "slic3r/GUI/DeviceCore/DevManager.h"
#include "slic3r/GUI/DeviceManager.hpp"
#include "slic3r/GUI/GUI.hpp"
#include "slic3r/GUI/GUI_App.hpp"
#include "slic3r/GUI/MainFrame.hpp"
#include "slic3r/GUI/Notebook.hpp"
#include "slic3r/GUI/PhysicalPrinterDialog.hpp"
#include "slic3r/GUI/Plater.hpp"
#include "slic3r/GUI/Tab.hpp"
#include "slic3r/GUI/Widgets/WebView.hpp"
#include "slic3r/Utils/Http.hpp"
#include "slic3r/Utils/PrintHost.hpp"

#include <boost/filesystem.hpp>
#include <boost/property_tree/ptree.hpp>
#include <boost/property_tree/json_parser.hpp>
#include <boost/nowide/fstream.hpp>
#include <boost/log/trivial.hpp>

#include <wx/datetime.h>
#include <wx/dialog.h>
#include <wx/filedlg.h>
#include <wx/menu.h>
#include <wx/msgdlg.h>
#include <wx/sizer.h>
#include <wx/stattext.h>
#include <wx/utils.h>
#include <wx/weakref.h>
#include <wx/webview.h>

#include <algorithm>
#include <cstdlib>
#include <iomanip>
#include <set>
#include <sstream>
#include <nlohmann/json.hpp>
#include <thread>

namespace Slic3r {
namespace D5X {
namespace hub {
namespace gui {

using nlohmann::json;

static ::Notebook *g_book = nullptr;
static PrinterHubPanel *g_panel = nullptr;

static std::string utf8(const wxString &s) { return std::string(s.utf8_str()); }

static std::string host_of(const DynamicPrintConfig &config)
{
    return config.has("print_host") ? config.opt_string("print_host") : std::string();
}

PrinterHubPanel::PrinterHubPanel(wxWindow *parent) : wxPanel(parent, wxID_ANY), m_conn(std::make_shared<HubConnection>())
{
    g_panel      = this;
    auto *root   = new wxBoxSizer(wxVERTICAL);
    m_notice     = new wxStaticText(this, wxID_ANY, "");
    m_notice->Hide();
    root->Add(m_notice, 0, wxEXPAND | wxALL, FromDIP(16));
    SetSizer(root);
    m_timer.SetOwner(this);
    Bind(wxEVT_TIMER, [this](wxTimerEvent &) { on_tick(); }, m_timer.GetId());
    m_timer.Start(100); // answers to the page; everything else every fifth tick
    Bind(wxEVT_SHOW, [this](wxShowEvent &e) {
        e.Skip();
        if (e.IsShown() && !m_auto_tried) {
            m_auto_tried = true;
            std::string url, key, twin;
            HubConnection::address_from_app(url, key, twin);
            if (!url.empty())
                connect_from_settings();
        }
    });
}

PrinterHubPanel::~PrinterHubPanel()
{
    g_panel = nullptr;
    m_timer.Stop();
    m_job_cancel = true;
    if (m_job.joinable())
        m_job.join();
    m_conn->disconnect();
}

void PrinterHubPanel::connect_from_settings()
{
    m_auto_tried = true;
    HubConnection::address_from_app(m_url, m_key, m_twin_url);
    if (m_url.empty()) {
        m_conn->disconnect();
        m_conn->add_log("no printer address: set it in the connection settings (print host of the printer preset)");
        toast("error", tr("No printer address. Please set it in the connection settings."));
        return;
    }
    m_conn->connect(m_url, m_key, m_twin_url);
}

void PrinterHubPanel::watch_address()
{
    if (!m_conn->connected_or_connecting() || GUI::wxGetApp().preset_bundle == nullptr)
        return;
    std::string url, key, twin;
    HubConnection::address_from_app(url, key, twin);
    if (url != m_url || key != m_key || twin != m_twin_url)
        connect_from_settings();
}

void PrinterHubPanel::open_anteach(int start_step)
{
    AnteachDialog dlg(this, m_conn, start_step);
    dlg.ShowModal();
}

void PrinterHubPanel::open_anteach_tool(int tool)
{
    AnteachDialog dlg(this, m_conn, AnteachDialog::S_DOCKS);
    dlg.select_tool(tool);
    dlg.ShowModal();
}

void PrinterHubPanel::on_tick()
{
    if (GUI::wxGetApp().is_closing() || GUI::wxGetApp().is_recreating_gui())
        return;
    deliver_responses();

    std::vector<std::pair<bool, std::string>> results;
    {
        std::lock_guard<std::mutex> lock(m_job_mutex);
        results.swap(m_job_results);
    }
    for (const auto &[ok, error] : results)
        toast(ok ? "ok" : "error",
              ok ? tr("The file was sent to the printer.") : tr("Sending the file failed") + ": " + wxString::FromUTF8(error));

    if (++m_tick % 5 != 0)
        return;
    watch_address();
    const LinkState link = m_conn->snapshot().link;
    // webcams, printer name and twin may appear after the connect: once connected, then every 10 s
    if (link == LinkState::connected && (m_last_link != LinkState::connected || m_tick % 100 == 0))
        m_conn->refresh_info();
    m_last_link = link;

    if (!IsShownOnScreen())
        return;
    if (m_view == nullptr) {
        if (!m_view_failed)
            create_view(); // built on the first visit, not at start-up
    } else if (m_page_ready) {
        push_hello();
        push_state();
    } else if (++m_waiting == 40)
        show_notice(tr("The page of the printer hub does not answer."));
}

void PrinterHubPanel::show_notice(const wxString &text)
{
    m_notice->SetLabel(text);
    m_notice->Wrap(std::max(FromDIP(300), GetClientSize().GetWidth() - FromDIP(32)));
    m_notice->Show(!text.empty());
    Layout();
}

void PrinterHubPanel::create_view()
{
    const wxString unavailable = tr("The printer hub cannot be shown: the web view (Microsoft Edge WebView2) is not available.");
    const auto     page        = boost::filesystem::path(resources_dir()) / "d5x" / "web" / "hub" / "index.html";
    boost::system::error_code ec;
    if (!boost::filesystem::exists(page, ec)) {
        m_view_failed = true;
        show_notice(tr("The page of the printer hub is missing") + ":\n" + wxString::FromUTF8(page.string()));
        return;
    }
#if wxUSE_WEBVIEW_EDGE
    if (!::WebView::CheckWebViewRuntime()) {
        m_view_failed = true;
        show_notice(unavailable);
        return;
    }
#endif
    m_view = ::WebView::CreateWebView(this, GUI::file_url_from_path(page));
    if (m_view == nullptr) {
        m_view_failed = true;
        show_notice(unavailable);
        return;
    }
    m_view->Bind(wxEVT_WEBVIEW_SCRIPT_MESSAGE_RECEIVED, &PrinterHubPanel::on_script_message, this);
    // The view shows the hub page and, in a frame of it, the fault simulation of the selected printer. Only the hub
    // page may talk to the printer through the slicer (see on_script_message).
    m_view->Bind(wxEVT_WEBVIEW_NAVIGATING, [](wxWebViewEvent &e) {
        const std::string url = utf8(e.GetURL());
        std::string       address, key, twin;
        HubConnection::address_from_app(address, key, twin);
        if (url.empty() || url == "about:blank" || is_hub_page_url(url) || is_fault_page_url(url, url_origin(address)))
            e.Skip();
        else {
            BOOST_LOG_TRIVIAL(warning) << "D5X printer hub: navigation refused";
            e.Veto();
        }
    });
    // light/dark changed: not skipped, so the page is not reloaded; it gets a new hello
    m_view->Bind(EVT_WEBVIEW_RECREATED, [this](wxCommandEvent &) { m_last_hello.clear(); });
    GetSizer()->Add(m_view, 1, wxEXPAND);
    Layout();
}

void PrinterHubPanel::on_script_message(wxWebViewEvent &event)
{
    if (m_view == nullptr)
        return;
    const std::string current = utf8(m_view->GetCurrentURL());
    if (!current.empty() && !is_hub_page_url(current))
        return;
    // Handled after the web view's callback returned: commands may open dialogs.
    const std::string   text = event.GetString().utf8_string();
    wxWeakRef<wxWindow> self(this);
    GUI::wxGetApp().CallAfter([self, this, text] {
        if (self)
            handle(text);
    });
}

void PrinterHubPanel::handle(const std::string &text)
{
    PageCommand command;
    if (!parse_command(text, command) || GUI::wxGetApp().is_closing() || GUI::wxGetApp().preset_bundle == nullptr)
        return;
    try {
        if (command.cmd == "ready") {
            // "ready" is repeated until the first hello; much later it means the page was loaded again
            if (m_page_ready && m_tick - m_ready_tick > 20)
                m_requests.new_page();
            if (!m_page_ready || m_tick - m_ready_tick > 20)
                m_ready_tick = m_tick;
            m_page_ready = true;
            m_waiting    = 0;
            show_notice("");
            m_last_hello.clear();
            m_last_state.clear();
        } else if (command.cmd == "request") {
            do_request(command.body);
            return; // the state follows with the timer
        } else if (command.cmd == "connect") {
            const auto printer = command.body.find("printer");
            if (printer != command.body.end() && printer->is_string() && !printer->get<std::string>().empty() &&
                !select_printer(printer->get<std::string>()))
                return;
            connect_from_settings();
        } else if (command.cmd == "disconnect")
            m_conn->disconnect();
        else if (command.cmd == "select_printer") {
            if (const auto id = command.body.find("id"); id != command.body.end() && id->is_string())
                select_printer(id->get<std::string>());
        } else if (command.cmd == "set_option")
            set_option(command.body);
        else if (command.cmd == "open") {
            do_open(command.body);
            return; // a dialog may have been open for a long time, the timer pushes the state
        }
        push_hello();
        push_state();
    } catch (const std::exception &e) {
        BOOST_LOG_TRIVIAL(error) << "D5X printer hub: " << e.what();
        toast("error", wxString::FromUTF8(e.what()));
    }
}

void PrinterHubPanel::send(const json &message)
{
    if (m_view != nullptr && m_page_ready)
        ::WebView::RunScript(m_view, wxString::FromUTF8(receive_script(message)));
}

void PrinterHubPanel::toast(const char *kind, const wxString &text) { send(toast_message(kind, utf8(text))); }

HelloInfo PrinterHubPanel::hello_info() const
{
    HelloInfo     info;
    PresetBundle *bundle = GUI::wxGetApp().preset_bundle;
    std::string   url, key, twin;
    HubConnection::address_from_app(url, key, twin);
    info.dark = GUI::GUI_App::dark_mode();
    info.base = url_origin(url);
    // the printers: printer presets with an address, and the one in use
    const Preset &edited = bundle->printers.get_edited_preset();
    info.selected        = edited.name;
    for (const Preset &p : bundle->printers.get_presets()) {
        const bool        selected = p.name == edited.name;
        const std::string host     = host_of(selected ? edited.config : p.config);
        if (selected || (!p.is_default && p.is_visible && !host.empty()))
            info.printers.push_back({p.name, p.name, selected ? url : host});
    }
    if (AppConfig *app = GUI::wxGetApp().app_config; app != nullptr && app->has_section("app"))
        info.options = options_from_settings(app->get_section("app"));
    return info;
}

StateInfo PrinterHubPanel::state_info() const
{
    const HubSnapshot s = m_conn->snapshot();
    StateInfo         info;
    info.link = s.link;
    wxString link;
    switch (s.link) {
    case LinkState::stopped: link = tr("not connected"); break;
    case LinkState::connecting: link = tr("connecting..."); break;
    case LinkState::connected: link = tr("connected"); break;
    case LinkState::lost: link = tr("connection lost, retrying"); break;
    }
    if (s.link != LinkState::connected && s.link != LinkState::stopped && !s.link_message.empty())
        link += " (" + wxString::FromUTF8(s.link_message) + ")";
    info.link_text = utf8(link);
    info.klippy    = s.status.klippy_state;

    PresetBundle &bundle = *GUI::wxGetApp().preset_bundle;
    const Preset &edited = bundle.printers.get_edited_preset();
    std::string   url, key, twin;
    HubConnection::address_from_app(url, key, twin);
    info.base = url_origin(url);
    info.name = edited.name;
    if (s.link == LinkState::connected) {
        info.status = m_conn->raw_status();
        if (const auto client = m_conn->client())
            for (Webcam c : s.webcams) {
                c.stream_url   = client->resolve_url(c.stream_url);
                c.snapshot_url = client->resolve_url(c.snapshot_url);
                info.webcams.push_back(std::move(c));
            }
    }
    info.twin_ok       = s.twin_ok;
    info.twin_text     = s.twin_message;
    info.twin_url      = s.twin_url;
    info.station_count = s.status.station_count;
    info.station_limit = s.status.station_limit;

    const auto *nozzles = edited.config.option<ConfigOptionFloats>("nozzle_diameter");
    const auto *colours = bundle.project_config.option<ConfigOptionStrings>("filament_colour");
    const int   tools   = nozzles == nullptr ? 0 : int(std::min<size_t>(nozzles->values.size(), nozzle_docks.size()));
    for (int t = 0; t < tools; ++t) {
        ToolSlot slot;
        slot.index  = nozzle_docks[size_t(t)];
        slot.nozzle = nozzles->values[size_t(t)];
        slot.colour = colours != nullptr && size_t(t) < colours->values.size() ? colours->values[size_t(t)] : std::string("#808080");
        if (size_t(t) < bundle.filament_presets.size()) {
            slot.preset = bundle.filament_presets[size_t(t)];
            if (const Preset *f = bundle.filaments.find_preset(slot.preset, false))
                if (const auto *type = f->config.option<ConfigOptionStrings>("filament_type"); type != nullptr && !type->values.empty())
                    slot.type = type->values.front();
        }
        if (const auto spool = Toolheads::shared_spools().spool(t); spool.known())
            slot.remaining_g = spool.remaining_g;
        info.tools.push_back(std::move(slot));
    }
    info.upload_percent = m_upload_percent;
    const size_t first  = s.log.size() > 50 ? s.log.size() - 50 : 0;
    info.log.assign(s.log.begin() + first, s.log.end());
    return info;
}

void PrinterHubPanel::push_hello()
{
    if (!m_page_ready || GUI::wxGetApp().preset_bundle == nullptr)
        return;
    const json        hello = hello_message(hello_info());
    const std::string text  = hello.dump(-1, ' ', true, json::error_handler_t::replace);
    if (text == m_last_hello)
        return;
    m_last_hello = text;
    send(hello);
}

void PrinterHubPanel::push_state()
{
    if (!m_page_ready || GUI::wxGetApp().preset_bundle == nullptr)
        return;
    try {
        json state = state_message(state_info());
        json devices = json::array();
        if (auto* manager = GUI::wxGetApp().getDeviceManager()) {
            for (const auto& entry : manager->get_my_machine_list("bbl")) {
                if (auto* machine = entry.second)
                    devices.push_back({{"name", machine->get_dev_name()},
                                       {"connected", machine->is_online() && machine->is_connected()}});
            }
        }
        state["bambuPrinters"] = std::move(devices);
        const std::string text  = state.dump(-1, ' ', true, json::error_handler_t::replace);
        if (text == m_last_state)
            return;
        m_last_state = text;
        send(state);
    } catch (const std::exception &e) {
        BOOST_LOG_TRIVIAL(error) << "D5X printer hub state: " << e.what();
    }
}

void PrinterHubPanel::deliver_responses()
{
    for (RequestRunner::Done &done : m_requests.take()) {
        if (done.kind == ErrorKind::offline || done.kind == ErrorKind::timeout) {
            const wxString what = done.kind == ErrorKind::offline ? tr("Printer not reachable") : tr("The printer does not answer in time");
            done.message["error"] = utf8(what + ": " + wxString::FromUTF8(done.message.value("error", std::string())));
        }
        send(done.message);
    }
}

void PrinterHubPanel::do_request(const json &message)
{
    PageRequest request;
    std::string error;
    if (!parse_request(message, request, error)) {
        BOOST_LOG_TRIVIAL(warning) << "D5X printer hub: request refused: " << error;
        if (request.id >= 0)
            send(error_response(request.id, utf8(tr("This request is not allowed."))));
        return;
    }
    watch_address(); // never to a printer that is no longer the selected one
    Endpoint endpoint;
    if (m_conn->connected_or_connecting())
        endpoint = m_conn->endpoint();
    else if (request.emergency) { // the emergency stop is always reachable
        std::string twin;
        HubConnection::address_from_app(endpoint.base_url, endpoint.api_key, twin);
    } else {
        send(error_response(request.id, utf8(tr("The printer is not connected."))));
        return;
    }
    if (request.emergency)
        m_conn->add_log("emergency stop");
    if (!m_requests.start(m_http, make_http_request(endpoint, request), request.id, request.emergency))
        send(error_response(request.id, utf8(tr("Too many requests at once."))));
}

bool PrinterHubPanel::select_printer(const std::string &id)
{
    const HelloInfo info = hello_info();
    if (std::none_of(info.printers.begin(), info.printers.end(), [&id](const PrinterEntry &p) { return p.id == id; })) {
        toast("error", tr("This printer is not in the list."));
        return false;
    }
    if (id == info.selected)
        return true;
    // OrcaSlicer's own preset selection (asks about unsaved changes)
    GUI::Tab *tab = GUI::wxGetApp().get_tab(Preset::TYPE_PRINTER);
    if (tab == nullptr)
        return false;
    tab->select_preset(id);
    watch_address();
    return GUI::wxGetApp().preset_bundle->printers.get_edited_preset().name == id;
}

void PrinterHubPanel::set_option(const json &message)
{
    const auto key   = message.find("key");
    const auto value = message.find("value");
    AppConfig *app   = GUI::wxGetApp().app_config;
    if (app == nullptr || key == message.end() || !key->is_string() || value == message.end() ||
        !valid_option(key->get<std::string>(), *value)) {
        toast("error", tr("The setting could not be stored."));
        return;
    }
    app->set(HUB_OPTION_PREFIX + key->get<std::string>(), encode_option(*value));
    app->save();
}

void PrinterHubPanel::do_open(const json &message)
{
    OpenCommand open;
    if (!parse_open(message, open))
        return;
    if (open.what == "anteach") {
        if (open.tool >= 0)
            open_anteach_tool(open.tool);
        else
            open_anteach(0);
    } else if (open.what == "service")
        open_service(open.service);
    else if (open.what == "print_plate")
        on_print_plate();
    else if (open.what == "print_file")
        on_print_file();
    else if (open.what == "toolheads_tab") {
        if (g_book != nullptr && g_book->FindPageByName("d5x_toolheads") != wxNOT_FOUND)
            g_book->SelectPageByName("d5x_toolheads");
        else
            toast("error", tr("The Toolheads tab is not available."));
    } else if (open.what == "device_tab")
        open_device_tab();
    else if (open.what == "preferences") {
        // Orca's own connection dialog (print_host of the printer preset = fixed address, H4)
        Slic3r::GUI::PhysicalPrinterDialog dlg(GUI::wxGetApp().mainframe);
        dlg.ShowModal();
        connect_from_settings();
    }
}

void PrinterHubPanel::open_service(const std::string &service)
{
    std::string which = service;
    if (which.empty()) {
        wxMenu    menu;
        const int cameras = wxWindow::NewControlId(), soak = wxWindow::NewControlId();
        menu.Append(cameras, tr("Set up cameras"));
        menu.Append(soak, tr("Endurance run"));
        const int choice = GetPopupMenuSelectionFromUser(menu);
        which            = choice == cameras ? "cameras" : choice == soak ? "soak" : "";
    }
    if (which == "cameras")
        ServiceDialog::open_cameras(this);
    else if (which == "soak")
        ServiceDialog::open_soak(this);
}

void PrinterHubPanel::open_device_tab()
{
    // Orca's Device tab shows Mainsail (PrinterWebView); else the browser
    if (g_book != nullptr && g_book->FindPageByName("monitor") != wxNOT_FOUND && std::getenv("D5X_PRINTER_HUB_URL") == nullptr) {
        g_book->SelectPageByName("monitor");
        return;
    }
    std::string url, key, twin;
    HubConnection::address_from_app(url, key, twin);
    const std::string origin = url_origin(url);
    if (origin.rfind("http", 0) == 0)
        wxLaunchDefaultBrowser(wxString::FromUTF8(origin));
    else
        toast("error", tr("No printer address. Please set it in the connection settings."));
}

void PrinterHubPanel::run_job(const std::string &what, std::function<std::string()> job)
{
    if (m_job_busy.exchange(true)) {
        toast("error", tr("Another action is still running."));
        return;
    }
    if (m_job.joinable())
        m_job.join();
    m_conn->add_log(what + " ...");
    std::shared_ptr<HubConnection> conn = m_conn;
    m_job = std::thread([this, what, job, conn]() {
        std::string err;
        try {
            err = job();
        } catch (const std::exception &e) {
            err = e.what();
        }
        conn->add_log(err.empty() ? what + ": ok" : what + ": " + err);
        {
            std::lock_guard<std::mutex> lock(m_job_mutex);
            m_job_results.emplace_back(err.empty(), err);
        }
        m_upload_percent = -1;
        m_job_busy       = false;
    });
}

void PrinterHubPanel::on_print_plate()
{
    // Orca's own Print flow (export, PrintHostSendDialog, Moonraker upload + start) needs the print host in the preset.
    const DynamicPrintConfig &cfg = GUI::wxGetApp().preset_bundle->printers.get_edited_preset().config;
    if (host_of(cfg).empty()) {
        wxMessageBox(tr("No printer address. Please set it in the connection settings."), tr("Printer hub"),
                     wxOK | wxICON_INFORMATION, this);
        return;
    }
    const HubSnapshot snap = m_conn->snapshot();
    if (snap.link == LinkState::connected && snap.status.is_printing()) {
        toast("error", tr("A print is already running."));
        return;
    }
    if (GUI::wxGetApp().plater() != nullptr)
        GUI::wxGetApp().plater()->send_gcode_legacy();
}

namespace {
std::map<int, double> used_grams_of_file(const std::string &path);
}

void PrinterHubPanel::on_print_file()
{
    const HubSnapshot snap = m_conn->snapshot();
    if (snap.address.empty() || snap.link == LinkState::stopped || !snap.reachable) {
        wxMessageBox(tr("The printer is not connected."), tr("Printer hub"), wxOK | wxICON_INFORMATION, this);
        return;
    }
    if (snap.status.is_printing()) {
        wxMessageBox(tr("A print is already running."), tr("Printer hub"), wxOK | wxICON_INFORMATION, this);
        return;
    }
    wxFileDialog dlg(this, tr("Print file"), "", "", "G-code (*.gcode;*.gcode.3mf)|*.gcode;*.gcode.3mf", wxFD_OPEN | wxFD_FILE_MUST_EXIST);
    if (dlg.ShowModal() != wxID_OK)
        return;
    const std::string path = dlg.GetPath().ToUTF8().data();
    if (!confirm_station_bin(path))
        return;
    {
        const Endpoint ep = m_conn->endpoint();
        if (!confirm_spools(used_grams_of_file(path), snap.address, ep.api_key))
            return;
    }
    // Orca's Moonraker PrintHost class does the upload with "print=true" and the start (reused, unchanged).
    DynamicPrintConfig cfg = GUI::wxGetApp().preset_bundle->printers.get_edited_preset().config;
    cfg.option<ConfigOptionEnum<PrintHostType>>("host_type", true)->value = htMoonraker;
    cfg.option<ConfigOptionString>("print_host", true)->value             = snap.address;
    const Endpoint ep                                                     = m_conn->endpoint();
    cfg.option<ConfigOptionString>("printhost_apikey", true)->value       = ep.api_key;
    if (!cfg.has("printhost_cafile"))
        cfg.option<ConfigOptionString>("printhost_cafile", true)->value = "";
    if (!cfg.has("printhost_ssl_ignore_revoke"))
        cfg.option<ConfigOptionBool>("printhost_ssl_ignore_revoke", true)->value = false;
    m_upload_percent = 0;
    run_job("print " + boost::filesystem::path(path).filename().string(), [cfg, path, this]() mutable {
        std::unique_ptr<PrintHost> host(PrintHost::get_print_host(&cfg));
        if (!host)
            return std::string("no Moonraker print host");
        PrintHostUpload up;
        up.source_path = path;
        up.upload_path = boost::filesystem::path(path).filename();
        up.post_action = PrintHostPostUploadAction::StartPrint;
        std::string err;
        const bool  ok = host->upload(
            up,
            [this](Http::Progress p, bool &cancel) {
                cancel = m_job_cancel; // the tab is being closed
                if (p.ultotal > 0)
                    m_upload_percent = int(100.0 * double(p.ulnow) / double(p.ultotal));
            },
            [&err](wxString e) { err = e.ToUTF8().data(); }, [](wxString, wxString) {});
        return ok ? std::string() : (err.empty() ? std::string("upload failed") : err);
    });
}

bool confirm_station_bin(const std::string &gcode_path)
{
    if (g_panel == nullptr || gcode_path.empty())
        return true;
    const StationEstimate e  = estimate_station_file(gcode_path);
    const PrinterStatus   st = g_panel->connection()->snapshot().status;
    if (e.visits == 0)
        return true;
    std::ostringstream ss;
    ss.setf(std::ios::fixed);
    ss << "prime station: " << e.visits << " changes, " << std::setprecision(1) << e.waste_g << " g waste, about "
       << std::setprecision(0) << e.time_s / 60. << " min";
    g_panel->connection()->add_log(ss.str());
    if (check_bin(e.visits, st.station_count, st.station_limit) != BinState::too_full)
        return true;
    return wxMessageBox(tr("The waste bin does not have enough room for this print. Print anyway?") +
                            wxString::Format("\n\n%ld ", e.visits) + tr("needed") +
                            wxString::Format(", %ld ", std::max(0L, st.station_limit - st.station_count)) + tr("free"),
                        tr("Prime station"), wxYES_NO | wxNO_DEFAULT | wxICON_WARNING, g_panel) == wxYES;
}

namespace {

std::string http_text(Http &&http, const std::string &api_key)
{
    std::string out;
    if (!api_key.empty())
        http.header("X-Api-Key", api_key);
    http.timeout_connect(2)
        .timeout_max(4)
        .on_complete([&out](std::string body, unsigned) { out = std::move(body); })
        .on_error([](std::string, std::string, unsigned) {})
        .perform_sync();
    return out;
}

// Spoolman through Moonraker: the macros T0..T3, T6..T9 carry the id of their spool (variable spool_id, as Mainsail sets it).
void merge_spoolman(Toolheads::SpoolMap &spools, const std::map<int, double> &used_g, std::string host, const std::string &api_key)
{
    if (host.empty())
        return;
    if (host.find("://") == std::string::npos)
        host = "http://" + host;
    while (!host.empty() && host.back() == '/')
        host.pop_back();
    std::string query;
    for (const auto &[tool, g] : used_g)
        query += (query.empty() ? "?" : "&") + std::string("gcode_macro%20T") + std::to_string(tool);
    if (query.empty())
        return;
    const auto ids = Toolheads::parse_tool_spool_ids(http_text(Http::get(host + "/printer/objects/query" + query), api_key));
    for (const auto &[tool, id] : ids) {
        Http http = Http::post(host + "/server/spoolman/proxy");
        http.header("Content-Type", "application/json");
        http.set_post_body(std::string("{\"request_method\": \"GET\", \"path\": \"/v1/spool/") + std::to_string(id) + "\"}");
        const double g = Toolheads::parse_spoolman_remaining(http_text(std::move(http), api_key));
        if (g >= 0.)
            spools[tool] = {g, "spoolman"};
    }
}

std::map<int, double> used_grams_of_file(const std::string &path)
{
    // the summary stands near the end of the G-code, before the configuration block
    boost::nowide::ifstream f(path, std::ios::binary);
    if (!f)
        return {};
    f.seekg(0, std::ios::end);
    const std::streamoff size = f.tellg(), part = std::min<std::streamoff>(size, 400000);
    f.seekg(size - part);
    std::string tail(size_t(part), '\0');
    f.read(tail.data(), part);
    return Toolheads::parse_used_grams(tail);
}

} // namespace

bool confirm_spools(const std::map<int, double> &used_g, const std::string &host, const std::string &api_key)
{
    if (used_g.empty())
        return true;
    Toolheads::SpoolMap spools = Toolheads::spools_from_store(Toolheads::shared_spools(), used_g);
    {
        boost::nowide::ifstream f(data_dir() + "/d5x_spool_source.json", std::ios::binary);
        if (f)
            Toolheads::merge_spool_file(spools, std::string{std::istreambuf_iterator<char>(f), std::istreambuf_iterator<char>()});
    }
    if (!host.empty()) {
        // Spoolman is asked over the network (up to several seconds when the printer does not answer). The
        // question runs in its own thread; a small window keeps the interface alive meanwhile and takes the
        // input, so nothing else can be started before the answer is there.
        wxDialog wait(GUI::wxGetApp().mainframe, wxID_ANY, tr("Spool check"), wxDefaultPosition, wxDefaultSize, wxCAPTION);
        auto    *rows = new wxBoxSizer(wxVERTICAL);
        rows->Add(new wxStaticText(&wait, wxID_ANY, tr("Asking the printer for the spools ...")), 0, wxALL, wait.FromDIP(18));
        wait.SetSizerAndFit(rows);
        wait.CentreOnParent();
        GUI::wxGetApp().UpdateDlgDarkUI(&wait);
        std::thread worker([&] {
            try {
                merge_spoolman(spools, used_g, host, api_key);
            } catch (const std::exception &e) {
                BOOST_LOG_TRIVIAL(error) << "D5X spool check: " << e.what();
            }
            // queued for the interface thread: it is handled inside ShowModal() below, never before it
            GUI::wxGetApp().CallAfter([&wait] {
                if (wait.IsModal())
                    wait.EndModal(wxID_OK);
            });
        });
        wait.ShowModal();
        worker.join();
    }
    const auto verdicts = Toolheads::check_spools(used_g, spools);
    wxString   lines;
    for (const Toolheads::SpoolVerdict &v : verdicts) {
        using State = Toolheads::SpoolVerdict::State;
        wxString line = wxString::Format("T%d: ", v.tool) + tr("needs") + wxString::Format(" %.0f g, ", v.need_g);
        if (v.state == State::unknown)
            line += tr("remaining weight unknown");
        else {
            line += tr("on the spool") + wxString::Format(" %.0f g", v.remaining_g);
            if (v.source == "spoolman")
                line += " (Spoolman)";
            if (v.state == State::too_little)
                line += "  -  " + tr("NOT ENOUGH");
            else if (v.state == State::tight)
                line += "  -  " + tr("very tight");
        }
        if (g_panel != nullptr)
            g_panel->connection()->add_log("spool check " + std::string(line.ToUTF8().data()));
        lines += "\n" + line;
    }
    if (!Toolheads::spools_need_warning(verdicts))
        return true;
    return wxMessageBox(tr("Not every spool is sufficient for this print. Print anyway?") + "\n" + lines, tr("Spools"),
                        wxYES_NO | wxNO_DEFAULT | wxICON_WARNING, g_panel) == wxYES;
}

bool confirm_spools_of_plate(int plate_idx, const std::string &host, const std::string &api_key)
{
    // the spools belong to the tools of the DTC
    const auto *model = GUI::wxGetApp().preset_bundle->printers.get_edited_preset().config.option<ConfigOptionString>("printer_model");
    if (model == nullptr || !D5X::is_printer_model(model->value))
        return true;
    return confirm_spools(Toolheads::plate_grams(plate_idx), host, api_key);
}

// Tom 22.12.: a print sent while another one runs is queued (Moonraker: queue_gcode_uploads), never cancels it.
namespace {
// Old G-code files stay until the space on the printer gets short (Tom 22.12.); then ask once and delete the
// oldest (top folder only; the running file never). The newest k_keep_gcodes always stay.
constexpr size_t k_keep_gcodes = 10;
constexpr double k_min_free    = 2e9; // bytes

std::string base_url(std::string host)
{
    if (!host.empty() && host.find("://") == std::string::npos)
        host = "http://" + host;
    while (!host.empty() && host.back() == '/')
        host.pop_back();
    return host;
}

boost::property_tree::ptree get_json(const std::string &url, const std::string &api_key)
{
    boost::property_tree::ptree pt;
    try {
        std::stringstream ss(http_text(Http::get(url), api_key));
        boost::property_tree::read_json(ss, pt);
    } catch (const std::exception &) {
        pt.clear(); // no answer: the caller takes its defaults
    }
    return pt;
}

std::set<std::string> queued_files(const std::string &host, const std::string &api_key)
{
    std::set<std::string> files;
    const auto status = get_json(host + "/server/job_queue/status", api_key);
    if (const auto jobs = status.get_child_optional("result.queued_jobs"))
        for (const auto &job : *jobs)
            files.insert(job.second.get<std::string>("filename", ""));
    return files;
}

void tidy_old_gcodes(const std::string &host, const std::string &api_key, const std::string &upload_name, const std::string &running)
{
    const double free = get_json(host + "/server/files/directory?path=gcodes", api_key).get<double>("result.disk_usage.free", -1.);
    if (free < 0. || free >= k_min_free)
        return;
    struct File { std::string path; double modified; double size; };
    std::vector<File> files;
    const auto        queued = queued_files(host, api_key);
    const auto list = get_json(host + "/server/files/list?root=gcodes", api_key);
    if (const auto result = list.get_child_optional("result"))
        for (const auto &it : *result) {
            const std::string path = it.second.get<std::string>("path", "");
            if (path.empty() || path.find('/') != std::string::npos || path == upload_name || path == running || queued.count(path) != 0)
                continue;
            files.push_back({path, it.second.get<double>("modified", 0.), it.second.get<double>("size", 0.)});
        }
    if (files.size() <= k_keep_gcodes)
        return;
    std::sort(files.begin(), files.end(), [](const File &a, const File &b) { return a.modified > b.modified; });
    const std::vector<File> old(files.begin() + k_keep_gcodes, files.end());
    double mb = 0.;
    for (const File &f : old)
        mb += f.size / 1e6;
    const wxString q = wxString::Format(tr("The printer is nearly full. Delete the %d oldest G-code files (%.0f MB)? The newest %d stay."),
                                        int(old.size()), mb, int(k_keep_gcodes));
    if (wxMessageBox(q, tr("Old G-code files"), wxYES_NO | wxICON_QUESTION, GUI::wxGetApp().mainframe) != wxYES)
        return;
    wxBusyCursor wait;
    for (const File &f : old)
        http_text(Http::del(host + "/server/files/gcodes/" + Http::url_encode(f.path)), api_key);
}
} // namespace

PrinterNow query_printer(const std::string &host_name, const std::string &api_key)
{
    PrinterNow        now;
    const std::string host = base_url(host_name);
    if (host.empty())
        return now;
    wxBusyCursor wait;
    const auto        stats = get_json(host + "/printer/objects/query?print_stats", api_key);
    const std::string state = stats.get<std::string>("result.status.print_stats.state", "");
    now.unknown             = state.empty(); // no answer: never start onto a possibly occupied bed
    now.busy                = now.unknown || state == "printing" || state == "paused";
    if (now.busy)
        now.file = stats.get<std::string>("result.status.print_stats.filename", "");
    now.lapse = get_json(host + "/server/database/item?namespace=dtc&key=watch", api_key).get<bool>("result.value.lapse", true);
    return now;
}

void set_print_options(const std::string &host_name, const std::string &api_key, int lapse, const std::vector<int> &calibrate_docks)
{
    const std::string host = base_url(host_name);
    if (host.empty())
        return;
    auto post = [&](const std::string &path, const std::string &body) {
        Http http = Http::post(host + path);
        http.header("Content-Type", "application/json").set_post_body(body);
        http_text(std::move(http), api_key);
    };
    if (lapse >= 0)
        post("/server/database/item", std::string("{\"namespace\":\"dtc\",\"key\":\"watch.lapse\",\"value\":") + (lapse ? "true}" : "false}"));
    if (!calibrate_docks.empty()) {
        // PRINT_START reads these: cal_day 0 = measure the machine, tools_pending = calibrate these tools.
        // shortcut: they count for the next print that starts; with other jobs queued before this one, that is one of those.
        std::set<int> docks(calibrate_docks.begin(), calibrate_docks.end());
        std::istringstream pending(get_json(host + "/printer/objects/query?save_variables", api_key)
                                       .get<std::string>("result.status.save_variables.variables.d5x_cal_tools_pending", ""));
        for (std::string item; std::getline(pending, item, ',');) // keep tools that still wait for calibration
            if (!item.empty() && item.find_first_not_of("0123456789") == std::string::npos)
                docks.insert(std::stoi(item));
        std::string tools;
        for (int dock : docks)
            tools += (tools.empty() ? "" : ",") + std::to_string(dock);
        post("/printer/gcode/script", "{\"script\":\"SAVE_VARIABLE VARIABLE=d5x_cal_day VALUE=0\\nSAVE_VARIABLE VARIABLE=d5x_cal_tools_pending VALUE=\\\"'" +
                                          tools + "'\\\"\"}");
    }
}

void prepare_upload(const std::string &host_name, const std::string &api_key, boost::filesystem::path &upload_name)
{
    const std::string host = base_url(host_name);
    if (host.empty() || upload_name.empty())
        return;
    const PrinterNow  now     = query_printer(host, api_key);
    const std::string running = boost::filesystem::path(now.file).filename().string();
    // never overwrite a file that prints or waits in the queue: send it under a second name
    if (now.busy || queued_files(host, api_key).count(upload_name.generic_string()) != 0) {
        const std::string ext  = upload_name.extension().string();
        const std::string time = wxDateTime::Now().Format("_%H%M%S").ToStdString();
        upload_name            = upload_name.parent_path() / (upload_name.stem().string() + time + ext);
    }
    tidy_old_gcodes(host, api_key, upload_name.filename().string(), running);
}

void queue_print(const std::string &host_name, const std::string &api_key, const std::string &file)
{
    Http http = Http::post(base_url(host_name) + "/server/job_queue/job");
    http.timeout_max(30);
    if (!api_key.empty())
        http.header("X-Api-Key", api_key);
    http.header("Content-Type", "application/json")
        .set_post_body(nlohmann::json{{"filenames", {file}}}.dump())
        .on_error([file](std::string, std::string, unsigned) {
            GUI::wxGetApp().CallAfter([file] {
                wxMessageBox(wxString::Format(tr("%s was uploaded, but queueing was not confirmed. Check the queue on the printer first."), wxString::FromUTF8(file)),
                             tr("Queue"), wxOK | wxICON_WARNING, GUI::wxGetApp().mainframe);
            });
        })
        .perform_sync();
}

void add_printer_hub_tab(::Notebook *book)
{
    if (book == nullptr)
        return;
    g_book      = book;
    auto *panel = new PrinterHubPanel(book);
    // Right after Orca's Device tab (Mainsail web view for Klipper printers), like Bambu's "Device".
    book->InsertPage(book->PositionAfter({"d5x_draw", "monitor_web", "monitor", "preview"}), PrinterHubPanel::TAB_ID, panel, tr("Printer hub"),
                     "d5x_tab_hub");
    // Screenshots/tests: D5X_PRINTER_HUB_SELECT=1 selects the tab after start, D5X_PRINTER_HUB_ANTEACH=<step> opens the assistant.
    if (const char *sel = std::getenv("D5X_PRINTER_HUB_SELECT"); sel != nullptr && *sel == '1') {
        auto *t = new wxTimer();
        t->Bind(wxEVT_TIMER, [t, panel](wxTimerEvent &) {
            if (g_book != nullptr)
                g_book->SelectPageByName(PrinterHubPanel::TAB_ID);
            panel->connect_from_settings();
            if (const char *a = std::getenv("D5X_PRINTER_HUB_ANTEACH"); a != nullptr && *a != '\0') {
                const int step = std::atoi(a);
                panel->CallAfter([panel, step]() { panel->open_anteach(step); });
            }
            t->Stop();
            panel->CallAfter([t]() { delete t; });
        });
        t->StartOnce(4000);
    }
}

} // namespace gui
} // namespace hub
} // namespace D5X
} // namespace Slic3r
