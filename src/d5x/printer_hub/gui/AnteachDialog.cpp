// D5XSlicer (DTC) - anteach assistant (AP2, B13).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "AnteachDialog.hpp"
#include <algorithm>
#include "HubText.hpp"

#include "libslic3r/Utils.hpp"
#include "slic3r/GUI/GUI_App.hpp"

#include <boost/filesystem.hpp>

#include <wx/button.h>
#include <wx/filedlg.h>
#include <wx/gauge.h>
#include <wx/listbox.h>
#include <wx/listctrl.h>
#include <wx/msgdlg.h>
#include <wx/panel.h>
#include <wx/radiobox.h>
#include <wx/sizer.h>
#include <wx/statbox.h>
#include <wx/stattext.h>
#include <wx/textctrl.h>

#include <cmath>
#include <iomanip>
#include <sstream>

namespace Slic3r {
namespace D5X {
namespace hub {
namespace gui {

namespace {

wxString f(double v, int prec = 2)
{
    if (!std::isfinite(v))
        return "--";
    std::ostringstream ss;
    ss.setf(std::ios::fixed);
    ss << std::setprecision(prec) << v;
    return wxString::FromUTF8(ss.str());
}

wxString vec_text(const Vec3 &v, int prec = 2) { return f(v[0], prec) + " / " + f(v[1], prec) + " / " + f(v[2], prec); }

wxString point_label(const AnteachPoint &p)
{
    switch (p.kind) {
    case PointKind::dock: return wxString::Format("Dock T%d", p.tool);
    case PointKind::purge: return tr("Purge (waste)");
    case PointKind::wiper_start: return tr("Wiper start");
    case PointKind::wiper_end: return tr("Wiper end");
    case PointKind::calibration: return tr("Calibration point");
    case PointKind::station: return tr("Prime station") + ": " + wxString::FromUTF8(p.id);
    }
    return wxString::FromUTF8(p.id);
}

wxString twin_label(const TwinCheckInfo &t)
{
    if (!t.checked)
        return "--";
    wxString s = t.allowed ? (t.twin_ok ? tr("ok") : tr("ok (rule)")) : tr("blocked");
    if (!t.codes.empty()) {
        s += " [";
        for (size_t i = 0; i < t.codes.size(); ++i)
            s += (i ? "," : "") + wxString::FromUTF8(t.codes[i]);
        s += "]";
    }
    return s;
}

struct MotionBundle
{
    std::shared_ptr<MoonrakerClient> client;
    std::shared_ptr<TwinClient>      twin;
    SafeMotion                       motion;
    MotionBundle(std::shared_ptr<MoonrakerClient> c, std::shared_ptr<TwinClient> t, const MachineNominal &m, const SafetyLimits &l)
        : client(std::move(c)), twin(std::move(t)), motion(*client, *twin, m, l)
    {}
};

const char *STEP_NAMES[AnteachDialog::S_COUNT] = {"Safety and dry run",        "Homing",          "Head 0 deg, bed in park pose",
                                                  "Docks T0-T3 / T6-T9",               "Prime station: purge", "Prime station: silicone wiper",
                                                  "Tool offsets",              "Check all points", "Save"};

const char *STEP_TEXT[AnteachDialog::S_COUNT] = {
    "All moves run in dry run (no heating, no extrusion) at 20 mm/s at most (docking and jogging 5 mm/s). "
    "Every target and every 10 mm of the way are checked in the digital twin before anything is sent. "
    "Keep the emergency stop within reach.",
    "Home the printer at the printer (Mainsail or display) with the hand on the emergency stop. "
    "The assistant does not home by itself, it only checks.",
    "Park the bed (D5X_PARK_BED) and set the head to 0 deg at the printer (tilt mode off). The assistant only checks.",
    "Move the head straight along Y to the dock (bed in park pose), dock slowly, centre the nozzle tip on the mark with "
    "the jog buttons and take over the position. Retract before going to the next dock.",
    "Enter the coordinates of the purge position (waste chute) or take the placeholder, move there, correct with the "
    "jog buttons and take over the position.",
    "Teach start and end of the silicone wiper stroke (coordinates or anteach).",
    "Move to the reference mark, align the nozzle of the mounted tool and take it over for this tool. Change the tool "
    "at the printer and repeat for every tool. Offsets are relative to the reference tool T0.",
    "Checks every point (taught, else nominal) in the digital twin without moving.",
    "Save the points as d5x_anteach.json and send them to Klipper as SAVE_VARIABLE (read by the macros T0-T3 / T6-T9 "
    "and _PRIME_STATION).",
};

} // namespace

std::string AnteachDialog::default_file()
{
    return (boost::filesystem::path(Slic3r::data_dir()) / "d5x" / "d5x_anteach.json").string();
}

AnteachDialog::AnteachDialog(wxWindow *parent, std::shared_ptr<HubConnection> conn, int start_step)
    : wxDialog(parent, wxID_ANY, tr("Anteach assistant - INDX docks and prime station"), wxDefaultPosition, wxDefaultSize,
               wxDEFAULT_DIALOG_STYLE | wxRESIZE_BORDER)
    , m_conn(std::move(conn))
{
    auto m = MachineNominal::load((boost::filesystem::path(Slic3r::resources_dir()) / "d5x" / "machine" / "d5x_machine.json").string());
    m_machine = m.ok ? m.value : MachineNominal::builtin();
    m_file    = default_file();
    if (boost::filesystem::exists(m_file)) {
        auto d = AnteachData::load(m_file);
        m_data = d.ok ? d.value : AnteachData::defaults(m_machine);
    } else
        m_data = AnteachData::defaults(m_machine);
    m_data.safety = m_limits.to_json();

    build();
    if (!m.ok)
        log(tr("Machine description (I1) not readable, built-in values used") + ": " + wxString::FromUTF8(m.message));
    log(tr("Data file") + ": " + wxString::FromUTF8(m_file));
    m_timer.SetOwner(this);
    Bind(wxEVT_TIMER, [this](wxTimerEvent &) { refresh_live(); });
    m_timer.Start(500);
    Bind(wxEVT_CLOSE_WINDOW, [this](wxCloseEvent &e) {
        if (m_busy && e.CanVeto()) {
            log(tr("A move is running - please wait until it has finished."));
            e.Veto();
            return;
        }
        e.Skip();
    });
    SetSize(FromDIP(wxSize(1320, 820)));
    SetMinSize(FromDIP(wxSize(1000, 640)));
    GUI::wxGetApp().UpdateDlgDarkUI(this); // 1.1 (12-09): no white dialog in dark mode
    CentreOnParent();
    show_step(std::max(0, std::min(int(S_COUNT) - 1, start_step)));
}

AnteachDialog::~AnteachDialog()
{
    *m_alive = false;
    m_timer.Stop();
    if (m_worker.joinable())
        m_worker.join();
}

void AnteachDialog::build()
{
    auto *root = new wxBoxSizer(wxVERTICAL);
    auto *body = new wxBoxSizer(wxHORIZONTAL);

    // left: steps
    m_steps = new wxListBox(this, wxID_ANY, wxDefaultPosition, FromDIP(wxSize(250, -1)));
    for (int i = 0; i < S_COUNT; ++i)
        m_steps->Append(wxString::Format("%d  ", i + 1) + tr(STEP_NAMES[i]));
    m_steps->Bind(wxEVT_LISTBOX, [this](wxCommandEvent &e) { show_step(e.GetSelection()); });
    body->Add(m_steps, 0, wxEXPAND | wxALL, 8);

    // centre
    auto *mid = new wxBoxSizer(wxVERTICAL);
    m_title   = new wxStaticText(this, wxID_ANY, "");
    m_title->SetFont(m_title->GetFont().Bold().Larger());
    m_desc   = new wxStaticText(this, wxID_ANY, "");
    m_banner = new wxStaticText(this, wxID_ANY,
                                "  " + tr("Dry run: no heating, no extrusion - max. 20 mm/s - twin check before every move - emergency stop ready") + "  ");
    m_banner->SetBackgroundColour(wxColour(250, 236, 200));
    m_banner->SetForegroundColour(wxColour(110, 70, 0));
    m_checks = new wxStaticText(this, wxID_ANY, "");
    m_points = new wxListCtrl(this, wxID_ANY, wxDefaultPosition, FromDIP(wxSize(-1, 260)), wxLC_REPORT | wxLC_SINGLE_SEL);
    m_points->AppendColumn(tr("Point"), wxLIST_FORMAT_LEFT, FromDIP(110));
    m_points->AppendColumn(tr("Nominal X / Y / Z"), wxLIST_FORMAT_LEFT, FromDIP(200));
    m_points->AppendColumn(tr("Taught X / Y / Z"), wxLIST_FORMAT_LEFT, FromDIP(200));
    m_points->AppendColumn(wxString::FromUTF8("Δ mm"), wxLIST_FORMAT_LEFT, FromDIP(150));
    m_points->AppendColumn(tr("Twin"), wxLIST_FORMAT_LEFT, FromDIP(210));

    m_coord_row = new wxPanel(this);
    auto *cr    = new wxBoxSizer(wxHORIZONTAL);
    cr->Add(new wxStaticText(m_coord_row, wxID_ANY, tr("Coordinates X / Y / Z")), 0, wxALIGN_CENTER_VERTICAL | wxRIGHT, 8);
    for (auto &c : m_coord) {
        c = new wxTextCtrl(m_coord_row, wxID_ANY, "", wxDefaultPosition, FromDIP(wxSize(80, -1)));
        cr->Add(c, 0, wxRIGHT, 4);
    }
    auto *btn_nom = new wxButton(m_coord_row, wxID_ANY, tr("Set as nominal"));
    cr->Add(btn_nom, 0, wxLEFT, 6);
    m_coord_row->SetSizer(cr);
    btn_nom->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { do_set_nominal(); });

