// D5XSlicer (DTC) - see DetailPanel.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "DetailPanel.hpp"
#include "DetailOverlay.hpp"

#include "slic3r/GUI/GUI_App.hpp"
#include <wx/dcbuffer.h>
#include <wx/timer.h>
#include <wx/sizer.h>
#include <wx/control.h>
#include <wx/menu.h>

#include <algorithm>

#include <cstdio>

namespace Slic3r { namespace D5X { namespace Toolheads {

namespace {

class DetailPanel : public wxPanel
{
public:
    explicit DetailPanel(wxWindow *parent) : wxPanel(parent, wxID_ANY), m_timer(this)
    {
        SetBackgroundStyle(wxBG_STYLE_PAINT);
        SetBackgroundColour(*wxWHITE);
        Bind(wxEVT_PAINT, &DetailPanel::paint, this);
        Bind(wxEVT_LEFT_DOWN, &DetailPanel::click, this);
        Bind(wxEVT_TIMER, [this](wxTimerEvent &) { poll(); });
        m_timer.Start(500);
        Hide();
    }

protected:
    wxSize DoGetBestSize() const override { return wxSize(FromDIP(200), GetMinSize().y > 0 ? GetMinSize().y : 0); }

private:
    wxTimer m_timer;
    int     m_rev = -1;

    bool dark() const { return GUI::wxGetApp().dark_mode(); }
    wxColour bgc() const { return dark() ? wxColour(0x23, 0x2a, 0x2c) : *wxWHITE; }
    wxColour rowc(bool sel) const { return dark() ? (sel ? wxColour(0x2c, 0x4a, 0x58) : wxColour(0x2d, 0x36, 0x39)) : (sel ? wxColour(228, 241, 248) : wxColour(244, 246, 246)); }
    wxColour textc(bool sure) const { return dark() ? (sure ? wxColour(235, 240, 240) : wxColour(140, 150, 150)) : (sure ? wxColour(30, 40, 40) : wxColour(130, 130, 130)); }
    wxColour subc() const { return dark() ? wxColour(160, 175, 175) : wxColour(110, 125, 125); }

    int row_h() const { return FromDIP(76); }
    int head_h() const { return FromDIP(28); }

    void poll()
    {
        const int rev = detail_revision();
        if (rev == m_rev)
            return;
        m_rev = rev;
        const bool want = !detail_infos().empty();
        const int  h    = want ? head_h() + int(detail_infos().size()) * row_h() + FromDIP(6) : 0;
        if (want != IsShown() || GetMinSize().y != h) {
            // a fixed small minimum width: without it the sizer takes the panel's current width as its
            // best width, and once the window was wide the whole sidebar could no longer get narrower
            SetMinSize(wxSize(FromDIP(200), h));
            Show(want);
            if (GetParent()) {
                GetParent()->Layout();
                if (wxWindow *w = GetParent()->GetParent()) { w->Layout(); w->FitInside(); }
            }
        }
        Refresh();
    }

    wxColour colour_of(const std::string &hex) const
    {
        unsigned r = 128, g = 128, b = 128;
        if (hex.size() >= 7 && hex[0] == '#')
            std::sscanf(hex.c_str() + 1, "%2x%2x%2x", &r, &g, &b);
        return wxColour(r, g, b);
    }

    wxRect card(size_t k) const { return wxRect(FromDIP(6), head_h() + int(k) * row_h(), GetClientSize().x - FromDIP(12), row_h() - FromDIP(8)); }
    wxRect button(size_t k) const
    {
        const wxRect c = card(k);
        const int    w = FromDIP(96), h = FromDIP(32);
        return wxRect(c.GetRight() - w - FromDIP(8), c.y + (c.height - h) / 2, w, h);
    }

