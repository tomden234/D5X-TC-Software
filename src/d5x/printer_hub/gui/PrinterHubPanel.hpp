// D5XSlicer (DTC) - printer hub tab "Druckerzentrale" (AP2).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// The tab shows resources/d5x/web/hub/index.html in a web view. The page sends commands as script
// messages (window.wx.postMessage) and gets hello, state, response and toast messages through
// window.d5xHub.receive(); the protocol is in ../HubBridge.hpp. Its HTTP requests go to the selected
// printer only, off the UI thread. The anteach assistant, the service dialogs, printing a plate or a
// file and the connection settings stay native windows, opened by the page.
#pragma once

#include <map>
#include "HubConnection.hpp"
#include "d5x/printer_hub/HubBridge.hpp"

#include <boost/filesystem/path.hpp>
#include <wx/panel.h>
#include <wx/timer.h>

#include <atomic>
#include <functional>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <utility>
#include <vector>

class wxStaticText;
class wxWebView;
class wxWebViewEvent;
class Notebook; // Orca's tab book (src/slic3r/GUI/Notebook.hpp), global namespace

namespace Slic3r {
namespace D5X {
namespace hub {
namespace gui {

class PrinterHubPanel : public wxPanel
{
public:
    static constexpr const char *TAB_ID = "d5x_printer_hub";

    PrinterHubPanel(wxWindow *parent);
    ~PrinterHubPanel() override;

    void connect_from_settings();
    void open_anteach(int start_step = 0);
    void open_anteach_tool(int tool); // the assistant at the dock of this tool (0..7)

    std::shared_ptr<HubConnection> connection() const { return m_conn; }

private:
    void on_tick();
    void watch_address(); // another printer or address was chosen: follow it

    // web view
    void create_view();
    void show_notice(const wxString &text);
    void on_script_message(wxWebViewEvent &event);
    void handle(const std::string &text);
    void send(const nlohmann::json &message);
    void toast(const char *kind, const wxString &text);
    void push_hello();
    void push_state();
    void deliver_responses();

    HelloInfo hello_info() const;
    StateInfo state_info() const;

    // commands of the page
    void do_request(const nlohmann::json &message);
    void do_open(const nlohmann::json &message);
    bool select_printer(const std::string &id);
    void set_option(const nlohmann::json &message);
    void open_service(const std::string &service);
    void open_device_tab();
    void on_print_plate();
    void on_print_file();
    void run_job(const std::string &what, std::function<std::string()> job); // returns error text or ""

    std::shared_ptr<HubConnection> m_conn;
    std::shared_ptr<IHttp>         m_http{make_default_http()};
    RequestRunner                  m_requests;
    wxTimer                        m_timer;
    unsigned                       m_tick{0};
    bool                           m_auto_tried{false};
    std::string                    m_url, m_key, m_twin_url; // what m_conn was connected with
    LinkState                      m_last_link{LinkState::stopped};

    wxWebView    *m_view{nullptr};
    wxStaticText *m_notice{nullptr};
    bool          m_view_failed{false};
    bool          m_page_ready{false};
    unsigned      m_waiting{0}; // half seconds without "ready"
    unsigned      m_ready_tick{0};
    std::string   m_last_hello, m_last_state;

    std::thread                              m_job;
    std::atomic<bool>                        m_job_busy{false};
    std::atomic<bool>                        m_job_cancel{false};
    std::atomic<int>                         m_upload_percent{-1};
    std::mutex                               m_job_mutex;
    std::vector<std::pair<bool, std::string>> m_job_results; // ok, error text
};

// D5X hook (MainFrame::init_tabpanel): adds the tab after Orca's "Device" tab.
void add_printer_hub_tab(::Notebook *book);
// "Bambu" tab: nozzles and AMS filament of the connected Bambu Lab printer.
void add_bambu_info_tab(::Notebook *book);

// D5X hook (Plater::send_gcode_legacy, AP13): false = the user stops because the waste bin is too full.
bool confirm_station_bin(const std::string &gcode_path);

// D5X hook (Plater::send_gcode_legacy and "Print file"): false = the user stops because a spool is too small.
// used_g: filament of the print per tool, host: print_host of the printer preset (may be empty).
bool confirm_spools(const std::map<int, double> &used_g, const std::string &host, const std::string &api_key);
bool confirm_spools_of_plate(int plate_idx, const std::string &host, const std::string &api_key);
// What the print dialog needs to know about the printer. No answer: not busy, time-lapse on.
struct PrinterNow
{
    bool busy{false}; // printing or paused, or unknown
    bool unknown{false}; // the printer did not answer the state query
    std::string file; // the running file
    bool lapse{true}; // time-lapse setting of the watcher service
};
PrinterNow query_printer(const std::string &host, const std::string &api_key);
// lapse: -1 unchanged, else 0/1. calibrate_docks not empty: the next PRINT_START measures everything and these tools.
void set_print_options(const std::string &host, const std::string &api_key, int lapse, const std::vector<int> &calibrate_docks);
// D5X hook (Plater::send_gcode_legacy): the running file cannot be overwritten, so upload_name gets a suffix;
// asks to delete old G-code files when the printer is nearly full.
void prepare_upload(const std::string &host, const std::string &api_key, boost::filesystem::path &upload_name);
// Puts an uploaded file at the end of Moonraker's queue. Blocking; call it off the interface thread.
void queue_print(const std::string &host, const std::string &api_key, const std::string &file);

} // namespace gui
} // namespace hub
} // namespace D5X
} // namespace Slic3r