    m_log = new wxTextCtrl(this, wxID_ANY, "", wxDefaultPosition, FromDIP(wxSize(-1, 110)), wxTE_MULTILINE | wxTE_READONLY | wxTE_DONTWRAP);
    mid->Add(m_title, 0, wxBOTTOM, 4);
    mid->Add(m_desc, 0, wxEXPAND | wxBOTTOM, 6);
    mid->Add(m_banner, 0, wxEXPAND | wxBOTTOM, 6);
    mid->Add(m_checks, 0, wxEXPAND | wxBOTTOM, 6);
    mid->Add(m_points, 1, wxEXPAND | wxBOTTOM, 6);
    mid->Add(m_coord_row, 0, wxEXPAND | wxBOTTOM, 6);
    mid->Add(m_log, 0, wxEXPAND);
    body->Add(mid, 1, wxEXPAND | wxTOP | wxBOTTOM, 8);

    // right: jog and actions
    auto *right = new wxStaticBoxSizer(wxVERTICAL, this, tr("Move (dry run, twin-checked)"));
    wxWindow *rb = right->GetStaticBox();
    const wxString widths[] = {"0.1", "1", "10"};
    m_stepwidth = new wxRadioBox(rb, wxID_ANY, tr("Step width (mm)"), wxDefaultPosition, wxDefaultSize, 3, widths, 3, wxRA_SPECIFY_COLS);
    m_stepwidth->SetSelection(1);
    right->Add(m_stepwidth, 0, wxEXPAND | wxALL, 4);
    auto       *jog    = new wxGridSizer(3, 3, 4, 4);
    const char *lbl[6] = {"X-", "X+", "Y-", "Y+", "Z-", "Z+"};
    for (int i = 0; i < 6; ++i) {
        m_jog[i] = new wxButton(rb, wxID_ANY, lbl[i], wxDefaultPosition, FromDIP(wxSize(56, 34)));
        const int axis = i / 2, sign = (i % 2) ? 1 : -1;
        m_jog[i]->Bind(wxEVT_BUTTON, [this, axis, sign](wxCommandEvent &) { do_jog(axis, sign); });
    }
    // layout:   .  Y+  Z+ /  X-  .  X+ /  .  Y-  Z-
    jog->AddSpacer(1);
    jog->Add(m_jog[3]);
    jog->Add(m_jog[5]);
    jog->Add(m_jog[0]);
    jog->AddSpacer(1);
    jog->Add(m_jog[1]);
    jog->AddSpacer(1);
    jog->Add(m_jog[2]);
    jog->Add(m_jog[4]);
    right->Add(jog, 0, wxALIGN_CENTER | wxALL, 6);
    m_pos = new wxStaticText(rb, wxID_ANY, "");
    m_pos->SetFont(wxFont(wxFontInfo(9).Family(wxFONTFAMILY_TELETYPE)));
    right->Add(m_pos, 0, wxEXPAND | wxALL, 4);
    m_btn_approach   = new wxButton(rb, wxID_ANY, tr("Move to approach point"));
    m_btn_seat       = new wxButton(rb, wxID_ANY, tr("Dock / lower slowly"));
    m_btn_retract    = new wxButton(rb, wxID_ANY, tr("Retract"));
    m_btn_teach      = new wxButton(rb, wxID_ANY, tr("Take over position"));
    m_btn_teach_tool = new wxButton(rb, wxID_ANY, tr("Take over for mounted tool"));
    m_btn_dry        = new wxButton(rb, wxID_ANY, tr("Switch dry run on"));
    m_btn_check      = new wxButton(rb, wxID_ANY, tr("Check all points"));
    m_btn_save       = new wxButton(rb, wxID_ANY, tr("Save (JSON)"));
    m_btn_export     = new wxButton(rb, wxID_ANY, tr("Export..."));
    m_btn_send       = new wxButton(rb, wxID_ANY, tr("Send to printer (SAVE_VARIABLE)"));
    for (wxButton *b : {m_btn_approach, m_btn_seat, m_btn_retract, m_btn_teach, m_btn_teach_tool, m_btn_dry, m_btn_check, m_btn_save,
                        m_btn_export, m_btn_send})
        right->Add(b, 0, wxEXPAND | wxALL, 3);
    m_btn_teach->SetFont(m_btn_teach->GetFont().Bold());
    m_progress = new wxGauge(rb, wxID_ANY, 100, wxDefaultPosition, FromDIP(wxSize(-1, 8)));
    right->Add(m_progress, 0, wxEXPAND | wxALL, 4);
    body->Add(right, 0, wxEXPAND | wxALL, 8);
    root->Add(body, 1, wxEXPAND);

