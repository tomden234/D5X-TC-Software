// D5XSlicer (DTC) - tab "Zeichnen": a picture becomes pen lines for the pen tool T5.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// The tab shows resources/d5x/web/zeichnen/index.html in a web view. The page does all the work (picture ->
// lines -> G-code, png2plot.js); it sends {d5x: "zeichnen", cmd: "ready"} and {cmd: "save", name, gcode} and {cmd: "send", name, gcode},
// the panel answers with the light/dark theme, saves the G-code through a native file dialog, or ("send") uploads it to the
// selected printer (Moonraker/Klipper, e.g. the phantom printer of the twin) and starts it after a yes/no question.
// The page asks before it starts a drawing ({cmd: "send", confirmed: true}), then shows the drawing while it runs: it
// polls {cmd: "status"} and sends {cmd: "steuern", was: "pause" | "resume" | "cancel"}. Status and control are only for
// the drawing it started: a queued drawing (printer busy) opens no live view, another job is never touched.
// {cmd: "kameras"} asks for the pictures of K1 + K2 and their camera models; they are fetched off the UI thread from the
// selected printer (the phantom printer of the twin gives its nominal camera poses at /phantom/cameras) and handed to
// the page as data URLs, so the page needs no network access of its own.
#pragma once

#include <wx/panel.h>

#include <atomic>
#include <string>
#include <thread>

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
    ~DrawPanel() override;

    // Ctrl+I: choose a picture (native dialog) and put it on the bed
    void import_image();

private:
    void create_view();
    void on_script_message(wxWebViewEvent &event);
    void handle(const std::string &text);
    void save(const std::string &name, const std::string &gcode);
    void send(const std::string &name, const std::string &gcode, bool confirmed);
    void sent(bool ok, const wxString &text);
    void control(const std::string &what);
    void fetch_status();
    void fetch_cameras();
    void run(const std::string &script);
    void push_theme();
    void toast(const wxString &text);

    wxWebView    *m_view{nullptr};
    wxStaticText *m_notice{nullptr};
    bool          m_tried{false};
    // one worker each: a slow camera picture or status answer must not block sending, pause or stop
    std::thread       m_job;        // cameras
    std::atomic<bool> m_busy{false};
    std::thread       m_send_job;   // send, pause, resume
    std::atomic<bool> m_sending{false};
    std::thread       m_stop_job;   // cancel: never waits for the others
    std::atomic<bool> m_stopping{false};
    std::string       m_drawing;    // print_stats.filename of the drawing this tab started (UI thread)
    std::thread       m_status_job;
    std::atomic<bool> m_asking{false};
};

// true for the drawing page itself (file:// .../d5x/web/zeichnen/index.html, query and anchor ignored)
bool is_draw_page_url(const std::string &url);

// D5X hook (MainFrame::init_tabpanel): adds the tab "Zeichnen" after the printer hub.
void add_draw_tab(::Notebook *book);

// D5X hook (MainFrame, Ctrl+I): when the drawing tab is open, imports a picture there and returns true
bool draw_tab_import(::Notebook *book);

} // namespace gui
} // namespace hub
} // namespace D5X
} // namespace Slic3r
