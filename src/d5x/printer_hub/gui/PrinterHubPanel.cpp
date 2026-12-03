// D5XSlicer (D5X-TC) - printer hub tab "Druckerzentrale" (AP2).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "PrinterHubPanel.hpp"
#include "AnteachDialog.hpp"
#include "CameraView.hpp"
#include "HubText.hpp"
#include "ServiceDialog.hpp"

#include "d5x/printer_hub/Station.hpp"
#include "d5x/theme/gui/RestartHint.hpp"
#include "d5x/MachineFeatures.hpp"

#include "libslic3r/PresetBundle.hpp"
#include "libslic3r/PrintConfig.hpp"
#include "slic3r/GUI/GUI_App.hpp"
#include "slic3r/GUI/MainFrame.hpp"
#include "slic3r/GUI/Notebook.hpp"
#include "slic3r/GUI/PhysicalPrinterDialog.hpp"
#include "slic3r/GUI/Plater.hpp"
#include "slic3r/Utils/PrintHost.hpp"

#include <boost/filesystem/path.hpp>

#include <wx/button.h>
#include <wx/filedlg.h>
#include <wx/gauge.h>
#include <wx/msgdlg.h>
#include <wx/sizer.h>
#include <wx/statbox.h>
#include <wx/stattext.h>
#include <wx/textctrl.h>
#include <wx/utils.h>

#include <cmath>
#include <cstdlib>
#include <iomanip>
#include <sstream>

namespace Slic3r {
namespace D5X {
namespace hub {
namespace gui {

static ::Notebook *g_book = nullptr;
static PrinterHubPanel *g_panel = nullptr;

static wxString num(double v, int prec = 1)
{
    if (!std::isfinite(v))
        return "--";
    std::ostringstream ss;
    ss.setf(std::ios::fixed);
    ss << std::setprecision(prec) << v;
    return wxString::FromUTF8(ss.str());
}

static wxString heater_text(const HeaterState &h, double limit = -1.0)
{
    if (!h.present)
        return tr("not present");
    wxString s = num(h.temperature) + " / " + (h.target > 0 ? num(h.target, 0) : tr("off")) + wxString::FromUTF8(" °C");
    if (limit > 0)
        s += "  (max. " + num(limit, 0) + wxString::FromUTF8(" °C)");
    return s;
}

PrinterHubPanel::PrinterHubPanel(wxWindow *parent) : wxPanel(parent, wxID_ANY), m_conn(std::make_shared<HubConnection>())
{
    g_panel = this;
    build();
    m_timer.SetOwner(this);
    Bind(wxEVT_TIMER, [this](wxTimerEvent &) { refresh(); });
    m_timer.Start(500);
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
    refresh(true);
}

PrinterHubPanel::~PrinterHubPanel()
{
    *m_alive = false;
    g_panel  = nullptr;
    m_timer.Stop();
    if (m_job.joinable())
        m_job.join();
    m_conn->disconnect();
}

void PrinterHubPanel::build()
{
    auto *root = new wxBoxSizer(wxVERTICAL);

    // --- top bar: address, connection, actions
    auto *top   = new wxBoxSizer(wxHORIZONTAL);
    auto *title = new wxStaticText(this, wxID_ANY, tr("Printer hub"));
    title->SetFont(title->GetFont().Bold().Larger());
    m_address        = new wxStaticText(this, wxID_ANY, "");
    m_link           = new wxStaticText(this, wxID_ANY, "");
    m_btn_connect    = new wxButton(this, wxID_ANY, tr("Connect"));
    m_btn_disconnect = new wxButton(this, wxID_ANY, tr("Disconnect"));
    auto *btn_conn   = new wxButton(this, wxID_ANY, tr("Connection..."));
    m_btn_anteach    = new wxButton(this, wxID_ANY, tr("Anteach assistant"));
    auto *btn_web    = new wxButton(this, wxID_ANY, tr("Open Mainsail"));
    auto *btn_cams   = new wxButton(this, wxID_ANY, tr("Set up cameras"));
    auto *btn_soak   = new wxButton(this, wxID_ANY, tr("Endurance run"));
    top->Add(title, 0, wxALIGN_CENTER_VERTICAL | wxRIGHT, 16);
    top->Add(m_address, 0, wxALIGN_CENTER_VERTICAL | wxRIGHT, 10);
    top->Add(m_link, 1, wxALIGN_CENTER_VERTICAL | wxRIGHT, 10);
    // buttons on their own row: the bar was too narrow at 1200 px and cut off the last one
    auto *acts = new wxBoxSizer(wxHORIZONTAL);
    acts->Add(m_btn_connect, 0, wxRIGHT, 4);
    acts->Add(m_btn_disconnect, 0, wxRIGHT, 4);
    acts->Add(btn_conn, 0, wxRIGHT, 12);
    acts->Add(m_btn_anteach, 0, wxRIGHT, 4);
    acts->Add(btn_cams, 0, wxRIGHT, 4);
    acts->Add(btn_soak, 0, wxRIGHT, 4);
    acts->Add(btn_web, 0);
    btn_cams->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { ServiceDialog::open_cameras(this); });
    btn_soak->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { ServiceDialog::open_soak(this); });
    root->Add(top, 0, wxEXPAND | wxALL, 8);
    root->Add(acts, 0, wxLEFT | wxRIGHT | wxBOTTOM, 8);

