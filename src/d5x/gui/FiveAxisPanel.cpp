// D5XSlicer (D5X-TC) - "5 Axes" tab (AP7): overhang analysis, tilt proposal, orientation, verdict, preview.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "FiveAxisPanel.hpp"

#include "d5x/theme/gui/RestartHint.hpp"

#include "libslic3r/Model.hpp"
#include "libslic3r/Utils.hpp"
#include "slic3r/GUI/GUI_App.hpp"
#include "slic3r/GUI/I18N.hpp"
#include "slic3r/GUI/MainFrame.hpp"
#include "slic3r/GUI/PartPlate.hpp"
#include "slic3r/GUI/Plater.hpp"
#include "slic3r/GUI/Widgets/TabCtrl.hpp"

#include <wx/button.h>
#include <wx/checkbox.h>
#include <wx/choice.h>
#include <wx/dataview.h>
#include <wx/dcbuffer.h>
#include <wx/filedlg.h>
#include <wx/simplebook.h>
#include <wx/sizer.h>
#include <wx/slider.h>
#include <wx/spinctrl.h>
#include <wx/stattext.h>
#include <wx/textctrl.h>

#include <boost/filesystem/path.hpp>

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <fstream>

namespace Slic3r {
namespace D5X {

namespace FA = FiveAxis;
using GUI::wxGetApp;

namespace {
wxColour level_colour(FA::Level l)
{
    switch (l) {
    case FA::Level::Green: return wxColour(46, 125, 50);
    case FA::Level::Yellow: return wxColour(240, 160, 0);
    default: return wxColour(198, 40, 40);
    }
}

wxString level_text(FA::Level l)
{
    switch (l) {
    case FA::Level::Green: return _L("feasible");
    case FA::Level::Yellow: return _L("feasible with remarks");
    default: return _L("not feasible - falls back to 0 deg with supports");
    }
}

wxString num(double v, int prec = 1) { return wxString::Format("%.*f", prec, v); }

} // namespace

// ---------------------------------------------------------------- schematic animation (side view)
// Side view in the vertical plane of the bed tilt: bed, part (silhouette, rotated with the bed),
// nozzle and head body along the tool axis; red when the twin reported a problem at this check layer.
class FiveAxisPreview : public wxPanel
{
public:
    explicit FiveAxisPreview(wxWindow *parent) : wxPanel(parent, wxID_ANY, wxDefaultPosition, wxSize(-1, 260))
    {
        SetBackgroundStyle(wxBG_STYLE_PAINT);
        Bind(wxEVT_PAINT, &FiveAxisPreview::on_paint, this);
        Bind(wxEVT_SIZE, [this](wxSizeEvent &e) {
            Refresh();
            e.Skip();
        });
    }
    void set_data(const FA::Mesh *mesh, const FA::TiltPlan *plan, const FA::PlanVerdict *v)
    {
        m_mesh    = mesh;
        m_plan    = plan;
        m_verdict = v;
        m_frame   = 0;
        Refresh();
    }
    void set_frame(int f)
    {
        m_frame = f;
        Refresh();
    }

private:
    void on_paint(wxPaintEvent &)
    {
        wxAutoBufferedPaintDC dc(this);
        dc.SetBackground(wxBrush(GetBackgroundColour()));
        dc.Clear();
        const wxSize sz = GetClientSize();
        if (!m_mesh || !m_plan || !m_verdict || m_verdict->keyframes.empty() || m_mesh->empty()) {
            dc.DrawText(_L("Run the analysis to see bed and head per check layer."), 10, 10);
            return;
        }
        const auto &kf  = m_verdict->keyframes[std::clamp(m_frame, 0, int(m_verdict->keyframes.size()) - 1)];
        const auto &seg = m_plan->segments[std::clamp(kf.segment, 0, int(m_plan->segments.size()) - 1)];
        const FA::Mat3d Rb  = FA::rot_tilt(seg.pose.bed_azimuth, seg.pose.bed_tilt);
        const double    az  = FA::deg2rad(seg.pose.bed_tilt > 1e-6 ? seg.pose.bed_azimuth : seg.pose.q);
        const FA::Vec3d hor(std::cos(az), std::sin(az), 0.0);
        auto proj = [&](const FA::Vec3d &p_bed) {
            FA::Vec3d w = Rb * p_bed;
            return Eigen::Vector2d(hor.dot(w), w.z());
        };
        // part silhouette (vertices below the current layer darker = already printed)
        std::vector<Eigen::Vector2d> all;
        const size_t step = std::max<size_t>(1, m_mesh->vertices.size() / 20000);
        const FA::Vec3d d = seg.pose.build_dir;
        for (size_t i = 0; i < m_mesh->vertices.size(); i += step) {
            all.push_back(proj(m_mesh->vertices[i]));
        }
        // view box: bed plate +-(part extent + margin), head length 90 mm
        double xmin = 1e300, xmax = -1e300, ymin = 1e300, ymax = -1e300;
        for (const auto &p : all) {
            xmin = std::min(xmin, p.x());
            xmax = std::max(xmax, p.x());
            ymin = std::min(ymin, p.y());
            ymax = std::max(ymax, p.y());
        }
        const double span = std::max({xmax - xmin, ymax - ymin, 40.0});
        xmin -= 0.6 * span;
        xmax += 0.6 * span;
        ymin -= 0.3 * span;
        ymax += 0.9 * span;
        const int    top = 3 * (GetTextExtent("Ag").GetHeight() + 2) + 6; // room for the text lines
        const double s   = std::min((sz.x - 20) / (xmax - xmin), (sz.y - top - 30) / (ymax - ymin));
        auto         px  = [&](const Eigen::Vector2d &p) {
            return wxPoint(int(10 + (p.x() - xmin) * s), int(sz.y - 30 - (p.y() - ymin) * s));
        };
        // bed plate (radius from the part extent, the real plate is 440 mm)
        const double r_bed = std::max(60.0, 0.6 * span);
        dc.SetPen(wxPen(wxColour(120, 120, 120), 3));
        dc.DrawLine(px(proj(-r_bed * FA::Vec3d(std::cos(az), std::sin(az), 0))), px(proj(r_bed * FA::Vec3d(std::cos(az), std::sin(az), 0))));
        // part
        // projected triangles: exact silhouette (also for concave parts); printed = below the current layer plane
        const double cut   = d.dot(kf.tcp_bed);
        const size_t fstep = std::max<size_t>(1, m_mesh->faces.size() / 30000);
        const wxColour c_new(236, 236, 236), c_done(150, 170, 190);
        for (int pass = 0; pass < 2; ++pass) {
            const wxColour &c = pass == 0 ? c_new : c_done;
            dc.SetPen(wxPen(c));
            dc.SetBrush(wxBrush(c));
            for (size_t f = 0; f < m_mesh->faces.size(); f += fstep) {
                const auto &t    = m_mesh->faces[f];
                const bool  done = std::max({d.dot(m_mesh->vertices[t[0]]), d.dot(m_mesh->vertices[t[1]]), d.dot(m_mesh->vertices[t[2]])}) <= cut + 1e-6;
                if (done != (pass == 1))
                    continue;
                wxPoint w[3] = {px(proj(m_mesh->vertices[t[0]])), px(proj(m_mesh->vertices[t[1]])), px(proj(m_mesh->vertices[t[2]]))};
                dc.DrawPolygon(3, w);
            }
        }
        // nozzle + head body along the tool axis
        const Eigen::Vector2d tip  = proj(kf.tcp_bed);
        const FA::Vec3d       axw  = Rb * d;
        const Eigen::Vector2d ax2  = Eigen::Vector2d(hor.dot(axw), axw.z()).normalized();
        const Eigen::Vector2d nrm2(-ax2.y(), ax2.x());
        const wxColour        col = !kf.checked ? wxColour(130, 130, 130) : (kf.ok ? wxColour(46, 125, 50) : wxColour(198, 40, 40));
        std::vector<wxPoint>  body = {px(tip + 8 * ax2 + 25 * nrm2), px(tip + 8 * ax2 - 25 * nrm2), px(tip + 90 * ax2 - 25 * nrm2),
                                      px(tip + 90 * ax2 + 25 * nrm2)};
        dc.SetPen(wxPen(col, 2));
        dc.SetBrush(*wxTRANSPARENT_BRUSH); // outline only: the printed part stays visible
        dc.DrawPolygon(int(body.size()), body.data());
        dc.SetPen(wxPen(col, 3));
        dc.DrawLine(px(tip), px(tip + 8 * ax2));
        // text
        dc.SetTextForeground(*wxBLACK);
        wxString t = wxString::Format(_L("Check layer %d/%d, segment %d, z = %.1f mm"), m_frame + 1, int(m_verdict->keyframes.size()),
                                      kf.segment, kf.z);
        const int lh = dc.GetTextExtent("Ag").GetHeight() + 2;
        dc.DrawText(t, 10, 6);
        wxString p = wxString::Format("A %.1f  B %.1f  P %.1f  Q %.1f", kf.a, kf.b, kf.p, kf.q);
        if (kf.twin_state)
            p += wxString::Format(_L("   (twin: head %.1f deg, bed yaw %.2f deg)"), kf.twin_head_tilt, kf.twin_yaw);
        dc.DrawText(p, 10, 6 + lh);
        if (!kf.codes.empty()) {
            wxString c;
            for (const auto &x : kf.codes)
                c += (c.empty() ? "" : ", ") + wxString::FromUTF8(x);
            dc.SetTextForeground(wxColour(198, 40, 40));
            dc.DrawText(c, 10, sz.y - lh - 4);
        } else if (!kf.checked) {
            dc.SetTextForeground(wxColour(110, 110, 110));
            dc.DrawText(_L("not checked by the digital twin"), 10, sz.y - lh - 4);
        }
    }

