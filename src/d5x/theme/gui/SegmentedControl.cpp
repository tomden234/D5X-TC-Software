// D5XSlicer (D5X-TC) - labelled segmented control, see SegmentedControl.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "SegmentedControl.hpp"

#include "slic3r/GUI/Widgets/Label.hpp"
#include "slic3r/GUI/Widgets/StateColor.hpp"

#include <wx/dcbuffer.h>
#include <wx/settings.h>

#include <algorithm>

namespace Slic3r { namespace D5X { namespace Theme {

int segment_at(int width, int x, int count)
{
    if (width <= 0 || count <= 0)
        return 0;
    return std::clamp(x * count / width, 0, count - 1);
}

int segments_width(wxWindow *win, const std::vector<wxString> &labels)
{
    int widest = 0;
    for (const wxString &label : labels) {
        int w = 0, h = 0;
        win->GetTextExtent(label, &w, &h, nullptr, nullptr, &::Label::Body_12);
        widest = std::max(widest, w);
    }
    return int(labels.size()) * (widest + win->FromDIP(14));
}

int segments_height(wxWindow *win)
{
    int w = 0, h = 0;
    win->GetTextExtent(wxString("Xg"), &w, &h, nullptr, nullptr, &::Label::Body_12);
    return std::max(win->FromDIP(24), h + win->FromDIP(8));
}

void draw_segments(wxWindow *win, wxDC &dc, const wxRect &rect, const std::vector<wxString> &labels, int selected, bool enabled)
{
    const int n = int(labels.size());
    if (n == 0 || rect.width <= 0 || rect.height <= 0)
        return;
    // Orca colours: the D5X theme translates them for light and dark (accent = petrol).
    const wxColour track  = StateColor::darkModeColorFor(wxColour("#EEEEEE"));
    const wxColour line   = StateColor::darkModeColorFor(wxColour("#CECECE"));
    const wxColour accent = StateColor::darkModeColorFor(wxColour("#009688"));
    const wxColour text   = StateColor::darkModeColorFor(wxColour(enabled ? "#262E30" : "#ACACAC"));
    const int      radius = win->FromDIP(7);

    dc.SetPen(wxPen(line, 1));
    dc.SetBrush(wxBrush(track));
    dc.DrawRoundedRectangle(rect, radius);

    for (int i = 0; i < n; ++i) {
        const int left = rect.x + rect.width * i / n, right = rect.x + rect.width * (i + 1) / n;
        wxRect    cell(left, rect.y, right - left, rect.height);
        if (i == selected) {
            wxRect thumb = cell;
            thumb.Deflate(win->FromDIP(2));
            dc.SetPen(*wxTRANSPARENT_PEN);
            dc.SetBrush(wxBrush(enabled ? accent : line));
            dc.DrawRoundedRectangle(thumb, radius - win->FromDIP(2));
        } else if (i > 0 && i - 1 != selected) {
            dc.SetPen(wxPen(line, 1));
            dc.DrawLine(left, rect.y + win->FromDIP(5), left, rect.GetBottom() - win->FromDIP(5));
        }
        wxFont font = i == selected ? ::Label::Head_12 : ::Label::Body_12;
        dc.SetFont(font);
        wxSize size = dc.GetTextExtent(labels[i]);
        while (size.x > cell.width - win->FromDIP(6) && font.GetPointSize() > 6) {
            font.SetPointSize(font.GetPointSize() - 1);
            dc.SetFont(font);
            size = dc.GetTextExtent(labels[i]);
        }
        dc.SetTextForeground(i == selected && enabled ? wxColour(255, 255, 255) : text);
        dc.DrawText(labels[i], cell.x + (cell.width - size.x) / 2, cell.y + (cell.height - size.y) / 2);
    }
}

SegmentedControl::SegmentedControl(wxWindow *parent, std::vector<wxString> labels, std::function<void(int)> on_click)
    : wxPanel(parent, wxID_ANY), m_labels(std::move(labels)), m_on_click(std::move(on_click))
{
    SetBackgroundStyle(wxBG_STYLE_PAINT);
    SetCursor(wxCursor(wxCURSOR_HAND));
    Bind(wxEVT_PAINT, [this](wxPaintEvent &) {
        wxAutoBufferedPaintDC dc(this);
        dc.SetBackground(wxBrush(StateColor::darkModeColorFor(*wxWHITE)));
        dc.Clear();
        draw_segments(this, dc, GetClientRect(), m_labels, m_selection, IsThisEnabled());
    });
    Bind(wxEVT_SIZE, [this](wxSizeEvent &e) { Refresh(); e.Skip(); });
    Bind(wxEVT_LEFT_UP, [this](wxMouseEvent &e) {
        if (IsThisEnabled() && GetClientRect().Contains(e.GetPosition()) && m_on_click)
            m_on_click(segment_at(GetClientSize().x, e.GetX(), int(m_labels.size())));
    });
    Bind(wxEVT_MOTION, [this](wxMouseEvent &e) {
        const int i = segment_at(GetClientSize().x, e.GetX(), int(m_labels.size()));
        if (i != m_hover && i < int(m_tips.size())) {
            m_hover = i;
            SetToolTip(m_tips[i]);
        }
        e.Skip();
    });
    rescale();
}

void SegmentedControl::set_selection(int selection)
{
    if (selection != m_selection) {
        m_selection = selection;
        Refresh();
    }
}

void SegmentedControl::rescale()
{
    SetMinSize(wxSize(FromDIP(60), segments_height(this)));
    Refresh();
}

}}} // namespace Slic3r::D5X::Theme
