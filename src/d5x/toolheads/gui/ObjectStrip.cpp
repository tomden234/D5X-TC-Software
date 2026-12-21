// D5XSlicer (DTC) - see ObjectStrip.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "ObjectStrip.hpp"

#include "libslic3r/Model.hpp"
#include "libslic3r/Polygon.hpp"
#include "libslic3r/PresetBundle.hpp"
#include "slic3r/GUI/GUI_App.hpp"
#include "slic3r/GUI/GUI_ObjectList.hpp"
#include "slic3r/GUI/MainFrame.hpp"
#include "slic3r/GUI/ObjectDataViewModel.hpp"
#include "slic3r/GUI/Plater.hpp"

#include <wx/control.h>
#include <wx/dcbuffer.h>
#include <wx/menu.h>
#include <wx/sizer.h>
#include <wx/timer.h>

#include <algorithm>
#include <cmath>
#include <functional>

namespace Slic3r { namespace D5X { namespace Toolheads {

namespace {

class ObjectStrip : public wxPanel
{
public:
    explicit ObjectStrip(wxWindow *parent) : wxPanel(parent, wxID_ANY), m_timer(this)
    {
        SetBackgroundStyle(wxBG_STYLE_PAINT);
        Bind(wxEVT_PAINT, &ObjectStrip::paint, this);
        Bind(wxEVT_LEFT_DOWN, &ObjectStrip::down, this);
        Bind(wxEVT_MOTION, &ObjectStrip::motion, this);
        Bind(wxEVT_LEFT_UP, &ObjectStrip::up, this);
        Bind(wxEVT_MOUSE_CAPTURE_LOST, [this](wxMouseCaptureLostEvent &) { m_drag = -1; Refresh(); });
        Bind(wxEVT_TIMER, [this](wxTimerEvent &) { poll(); });
        m_timer.Start(400);
        SetMinSize(wxSize(FromDIP(200), 0));
        Hide();
    }

protected:
    wxSize DoGetBestSize() const override { return wxSize(FromDIP(200), GetMinSize().y > 0 ? GetMinSize().y : 0); }

private:
    struct Obj
    {
        wxString             name;
        int                  extruder = 1;
        std::vector<wxPoint> hull; // outline in 0..1000, top view
        bool                 selected = false;
    };

    wxTimer              m_timer;
    std::vector<Obj>     m_objs;
    std::vector<wxColour> m_cols;
    std::vector<double>  m_noz;   // nozzle diameter per filament slot
    std::vector<double>  m_sizes; // the nozzle sizes of the printer, ascending
    std::string          m_sig;
    int                  m_drag = -1; // palette swatch being dragged
    wxPoint              m_pos;

    bool     dark() const { return GUI::wxGetApp().dark_mode(); }
    wxColour bgc() const { return dark() ? wxColour(0x23, 0x2a, 0x2c) : *wxWHITE; }
    wxColour rowc(bool sel) const { return dark() ? (sel ? wxColour(0x2c, 0x4a, 0x58) : wxColour(0x2d, 0x36, 0x39)) : (sel ? wxColour(228, 241, 248) : wxColour(244, 246, 246)); }
    wxColour textc() const { return dark() ? wxColour(235, 240, 240) : wxColour(30, 40, 40); }
    wxColour subc() const { return dark() ? wxColour(160, 175, 175) : wxColour(110, 125, 125); }

    int head_h() const { return FromDIP(54); } // title and palette
    int row_h() const { return FromDIP(60); }
    int sw() const { return FromDIP(24); }

    wxRect palette_swatch(size_t i) const { return wxRect(FromDIP(8) + int(i) * (sw() + FromDIP(5)), FromDIP(24), sw(), sw()); }
    wxRect card(size_t k) const { return wxRect(FromDIP(6), head_h() + int(k) * row_h(), GetClientSize().x - FromDIP(12), row_h() - FromDIP(6)); }
    wxRect button(size_t k) const
    {
        const wxRect c = card(k);
        const int    w = FromDIP(70), h = FromDIP(30);
        return wxRect(c.GetRight() - w - FromDIP(8), c.y + (c.height - h) / 2, w, h);
    }