    m_btn_approach->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { do_move(SafeMotion::Goal::approach); });
    m_btn_seat->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { do_move(SafeMotion::Goal::seat); });
    m_btn_retract->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { do_move(SafeMotion::Goal::retract); });
    m_btn_teach->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { do_teach(false); });
    m_btn_teach_tool->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { do_teach(true); });
    m_btn_dry->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { do_dry_run(); });
    m_btn_check->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { do_check_all(); });
    m_btn_save->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { do_save(false); });
    m_btn_export->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { do_save(true); });
    m_btn_send->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { do_send_vars(); });

    // bottom
    auto *bottom = new wxBoxSizer(wxHORIZONTAL);
    bottom->Add(new wxStaticText(this, wxID_ANY, tr("Values go to d5x_anteach.json and to Klipper (SAVE_VARIABLE); I1 is not changed.")), 1,
                wxALIGN_CENTER_VERTICAL);
    auto *btn_close = new wxButton(this, wxID_ANY, tr("Close"));
    m_btn_back      = new wxButton(this, wxID_ANY, tr("< Back"));
    m_btn_next      = new wxButton(this, wxID_ANY, tr("Next >"));
    bottom->Add(btn_close, 0, wxRIGHT, 12);
    bottom->Add(m_btn_back, 0, wxRIGHT, 6);
    bottom->Add(m_btn_next, 0);
    root->Add(bottom, 0, wxEXPAND | wxALL, 8);
    btn_close->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { Close(); });
    m_btn_back->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { show_step(m_step - 1); });
    m_btn_next->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { show_step(m_step + 1); });
    m_points->Bind(wxEVT_LIST_ITEM_SELECTED, [this](wxListEvent &) {
        const std::string id = selected_point();
        if (const AnteachPoint *p = m_data.find(id))
            for (int i = 0; i < 3; ++i)
                m_coord[i]->ChangeValue(f(p->target()[size_t(i)], 2));
    });
    SetSizer(root);
}

