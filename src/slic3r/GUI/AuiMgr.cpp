#include "AuiMgr.hpp"

#include "GUI_App.hpp"
#ifdef D5X_ENABLE
#include "libslic3r/AppConfig.hpp"
#include "I18N.hpp"
#include "d5x/theme/gui/SidebarLayout.hpp" // D5X: sidebar width limits
#include <wx/utils.h>
#include <wx/dcbuffer.h>
#include <wx/dcclient.h>
#include <wx/window.h>
#include <algorithm>
#include <cstdlib>
#include <string>
#endif
#ifdef __WXGTK__
#include "LinuxDisplayBackend.hpp"
#endif

#include <wx/aui/dockart.h>
#include <wx/aui/floatpane.h>
#include <wx/aui/framemanager.h>
#include <wx/colour.h>
#include <wx/event.h>
#include <wx/gdicmn.h>

namespace Slic3r { namespace GUI {

namespace {

// TODO: listen on dark ui change
class FloatFrame : public wxAuiFloatingFrame
{
public:
    FloatFrame(wxWindow* parent, wxAuiManager* ownerMgr, const wxAuiPaneInfo& pane) : wxAuiFloatingFrame(parent, ownerMgr, pane)
    {
        wxGetApp().UpdateFrameDarkUI(this);
    }
};

#ifdef D5X_ENABLE
// The grip of the sidebar: a lighter bar over the whole height with three dots in the middle.
void d5x_draw_grip(wxDC& dc, wxWindow* window, const wxRect& rect)
{
    const bool dark = wxGetApp().dark_mode();
    dc.SetPen(*wxTRANSPARENT_PEN);
    dc.SetBrush(wxBrush(dark ? wxColour(38, 46, 48) : wxColour(206, 206, 206)));
    dc.DrawRectangle(rect);
    if (rect.height <= rect.width * 4)
        return; // a horizontal sash keeps the plain look
    const int inset = std::max(1, rect.width / 5);
    dc.SetBrush(wxBrush(dark ? wxColour(98, 110, 113) : wxColour(160, 165, 165)));
    dc.DrawRoundedRectangle(wxRect(rect.x + inset, rect.y + window->FromDIP(4), rect.width - 2 * inset, rect.height - window->FromDIP(8)), (rect.width - 2 * inset) / 2.);
    dc.SetBrush(wxBrush(dark ? wxColour(240, 244, 244) : wxColour(40, 46, 46)));
    const int d = std::max(2, window->FromDIP(3)), cx = rect.x + rect.width / 2, cy = rect.y + rect.height / 2, step = window->FromDIP(8);
    for (int i = -1; i <= 1; ++i)
        dc.DrawRectangle(cx - d / 2, cy + i * step - d / 2, d, d);
}

class GripArt : public wxAuiDefaultDockArt
{
public:
    void DrawSash(wxDC& dc, wxWindow* window, int orientation, const wxRect& rect) override
    {
        if (window == nullptr || rect.height <= rect.width * 4)
            wxAuiDefaultDockArt::DrawSash(dc, window, orientation, rect);
        else
            d5x_draw_grip(dc, window, rect);
    }
};
#endif

} // namespace

void AuiMgr::init(wxWindow* window)
{
    SetManagedWindow(window);
    SetDockSizeConstraint(1, 1);
#ifdef D5X_ENABLE
    SetArtProvider(new GripArt); // the manager owns it
    GetArtProvider()->SetMetric(wxAUI_DOCKART_SASH_SIZE, window->FromDIP(10));
#endif
#ifdef __WXGTK__
    // Floating and its docking hints need global pointer positions and window moves, which Wayland does not provide.
    if (is_running_on_wayland())
        SetFlags(GetFlags() & ~wxAUI_MGR_ALLOW_FLOATING);
#endif
    GetArtProvider()->SetMetric(wxAUI_DOCKART_CAPTION_SIZE, 18);
    GetArtProvider()->SetMetric(wxAUI_DOCKART_GRADIENT_TYPE, wxAUI_GRADIENT_NONE);
    apply_color_mode();
}

void AuiMgr::apply_color_mode()
{
    const bool     is_dark    = wxGetApp().dark_mode();
    const wxColour sash_color = is_dark ? wxColour(38, 46, 48) : wxColour(206, 206, 206);
    GetArtProvider()->SetColour(wxAUI_DOCKART_INACTIVE_CAPTION_COLOUR, sash_color);
    GetArtProvider()->SetColour(wxAUI_DOCKART_INACTIVE_CAPTION_TEXT_COLOUR, *wxWHITE);
    GetArtProvider()->SetColour(wxAUI_DOCKART_SASH_COLOUR, sash_color);
    GetArtProvider()->SetColour(wxAUI_DOCKART_BORDER_COLOUR, is_dark ? *wxBLACK : wxColour(165, 165, 165));
}

void AuiMgr::track_docked_size(wxWindow* window)
{
    window->Bind(wxEVT_IDLE, [this, window](wxIdleEvent& evt) {
        wxAuiPaneInfo& pane = GetPane(window);
        if (pane.IsOk() && pane.IsShown() && pane.IsDocked() && pane.rect.GetWidth() > 0 && pane.rect.GetHeight() > 0) {
            const bool horizontal = pane.dock_direction == wxAUI_DOCK_TOP || pane.dock_direction == wxAUI_DOCK_BOTTOM;
            pane.BestSize(horizontal ? pane.best_size.GetWidth() : pane.rect.GetWidth(),
                          horizontal ? pane.rect.GetHeight() : pane.best_size.GetHeight());
        }
        evt.Skip();
    });
}

#ifdef D5X_ENABLE
void AuiMgr::d5x_grip(wxWindow* sidebar, std::function<void(bool)> collapse)
{
    m_d5x_sidebar  = sidebar;
    m_d5x_collapse = std::move(collapse);
    wxWindow* frame = GetManagedWindow();
    m_d5x_strip     = new wxWindow(frame, wxID_ANY, wxDefaultPosition, wxSize(frame->FromDIP(10), -1));
    m_d5x_strip->SetBackgroundStyle(wxBG_STYLE_PAINT);
    m_d5x_strip->SetCursor(wxCursor(wxCURSOR_HAND));
    m_d5x_strip->SetToolTip(_L("Expand sidebar"));
    m_d5x_strip->Bind(wxEVT_PAINT, [this](wxPaintEvent&) {
        wxAutoBufferedPaintDC dc(m_d5x_strip);
        d5x_draw_grip(dc, m_d5x_strip, m_d5x_strip->GetClientRect());
    });
    m_d5x_strip->Bind(wxEVT_SIZE, [this](wxSizeEvent& e) { m_d5x_strip->Refresh(); e.Skip(); });
    m_d5x_strip->Bind(wxEVT_LEFT_UP, [this](wxMouseEvent&) {
        if (m_d5x_collapse)
            m_d5x_collapse(false);
    });
    AddPane(m_d5x_strip, wxAuiPaneInfo().Name("d5x_grip").Left().Layer(1).CaptionVisible(false).PaneBorder(false).CloseButton(false)
                             .Floatable(false).Movable(false).Fixed().MinSize(wxSize(frame->FromDIP(10), -1)).BestSize(wxSize(frame->FromDIP(10), -1)).Hide());
    // A double click on the sash beside the sidebar (the manager gets its mouse events from the managed window too).
    frame->Bind(wxEVT_LEFT_DCLICK, [this](wxMouseEvent& e) {
        wxAuiPaneInfo& pane = GetPane(m_d5x_sidebar);
        if (pane.IsOk() && pane.IsShown() && pane.IsDocked() && m_d5x_collapse) {
            const int  sash = GetArtProvider()->GetMetric(wxAUI_DOCKART_SASH_SIZE);
            const bool left = pane.dock_direction == wxAUI_DOCK_LEFT;
            const int  x    = e.GetX(), edge = left ? pane.rect.GetRight() : pane.rect.GetLeft();
            if (left ? (x >= edge - 2 && x <= edge + sash + 4) : (x <= edge + 2 && x >= edge - sash - 4)) {
                m_d5x_collapse(true);
                return;
            }
        }
        e.Skip();
    });
}

bool AuiMgr::d5x_show_strip(bool show)
{
    if (m_d5x_strip == nullptr)
        return false;
    wxAuiPaneInfo& strip   = GetPane(m_d5x_strip);
    wxAuiPaneInfo& sidebar = GetPane(m_d5x_sidebar);
    if (!strip.IsOk())
        return false;
    bool changed = false;
    if (sidebar.IsOk() && (sidebar.dock_direction == wxAUI_DOCK_LEFT || sidebar.dock_direction == wxAUI_DOCK_RIGHT) &&
        strip.dock_direction != sidebar.dock_direction) {
        strip.Direction(sidebar.dock_direction);
        changed = show;
    }
    if (strip.IsShown() != show || strip.IsFloating()) {
        strip.Dock().Show(show);
        changed = true;
    }
    return changed;
}

void AuiMgr::d5x_limit_sidebar_width(wxWindow* window)
{
    window->Bind(wxEVT_IDLE, [this, window](wxIdleEvent& evt) {
        evt.Skip();
        d5x_fit_sidebar_width(window);
    });
}

void AuiMgr::d5x_fit_sidebar_width(wxWindow* window)
{
    wxAuiPaneInfo& pane = GetPane(window);
    if (!pane.IsOk() || !pane.IsShown() || !pane.IsDocked() ||
        (pane.dock_direction != wxAUI_DOCK_LEFT && pane.dock_direction != wxAUI_DOCK_RIGHT))
        return;
    // not while a sash is being dragged: Update() would drop the drag
    if (wxGetMouseState().LeftIsDown())
        return;
    const int managed = GetManagedWindow()->GetClientSize().x;
    if (managed < window->FromDIP(500))
        return;
    const int em        = wxGetApp().em_unit();
    const int min_width = D5X::Theme::SIDEBAR_MIN_EM * em;
    const int max_width = std::max(min_width, managed * D5X::Theme::SIDEBAR_MAX_PERCENT / 100);
    for (size_t i = 0; i < m_docks.GetCount(); ++i) {
        wxAuiDockInfo& dock = m_docks.Item(i);
        if (dock.dock_direction != pane.dock_direction || dock.dock_layer != pane.dock_layer || dock.dock_row != pane.dock_row)
            continue;
        const int current = dock.size;
        if (m_d5x_wanted_width == 0) {
            // stored in tenths of the em unit
            const int stored   = std::atoi(wxGetApp().app_config->get("d5x_sidebar_width").c_str()) * em / 10;
            m_d5x_wanted_width = stored > 0 ? stored : current;
        } else if (m_d5x_applied_width != 0 && current != m_d5x_applied_width) { // dragged by the user
            m_d5x_wanted_width = std::clamp(current, min_width, max_width);
            wxGetApp().app_config->set("d5x_sidebar_width", std::to_string(m_d5x_wanted_width * 10 / std::max(1, em)));
        }
        // wxAuiManager keeps a dock at least as wide as the minimum of its pane plus the pane border (dock.min_size,
        // set by the last Update()). A target below that came back two pixels wider from every Update(), was "wrong"
        // again in the next idle event and was set again: the interface thread did nothing but lay out and paint the
        // window (97 % of a core, measured 2026-12-20), and a drag of the sash was dropped by the next Update().
        // It happened whenever the stored width was at the minimum, so for everybody after the minimum grew to 47 em.
        const int  lowest   = std::max(min_width, dock.min_size);
        const int  target   = std::clamp(m_d5x_wanted_width, lowest, std::max(lowest, max_width));
        const bool min_new  = pane.min_size.x != min_width;
        m_d5x_applied_width = current;
        // never the same request twice in a row: whatever else the manager makes of a size, it is asked once
        const bool tried    = !min_new && current == m_d5x_tried_from && target == m_d5x_tried_to;
        if ((current != target || min_new) && !tried) {
            m_d5x_tried_from = current;
            m_d5x_tried_to   = target;
            pane.MinSize(min_width, pane.min_size.y);
            dock.size = target;
            Update(); // `dock` is not valid after this
            for (size_t j = 0; j < m_docks.GetCount(); ++j) {
                const wxAuiDockInfo& d = m_docks.Item(j);
                if (d.dock_direction == pane.dock_direction && d.dock_layer == pane.dock_layer && d.dock_row == pane.dock_row)
                    m_d5x_applied_width = d.size;
            }
        }
        return;
    }
}
#endif

wxAuiPaneInfo AuiMgr::sidebar_pane_info()
{
    return wxAuiPaneInfo()
        .Name("sidebar")
        .Left()
        .CloseButton(false)
        .TopDockable(false)
        .BottomDockable(false)
#ifdef D5X_ENABLE
        // A6 (Tom 22.12.): the sidebar never leaves the window. Dragged by its bar it became a window of its own
        // (a floating frame); the sidebar is resized at its edge, it is not meant to be moved.
        .Floatable(false)
        .BestSize(wxSize(47 * wxGetApp().em_unit(), 90 * wxGetApp().em_unit())); // D5X: AP3, wider by the icon rail
#else
        .BestSize(wxSize(39 * wxGetApp().em_unit(), 90 * wxGetApp().em_unit()));
#endif
}

wxAuiFloatingFrame* AuiMgr::CreateFloatingFrame(wxWindow* parent, const wxAuiPaneInfo& pane)
{
    return new FloatFrame(parent, this, pane);
}

}} // namespace Slic3r::GUI