    void swatch(wxDC &dc, const wxRect &r, int idx, const wxColour &col, bool dim) const
    {
        wxColour c = col;
        if (dim) {
            const wxColour m = rowc(false);
            c = wxColour((c.Red() + m.Red() * 3) / 4, (c.Green() + m.Green() * 3) / 4, (c.Blue() + m.Blue() * 3) / 4);
        }
        dc.SetPen(*wxTRANSPARENT_PEN);
        dc.SetBrush(wxBrush(c));
        dc.DrawRoundedRectangle(r, FromDIP(3));
        dc.SetTextForeground(dim ? wxColour(200, 205, 205) : *wxWHITE);
        const wxString n = wxString::Format("%d", idx + 1);
        const wxSize   ts = dc.GetTextExtent(n);
        dc.DrawText(n, r.x + (r.width - ts.x) / 2, r.y + (r.height - ts.y) / 2);
    }

    void paint(wxPaintEvent &)
    {
        wxAutoBufferedPaintDC dc(this);
        dc.SetBackground(wxBrush(bgc()));
        dc.Clear();
        const auto &info  = detail_infos();
        const auto &tools = detail_tools();
        if (info.empty())
            return;
        const wxFont f = GetFont();
        dc.SetFont(f.Bold());
        dc.SetTextForeground(wxColour(224, 176, 32));
        dc.DrawText(wxString::Format("Details (%d)", int(info.size())), FromDIP(8), FromDIP(5));
        for (size_t k = 0; k < info.size(); ++k) {
            const auto &d   = info[k];
            const wxRect c  = card(k);
            const bool   sel = int(k) == detail_selected();
            dc.SetPen(sel ? wxPen(wxColour(40, 150, 210), 2) : *wxTRANSPARENT_PEN);
            dc.SetBrush(wxBrush(rowc(sel)));
            dc.DrawRoundedRectangle(c, FromDIP(8));
            // preview box with a symbol
            // preview: as wide as the labels need, at most a third of the card
            const int    pv_h = c.height - FromDIP(16);
            const int    pv_w = d.pw > 0 && d.ph > 0 ? std::clamp(pv_h * d.pw / d.ph, FromDIP(60), std::max(FromDIP(60), c.width / 3)) : FromDIP(60);
            const wxRect pv(c.x + FromDIP(8), c.y + FromDIP(8), pv_w, pv_h);
            dc.SetPen(*wxTRANSPARENT_PEN);
            dc.SetBrush(wxBrush(dark() ? wxColour(0x3a, 0x45, 0x49) : wxColour(220, 226, 226)));
            dc.DrawRoundedRectangle(pv, FromDIP(6));
            if (d.pw > 0 && d.ph > 0 && d.preview.size() == size_t(d.pw) * size_t(d.ph)) {
                wxImage img(d.pw, d.ph);
                unsigned char *rgb = img.GetData();
                for (size_t i = 0; i < d.preview.size(); ++i) {
                    const unsigned char v = d.preview[i];
                    rgb[3 * i] = v ? v : 58; rgb[3 * i + 1] = v ? v : 69; rgb[3 * i + 2] = v ? v : 73;
                }
                const double sc_ = std::min(double(pv.width) / d.pw, double(pv.height) / d.ph);
                const int    w_ = std::max(1, int(d.pw * sc_)), h_ = std::max(1, int(d.ph * sc_));
                dc.DrawBitmap(wxBitmap(img.Scale(w_, h_, wxIMAGE_QUALITY_BILINEAR)), pv.x + (pv.width - w_) / 2, pv.y + (pv.height - h_) / 2);
            }
            // text between the preview and the button, cut with "..." where the sidebar is narrow
            const int tx = pv.GetRight() + FromDIP(10), tw = button(k).x - FromDIP(8) - tx;
            dc.SetFont(f.Bold());
            dc.SetTextForeground(textc(d.sure));
            dc.DrawText(wxControl::Ellipsize(wxString::FromUTF8(d.title.c_str()), dc, wxELLIPSIZE_END, std::max(tw, 0)), tx, c.y + FromDIP(12));
            dc.SetFont(f.Smaller());
            dc.SetTextForeground(subc());
            dc.DrawText(wxControl::Ellipsize(wxString::FromUTF8(d.sub.c_str()), dc, wxELLIPSIZE_END, std::max(tw, 0)), tx, c.y + FromDIP(34));
            // drop-down button
            // the tool: the chosen one, else the suggestion of a sure finding whose nozzle fits (as the 3D view tints it)
            const bool fits = d.suggested >= 0 && d.suggested < int(tools.size()) && tools[size_t(d.suggested)].nozzle <= d.detail_mm * 0.5 + 1e-6;
            const int  cur  = d.chosen >= 0 ? d.chosen : d.sure && fits ? d.suggested : -1;
            const wxRect bt = button(k);
            dc.SetPen(wxPen(wxColour(40, 150, 210), 1));
            dc.SetBrush(wxBrush(dark() ? wxColour(0x16, 0x1c, 0x1e) : wxColour(250, 252, 252)));
            dc.DrawRoundedRectangle(bt, FromDIP(6));
            if (cur >= 0 && cur < int(tools.size())) {
                swatch(dc, wxRect(bt.x + FromDIP(8), bt.y + FromDIP(7), FromDIP(18), FromDIP(18)), cur, colour_of(tools[size_t(cur)].colour), false);
                dc.SetFont(f);
                dc.SetTextForeground(textc(true));
                dc.DrawText(wxString::Format("%.2g mm  ", tools[size_t(cur)].nozzle) + wxString::FromUTF8("\xE2\x96\xBE"), bt.x + FromDIP(32), bt.y + (bt.height - dc.GetTextExtent("0").y) / 2);
            } else { // no tool yet (not sure, or no nozzle fine enough): the user picks one
                dc.SetFont(f);
                dc.SetTextForeground(subc());
                dc.DrawText(wxString::FromUTF8("w\xC3\xA4hlen  \xE2\x96\xBE"), bt.x + FromDIP(12), bt.y + (bt.height - dc.GetTextExtent("0").y) / 2);
            }
        }
    }