void AnteachDialog::log(const wxString &line)
{
    m_log->AppendText(line + "\n");
    m_conn->add_log(std::string("anteach: ") + line.ToUTF8().data());
}

std::vector<std::string> AnteachDialog::step_points(int step) const
{
    switch (step) {
    case S_DOCKS: return {"dock_t0", "dock_t1", "dock_t2", "dock_t3", "dock_t6", "dock_t7", "dock_t8", "dock_t9"};
    case S_PURGE: return {"prime_in", "purge", "bin_check"};
    case S_WIPER: return {"wiper_start", "wiper_end", "brush_start", "brush_end"};
    case S_OFFSETS: return {"cal_ref"};
    case S_CHECK:
    case S_SAVE: {
        std::vector<std::string> all;
        for (const auto &p : m_data.points)
            all.push_back(p.id);
        return all;
    }
    default: return {};
    }
}

std::string AnteachDialog::selected_point() const
{
    const auto ids = step_points(m_step);
    if (ids.empty())
        return {};
    long sel = m_points->GetNextItem(-1, wxLIST_NEXT_ALL, wxLIST_STATE_SELECTED);
    if (sel < 0 || sel >= long(ids.size()))
        sel = 0; // tool rows in the offset step belong to the calibration point
    return ids[size_t(sel)];
}

void AnteachDialog::show_step(int step)
{
    if (step < 0 || step >= S_COUNT)
        return;
    m_step = step;
    m_steps->SetSelection(step);
    m_title->SetLabel(wxString::Format("%d. ", step + 1) + tr(STEP_NAMES[step]));
    m_desc->SetLabel(tr(STEP_TEXT[step]));
    m_desc->Wrap(FromDIP(760));
    const bool motion = step >= S_DOCKS && step <= S_OFFSETS;
    for (auto *b : m_jog)
        b->Show(motion);
    m_stepwidth->Show(motion);
    m_btn_approach->Show(motion);
    m_btn_seat->Show(motion);
    m_btn_retract->Show(motion);
    m_btn_teach->Show(motion);
    m_btn_teach_tool->Show(step == S_OFFSETS);
    m_btn_dry->Show(step == S_SAFETY);
    m_btn_check->Show(step == S_CHECK);
    m_btn_save->Show(step == S_SAVE);
    m_btn_export->Show(step == S_SAVE);
    m_btn_send->Show(step == S_SAVE);
    m_coord_row->Show(step == S_PURGE || step == S_WIPER || step == S_OFFSETS);
    m_points->Show(step >= S_DOCKS);
    m_checks->Show(step <= S_PARK || step == S_SAVE);
    m_btn_seat->SetLabel(step == S_DOCKS ? tr("Dock slowly") : tr("Lower slowly"));
    m_btn_back->Enable(step > 0);
    fill_points();
    refresh_live();
    Layout();
}

