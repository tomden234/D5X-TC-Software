// D5XSlicer (DTC) - AP3: layout "V3 Luftig" of the left sidebar (cards and a slim icon rail) and
// its adaption to the window size: the sidebar scrolls as a whole when the window is too small, the
// process settings keep a minimum height, the filament lists can be folded and resized by dragging.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

class wxPanel;
class wxScrolledWindow;
class wxSizer;
class wxWindow;

namespace Slic3r { namespace D5X { namespace Theme {

// Width of the rail in device independent pixels. The sidebar pane is made wider by this amount.
constexpr int RAIL_WIDTH = 48;

// Limits of the sidebar width: at least this many em units, at most this share of the window width.
// At 45 em the process card, its tab row and the "Details" button were cut off on the right by 18 px (Punkt 1,
// measured 2026-12-20); the minimum went up to 47 em. Since 21.12. (Tom: "every width, nothing cut off") the rows
// follow the width themselves (ParamsPanel, SpeedBar), so the sidebar can be drawn down to 30 em (300 px at 100 %).
constexpr int SIDEBAR_MIN_EM      = 30;
constexpr int SIDEBAR_MAX_PERCENT = 45;

// Windows of the sidebar whose size or visibility the layout manages. Null pointers are allowed.
struct SidebarSections
{
    wxWindow         *printer_title   = nullptr;
    wxWindow         *printer_content = nullptr;
    wxWindow         *filament_title  = nullptr;
    wxWindow         *filament_area   = nullptr; // everything below the filament title
    wxScrolledWindow *filament_list   = nullptr;
    wxWindow         *mixed_title     = nullptr; // title row of the mixed filaments
    wxWindow         *mixed_label     = nullptr; // the labelled line in it
    wxScrolledWindow *mixed_list      = nullptr;
    wxWindow         *process_title   = nullptr;
    wxWindow         *params_panel    = nullptr; // process settings
    wxSizer          *object_sizer    = nullptr; // object list (view "Objects")
};

// The sidebar shows one of three pages, chosen with the tabs above it.
enum SidebarTab { PRINTER_TAB = 0, FILAMENT_TAB = 1, PROCESS_TAB = 2 };

// Shows a page of the sidebar and remembers it. Does nothing before setup_sidebar().
void show_sidebar_tab(SidebarTab tab);

// Opens the (by default folded) list of the mixed filaments, e.g. after the user added one.
void unfold_mixed(wxWindow *sidebar);

// Called once at the end of the Sidebar constructor. The title bars of the sections (printer,
// filament, process) each start a new card and a tab page. `scrolled` moves into a scrolling view inside
// `sidebar`; its children and Orca's own show/hide and layout code stay as they are.
void setup_sidebar(wxWindow *sidebar, wxSizer *sidebar_sizer, wxPanel *scrolled, wxSizer *scrolled_sizer,
                   const SidebarSections &sections);

// Sizes the lists and the scrolling view again. Called after Orca set list sizes of its own.
void refit_sidebar(wxWindow *sidebar);

}}} // namespace Slic3r::D5X::Theme