    void open_menu(size_t k)
    {
        const auto &info  = detail_infos();
        const auto &tools = detail_tools();
        wxMenu       menu;
        for (size_t i = 0; i < tools.size(); ++i) {
            const bool ok = tools[i].nozzle <= info[k].detail_mm * 0.5 + 1e-6;
            wxString   t  = wxString::Format("%d   %.2g mm%s%s", int(i) + 1, tools[i].nozzle, int(i) == info[k].suggested ? "   (Vorschlag)" : "", ok ? "" : "   (zu grob)");
            wxMenuItem *mi = new wxMenuItem(&menu, 1000 + int(i), t);
            wxBitmap    bm(FromDIP(16), FromDIP(16));
            {
                wxMemoryDC mdc(bm);
                mdc.SetBackground(wxBrush(colour_of(tools[i].colour)));
                mdc.Clear();
                mdc.SetPen(*wxTRANSPARENT_PEN);
            }
            mi->SetBitmap(bm);
            menu.Append(mi);
            if (!ok)
                mi->SetItemLabel(t); // still selectable, the label says it
        }
        menu.AppendSeparator();
        menu.Append(1100, wxString::FromUTF8("Zur\xC3\xBC" "ck auf Vorschlag"));
        const wxRect bt  = button(k);
        const int    sel = GetPopupMenuSelectionFromUser(menu, wxPoint(bt.x, bt.GetBottom()));
        if (sel >= 1000 && sel < 1000 + int(tools.size()))
            detail_set_choice(int(k), sel - 1000);
        else if (sel == 1100)
            detail_set_choice(int(k), -1);
    }

    void click(wxMouseEvent &e)
    {
        const auto &info = detail_infos();
        for (size_t k = 0; k < info.size(); ++k) {
            if (button(k).Contains(e.GetPosition())) {
                detail_select(int(k));
                open_menu(k);
                return;
            }
            if (card(k).Contains(e.GetPosition())) { detail_select(int(k)); return; }
        }
    }
};

} // namespace

wxPanel *create_detail_panel(wxWindow *parent) { return new DetailPanel(parent); }

}}} // namespace Slic3r::D5X::Toolheads