    static wxColour parse(const std::string &hex)
    {
        unsigned r = 128, g = 128, b = 128;
        if (hex.size() >= 7 && hex[0] == '#')
            std::sscanf(hex.c_str() + 1, "%2x%2x%2x", &r, &g, &b);
        return wxColour(r, g, b);
    }

    // Tom's pick of 2026-12-20 ("drei Knoepfe je Objekt"): beside every object one button per nozzle size; a click
    // puts the object on a head with that nozzle, no dragging.
    int    pill_w() const { return FromDIP(36); }
    wxRect pill(size_t k, size_t j) const
    {
        const wxRect bt = button(k);
        const int    h = FromDIP(22), gap = FromDIP(3), n = int(m_sizes.size());
        const int    x0 = bt.x - FromDIP(8) - n * pill_w() - (n - 1) * gap;
        return wxRect(x0 + int(j) * (pill_w() + gap), bt.y + (bt.height - h) / 2, pill_w(), h);
    }
    double nozzle_of(int extruder) const { return extruder >= 1 && extruder <= int(m_noz.size()) ? m_noz[size_t(extruder - 1)] : 0.; }
    static bool same(double a, double b) { return std::abs(a - b) < 1e-6; }
    static wxString size_text(double d)
    {
        return std::lround(d * 100.) % 10 == 0 ? wxString::Format("%.1f", d) : wxString::Format("%.2f", d);
    }
    // The head an object goes to for a nozzle size: its own if that already has the size, else the first with it.
    int head_for(int current, double size) const
    {
        if (same(nozzle_of(current), size))
            return current;
        for (size_t i = 0; i < m_noz.size(); ++i)
            if (same(m_noz[i], size))
                return int(i) + 1;
        return 0;
    }

    wxColour colour_of(int extruder) const
    {
        return extruder >= 1 && extruder <= int(m_cols.size()) ? m_cols[size_t(extruder - 1)] : wxColour(160, 160, 160);
    }

