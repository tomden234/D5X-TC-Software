// D5XSlicer (D5X-TC) - labelled segmented control ("Einfach | Erweitert | Experte" and the speed modes).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

#include <wx/panel.h>

#include <functional>
#include <vector>

class wxDC;

namespace Slic3r { namespace D5X { namespace Theme {

// Equal segments with one label each. `selected` < 0: nothing selected. A label that does not fit
// its segment is drawn in a smaller font, so nothing is cut at any width.
void draw_segments(wxWindow *win, wxDC &dc, const wxRect &rect, const std::vector<wxString> &labels, int selected, bool enabled);
// Segment under the position x of a control of the given width.
int segment_at(int width, int x, int count);
// Width at which all labels fit in the normal font.
int segments_width(wxWindow *win, const std::vector<wxString> &labels);
// Row height of the control in pixels (follows the font).
int segments_height(wxWindow *win);

class SegmentedControl : public wxPanel
{
public:
    SegmentedControl(wxWindow *parent, std::vector<wxString> labels, std::function<void(int)> on_click);

    void set_selection(int selection);
    int  selection() const { return m_selection; }
    void set_tooltips(std::vector<wxString> tips) { m_tips = std::move(tips); }
    void rescale();

private:
    std::vector<wxString>    m_labels, m_tips;
    std::function<void(int)> m_on_click;
    int                      m_selection{-1};
    int                      m_hover{-1};
};

}}} // namespace Slic3r::D5X::Theme