void AnteachDialog::select_tool(int tool)
{
    if (!is_nozzle_dock(tool))
        return;
    show_step(S_DOCKS);
    const long row = std::find(nozzle_docks.begin(), nozzle_docks.end(), tool) - nozzle_docks.begin();
    if (row < m_points->GetItemCount()) {
        m_points->SetItemState(row, wxLIST_STATE_SELECTED, wxLIST_STATE_SELECTED);
        m_points->EnsureVisible(row);
    }
}

void AnteachDialog::fill_points()
{
    m_points->DeleteAllItems();
    long row = 0;
    for (const auto &id : step_points(m_step)) {
        const AnteachPoint *p = m_data.find(id);
        if (p == nullptr)
            continue;
        m_points->InsertItem(row, point_label(*p));
        m_points->SetItem(row, 1, vec_text(p->nominal) + (p->nominal_assumed ? " *" : ""));
        m_points->SetItem(row, 2, p->taught ? vec_text(p->position) : tr("not taught"));
        m_points->SetItem(row, 3, p->taught ? vec_text(p->deviation()) : "");
        m_points->SetItem(row, 4, twin_label(p->twin));
        ++row;
    }
    if (m_step == S_OFFSETS) {
        for (int t : nozzle_docks) {
            const ToolOffset &o = m_data.tool_offsets[size_t(t)];
            m_points->InsertItem(row, wxString::Format("T%d", t) + (t == m_data.reference_tool ? " (" + tr("reference") + ")" : wxString()));
            m_points->SetItem(row, 1, "");
            m_points->SetItem(row, 2, o.measured ? vec_text(o.position) : tr("not measured"));
            const auto off = m_data.tool_offset(t);
            m_points->SetItem(row, 3, off ? tr("offset") + " " + vec_text(*off, 3) : wxString());
            ++row;
        }
    }
    if (row > 0) {
        long sel = 0;
        if (m_step == S_DOCKS) { // preselect the dock the head is at
            const PrinterStatus &st = m_conn->snapshot().status;
            if (st.position.size() >= 3) {
                const int t = dock_zone_of({st.pos(0), st.pos(1), st.pos(2)}, m_machine, m_limits);
                if (t >= 0)
                    sel = t;
            }
        }
        m_points->SetItemState(sel, wxLIST_STATE_SELECTED, wxLIST_STATE_SELECTED);
        m_points->EnsureVisible(sel);
    }
}

bool AnteachDialog::step_ready(int step, wxString *why) const
{
    const HubSnapshot    s  = m_conn->snapshot();
    const PrinterStatus &st = s.status;
    auto                 no = [why](const wxString &w) {
        if (why)
            *why = w;
        return false;
    };
    switch (step) {
    case S_SAFETY:
        if (s.link != LinkState::connected)
            return no(tr("printer not connected"));
        if (!st.klippy_ready())
            return no(tr("Klipper not ready"));
        if (st.is_printing())
            return no(tr("a print is running"));
        if (!st.has_d5x || !st.dry_run)
            return no(tr("dry run is off"));
        if (st.max_heater_target() > 0)
            return no(tr("a heater is on"));
        if (!s.twin_ok)
            return no(tr("twin service offline"));
        return true;
    case S_HOME: return (st.homed_xyz() || st.d5x_homed) ? true : no(tr("not homed"));
    case S_PARK: {
        const bool park = !st.tilt_mode && std::abs(st.pos(4)) <= 0.05 && std::abs(st.pos(5)) <= 0.05 && std::abs(st.pos(6)) <= 0.05;
        return park ? true : no(tr("bed or head not at 0 deg"));
    }
    default: return true;
    }
}