    void poll()
    {
        GUI::Plater *plater = GUI::wxGetApp().plater();
        if (plater == nullptr || GUI::wxGetApp().mainframe == nullptr || !GUI::wxGetApp().mainframe->IsShown())
            return;
        std::vector<Obj> objs;
        std::string      sig;
        const Model     &model = plater->model();
        const auto       cols  = plater->get_extruder_colors_from_plater_config();
        for (size_t i = 0; i < model.objects.size(); ++i) {
            const ModelObject *mo = model.objects[i];
            Obj                o;
            o.name     = wxString::FromUTF8(mo->name.c_str());
            o.extruder = mo->config.has("extruder") ? mo->config.opt_int("extruder") : 1;
            if (o.extruder < 1)
                o.extruder = 1;
            // Change check without touching the mesh (Tom 21.12.: the slicer must stay fast with big models).
            // instance_bounding_box() transformed every vertex of every object every 400 ms in the UI thread;
            // the outline only changes with the triangles or with turning/scaling the first instance.
            sig += mo->name + "|" + std::to_string(o.extruder) + "|" + std::to_string(mo->volumes.size()) + "|";
            for (const ModelVolume *v : mo->volumes) {
                sig += std::to_string(v->mesh().its.indices.size()) + ":";
                const Transform3d &vm = v->get_matrix();
                for (int i = 0; i < 12; ++i)
                    sig += std::to_string(std::lround(vm.data()[i] * 1000.)) + ",";
            }
            if (!mo->instances.empty()) {
                const Transform3d m = mo->instances.front()->get_transformation().get_matrix_no_offset();
                for (int r = 0; r < 3; ++r)
                    for (int c = 0; c < 3; ++c)
                        sig += std::to_string(std::lround(m(r, c) * 1000.)) + ",";
            }
            sig += ";";
            objs.push_back(std::move(o));
        }
        for (const std::string &c : cols)
            sig += c;
        std::vector<double> noz;
        if (const PresetBundle *bundle = GUI::wxGetApp().preset_bundle)
            if (const auto *opt = bundle->printers.get_edited_preset().config.option<ConfigOptionFloats>("nozzle_diameter"))
                noz = opt->values;
        noz.resize(std::min(noz.size(), cols.size()));
        for (double d : noz)
            sig += "/" + std::to_string(std::lround(d * 100.));
        if (sig == m_sig)
            return;
        m_sig = sig;
        m_noz = noz;
        m_sizes = noz;
        std::sort(m_sizes.begin(), m_sizes.end());
        m_sizes.erase(std::unique(m_sizes.begin(), m_sizes.end(), same), m_sizes.end());
        if (m_sizes.size() < 2 || m_sizes.size() > 4)
            m_sizes.clear(); // one nozzle size: nothing to choose
        // outlines only when something changed
        for (size_t i = 0; i < objs.size(); ++i) {
            const ModelObject *mo = model.objects[i];
            if (mo->instances.empty())
                continue;
            try {
                const Polygon hull = mo->convex_hull_2d(mo->instances.front()->get_transformation().get_matrix());
                BoundingBox   bb(hull.points);
                if (!bb.defined || bb.size().x() <= 0 || bb.size().y() <= 0)
                    continue;
                const double sc = 1000.0 / double(std::max(bb.size().x(), bb.size().y()));
                const double ox = (1000.0 - bb.size().x() * sc) / 2, oy = (1000.0 - bb.size().y() * sc) / 2;
                for (const Point &p : hull.points)
                    objs[i].hull.emplace_back(int(ox + (p.x() - bb.min.x()) * sc), int(1000 - (oy + (p.y() - bb.min.y()) * sc)));
            } catch (...) {
            }
        }
        m_objs = std::move(objs);
        m_cols.clear();
        for (const std::string &c : cols)
            m_cols.push_back(parse(c));
        const bool want = !m_objs.empty();
        const int  h    = want ? head_h() + int(m_objs.size()) * row_h() + FromDIP(4) : 0;
        if (want != IsShown() || GetMinSize().y != h) {
            SetMinSize(wxSize(FromDIP(200), h));
            Show(want);
            if (GetParent()) {
                GetParent()->Layout();
                if (wxWindow *w = GetParent()->GetParent()) { w->Layout(); w->FitInside(); }
            }
        }
        Refresh();
    }