    const FA::Mesh        *m_mesh    = nullptr;
    const FA::TiltPlan    *m_plan    = nullptr;
    const FA::PlanVerdict *m_verdict = nullptr;
    int                    m_frame   = 0;
};

// ---------------------------------------------------------------- panel
FiveAxisPanel::FiveAxisPanel(wxWindow *parent)
    : wxPanel(parent, wxID_ANY), m_timer(this, wxID_HIGHEST + 701), m_autotest(this, wxID_HIGHEST + 702), m_alive(std::make_shared<std::atomic<bool>>(true))
{
    const std::string i1 = resources_dir() + "/d5x/machine/d5x_machine.json";
    std::string       err;
    if (!FA::MachineLimits::load_i1(i1, m_limits, err))
        m_limits.source = "built-in defaults (" + err + ")";
    build_ui();
    Bind(wxEVT_SHOW, [this](wxShowEvent &e) {
        if (e.IsShown())
            refresh_objects();
        e.Skip();
    });
    Bind(wxEVT_TIMER, [this](wxTimerEvent &) {
        if (!m_have_result || m_analysis.verdict.keyframes.empty())
            return;
        int f = (m_frame->GetValue() + 1) % int(m_analysis.verdict.keyframes.size());
        m_frame->SetValue(f);
        m_preview->set_frame(f);
    }, m_timer.GetId());
    // Automated GUI smoke test (screenshots, no effect unless set): D5X_FIVEAXIS_AUTOTEST=<part.stl> loads the
    // part a few seconds after start, opens this tab and runs the analysis (twin URL from the settings).
    if (const char *p = std::getenv("D5X_FIVEAXIS_AUTOTEST"); p != nullptr && *p != 0) {
        const std::string path = p;
        Bind(wxEVT_TIMER, [this, path](wxTimerEvent &) {
            auto *plater = wxGetApp().plater();
            if (!plater || !wxGetApp().mainframe)
                return;
            plater->load_files(std::vector<boost::filesystem::path>{boost::filesystem::path(path)});
            wxGetApp().mainframe->select_tab(wxString(TAB_ID_FIVE_AXIS));
            refresh_objects();
            if (m_object->GetCount() > 0)
                m_object->SetSelection(int(m_object->GetCount()) - 1);
            start_analysis(false, FA::OrientMode::Normal);
        }, m_autotest.GetId());
        m_autotest.StartOnce(6000);
    }
}

FiveAxisPanel::~FiveAxisPanel()
{
    *m_alive = false;
    m_timer.Stop();
    if (m_worker.joinable())
        m_worker.join();
}

void FiveAxisPanel::build_ui()
{
    auto *top = new wxBoxSizer(wxVERTICAL);

    // --- settings row
    auto *row1 = new wxBoxSizer(wxHORIZONTAL);
    row1->Add(new wxStaticText(this, wxID_ANY, _L("Object")), 0, wxALIGN_CENTER_VERTICAL | wxRIGHT, 4);
    m_object = new wxChoice(this, wxID_ANY, wxDefaultPosition, wxSize(220, -1));
    row1->Add(m_object, 0, wxRIGHT, 12);
    row1->Add(new wxStaticText(this, wxID_ANY, _L("Overhang threshold")), 0, wxALIGN_CENTER_VERTICAL | wxRIGHT, 4);
    m_threshold = new wxSpinCtrlDouble(this, wxID_ANY, "45", wxDefaultPosition, wxSize(80, -1), wxSP_ARROW_KEYS, 10, 89, 45, 1);
    row1->Add(m_threshold, 0, wxRIGHT, 12);
    m_tilt = new wxCheckBox(this, wxID_ANY, _L("Tilt instead of support"));
    m_tilt->SetValue(true);
    row1->Add(m_tilt, 0, wxALIGN_CENTER_VERTICAL | wxRIGHT, 12);
    m_supports = new wxCheckBox(this, wxID_ANY, _L("Normal supports for the rest"));
    m_supports->SetValue(true);
    row1->Add(m_supports, 0, wxALIGN_CENTER_VERTICAL);
    top->Add(row1, 0, wxALL, 8);

    auto *row2 = new wxBoxSizer(wxHORIZONTAL);
    row2->Add(new wxStaticText(this, wxID_ANY, _L("Time")), 0, wxALIGN_CENTER_VERTICAL | wxRIGHT, 4);
    m_quality = new wxSlider(this, wxID_ANY, 50, 0, 100, wxDefaultPosition, wxSize(180, -1));
    m_quality->SetToolTip(_L("Time: few tilt changes, coarse steps. Quality: precise angles, overhangs clearly below the threshold, more checks."));
    row2->Add(m_quality, 0, wxRIGHT, 4);
    row2->Add(new wxStaticText(this, wxID_ANY, _L("Quality")), 0, wxALIGN_CENTER_VERTICAL | wxRIGHT, 16);
    m_use_twin = new wxCheckBox(this, wxID_ANY, _L("Check with digital twin"));
    m_use_twin->SetValue(true);
    row2->Add(m_use_twin, 0, wxALIGN_CENTER_VERTICAL | wxRIGHT, 4);
    std::string url = wxGetApp().app_config ? wxGetApp().app_config->get("d5x_twin_url") : std::string();
    m_twin_url      = new wxTextCtrl(this, wxID_ANY, url.empty() ? "http://127.0.0.1:8765" : wxString::FromUTF8(url), wxDefaultPosition,
                                     wxSize(190, -1));
    m_twin_url->SetToolTip(_L("Local twin service (d5x-twin serve), localhost only"));
    row2->Add(m_twin_url, 0, wxRIGHT, 12);
    m_analyse = new wxButton(this, wxID_ANY, _L("Analyse"));
    row2->Add(m_analyse, 0, wxRIGHT, 8);
    m_status = new wxStaticText(this, wxID_ANY, "");
    row2->Add(m_status, 1, wxALIGN_CENTER_VERTICAL);
    top->Add(row2, 0, wxLEFT | wxRIGHT | wxBOTTOM, 8);

    // --- verdict
    m_verdict = new wxStaticText(this, wxID_ANY, _L("No analysis yet"));
    wxFont f  = m_verdict->GetFont();
    f.SetWeight(wxFONTWEIGHT_BOLD);
    f.SetPointSize(f.GetPointSize() + 2);
    m_verdict->SetFont(f);
    top->Add(m_verdict, 0, wxLEFT | wxRIGHT, 8);

    // --- pages
    // OrcaSlicer's tab control, because the native one stays black in the dark theme
    m_tabs     = new TabCtrl(this, wxID_ANY);
    m_tabs->SetBackgroundColor(*wxWHITE);
    auto *book = new wxSimplebook(this, wxID_ANY);
    m_book     = book;
    m_tabs->Bind(wxEVT_TAB_SEL_CHANGED, [this](wxCommandEvent &) {
        if (const int sel = m_tabs->GetSelection(); sel >= 0 && sel < int(m_book->GetPageCount()))
            m_book->SetSelection(size_t(sel));
    });
    top->Add(m_tabs, 0, wxEXPAND | wxLEFT | wxRIGHT | wxTOP, 8);

    // page 1: analysis & tilt
    auto *p1  = new wxPanel(book);
    auto *s1  = new wxBoxSizer(wxVERTICAL);
    m_segments = new wxDataViewListCtrl(p1, wxID_ANY, wxDefaultPosition, wxSize(-1, 200));
    for (const wxString &c : {_L("Segment"), _L("z from"), _L("z to"), _L("Tilt"), _L("Azimuth"), wxString("A"), wxString("B"),
                              wxString("P"), wxString("Q"), _L("Residual mm2"), _L("Source"), _L("Verdict")})
        m_segments->AppendTextColumn(c, wxDATAVIEW_CELL_INERT, 80);
    s1->Add(m_segments, 1, wxEXPAND | wxALL, 4);
    auto *edit = new wxBoxSizer(wxHORIZONTAL);
    edit->Add(new wxStaticText(p1, wxID_ANY, _L("Tilt of the build direction")), 0, wxALIGN_CENTER_VERTICAL | wxRIGHT, 4);
    m_theta = new wxSpinCtrlDouble(p1, wxID_ANY, "0", wxDefaultPosition, wxSize(80, -1), wxSP_ARROW_KEYS, 0, 89, 0, 0.5);
    edit->Add(m_theta, 0, wxRIGHT, 8);
    edit->Add(new wxStaticText(p1, wxID_ANY, _L("Azimuth")), 0, wxALIGN_CENTER_VERTICAL | wxRIGHT, 4);
    m_phi = new wxSpinCtrlDouble(p1, wxID_ANY, "0", wxDefaultPosition, wxSize(80, -1), wxSP_ARROW_KEYS | wxSP_WRAP, 0, 359.5, 0, 0.5);
    edit->Add(m_phi, 0, wxRIGHT, 8);
    m_apply = new wxButton(p1, wxID_ANY, _L("Apply"));
    m_undo  = new wxButton(p1, wxID_ANY, _L("Undo"));
    m_redo  = new wxButton(p1, wxID_ANY, _L("Redo"));
    m_check = new wxButton(p1, wxID_ANY, _L("Check again"));
    for (auto *b : {m_apply, m_undo, m_redo, m_check})
        edit->Add(b, 0, wxRIGHT, 4);
    s1->Add(edit, 0, wxALL, 4);
    p1->SetSizer(s1);
    book->AddPage(p1, _L("Analysis and tilt"));

    // page 2: orientation (E9)
    auto *p2 = new wxPanel(book);
    auto *s2 = new wxBoxSizer(wxVERTICAL);
    s2->Add(new wxStaticText(p2, wxID_ANY,
                             _L("Automatic orientation of the selected object. Normal: least support. 5 axes: least residual overhang "
                                "after tilting, few and small tilts. Can be undone here or with Ctrl+Z in Prepare.")),
            0, wxALL, 6);
    auto *ob        = new wxBoxSizer(wxHORIZONTAL);
    m_orient_normal = new wxButton(p2, wxID_ANY, _L("Orient (normal)"));
    m_orient_five   = new wxButton(p2, wxID_ANY, _L("Orient (5 axes)"));
    m_orient_undo   = new wxButton(p2, wxID_ANY, _L("Undo orientation"));
    for (auto *b : {m_orient_normal, m_orient_five, m_orient_undo})
        ob->Add(b, 0, wxRIGHT, 6);
    s2->Add(ob, 0, wxALL, 6);
    m_orient_info = new wxStaticText(p2, wxID_ANY, "");
    s2->Add(m_orient_info, 0, wxALL, 6);
    p2->SetSizer(s2);
    book->AddPage(p2, _L("Orientation"));

    // page 3: preview (E10)
    auto *p3  = new wxPanel(book);
    auto *s3  = new wxBoxSizer(wxVERTICAL);
    m_preview = new FiveAxisPreview(p3);
    s3->Add(m_preview, 1, wxEXPAND | wxALL, 4);
    auto *pb = new wxBoxSizer(wxHORIZONTAL);
    m_play   = new wxButton(p3, wxID_ANY, _L("Play"));
    m_frame  = new wxSlider(p3, wxID_ANY, 0, 0, 1);
    pb->Add(m_play, 0, wxRIGHT, 6);
    pb->Add(m_frame, 1, wxEXPAND);
    s3->Add(pb, 0, wxEXPAND | wxALL, 4);
    p3->SetSizer(s3);
    book->AddPage(p3, _L("Preview"));

    for (size_t i = 0; i < book->GetPageCount(); ++i)
        m_tabs->AppendItem(book->GetPageText(i));
    m_tabs->SelectItem(0);
    top->Add(book, 1, wxEXPAND | wxALL, 8);

    // --- reasons + report
    m_reasons = new wxTextCtrl(this, wxID_ANY, "", wxDefaultPosition, wxSize(-1, 110), wxTE_MULTILINE | wxTE_READONLY);
    top->Add(m_reasons, 0, wxEXPAND | wxLEFT | wxRIGHT, 8);
    m_save = new wxButton(this, wxID_ANY, _L("Save analysis report (I5)..."));
    top->Add(m_save, 0, wxALL, 8);
    SetSizer(top);
    Theme::add_restart_hint(this);

    // --- events
    m_analyse->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { start_analysis(false, FA::OrientMode::Normal); });
    m_orient_normal->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { start_analysis(true, FA::OrientMode::Normal); });
    m_orient_five->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { start_analysis(true, FA::OrientMode::FiveAxis); });
    m_orient_undo->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { undo_orientation(); });
    m_save->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { save_report(); });
    m_segments->Bind(wxEVT_DATAVIEW_SELECTION_CHANGED, [this](wxDataViewEvent &) {
        int r = m_segments->GetSelectedRow();
        if (r == wxNOT_FOUND || r >= int(m_editor.plan().segments.size()))
            return;
        const auto &p = m_editor.plan().segments[r].pose;
        m_theta->SetValue(p.theta);
        m_phi->SetValue(p.phi);
    });
    m_apply->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) {
        int r = m_segments->GetSelectedRow();
        if (!m_have_result || r == wxNOT_FOUND)
            return;
        m_editor.set_direction(m_analysis.mesh, m_limits, r, m_theta->GetValue(), m_phi->GetValue());
        m_analysis.plan = m_editor.plan();
        FA::precheck(m_analysis.plan, m_limits, m_analysis.verdict); // twin check on "Check again"
        FA::nominal_keyframes(m_analysis.mesh, m_analysis.plan, FA::verify_settings_for_quality(m_analysis.plan.settings.quality), m_analysis.verdict);
        show_result();
    });
    auto after_undo = [this]() {
        m_analysis.plan = m_editor.plan();
        FA::precheck(m_analysis.plan, m_limits, m_analysis.verdict);
        FA::nominal_keyframes(m_analysis.mesh, m_analysis.plan, FA::verify_settings_for_quality(m_analysis.plan.settings.quality), m_analysis.verdict);
        show_result();
    };
    m_undo->Bind(wxEVT_BUTTON, [this, after_undo](wxCommandEvent &) {
        if (m_editor.undo())
            after_undo();
    });
    m_redo->Bind(wxEVT_BUTTON, [this, after_undo](wxCommandEvent &) {
        if (m_editor.redo())
            after_undo();
    });
    m_check->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) { reverify_plan(); });
    m_frame->Bind(wxEVT_SLIDER, [this](wxCommandEvent &) { m_preview->set_frame(m_frame->GetValue()); });
    m_play->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) {
        if (m_timer.IsRunning()) {
            m_timer.Stop();
            m_play->SetLabel(_L("Play"));
        } else {
            m_timer.Start(500);
            m_play->SetLabel(_L("Stop"));
        }
    });
    show_result();
}