void AnteachDialog::refresh_live()
{
    const HubSnapshot    s  = m_conn->snapshot();
    const PrinterStatus &st = s.status;
    const bool           connected = s.link == LinkState::connected;
    wxString             pos;
    pos << "X " << f(st.pos(0)) << "\nY " << f(st.pos(1)) << "\nZ " << f(st.pos(2)) << "\n"
        << tr("Tool") << " " << (st.tool >= 0 ? wxString::Format("T%d", st.tool) : wxString("--")) << "\n"
        << tr("Dry run") << " " << (st.dry_run ? tr("on") : tr("off"));
    if (const AnteachPoint *p = m_data.find(selected_point()); p != nullptr && st.position.size() >= 3) {
        const Vec3 d = Vec3{st.pos(0), st.pos(1), st.pos(2)} - p->target();
        pos << "\n" << wxString::FromUTF8("Δ ") << vec_text(d);
    }
    m_pos->SetLabel(pos);

    if (m_step <= S_PARK) {
        auto     ok = [](bool b) { return wxString::FromUTF8(b ? "✓ " : "✗ "); };
        wxString c;
        c << ok(connected) << tr("Printer connected") << "  (" << wxString::FromUTF8(s.address) << ")\n";
        c << ok(st.klippy_ready()) << tr("Klipper ready") << "\n";
        c << ok(!st.is_printing()) << tr("No print running") << "\n";
        c << ok(st.has_d5x && st.dry_run) << tr("Dry run on (D5X_DRY_RUN)") << "\n";
        c << ok(st.max_heater_target() <= 0) << tr("All heaters off") << "\n";
        c << ok(s.twin_ok) << tr("Twin service online") << "  (" << wxString::FromUTF8(s.twin_url) << ")\n";
        c << ok(st.homed_xyz() || st.d5x_homed) << tr("Homed") << "\n";
        c << ok(!st.tilt_mode && std::abs(st.pos(4)) <= 0.05 && std::abs(st.pos(5)) <= 0.05 && std::abs(st.pos(6)) <= 0.05)
          << tr("Bed in park pose, head 0 deg, tilt mode off");
        m_checks->SetLabel(c);
    } else if (m_step == S_SAVE) {
        m_checks->SetLabel(tr("File") + ": " + wxString::FromUTF8(m_file) + "\n" + tr("Taught points") + ": " +
                           wxString::Format("%d / %d", int(m_data.taught_count()), int(m_data.points.size())) + "   " +
                           tr("Klipper variables") + ": " + wxString::Format("%d", int(m_data.save_variables().size())));
    }
    wxString why;
    const bool ready = step_ready(m_step, &why);
    m_btn_next->Enable(m_step + 1 < S_COUNT && ready && !m_busy);
    m_btn_next->SetToolTip(ready ? wxString() : why);
    const bool can_move = connected && !m_busy;
    for (auto *b : m_jog)
        b->Enable(can_move);
    for (wxButton *b : {m_btn_approach, m_btn_seat, m_btn_retract, m_btn_teach, m_btn_teach_tool, m_btn_dry, m_btn_send})
        b->Enable(can_move);
    m_btn_check->Enable(!m_busy && s.twin_ok);
    if (m_total > 0)
        m_progress->SetValue(std::min(100, 100 * m_done / std::max(1, m_total.load())));
    else
        m_progress->SetValue(0);
}

std::shared_ptr<SafeMotion> AnteachDialog::make_motion() const
{
    auto c = m_conn->client();
    auto t = m_conn->twin();
    if (!c || !t)
        return nullptr;
    auto b = std::make_shared<MotionBundle>(c, t, m_machine, m_limits);
    return std::shared_ptr<SafeMotion>(b, &b->motion);
}

void AnteachDialog::start_work(const wxString &what, std::function<void()> work, std::function<void()> done)
{
    if (m_busy.exchange(true)) {
        log(tr("Please wait, an action is still running."));
        return;
    }
    if (m_worker.joinable())
        m_worker.join();
    m_done  = 0;
    m_total = 0;
    log(what + " ...");
    std::weak_ptr<bool> alive = m_alive;
    m_worker                  = std::thread([this, work, done, alive]() {
        try {
            work();
        } catch (const std::exception &e) {
            const std::string msg = e.what();
            CallAfter([this, msg, alive]() {
                if (auto a = alive.lock(); a && *a)
                    log("error: " + wxString::FromUTF8(msg));
            });
        }
        CallAfter([this, done, alive]() {
            auto a = alive.lock();
            if (!a || !*a)
                return;
            m_busy = false;
            done();
            refresh_live();
        });
    });
}

void AnteachDialog::report(const wxString &what, const SafeMotion::Report &r)
{
    int counts[5] = {0, 0, 0, 0, 0};
    for (const auto &c : r.samples)
        ++counts[int(c.cls)];
    if (r.sent)
        log(what + ": " + tr("sent") + wxString::Format(" (%d %s: %d ok, %d %s, %d %s)", int(r.samples.size()), tr("twin checks"), counts[0],
                                                       counts[1], tr("outside the print volume"), counts[2], tr("dock contact")));
    else if (r.allowed)
        log(what + ": " + tr("nothing to do (already there)"));
    else {
        log(what + ": " + tr("REFUSED, nothing was sent"));
        for (const auto &p : r.problems)
            log("   " + wxString::FromUTF8(p));
    }
}