    void paint(wxPaintEvent &)
    {
        wxAutoBufferedPaintDC dc(this);
        dc.SetBackground(wxBrush(bgc()));
        dc.Clear();
        if (m_objs.empty())
            return;
        const wxFont f = GetFont();
        dc.SetFont(f.Bold());
        dc.SetTextForeground(wxColour(224, 176, 32));
        dc.DrawText(_L("Objects") + wxString::Format(" (%d)", int(m_objs.size())), FromDIP(8), FromDIP(4));
        dc.SetFont(f.Smaller());
        dc.SetTextForeground(subc());
        dc.DrawText(_L("Drag a colour onto an object"), FromDIP(8) + dc.GetTextExtent(_L("Objects") + wxString::Format(" (%d)", int(m_objs.size()))).x + FromDIP(30), FromDIP(6));
        for (size_t i = 0; i < m_cols.size(); ++i) {
            const wxRect r = palette_swatch(i);
            dc.SetPen(m_drag == int(i) ? wxPen(wxColour(40, 150, 210), 2) : *wxTRANSPARENT_PEN);
            dc.SetBrush(wxBrush(m_cols[i]));
            dc.DrawRoundedRectangle(r, FromDIP(4));
            dc.SetTextForeground(m_cols[i].Red() * 3 + m_cols[i].Green() * 6 + m_cols[i].Blue() > 1280 ? *wxBLACK : *wxWHITE);
            const wxString n = wxString::Format("%d", int(i) + 1);
            const wxSize   ts = dc.GetTextExtent(n);
            dc.DrawText(n, r.x + (r.width - ts.x) / 2, r.y + (r.height - ts.y) / 2);
        }
        const int hover = m_drag >= 0 ? card_at(m_pos) : -1;
        for (size_t k = 0; k < m_objs.size(); ++k) {
            const Obj   &o = m_objs[k];
            const wxRect c = card(k);
            dc.SetPen(int(k) == hover ? wxPen(wxColour(40, 150, 210), 2) : *wxTRANSPARENT_PEN);
            dc.SetBrush(wxBrush(rowc(int(k) == hover)));
            dc.DrawRoundedRectangle(c, FromDIP(8));
            // picture: top view outline filled with the filament colour
            const wxRect pv(c.x + FromDIP(6), c.y + FromDIP(6), c.height - FromDIP(12), c.height - FromDIP(12));
            dc.SetPen(*wxTRANSPARENT_PEN);
            dc.SetBrush(wxBrush(dark() ? wxColour(0x3a, 0x45, 0x49) : wxColour(226, 230, 230)));
            dc.DrawRoundedRectangle(pv, FromDIP(6));
            if (o.hull.size() >= 3) {
                std::vector<wxPoint> pts;
                for (const wxPoint &p : o.hull)
                    pts.emplace_back(pv.x + FromDIP(4) + p.x * (pv.width - FromDIP(8)) / 1000, pv.y + FromDIP(4) + p.y * (pv.height - FromDIP(8)) / 1000);
                dc.SetPen(wxPen(wxColour(60, 70, 72), 1));
                dc.SetBrush(wxBrush(colour_of(o.extruder)));
                dc.DrawPolygon(int(pts.size()), pts.data());
            }
            const int tx = pv.GetRight() + FromDIP(10), tw = (m_sizes.empty() ? button(k).x : pill(k, 0).x) - FromDIP(8) - tx;
            dc.SetFont(f.Bold());
            dc.SetTextForeground(textc());
            dc.DrawText(wxControl::Ellipsize(o.name, dc, wxELLIPSIZE_MIDDLE, std::max(tw, 0)), tx, c.y + (c.height - dc.GetTextExtent("Ag").y) / 2);
            dc.SetFont(f.Smaller());
            for (size_t j = 0; j < m_sizes.size(); ++j) {
                const wxRect   p   = pill(k, j);
                const bool     on  = same(nozzle_of(o.extruder), m_sizes[j]);
                const wxColour acc = dark() ? wxColour(0, 174, 66) : wxColour(0, 122, 48);
                dc.SetPen(wxPen(on ? acc : (dark() ? wxColour(0x70, 0x70, 0x76) : wxColour(170, 180, 180)), 1));
                dc.SetBrush(on ? wxBrush(acc) : *wxTRANSPARENT_BRUSH);
                dc.DrawRoundedRectangle(p, p.height / 2);
                dc.SetTextForeground(on ? *wxWHITE : textc());
                const wxString t  = size_text(m_sizes[j]);
                const wxSize   ts = dc.GetTextExtent(t);
                dc.DrawText(t, p.x + (p.width - ts.x) / 2, p.y + (p.height - ts.y) / 2);
            }
            const wxRect bt = button(k);
            dc.SetPen(wxPen(wxColour(40, 150, 210), 1));
            dc.SetBrush(wxBrush(dark() ? wxColour(0x16, 0x1c, 0x1e) : wxColour(250, 252, 252)));
            dc.DrawRoundedRectangle(bt, FromDIP(6));
            dc.SetPen(*wxTRANSPARENT_PEN);
            dc.SetBrush(wxBrush(colour_of(o.extruder)));
            dc.DrawRoundedRectangle(wxRect(bt.x + FromDIP(6), bt.y + FromDIP(6), FromDIP(18), FromDIP(18)), FromDIP(3));
            dc.SetFont(f);
            dc.SetTextForeground(textc());
            dc.DrawText(wxString::Format("%d  ", o.extruder) + wxString::FromUTF8("\xE2\x96\xBE"), bt.x + FromDIP(30), bt.y + (bt.height - dc.GetTextExtent("0").y) / 2);
        }
        if (m_drag >= 0 && m_drag < int(m_cols.size())) { // the swatch that follows the mouse
            dc.SetPen(wxPen(*wxWHITE, 2));
            dc.SetBrush(wxBrush(m_cols[size_t(m_drag)]));
            dc.DrawCircle(m_pos, FromDIP(12));
        }
    }