    auto *main = new wxBoxSizer(wxHORIZONTAL);

    // --- left: cameras, job, log
    auto *left = new wxBoxSizer(wxVERTICAL);
    auto *cams = new wxBoxSizer(wxHORIZONTAL);
    m_cams[0]  = new CameraView(this, "K1");
    m_cams[1]  = new CameraView(this, "K2");
    cams->Add(m_cams[0], 1, wxEXPAND | wxRIGHT, 6);
    cams->Add(m_cams[1], 1, wxEXPAND);
    left->Add(cams, 3, wxEXPAND | wxBOTTOM, 8);

    auto *jobbox = new wxStaticBoxSizer(wxVERTICAL, this, tr("Print job"));
    m_job_file   = new wxStaticText(jobbox->GetStaticBox(), wxID_ANY, "");
    m_job_file->SetFont(m_job_file->GetFont().Bold());
    m_job_state = new wxStaticText(jobbox->GetStaticBox(), wxID_ANY, "");
    m_gauge     = new wxGauge(jobbox->GetStaticBox(), wxID_ANY, 1000, wxDefaultPosition, FromDIP(wxSize(-1, 10)));
    auto *jb    = new wxBoxSizer(wxHORIZONTAL);
    m_btn_print_plate = new wxButton(jobbox->GetStaticBox(), wxID_ANY, tr("Print plate"));
    m_btn_print_file  = new wxButton(jobbox->GetStaticBox(), wxID_ANY, tr("Print file..."));
    m_btn_pause       = new wxButton(jobbox->GetStaticBox(), wxID_ANY, tr("Pause"));
    m_btn_resume      = new wxButton(jobbox->GetStaticBox(), wxID_ANY, tr("Resume"));
    m_btn_cancel      = new wxButton(jobbox->GetStaticBox(), wxID_ANY, tr("Cancel print"));
    for (wxButton *b : {m_btn_print_plate, m_btn_print_file, m_btn_pause, m_btn_resume, m_btn_cancel})
        jb->Add(b, 0, wxRIGHT, 6);
    jobbox->Add(m_job_file, 0, wxALL, 4);
    jobbox->Add(m_job_state, 0, wxLEFT | wxRIGHT | wxBOTTOM, 4);
    jobbox->Add(m_gauge, 0, wxEXPAND | wxALL, 4);
    jobbox->Add(jb, 0, wxALL, 4);
    left->Add(jobbox, 0, wxEXPAND | wxBOTTOM, 8);

    auto *logbox = new wxStaticBoxSizer(wxVERTICAL, this, tr("Messages"));
    m_log        = new wxTextCtrl(logbox->GetStaticBox(), wxID_ANY, "", wxDefaultPosition, FromDIP(wxSize(-1, 90)),
                                  wxTE_MULTILINE | wxTE_READONLY | wxTE_DONTWRAP);
    logbox->Add(m_log, 1, wxEXPAND | wxALL, 4);
    left->Add(logbox, 1, wxEXPAND);
    main->Add(left, 3, wxEXPAND | wxRIGHT, 10);