void FiveAxisPanel::refresh_objects()
{
    auto *plater = wxGetApp().plater();
    if (!plater)
        return;
    wxString prev = m_object->GetStringSelection();
    m_object->Clear();
    const auto &objs = plater->model().objects;
    for (size_t i = 0; i < objs.size(); ++i)
        m_object->Append(wxString::Format("%d: %s", int(i + 1), wxString::FromUTF8(objs[i]->name)));
    int sel = plater->get_selected_object_idx();
    if (sel >= 0 && sel < int(objs.size()))
        m_object->SetSelection(sel);
    else if (!prev.empty() && m_object->FindString(prev) != wxNOT_FOUND)
        m_object->SetSelection(m_object->FindString(prev));
    else if (!objs.empty())
        m_object->SetSelection(0);
}

bool FiveAxisPanel::collect_part(int idx, FA::Mesh &out, std::string &err) const
{
    auto *plater = wxGetApp().plater();
    if (!plater || idx < 0 || idx >= int(plater->model().objects.size())) {
        err = "no object";
        return false;
    }
    const ModelObject *obj = plater->model().objects[idx];
    if (obj->instances.empty()) {
        err = "object has no instance";
        return false;
    }
    // Bed coordinates: plater coordinates minus the origin of the current plate (D5X profile: circle around 0,0).
    const Slic3r::Vec3d origin = plater->get_partplate_list().get_curr_plate()->get_origin();
    const Transform3d   Ti     = obj->instances.front()->get_matrix();
    out                        = FA::Mesh();
    for (const ModelVolume *v : obj->volumes) {
        if (!v->is_model_part())
            continue;
        const Transform3d T    = Ti * v->get_matrix();
        const auto       &its  = v->mesh().its;
        const int         base = int(out.vertices.size());
        for (const auto &p : its.vertices) {
            Slic3r::Vec3d w = T * p.cast<double>() - origin;
            out.vertices.emplace_back(w.x(), w.y(), w.z());
        }
        for (const auto &t : its.indices)
            out.faces.push_back({base + t[0], base + t[1], base + t[2]});
    }
    if (out.empty()) {
        err = "object has no model part";
        return false;
    }
    return true;
}

