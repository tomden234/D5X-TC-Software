// D5XSlicer (D5X-TC) - anteach assistant (AP2, B13): teach the INDX docks T0..T7, the purge position,
// the silicone wiper and the tool offsets step by step.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Every move goes through SafeMotion: dry run required, every target and every 10 mm of the way
// checked in the digital twin (POST /reachable, collision: true), 20 mm/s travel, 5 mm/s docking
// and jogging, G1 X Y Z only. Homing, parking, tool changes and heating are left to the operator.
// Results: <data dir>/d5x/d5x_anteach.json (saved after every taught point) and SAVE_VARIABLE.
#pragma once

#include "HubConnection.hpp"
#include "d5x/printer_hub/SafeMotion.hpp"

#include <wx/dialog.h>
#include <wx/timer.h>

#include <atomic>
#include <functional>
#include <memory>
#include <string>
#include <thread>
#include <vector>

class wxButton;
class wxGauge;
class wxListBox;
class wxListCtrl;
class wxRadioBox;
class wxStaticText;
class wxTextCtrl;
class wxPanel;

namespace Slic3r {
namespace D5X {
namespace hub {
namespace gui {

class AnteachDialog : public wxDialog
{
public:
    enum Step { S_SAFETY, S_HOME, S_PARK, S_DOCKS, S_PURGE, S_WIPER, S_OFFSETS, S_CHECK, S_SAVE, S_COUNT };

    AnteachDialog(wxWindow *parent, std::shared_ptr<HubConnection> conn, int start_step = 0);
    ~AnteachDialog() override;

    static std::string default_file();

    // Opens the dock step with the dock of this tool (0..7) selected.
    void select_tool(int tool);

private:
    void build();
    void show_step(int step);
    void refresh_live();
    void fill_points();
    bool step_ready(int step, wxString *why) const;
    std::vector<std::string> step_points(int step) const;
    std::string              selected_point() const;
    void                     log(const wxString &line);

    std::shared_ptr<SafeMotion> make_motion() const;
    // Runs `work` on a worker thread; `done` on the GUI thread afterwards.
    void start_work(const wxString &what, std::function<void()> work, std::function<void()> done);

    void do_move(SafeMotion::Goal goal);
    void do_jog(int axis, int sign);
    void do_teach(bool tool_offset);
    void do_check_all();
    void do_save(bool export_copy);
    void do_send_vars();
    void do_set_nominal();
    void do_dry_run();
    void report(const wxString &what, const SafeMotion::Report &r);
    void autosave();

    std::shared_ptr<HubConnection> m_conn;
    MachineNominal                 m_machine;
    AnteachData                    m_data;
    SafetyLimits                   m_limits;
    std::string                    m_file;
    int                            m_step{0};

    wxListBox    *m_steps{nullptr};
    wxStaticText *m_title{nullptr};
    wxStaticText *m_desc{nullptr};
    wxStaticText *m_banner{nullptr};
    wxStaticText *m_checks{nullptr};
    wxListCtrl   *m_points{nullptr};
    wxPanel      *m_coord_row{nullptr};
    wxTextCtrl   *m_coord[3]{nullptr, nullptr, nullptr};
    wxRadioBox   *m_stepwidth{nullptr};
    wxButton     *m_jog[6]{};
    wxButton     *m_btn_approach{nullptr};
    wxButton     *m_btn_seat{nullptr};
    wxButton     *m_btn_retract{nullptr};
    wxButton     *m_btn_teach{nullptr};
    wxButton     *m_btn_teach_tool{nullptr};
    wxButton     *m_btn_dry{nullptr};
    wxButton     *m_btn_check{nullptr};
    wxButton     *m_btn_save{nullptr};
    wxButton     *m_btn_export{nullptr};
    wxButton     *m_btn_send{nullptr};
    wxButton     *m_btn_back{nullptr};
    wxButton     *m_btn_next{nullptr};
    wxStaticText *m_pos{nullptr};
    wxGauge      *m_progress{nullptr};
    wxTextCtrl   *m_log{nullptr};
    wxTimer       m_timer;

    std::thread           m_worker;
    std::atomic<bool>     m_busy{false};
    std::atomic<int>      m_done{0}, m_total{0};
    std::shared_ptr<bool> m_alive{std::make_shared<bool>(true)};
};

} // namespace gui
} // namespace hub
} // namespace D5X
} // namespace Slic3r
