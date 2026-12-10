// D5XSlicer (DTC) - tab "Zeichnen": a picture becomes pen lines for the pen tool T9.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// The tab shows resources/d5x/web/zeichnen/index.html in a web view. The page does all the work (picture ->
// lines -> G-code, png2plot.js); it sends {d5x: "zeichnen", cmd: "ready"} and {cmd: "save", name, gcode},
// the panel answers with the light/dark theme and saves the G-code through a native file dialog.
#pragma once

#include <wx/panel.h>

#include <string>

class wxStaticText;
class wxWebView;
class wxWebViewEvent;
class Notebook; // Orca's tab book (src/slic3r/GUI/Notebook.hpp), global namespace

namespace Slic3r {
namespace D5X {
namespace hub {
namespace gui {

class DrawPanel : public wxPanel
{
public:
    static constexpr const char *TAB_ID = "d5x_draw";

    explicit DrawPanel(wxWindow *parent);

private:
    void create_view();
    void on_script_message(wxWebViewEvent &event);
    void handle(const std::string &text);
    void save(const std::string &name, const std::string &gcode);
    void run(const std::string &script);
    void push_theme();
    void toast(const wxString &text);

    wxWebView    *m_view{nullptr};
    wxStaticText *m_notice{nullptr};
    bool          m_tried{false};
};

// true for the drawing page itself (file:// .../d5x/web/zeichnen/index.html, query and anchor ignored)
bool is_draw_page_url(const std::string &url);

// D5X hook (MainFrame::init_tabpanel): adds the tab "Zeichnen" after the printer hub.
void add_draw_tab(::Notebook *book);

} // namespace gui
} // namespace hub
} // namespace D5X
} // namespace Slic3r