FA::AnalysisSettings FiveAxisPanel::settings_from_ui() const
{
    FA::AnalysisSettings s;
    s.planner.threshold_deg    = m_threshold->GetValue();
    s.planner.tilt_enabled     = m_tilt->GetValue();
    s.planner.supports_enabled = m_supports->GetValue();
    s.planner.quality          = m_quality->GetValue() / 100.0;
    s.verify                   = m_use_twin->GetValue();
    return s;
}

void FiveAxisPanel::set_busy(bool busy, const wxString &what)
{
    m_busy = busy;
    for (wxWindow *w : std::initializer_list<wxWindow *>{m_analyse, m_orient_normal, m_orient_five, m_orient_undo, m_apply, m_undo, m_redo,
                                                         m_check, m_save})
        w->Enable(!busy);
    m_status->SetLabel(what);
}

void FiveAxisPanel::start_analysis(bool orient, FA::OrientMode mode)
{
    if (m_busy)
        return;
    if (m_worker.joinable())
        m_worker.join();
    int idx = m_object->GetSelection();
    FA::Mesh    mesh;
    std::string err;
    if (!collect_part(idx, mesh, err)) {
        m_status->SetLabel(_L("Select an object on the plate first."));
        return;
    }
    m_obj_idx  = idx;
    m_obj_name = wxGetApp().plater()->model().objects[idx]->name;
    if (wxGetApp().app_config)
        wxGetApp().app_config->set("d5x_twin_url", m_twin_url->GetValue().ToStdString());
    FA::AnalysisSettings s = settings_from_ui();
    s.orient               = orient;
    s.orient_mode          = mode;
    std::string url        = m_twin_url->GetValue().ToStdString();
    set_busy(true, orient ? _L("Orienting and checking...") : _L("Analysing and checking with the digital twin..."));
    auto alive = m_alive;
    m_worker   = std::thread([this, alive, mesh, s, url, orient]() {
        std::unique_ptr<FA::LocalHttpTransport> twin;
        if (s.verify)
            twin = std::make_unique<FA::LocalHttpTransport>(url);
        auto a = std::make_shared<FA::Analysis>(FA::run_analysis(mesh, s, m_limits, twin.get()));
        if (*alive)
            wxGetApp().CallAfter([this, alive, a, orient]() {
                if (*alive)
                    on_analysis_done(a, orient);
            });
    });
}

