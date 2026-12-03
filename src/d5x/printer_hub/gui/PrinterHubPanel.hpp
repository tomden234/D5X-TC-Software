// D5XSlicer (D5X-TC) - printer hub tab "Druckerzentrale" (AP2).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Status, temperatures (bed 2 zones, chamber, 8 tools), position and D5X state, two cameras from
// Moonraker's webcam list, print job (print the plate via Orca's Print flow, print a file via Orca's
// Moonraker PrintHost class, pause/resume/cancel) and the anteach assistant.
// Placeholder style only (Tom chooses the design on 2026-12-03, theme = AP3); layout after the
// D2 sketch V1 "Geraet".
#pragma once

#include "HubConnection.hpp"

#include <wx/panel.h>
#include <wx/timer.h>

#include <array>
#include <atomic>
#include <memory>
#include <thread>

class wxButton;
class wxGauge;
class wxStaticText;
class wxTextCtrl;
class Notebook; // Orca's tab book (src/slic3r/GUI/Notebook.hpp), global namespace

namespace Slic3r {
namespace D5X {
namespace hub {
namespace gui {

class CameraView;

class PrinterHubPanel : public wxPanel
{
public:
    static constexpr const char *TAB_ID = "d5x_printer_hub";

    PrinterHubPanel(wxWindow *parent);
    ~PrinterHubPanel() override;

    void connect_from_settings();
    void open_anteach(int start_step = 0);

    std::shared_ptr<HubConnection> connection() const { return m_conn; }

private:
    void build();
    void refresh(bool force = false);
    void on_print_plate();
    void on_print_file();
    void run_job(const std::string &what, std::function<std::string()> job); // returns error text or ""

    std::shared_ptr<HubConnection> m_conn;
    wxTimer                        m_timer;
    unsigned                       m_last_gen{~0u};
    bool                           m_auto_tried{false};

    wxStaticText *m_address{nullptr};
    wxStaticText *m_link{nullptr};
    wxButton     *m_btn_connect{nullptr};
    wxButton     *m_btn_disconnect{nullptr};
    wxButton     *m_btn_anteach{nullptr};
    std::array<CameraView *, 2> m_cams{};
    wxStaticText *m_job_file{nullptr};
    wxStaticText *m_job_state{nullptr};
    wxGauge      *m_gauge{nullptr};
    wxButton     *m_btn_pause{nullptr};
    wxButton     *m_btn_resume{nullptr};
    wxButton     *m_btn_cancel{nullptr};
    wxButton     *m_btn_print_plate{nullptr};
    wxButton     *m_btn_print_file{nullptr};
    wxTextCtrl   *m_log{nullptr};
    std::array<wxStaticText *, 11> m_temps{}; // bed inner, bed outer, chamber, T0..T7
    std::array<wxStaticText *, 11> m_temp_names{};
    wxStaticText *m_motion{nullptr};
    wxStaticText *m_d5x{nullptr};
    wxStaticText *m_twin{nullptr};
    wxStaticText *m_station{nullptr};
    wxStaticText *m_footer{nullptr};

    std::thread                m_job;
    std::atomic<bool>          m_job_busy{false};
    std::atomic<int>           m_upload_percent{-1};
    std::shared_ptr<bool>      m_alive{std::make_shared<bool>(true)};
};

// D5X hook (MainFrame::init_tabpanel): adds the tab after Orca's "Device" tab.
void add_printer_hub_tab(::Notebook *book);

// D5X hook (Plater::send_gcode_legacy, AP13): false = the user stops because the waste bin is too full.
bool confirm_station_bin(const std::string &gcode_path);

} // namespace gui
} // namespace hub
} // namespace D5X
} // namespace Slic3r