void AnteachDialog::do_move(SafeMotion::Goal goal)
{
    const std::string id = selected_point();
    const AnteachPoint *pp = m_data.find(id);
    auto motion = make_motion();
    if (pp == nullptr || !motion) {
        log(tr("Select a point and connect the printer first."));
        return;
    }
    const AnteachPoint p    = *pp;
    const char        *gname = goal == SafeMotion::Goal::approach ? "approach" : goal == SafeMotion::Goal::seat ? "seat" : "retract";
    const wxString     what  = point_label(p) + ": " + tr(gname);
    auto               rep   = std::make_shared<SafeMotion::Report>();
    start_work(
        what, [this, motion, p, goal, rep]() { *rep = motion->move_to_point(p, goal, true, [this](int d, int t) { m_done = d; m_total = t; }); },
        [this, what, rep]() { report(what, *rep); });
}

void AnteachDialog::do_jog(int axis, int sign)
{
    auto motion = make_motion();
    if (!motion)
        return;
    const double step[3] = {0.1, 1.0, 10.0};
    Vec3         d{0, 0, 0};
    d[size_t(axis)]      = sign * step[std::max(0, std::min(2, m_stepwidth->GetSelection()))];
    const wxString what  = wxString::Format("%s %c%s mm", tr("jog"), "XYZ"[axis], (sign > 0 ? "+" : "-") + f(std::abs(d[size_t(axis)]), 1));
    auto           rep   = std::make_shared<SafeMotion::Report>();
    start_work(
        what, [this, motion, d, rep]() { *rep = motion->jog(d, true, [this](int dd, int t) { m_done = dd; m_total = t; }); },
        [this, what, rep]() { report(what, *rep); });
}

void AnteachDialog::do_teach(bool tool_offset)
{
    auto motion = make_motion();
    if (!motion) {
        log(tr("Printer not connected."));
        return;
    }
    const std::string id = tool_offset ? std::string("cal_ref") : selected_point();
    if (m_data.find(id) == nullptr)
        return;
    auto st = std::make_shared<Result<PrinterStatus>>();
    start_work(tr("read position"), [motion, st]() { *st = motion->fresh_status(); }, [this, motion, st, id, tool_offset]() {
        if (!st->ok || st->value.position.size() < 3) {
            log(tr("Position could not be read") + ": " + wxString::FromUTF8(st->message));
            return;
        }
        const Vec3 pos{st->value.pos(0), st->value.pos(1), st->value.pos(2)};
        const int  tool = st->value.tool;
        if (!is_nozzle_dock(tool)) {
            log(tr("No tool reported by the printer."));
            return;
        }
        if (tool_offset) {
            m_data.teach_tool(tool, pos, now_iso8601());
            log(wxString::Format("T%d ", tool) + tr("taken over at the calibration point") + ": " + vec_text(pos));
            autosave();
            fill_points();
            return;
        }
        const AnteachPoint *p   = m_data.find(id);
        const double        dev = norm(pos - p->nominal);
        if (dev > m_limits.max_teach_deviation &&
            wxMessageBox(wxString::Format(tr("The position is %.1f mm away from the nominal value. Take it over anyway?"), dev), tr("Anteach assistant"),
                         wxYES_NO | wxNO_DEFAULT | wxICON_WARNING, this) != wxYES)
            return;
        m_data.teach(id, pos, tool, now_iso8601());
        log(point_label(*p) + ": " + tr("taken over") + " " + vec_text(pos));
        autosave();
        fill_points();
        // twin check of the taught point (no motion)
        auto      chk       = std::make_shared<SampleCheck>();
        const int twin_tool = p->kind == PointKind::dock ? p->tool : tool;
        start_work(tr("twin check"), [motion, chk, pos, twin_tool]() { *chk = motion->check_point(pos, twin_tool); }, [this, chk, id]() {
            if (AnteachPoint *q = m_data.find(id)) {
                q->twin.checked      = true;
                q->twin.allowed      = sample_allowed(chk->cls);
                q->twin.twin_ok      = chk->cls == SampleClass::ok;
                q->twin.codes        = chk->codes;
                q->twin.min_distance = chk->min_distance;
                q->twin.at           = now_iso8601();
                log(point_label(*q) + ": " + tr("twin") + " " + twin_label(q->twin) + " " + wxString::FromUTF8(chk->detail));
            }
            autosave();
            fill_points();
        });
    });
}