void FiveAxisPanel::on_analysis_done(std::shared_ptr<FA::Analysis> a, bool orient)
{
    if (m_worker.joinable())
        m_worker.join();
    set_busy(false);
    m_analysis    = *a;
    m_have_result = true;
    m_editor.reset(m_analysis.plan);
    // GUI smoke test: D5X_FIVEAXIS_AUTOTEST_PAGE=<0..2> shows that sub-page after the automatic run
    if (const char *pg = std::getenv("D5X_FIVEAXIS_AUTOTEST_PAGE"); pg != nullptr && *pg != 0 && m_book)
        m_tabs->SelectItem(int(std::clamp(std::atoi(pg), 0, int(m_book->GetPageCount()) - 1)));
    if (orient) {
        const auto &o = m_analysis.orient;
        if (m_analysis.orientation_applied) {
            apply_orientation(o.best.R);
            m_orient_info->SetLabel(wxString::Format(_L("Rotated (%s). Score %.3f -> %.3f, overhang %.0f -> %.0f mm2, residual after tilt %.0f mm2."),
                                                     wxString::FromUTF8(FA::to_string(o.mode)), o.current.score, o.best.score,
                                                     o.current.overhang_area, o.best.overhang_area, o.best.residual_area));
        } else
            m_orient_info->SetLabel(_L("The current orientation is already the best one found."));
    }
    show_result();
    // GUI smoke test: D5X_FIVEAXIS_AUTOTEST_FRAME=<n> (-1 = last) shows that check layer in the preview
    if (const char *fr = std::getenv("D5X_FIVEAXIS_AUTOTEST_FRAME"); fr != nullptr && *fr != 0 && !m_analysis.verdict.keyframes.empty()) {
        const int n = int(m_analysis.verdict.keyframes.size());
        const int f = std::clamp(std::atoi(fr) < 0 ? n + std::atoi(fr) : std::atoi(fr), 0, n - 1);
        m_frame->SetValue(f);
        m_preview->set_frame(f);
    }
}