    // --- right: temperatures, motion, D5X state, twin
    auto *right = new wxBoxSizer(wxVERTICAL);
    auto *tbox  = new wxStaticBoxSizer(wxVERTICAL, this, tr("Temperatures"));
    auto *grid  = new wxFlexGridSizer(2, 4, 12);
    grid->AddGrowableCol(1);
    const char *names[3] = {"Bed inner zone", "Bed outer zone", "Chamber"};
    for (int i = 0; i < 11; ++i) {
        const wxString label = i < 3 ? tr(names[i]) : wxString::Format("T%d", i - 3);
        m_temp_names[i]      = new wxStaticText(tbox->GetStaticBox(), wxID_ANY, label);
        m_temps[i]           = new wxStaticText(tbox->GetStaticBox(), wxID_ANY, "--");
        grid->Add(m_temp_names[i], 0, wxALIGN_CENTER_VERTICAL);
        grid->Add(m_temps[i], 0, wxALIGN_CENTER_VERTICAL);
    }
    tbox->Add(grid, 0, wxEXPAND | wxALL, 6);
    right->Add(tbox, 0, wxEXPAND | wxBOTTOM, 8);

    auto *mbox = new wxStaticBoxSizer(wxVERTICAL, this, tr("Motion and D5X state"));
    m_motion   = new wxStaticText(mbox->GetStaticBox(), wxID_ANY, "");
    m_motion->SetFont(wxFont(wxFontInfo(9).Family(wxFONTFAMILY_TELETYPE)));
    m_d5x = new wxStaticText(mbox->GetStaticBox(), wxID_ANY, "");
    mbox->Add(m_motion, 0, wxALL, 6);
    mbox->Add(m_d5x, 0, wxALL, 6);
    right->Add(mbox, 0, wxEXPAND | wxBOTTOM, 8);

    auto *stbox = new wxStaticBoxSizer(wxVERTICAL, this, tr("Prime station"));
    m_station   = new wxStaticText(stbox->GetStaticBox(), wxID_ANY, "");
    stbox->Add(m_station, 0, wxALL, 6);
    right->Add(stbox, 0, wxEXPAND | wxBOTTOM, 8);

    auto *twbox = new wxStaticBoxSizer(wxVERTICAL, this, tr("Digital twin and Obico"));
    m_twin      = new wxStaticText(twbox->GetStaticBox(), wxID_ANY, "");
    twbox->Add(m_twin, 0, wxALL, 6);
    right->Add(twbox, 0, wxEXPAND);
    right->AddStretchSpacer(1);
    main->Add(right, 1, wxEXPAND);
    main->SetItemMinSize(right, FromDIP(wxSize(360, -1)));

    root->Add(main, 1, wxEXPAND | wxLEFT | wxRIGHT, 8);
    m_footer = new wxStaticText(this, wxID_ANY, "");
    root->Add(m_footer, 0, wxEXPAND | wxALL, 8);
    SetSizer(root);
    Theme::add_restart_hint(this);

    // --- actions
    m_btn_connect->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { connect_from_settings(); });
    m_btn_disconnect->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) {
        m_conn->disconnect();
        refresh(true);
    });
    btn_conn->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) {
        // Orca's own connection dialog (print_host of the printer preset = fixed address, H4)
        Slic3r::GUI::PhysicalPrinterDialog dlg(GUI::wxGetApp().mainframe);
        dlg.ShowModal();
        connect_from_settings();
    });
    m_btn_anteach->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { open_anteach(0); });
    btn_web->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) {
        // Orca's Device tab shows Mainsail (PrinterWebView); else the browser
        if (g_book != nullptr && g_book->FindPageByName("monitor") != wxNOT_FOUND && std::getenv("D5X_PRINTER_HUB_URL") == nullptr) {
            g_book->SelectPageByName("monitor");
            return;
        }
        const std::string a = m_conn->snapshot().address;
        if (!a.empty())
            wxLaunchDefaultBrowser(wxString::FromUTF8(a));
    });
    m_btn_print_plate->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { on_print_plate(); });
    m_btn_print_file->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { on_print_file(); });
    m_btn_pause->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) {
        run_job("pause", [c = m_conn->client()]() { auto r = c->print_pause(); return r.ok ? std::string() : r.message; });
    });
    m_btn_resume->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) {
        run_job("resume", [c = m_conn->client()]() { auto r = c->print_resume(); return r.ok ? std::string() : r.message; });
    });
    m_btn_cancel->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) {
        if (wxMessageBox(tr("Really cancel the running print?"), tr("Printer hub"), wxYES_NO | wxNO_DEFAULT | wxICON_WARNING, this) != wxYES)
            return;
        run_job("cancel", [c = m_conn->client()]() { auto r = c->print_cancel(); return r.ok ? std::string() : r.message; });
    });
}

