#pragma once

#include <wx/aui/framemanager.h>
#ifdef D5X_ENABLE
#include <functional>
#endif

namespace Slic3r { namespace GUI {

// The wxAuiManager behind Orca's docked sidebars: Orca's caption and sash art in both themes,
// floating frames that follow the app theme, and no floating on Wayland.
class AuiMgr : public wxAuiManager
{
public:
    // Manages `window`, whose own wxEVT_SIZE handlers must Skip().
    void init(wxWindow* window);
    // Captions, sashes and borders in the current theme.
    void apply_color_mode();
    // Keeps the docked size of `window`'s pane in its best_size, which re-docking and a saved layout
    // use: wxAUI does not record a dragged sash there.
    void track_docked_size(wxWindow* window);

    // A tab's sidebar pane: docked left by default, movable to the right or floating, no close button.
    static wxAuiPaneInfo sidebar_pane_info();

    wxAuiFloatingFrame* CreateFloatingFrame(wxWindow* parent, const wxAuiPaneInfo& pane) override;

#ifdef D5X_ENABLE
    // D5X: keeps the docked width of `window`'s pane between a minimum and a share of the window width.
    // The width the user dragged is remembered and comes back when the window grows again.
    void d5x_limit_sidebar_width(wxWindow* window);
    // D5X (Tom 2026-12-20, Seitenleiste, Auswahl A): the sash beside the sidebar is a visible grip. Dragging it
    // changes the width, a double click collapses the sidebar. While the sidebar is collapsed a narrow strip with
    // the same grip stands in its place; a click on it brings the sidebar back.
    void d5x_grip(wxWindow* sidebar, std::function<void(bool)> collapse);
    // Shows or hides the strip; true when that changed and Update() is due.
    bool d5x_show_strip(bool show);

private:
    wxWindow*                 m_d5x_sidebar{nullptr};
    wxWindow*                 m_d5x_strip{nullptr};
    bool                      m_d5x_strip_hover{false};   // A14: dots only while the mouse is over the collapsed strip
    std::function<void(bool)> m_d5x_collapse;
    void d5x_fit_sidebar_width(wxWindow* window);
    int  m_d5x_applied_width{0};
    int  m_d5x_wanted_width{0};
    int  m_d5x_tried_from{-1}; // dock width and target of the last Update() of d5x_fit_sidebar_width()
    int  m_d5x_tried_to{-1};
#endif
};

}} // namespace Slic3r::GUI