void FiveAxisPanel::reverify_plan()
{
    if (!m_have_result || m_busy)
        return;
    if (m_worker.joinable())
        m_worker.join();
    FA::AnalysisSettings s = settings_from_ui();
    std::string          url = m_twin_url->GetValue().ToStdString();
    set_busy(true, _L("Checking with the digital twin..."));
    auto alive = m_alive;
    auto copy  = std::make_shared<FA::Analysis>(m_analysis);
    m_worker   = std::thread([this, alive, copy, s, url]() {
        std::unique_ptr<FA::LocalHttpTransport> twin;
        if (s.verify)
            twin = std::make_unique<FA::LocalHttpTransport>(url);
        FA::reverify(*copy, s, m_limits, twin.get());
        if (*alive)
            wxGetApp().CallAfter([this, alive, copy]() {
                if (!*alive)
                    return;
                if (m_worker.joinable())
                    m_worker.join();
                set_busy(false);
                m_analysis.verdict = copy->verdict;
                show_result();
            });
    });
}

void FiveAxisPanel::show_result()
{
    m_segments->DeleteAllItems();
    if (!m_have_result) {
        m_verdict->SetLabel(_L("No analysis yet"));
        m_reasons->SetValue(wxString::Format(_L("Machine limits: %s (bed up to %.0f deg, head after the CAD target, DT1-F9)."),
                                             wxString::FromUTF8(m_limits.source), m_limits.bed_tilt_max));
        m_preview->set_data(nullptr, nullptr, nullptr);
        return;
    }
    const auto &plan = m_analysis.plan;
    const auto &v    = m_analysis.verdict;
    for (size_t i = 0; i < plan.segments.size(); ++i) {
        const auto &g = plan.segments[i];
        wxVector<wxVariant> row;
        row.push_back(wxString::Format("%d", int(i)));
        row.push_back(num(g.z_from));
        row.push_back(num(g.z_to));
        row.push_back(num(g.pose.theta));
        row.push_back(num(g.pose.phi));
        row.push_back(num(g.pose.a));
        row.push_back(num(g.pose.b));
        row.push_back(num(g.pose.p));
        row.push_back(num(g.pose.q));
        row.push_back(num(g.residual_area, 0));
        row.push_back(wxString::FromUTF8(g.source));
        row.push_back(i < v.segments.size() ? wxString::FromUTF8(FA::to_string(v.segments[i].level)) : wxString("-"));
        m_segments->AppendItem(row);
    }
    m_verdict->SetLabel(wxString::Format("%s: %s%s", wxString::FromUTF8(m_obj_name), level_text(v.level),
                                         v.twin_checked ? wxString() : wxString(_L(" (not checked by the twin)"))));
    m_verdict->SetForegroundColour(level_colour(v.level));
    wxString r = wxString::Format(_L("Critical overhang %.0f mm2, after tilting %.0f mm2, %d segments, %d tilt changes, bed up to %.1f deg, head up to %.1f deg."),
                                  m_analysis.overhang.area_critical, plan.area_residual, int(plan.segments.size()), plan.tilt_changes,
                                  plan.max_bed_tilt, plan.max_head_tilt);
    r += "\n";
    for (const auto &x : v.reasons)
        r += wxString::Format("[%s] %s: %s (%s)\n", wxString::FromUTF8(x.severity), wxString::FromUTF8(x.code), wxString::FromUTF8(x.text),
                              wxString::FromUTF8(x.detail));
    m_reasons->SetValue(r);
    m_frame->SetRange(0, std::max(1, int(v.keyframes.size()) - 1));
    m_frame->SetValue(0);
    m_preview->set_data(&m_analysis.mesh, &m_analysis.plan, &m_analysis.verdict);
    m_undo->Enable(m_editor.can_undo());
    m_redo->Enable(m_editor.can_redo());
    m_orient_undo->Enable(!m_orient_undo_stack.empty());
    Layout();
}

