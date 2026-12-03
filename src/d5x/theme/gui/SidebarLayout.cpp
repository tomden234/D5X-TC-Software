// D5XSlicer (D5X-TC) - AP3 sidebar layout, see SidebarLayout.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "SidebarLayout.hpp"

#include "slic3r/GUI/GUI_App.hpp"
#include "slic3r/GUI/I18N.hpp"
#include "slic3r/GUI/MainFrame.hpp"
#include "slic3r/GUI/Notebook.hpp"
#include "slic3r/GUI/ParamsPanel.hpp"
#include "slic3r/GUI/Plater.hpp"
#include "slic3r/GUI/Widgets/StateColor.hpp"
#include "slic3r/GUI/wxExtensions.hpp"

#include "d5x/MachineFeatures.hpp"

#include <wx/dcclient.h>
#include <wx/panel.h>
#include <wx/sizer.h>

#include <algorithm>
#include <functional>

namespace Slic3r { namespace D5X { namespace Theme {

namespace {

// Sizes in device independent pixels: distance window edge - card, card - content, card radius.
constexpr int EDGE = 6, INSET = 4, RADIUS = 10;
const char   *APP_BACKGROUND = "#EFF1F0"; // token bg_app, translated for the dark theme by the theme table

void draw_card(wxWindow *win, wxDC &dc, const wxRect &rect)
{
    const wxColour panel = StateColor::darkModeColorFor(*wxWHITE);
    dc.SetPen(*wxTRANSPARENT_PEN);
    dc.SetBrush(wxBrush(panel));
    dc.DrawRoundedRectangle(rect, win->FromDIP(RADIUS));
}

void clear(wxWindow *win, wxDC &dc)
{
    dc.SetBackground(wxBrush(StateColor::darkModeColorFor(wxColour(APP_BACKGROUND))));
    dc.Clear();
    (void) win;
}

void make_cards(wxPanel *scrolled, wxSizer *sizer, const std::vector<wxWindow *> &titles)
{
    const int margin = scrolled->FromDIP(EDGE + INSET);
    // side margins; a vertical border that already exists keeps its sides
    for (wxSizerItem *item : sizer->GetChildren()) {
        int flag = item->GetFlag();
        if (item->GetBorder() == 0)
            flag &= ~(wxTOP | wxBOTTOM);
        item->SetFlag(flag | wxLEFT | wxRIGHT);
        item->SetBorder(margin);
    }
    for (size_t i = titles.size(); i-- > 0;) {
        size_t pos = 0;
        for (wxSizerItem *item : sizer->GetChildren()) {
            if (item->GetWindow() == titles[i])
                break;
            ++pos;
        }
        if (pos < sizer->GetItemCount())
            sizer->InsertSpacer(pos, scrolled->FromDIP(EDGE + INSET + (i > 0 ? INSET : 0)));
    }
    sizer->AddSpacer(scrolled->FromDIP(EDGE + INSET));

    scrolled->SetBackgroundColour(wxColour(APP_BACKGROUND));
    GUI::wxGetApp().UpdateDarkUI(scrolled);
    scrolled->Bind(wxEVT_PAINT, [scrolled, titles](wxPaintEvent &) {
        wxPaintDC dc(scrolled);
        clear(scrolled, dc);
        const int edge = scrolled->FromDIP(EDGE), inset = scrolled->FromDIP(INSET);
        const wxSize size = scrolled->GetClientSize();
        for (size_t i = 0; i < titles.size(); ++i) {
            const int top    = titles[i]->GetPosition().y - inset;
            const int bottom = i + 1 < titles.size() ? titles[i + 1]->GetPosition().y - inset - edge : size.y - edge;
            if (bottom > top)
                draw_card(scrolled, dc, wxRect(edge, top, size.x - 2 * edge, bottom - top));
        }
    });
    scrolled->Bind(wxEVT_SIZE, [scrolled](wxSizeEvent &e) { scrolled->Refresh(); e.Skip(); });
    for (wxWindow *title : titles) // a section was folded or grew
        title->Bind(wxEVT_MOVE, [scrolled](wxMoveEvent &e) { scrolled->Refresh(); e.Skip(); });
}

wxPanel *make_rail(wxWindow *sidebar, const std::vector<wxWindow *> &titles)
{
    auto *rail = new wxPanel(sidebar, wxID_ANY);
    rail->SetMinSize(wxSize(rail->FromDIP(RAIL_WIDTH), -1));
    rail->SetBackgroundColour(wxColour(APP_BACKGROUND));
    GUI::wxGetApp().UpdateDarkUI(rail);

    auto *sizer = new wxBoxSizer(wxVERTICAL);
    sizer->AddSpacer(rail->FromDIP(EDGE + 10));
    auto add = [&](const std::string &icon, const wxString &tip, std::function<void()> action) {
        auto *btn = new ScalableButton(rail, wxID_ANY, icon, wxEmptyString, wxDefaultSize, wxDefaultPosition,
                                       wxBU_EXACTFIT | wxNO_BORDER, false, 20);
        btn->SetBackgroundColour(*wxWHITE);
        GUI::wxGetApp().UpdateDarkUI(btn);
        btn->SetToolTip(tip);
        btn->Bind(wxEVT_BUTTON, [action](wxCommandEvent &) { action(); });
        // 32 px is the row height of the layout, which also makes the targets easy to hit on a touch screen
        btn->SetMinSize(rail->FromDIP(wxSize(32, 32)));
        sizer->Add(btn, 0, wxALIGN_CENTER_HORIZONTAL | wxBOTTOM, rail->FromDIP(10));
        return btn;
    };
    // A click on the title bar folds a section; the rail sends the same click.
    auto fold = [](wxWindow *title) {
        return [title] {
            wxMouseEvent e(wxEVT_LEFT_DOWN);
            e.SetEventObject(title);
            title->GetEventHandler()->ProcessEvent(e);
        };
    };
    if (titles.size() > 1) {
        add("printer", _L("Printer"), fold(titles[0]));
        add("filament", _L("Filament"), fold(titles[1]));
    }
    add("d5x_rail_objects", _L("Objects"), [] {
        if (GUI::ParamsPanel *params = GUI::wxGetApp().mainframe->m_param_panel)
            params->switch_to_object();
    });
    add("process", _L("Process"), [] {
        if (GUI::ParamsPanel *params = GUI::wxGetApp().mainframe->m_param_panel)
            params->switch_to_global();
    });
    if (MachineFeatures::current().tilting())
    add("d5x_rail_tilt", _L("5 Axes"), [] {
        // tab of AP7, see src/d5x/gui/FiveAxisPanel.hpp; does nothing in a build without it
        Notebook *tabs = GUI::wxGetApp().mainframe->m_tabpanel;
        if (tabs->FindPageByName("d5x_five_axis") != wxNOT_FOUND)
            GUI::wxGetApp().mainframe->select_tab(wxString("d5x_five_axis"));
    });
    add("search", _L("Search"), [] { GUI::wxGetApp().sidebar().search(); });
    sizer->AddStretchSpacer(1);
    add("settings", _L("Preferences"), [] { GUI::wxGetApp().open_preferences(); });
    sizer->AddSpacer(rail->FromDIP(EDGE));
    rail->SetSizer(sizer);

    rail->Bind(wxEVT_PAINT, [rail](wxPaintEvent &) {
        wxPaintDC dc(rail);
        clear(rail, dc);
        const int    edge = rail->FromDIP(EDGE);
        const wxSize size = rail->GetClientSize();
        draw_card(rail, dc, wxRect(edge, edge, size.x - edge, size.y - 2 * edge));
    });
    rail->Bind(wxEVT_SIZE, [rail](wxSizeEvent &e) { rail->Refresh(); e.Skip(); });
    return rail;
}

} // namespace

void setup_sidebar(wxWindow *sidebar, wxSizer *sidebar_sizer, wxPanel *scrolled, wxSizer *scrolled_sizer,
                   const std::vector<wxWindow *> &titles)
{
    std::vector<wxWindow *> cards;
    std::copy_if(titles.begin(), titles.end(), std::back_inserter(cards), [](wxWindow *w) { return w != nullptr; });
    make_cards(scrolled, scrolled_sizer, cards);

    sidebar_sizer->Detach(scrolled);
    auto *row = new wxBoxSizer(wxHORIZONTAL);
    row->Add(make_rail(sidebar, cards), 0, wxEXPAND);
    row->Add(scrolled, 1, wxEXPAND);
    sidebar_sizer->Add(row, 1, wxEXPAND);
}

}}} // namespace Slic3r::D5X::Theme
