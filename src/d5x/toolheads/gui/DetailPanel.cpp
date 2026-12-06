// D5XSlicer (D5X-TC) - see DetailPanel.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "DetailPanel.hpp"
#include "DetailOverlay.hpp"

#include "slic3r/GUI/GUI_App.hpp"
#include <wx/dcbuffer.h>
#include <wx/timer.h>
#include <wx/sizer.h>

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

private:
    wxTimer m_timer;
    int     m_rev = -1;

    bool dark() const { return GUI::wxGetApp().dark_mode(); }
    wxColour bgc() const { return dark() ? wxColour(0x23, 0x2a, 0x2c) : *wxWHITE; }
    wxColour rowc(bool sel) const { return dark() ? (sel ? wxColour(0x2c, 0x4a, 0x58) : wxColour(0x2d, 0x36, 0x39)) : (sel ? wxColour(228, 241, 248) : wxColour(244, 246, 246)); }
    wxColour textc(bool sure) const { return dark() ? (sure ? wxColour(235, 240, 240) : wxColour(140, 150, 150)) : (sure ? wxColour(30, 40, 40) : wxColour(130, 130, 130)); }
    wxColour subc() const { return dark() ? wxColour(160, 175, 175) : wxColour(110, 125, 125); }

    int row_h() const { return FromDIP(74); }
    int head_h() const { return FromDIP(26); }

    void poll()
    {
        const int rev = detail_revision();
        if (rev == m_rev)
            return;
        m_rev = rev;
        const bool want = !detail_infos().empty();
        const int  h    = want ? head_h() + int(detail_infos().size()) * row_h() + FromDIP(6) : 0;
        if (want != IsShown() || GetMinSize().y != h) {
            SetMinSize(wxSize(-1, h));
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

    wxPoint chip_pos(size_t row, size_t i) const
    {
        const int w = GetClientSize().x - FromDIP(16);
        const int n = int(std::max<size_t>(1, detail_tools().size()));
        const int step = w / n;
        return wxPoint(FromDIP(8) + int(i) * step + step / 2, head_h() + int(row) * row_h() + FromDIP(50));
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
        wxFont f = GetFont();
        dc.SetFont(f.Bold());
        dc.SetTextForeground(wxColour(196, 140, 0));
        dc.DrawText(wxString::Format("Details (%d)", int(info.size())), FromDIP(8), FromDIP(4));
        const int R = FromDIP(11);
        for (size_t k = 0; k < info.size(); ++k) {
            const auto &d  = info[k];
            const int   y  = head_h() + int(k) * row_h();
            const bool  sel = int(k) == detail_selected();
            dc.SetPen(sel ? wxPen(wxColour(40, 150, 210), 2) : *wxTRANSPARENT_PEN);
            dc.SetBrush(wxBrush(rowc(sel)));
            dc.DrawRoundedRectangle(FromDIP(6), y, GetClientSize().x - FromDIP(12), row_h() - FromDIP(6), FromDIP(8));
            dc.SetFont(f);
            dc.SetTextForeground(textc(d.sure));
            dc.DrawText(wxString::FromUTF8(d.label.c_str()), FromDIP(14), y + FromDIP(5));
            wxString right;
            if (d.suggested >= 0)
                right = d.sure ? wxString::Format("Vorschlag T%d", d.suggested) : wxString("unsicher");
            dc.SetTextForeground(subc());
            const wxSize ts = dc.GetTextExtent(right);
            dc.DrawText(right, GetClientSize().x - ts.x - FromDIP(14), y + FromDIP(5));
            for (size_t i = 0; i < tools.size(); ++i) {
                const bool ok  = tools[i].nozzle <= d.detail_mm * 0.5 + 1e-6;
                const int  cur = d.chosen >= 0 ? d.chosen : d.suggested;
                const wxPoint c = chip_pos(k, i);
                wxColour col = colour_of(tools[i].colour);
                if (!ok) { // too coarse: pale
                    const wxColour m = dark() ? wxColour(0x2d, 0x36, 0x39) : *wxWHITE;
                    col = wxColour((col.Red() + m.Red() * 3) / 4, (col.Green() + m.Green() * 3) / 4, (col.Blue() + m.Blue() * 3) / 4);
                }
                dc.SetBrush(wxBrush(col));
                dc.SetPen(int(i) == cur ? wxPen(wxColour(40, 150, 210), 3) : wxPen(wxColour(170, 175, 175), 1));
                dc.DrawCircle(c, R);
                const wxString nz = wxString::Format("%.2g", tools[i].nozzle);
                dc.SetTextForeground(subc());
                const wxSize nsz = dc.GetTextExtent(nz);
                dc.DrawText(nz, c.x - nsz.x / 2, c.y + R + FromDIP(1));
            }
        }
    }

    void click(wxMouseEvent &e)
    {
        const auto &info  = detail_infos();
        const auto &tools = detail_tools();
        const int   R     = FromDIP(11);
        for (size_t k = 0; k < info.size(); ++k) {
            for (size_t i = 0; i < tools.size(); ++i) {
                const wxPoint c = chip_pos(k, i);
                if (std::abs(e.GetX() - c.x) <= R + 2 && std::abs(e.GetY() - c.y) <= R + 2) {
                    detail_select(int(k));
                    detail_set_choice(int(k), info[k].chosen == int(i) ? -1 : int(i)); // second click: back to the suggestion
                    return;
                }
            }
            const int y = head_h() + int(k) * row_h();
            if (e.GetY() >= y && e.GetY() < y + row_h()) { detail_select(int(k)); return; }
        }
    }
};

} // namespace

wxPanel *create_detail_panel(wxWindow *parent) { return new DetailPanel(parent); }

}}} // namespace Slic3r::D5X::Toolheads
