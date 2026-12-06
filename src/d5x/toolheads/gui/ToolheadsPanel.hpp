// D5XSlicer (D5X-TC) - tab "Toolheads": the eight tools, their filaments and nozzles.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// The page is resources/d5x/web/toolheads.html in a web view. It gets the state as JSON
// (window.d5xToolheads.receive) and sends commands as script messages (window.wx.postMessage);
// ToolheadsBridge turns them into OrcaSlicer changes. While the tab is visible the state is compared
// twice a second, so changes made in the sidebar or by slicing show up without further hooks.
#pragma once

#include "ToolheadsBridge.hpp"

#include <wx/panel.h>
#include <wx/timer.h>

#include <cstddef>
#include <memory>
#include <string>

class Notebook; // Orca's tab book (src/slic3r/GUI/Notebook.hpp), global namespace
class wxWebView;
class wxWebViewEvent;

namespace Slic3r { namespace D5X { namespace Toolheads {

class ToolheadsPanel : public wxPanel
{
public:
    static constexpr const char *TAB_ID = "d5x_toolheads";

    explicit ToolheadsPanel(wxWindow *parent);
    ~ToolheadsPanel() override;

private:
    void on_tick();
    void create_view();
    void on_script_message(wxWebViewEvent &event);
    void handle(const std::string &text);
    void push_state();
    void auto_detect(); // new or resized models on the plate: look for fine details and say so

    wxTimer                          m_timer;
    wxWebView                       *m_view = nullptr;
    std::unique_ptr<ToolheadsBridge> m_bridge;
    std::string                      m_last_state;
    bool                             m_page_ready = false;
    unsigned                         m_ticks      = 0;
    std::string                      m_auto_seen, m_auto_done;
};

// Inserts the tab at `position` (right after "Prepare"). Does nothing when it exists already.
void insert_toolheads_tab(::Notebook *book, std::size_t position);

}}} // namespace Slic3r::D5X::Toolheads