void FiveAxisPanel::apply_orientation(const FA::Mat3d &R)
{
    auto *plater = wxGetApp().plater();
    if (!plater || m_obj_idx < 0 || m_obj_idx >= int(plater->model().objects.size()))
        return;
    ModelObject   *obj  = plater->model().objects[m_obj_idx];
    ModelInstance *inst = obj->instances.front();
    m_orient_undo_stack.push_back({m_obj_idx, inst->get_transformation()});
    GUI::Plater::TakeSnapshot snapshot(plater, "D5X: automatic orientation");
    const Slic3r::Vec3d c0 = obj->instance_bounding_box(0).center();
    Matrix3d            Rm;
    for (int i = 0; i < 3; ++i)
        for (int j = 0; j < 3; ++j)
            Rm(i, j) = R(i, j);
    inst->rotate(Rm);
    obj->invalidate_bounding_box();
    const Slic3r::Vec3d c1 = obj->instance_bounding_box(0).center();
    inst->set_offset(inst->get_offset() + Slic3r::Vec3d(c0.x() - c1.x(), c0.y() - c1.y(), 0.0));
    obj->invalidate_bounding_box();
    obj->ensure_on_bed();
    plater->changed_object(m_obj_idx);
}

void FiveAxisPanel::undo_orientation()
{
    auto *plater = wxGetApp().plater();
    if (!plater || m_orient_undo_stack.empty())
        return;
    OrientUndo u = m_orient_undo_stack.back();
    m_orient_undo_stack.pop_back();
    if (u.obj_idx < 0 || u.obj_idx >= int(plater->model().objects.size()))
        return;
    ModelObject         *obj = plater->model().objects[u.obj_idx];
    GUI::Plater::TakeSnapshot snapshot(plater, "D5X: undo automatic orientation");
    obj->instances.front()->set_transformation(u.before);
    obj->invalidate_bounding_box();
    obj->ensure_on_bed();
    plater->changed_object(u.obj_idx);
    m_orient_info->SetLabel(_L("Orientation undone. Run the analysis again."));
    m_have_result = false;
    show_result();
}

void FiveAxisPanel::save_report()
{
    if (!m_have_result)
        return;
    wxFileDialog dlg(this, _L("Save analysis report (I5)"), "", wxString::FromUTF8(m_obj_name) + "_d5x_analysis.json",
                     "JSON (*.json)|*.json", wxFD_SAVE | wxFD_OVERWRITE_PROMPT);
    if (dlg.ShowModal() != wxID_OK)
        return;
    FA::ReportInput in;
    in.object_name         = m_obj_name;
    in.source_file         = "plater object " + std::to_string(m_obj_idx + 1);
    in.mesh                = &m_analysis.mesh;
    in.overhang            = &m_analysis.overhang;
    in.plan                = &m_analysis.plan;
    in.verdict             = &m_analysis.verdict;
    in.limits              = &m_limits;
    in.orient              = m_analysis.orient.evaluated > 0 ? &m_analysis.orient : nullptr;
    in.orientation_applied = m_analysis.orientation_applied;
    std::ofstream f(dlg.GetPath().fn_str(), std::ios::binary);
    f << FA::build_report_json(in);
    m_status->SetLabel(f ? _L("Report saved.") : _L("Could not write the report."));
}

} // namespace D5X
} // namespace Slic3r