void PrinterHubPanel::connect_from_settings()
{
    std::string url, key, twin;
    HubConnection::address_from_app(url, key, twin);
    if (url.empty()) {
        m_conn->disconnect();
        m_conn->add_log("no printer address: set it with \"Connection...\" (print host of the printer preset)");
        refresh(true);
        return;
    }
    m_conn->connect(url, key, twin);
    refresh(true);
}

void PrinterHubPanel::open_anteach(int start_step)
{
    AnteachDialog dlg(this, m_conn, start_step);
    dlg.ShowModal();
}

void PrinterHubPanel::run_job(const std::string &what, std::function<std::string()> job)
{
    if (m_job_busy.exchange(true)) {
        m_conn->add_log(what + ": another action is still running");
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
        m_upload_percent = -1;
        m_job_busy       = false;
    });
}

void PrinterHubPanel::on_print_plate()
{
    // Orca's own Print flow (export, PrintHostSendDialog, Moonraker upload + start) needs the print host in the preset.
    const DynamicPrintConfig &cfg = GUI::wxGetApp().preset_bundle->printers.get_edited_preset().config;
    if (!cfg.has("print_host") || cfg.opt_string("print_host").empty()) {
        wxMessageBox(tr("No printer address in the printer preset. Please set it with \"Connection...\"."), tr("Printer hub"),
                     wxOK | wxICON_INFORMATION, this);
        return;
    }
    if (GUI::wxGetApp().plater() != nullptr)
        GUI::wxGetApp().plater()->send_gcode_legacy();
}

void PrinterHubPanel::on_print_file()
{
    const HubSnapshot snap = m_conn->snapshot();
    if (snap.address.empty() || !snap.reachable) {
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
            [this](Http::Progress p, bool &) {
                if (p.ultotal > 0)
                    m_upload_percent = int(100.0 * double(p.ulnow) / double(p.ultotal));
            },
            [&err](wxString e) { err = e.ToUTF8().data(); }, [](wxString, wxString) {});
        return ok ? std::string() : (err.empty() ? std::string("upload failed") : err);
    });
}