void AnteachDialog::do_check_all()
{
    auto c = m_conn->client();
    auto t = m_conn->twin();
    if (!t)
        return;
    // only the twin is needed; a placeholder client is fine
    if (!c)
        c = std::make_shared<MoonrakerClient>(make_default_http(), Endpoint{});
    auto       bundle  = std::make_shared<MotionBundle>(c, t, m_machine, m_limits);
    const int  tool    = m_conn->snapshot().status.tool;
    struct Item { std::string id; Vec3 p; int tool; };
    std::vector<Item> items;
    for (const auto &p : m_data.points)
        items.push_back({p.id, p.target(), p.kind == PointKind::dock ? p.tool : (tool >= 0 ? tool : 3)});
    auto results = std::make_shared<std::vector<SampleCheck>>();
    start_work(tr("Check all points"), [this, bundle, items, results]() {
        m_total = int(items.size());
        for (const auto &it : items) {
            results->push_back(bundle->motion.check_point(it.p, it.tool));
            ++m_done;
        }
    }, [this, items, results]() {
        int blocked = 0;
        for (size_t i = 0; i < items.size() && i < results->size(); ++i) {
            AnteachPoint *q = m_data.find(items[i].id);
            const auto   &r = (*results)[i];
            if (q == nullptr)
                continue;
            q->twin.checked      = true;
            q->twin.allowed      = sample_allowed(r.cls);
            q->twin.twin_ok      = r.cls == SampleClass::ok;
            q->twin.codes        = r.codes;
            q->twin.min_distance = r.min_distance;
            q->twin.at           = now_iso8601();
            blocked += q->twin.allowed ? 0 : 1;
        }
        log(wxString::Format("%s: %d / %d %s", tr("Check all points"), int(items.size()) - blocked, int(items.size()), tr("allowed")));
        autosave();
        fill_points();
    });
}

void AnteachDialog::autosave()
{
    m_data.safety = m_limits.to_json();
    if (m_data.printer.empty())
        m_data.printer = m_conn->snapshot().address;
    auto r = m_data.save(m_file);
    if (!r.ok)
        log(tr("Saving failed") + ": " + wxString::FromUTF8(r.message));
}

void AnteachDialog::do_save(bool export_copy)
{
    if (!export_copy) {
        autosave();
        log(tr("Saved") + ": " + wxString::FromUTF8(m_file));
        return;
    }
    wxFileDialog dlg(this, tr("Export..."), "", "d5x_anteach.json", "JSON (*.json)|*.json", wxFD_SAVE | wxFD_OVERWRITE_PROMPT);
    if (dlg.ShowModal() != wxID_OK)
        return;
    auto r = m_data.save(dlg.GetPath().ToUTF8().data());
    log(r.ok ? tr("Exported") + ": " + dlg.GetPath() : tr("Saving failed") + ": " + wxString::FromUTF8(r.message));
}

void AnteachDialog::do_send_vars()
{
    const auto vars = m_data.save_variables();
    if (vars.empty()) {
        log(tr("Nothing taught yet."));
        return;
    }
    if (wxMessageBox(wxString::Format(tr("Send %d values to Klipper (SAVE_VARIABLE)? They replace the placeholders of the macros."), int(vars.size())),
                     tr("Anteach assistant"), wxYES_NO | wxICON_QUESTION, this) != wxYES)
        return;
    auto motion = make_motion();
    if (!motion)
        return;
    const AnteachData data = m_data;
    auto              res  = std::make_shared<Result<Empty>>();
    start_work(tr("Send to printer (SAVE_VARIABLE)"), [motion, data, res]() { *res = motion->send_save_variables(data); }, [this, res]() {
        log(res->ok ? tr("Klipper variables saved") : tr("REFUSED, nothing was sent") + ": " + wxString::FromUTF8(res->message));
    });
}

void AnteachDialog::do_set_nominal()
{
    const std::string id = selected_point();
    Vec3              v{0, 0, 0};
    for (int i = 0; i < 3; ++i) {
        double d = 0;
        if (!m_coord[i]->GetValue().ToCDouble(&d)) {
            log(tr("Please enter numbers (decimal point)."));
            return;
        }
        v[size_t(i)] = d;
    }
    if (!m_data.set_nominal(id, v, "typed in (anteach assistant)"))
        return;
    log(point_label(*m_data.find(id)) + ": " + tr("nominal set to") + " " + vec_text(v) + " - " + tr("check it in the twin by moving there"));
    autosave();
    fill_points();
}

void AnteachDialog::do_dry_run()
{
    auto motion = make_motion();
    if (!motion)
        return;
    auto res = std::make_shared<Result<Empty>>();
    start_work(tr("Switch dry run on"), [motion, res]() { *res = motion->enable_dry_run(); }, [this, res]() {
        log(res->ok ? tr("Dry run is on") : tr("Dry run could not be switched on") + ": " + wxString::FromUTF8(res->message));
    });
}

} // namespace gui
} // namespace hub
} // namespace D5X
} // namespace Slic3r