    int card_at(const wxPoint &p) const
    {
        for (size_t k = 0; k < m_objs.size(); ++k)
            if (card(k).Contains(p))
                return int(k);
        return -1;
    }

    void assign(int obj, int extruder)
    {
        GUI::ObjectList *list = GUI::wxGetApp().obj_list();
        if (list == nullptr || obj < 0)
            return;
        list->select_item(list->GetModel()->GetItemById(obj));
        list->set_extruder_for_selected_items(extruder);
        m_sig.clear();
        poll();
    }

    void open_menu(size_t k)
    {
        wxMenu menu;
        for (size_t i = 0; i < m_cols.size(); ++i) {
            wxMenuItem *mi = new wxMenuItem(&menu, 1000 + int(i), wxString::Format(_L("Filament %d"), int(i) + 1));
            wxBitmap    bm(FromDIP(16), FromDIP(16));
            {
                wxMemoryDC mdc(bm);
                mdc.SetBackground(wxBrush(m_cols[i]));
                mdc.Clear();
            }
            mi->SetBitmap(bm);
            menu.Append(mi);
        }
        const wxRect bt  = button(k);
        const int    sel = GetPopupMenuSelectionFromUser(menu, wxPoint(bt.x, bt.GetBottom()));
        if (sel >= 1000 && sel < 1000 + int(m_cols.size()))
            assign(int(k), sel - 1000 + 1);
    }

    void down(wxMouseEvent &e)
    {
        for (size_t i = 0; i < m_cols.size(); ++i)
            if (palette_swatch(i).Contains(e.GetPosition())) {
                m_drag = int(i);
                m_pos  = e.GetPosition();
                if (!HasCapture())
                    CaptureMouse();
                Refresh();
                return;
            }
        for (size_t k = 0; k < m_objs.size(); ++k) {
            if (button(k).Contains(e.GetPosition())) {
                open_menu(k);
                return;
            }
            for (size_t j = 0; j < m_sizes.size(); ++j)
                if (pill(k, j).Contains(e.GetPosition())) {
                    const int head = head_for(m_objs[k].extruder, m_sizes[j]);
                    if (head >= 1 && head != m_objs[k].extruder)
                        assign(int(k), head);
                    return;
                }
            if (card(k).Contains(e.GetPosition())) {
                GUI::ObjectList *list = GUI::wxGetApp().obj_list();
                if (list)
                    list->select_item(list->GetModel()->GetItemById(int(k)));
                return;
            }
        }
    }

    void motion(wxMouseEvent &e)
    {
        if (m_drag < 0)
            return;
        m_pos = e.GetPosition();
        Refresh();
    }

    void up(wxMouseEvent &e)
    {
        if (m_drag < 0)
            return;
        const int drag = m_drag;
        m_drag         = -1;
        if (HasCapture())
            ReleaseMouse();
        const int target = card_at(e.GetPosition());
        if (target >= 0)
            assign(target, drag + 1);
        Refresh();
    }
};

} // namespace

wxPanel *create_object_strip(wxWindow *parent) { return new ObjectStrip(parent); }

}}} // namespace Slic3r::D5X::Toolheads