void PrinterHubPanel::refresh(bool force)
{
    const HubSnapshot s = m_conn->snapshot();
    if (!force && s.generation == m_last_gen && m_upload_percent < 0)
        return;
    m_last_gen = s.generation;
    const PrinterStatus &st = s.status;

    m_address->SetLabel(s.address.empty() ? tr("no printer address") : wxString::FromUTF8(s.address));
    wxString link;
    switch (s.link) {
    case LinkState::stopped: link = tr("not connected"); break;
    case LinkState::connecting: link = tr("connecting..."); break;
    case LinkState::connected: link = tr("connected"); break;
    case LinkState::lost: link = tr("connection lost, retrying"); break;
    }
    if (!st.klippy_state.empty())
        link += "  |  Klipper: " + wxString::FromUTF8(st.klippy_state);
    if (s.link != LinkState::connected && !s.link_message.empty() && s.link != LinkState::stopped)
        link += "  (" + wxString::FromUTF8(s.link_message) + ")";
    m_link->SetLabel(link);
    m_link->SetForegroundColour(s.link == LinkState::connected && st.klippy_ready() ? wxColour(15, 124, 128) :
                                s.link == LinkState::stopped                         ? wxColour(110, 110, 110) :
                                                                                       wxColour(200, 90, 20));
    const bool connected = s.link == LinkState::connected;
    m_btn_connect->Enable(true);
    m_btn_disconnect->Enable(s.link != LinkState::stopped);
    m_btn_anteach->Enable(true);

    // cameras
    for (size_t i = 0; i < m_cams.size(); ++i) {
        std::vector<Webcam> enabled;
        for (const auto &c : s.webcams)
            if (c.enabled)
                enabled.push_back(c);
        if (i < enabled.size() && s.reachable) {
            auto c = m_conn->client();
            m_cams[i]->show_camera(enabled[i], c ? c->resolve_url(enabled[i].stream_url) : enabled[i].stream_url);
        } else
            m_cams[i]->clear(s.reachable ? tr("No camera in Moonraker's webcam list") : tr("Printer not connected"));
    }

    // job
    const bool printing = st.print_state == "printing", paused = st.print_state == "paused";
    m_job_file->SetLabel(st.filename.empty() ? tr("No print job") : wxString::FromUTF8(st.filename));
    wxString js = st.print_state.empty() ? wxString("--") : tr(st.print_state.c_str());
    if (printing || paused)
        js += "  |  " + num(st.progress * 100.0, 0) + " %";
    if (m_upload_percent >= 0)
        js += "  |  " + tr("upload") + " " + wxString::Format("%d %%", m_upload_percent.load());
    m_job_state->SetLabel(js);
    m_gauge->SetValue(int(std::round(st.progress * 1000)));
    m_btn_pause->Enable(connected && printing && !m_job_busy);
    m_btn_resume->Enable(connected && paused && !m_job_busy);
    m_btn_cancel->Enable(connected && (printing || paused) && !m_job_busy);
    m_btn_print_file->Enable(connected && st.klippy_ready() && !st.is_printing() && !m_job_busy);
    m_btn_print_plate->Enable(!st.is_printing());

    // temperatures
    m_temps[0]->SetLabel(heater_text(st.bed_inner));
    m_temps[1]->SetLabel(heater_text(st.bed_outer));
    m_temps[2]->SetLabel(heater_text(st.chamber, st.chamber_temp_max));
    for (int t = 0; t < 8; ++t) {
        const bool active = st.tool == t;
        m_temp_names[3 + t]->SetLabel(wxString::Format("T%d", t) + (active ? "  " + tr("(in head)") : wxString()));
        m_temp_names[3 + t]->SetFont(active ? m_temp_names[0]->GetFont().Bold() : m_temp_names[0]->GetFont());
        m_temps[3 + t]->SetLabel(heater_text(st.tools[t]));
    }

    // motion and D5X state
    wxString m;
    // bed angles A/B and head angles P/Q only when I1 allows that tilt (fixed bed, level head since 2026-12-03)
    const MachineFeatures &tilt = MachineFeatures::current();
    m += "X/Y/Z  " + num(st.pos(0), 2) + " / " + num(st.pos(1), 2) + " / " + num(st.pos(2), 2);
    if (tilt.bed_tilt)
        m += "\nA/B    " + num(st.pos(4), 1) + wxString::FromUTF8("° / ") + num(st.pos(5), 1) + wxString::FromUTF8("°");
    if (tilt.head_tilt)
        m += "\nP/Q    " + num(st.pos(6), 1) + wxString::FromUTF8("° / ") + num(st.pos(7), 1) + wxString::FromUTF8("°");
    m_motion->SetLabel(m);
    wxString d;
    if (!st.has_d5x)
        d = tr("d5x_kinematics not reported (no D5X firmware?)");
    else {
        d += tr("Tool") + ": " + (st.tool >= 0 ? wxString::Format("T%d", st.tool) : wxString("--")) + "\n";
        d += tr("Dry run") + ": " + (st.dry_run ? tr("on") : tr("off")) + "\n";
        if (tilt.tilting())
            d += tr("Tilt mode") + ": " + (st.tilt_mode ? tr("on") : tr("off")) + "\n";
        d += tr("Homed") + ": " + (st.homed_xyz() || st.d5x_homed ? tr("yes") : tr("no"));
    }
    m_d5x->SetLabel(d);
    m_station->SetLabel(st.station_count < 0 ? tr("counter not reported") :
                                               wxString::Format("%ld / %ld ", st.station_count, st.station_limit) + tr("pellets"));
    m_twin->SetLabel(tr("Twin service") + ": " + (s.twin_ok ? tr("online") : tr("offline")) + "  " + wxString::FromUTF8(s.twin_message) +
                     "\n" + wxString::FromUTF8(s.twin_url) + "\n" +
                     tr("Obico (local) evaluates both cameras on the printer PC;\nno subscription, no cloud."));

    // log
    wxString log;
    for (const auto &l : s.log)
        log += wxString::FromUTF8(l) + "\n";
    if (m_log->GetValue() != log) {
        m_log->ChangeValue(log);
        m_log->ShowPosition(m_log->GetLastPosition());
    }
    m_footer->SetLabel((connected ? tr("Connected") + ": " + wxString::FromUTF8(s.address) : tr("Not connected")) +
                       (s.moonraker_version.empty() ? wxString() : "  |  Moonraker " + wxString::FromUTF8(s.moonraker_version)) +
                       (s.hostname.empty() ? wxString() : "  |  " + wxString::FromUTF8(s.hostname)));
    Layout();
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

void add_printer_hub_tab(::Notebook *book)
{
    if (book == nullptr)
        return;
    g_book      = book;
    auto *panel = new PrinterHubPanel(book);
    // Right after Orca's Device tab (Mainsail web view for Klipper printers), like Bambu's "Device".
    book->InsertPage(book->PositionAfter({"monitor_web", "monitor", "preview"}), PrinterHubPanel::TAB_ID, panel, tr("Printer hub"),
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
