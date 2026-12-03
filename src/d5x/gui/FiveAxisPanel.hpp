// D5XSlicer (D5X-TC) - "5 Axes" tab (AP7): overhang analysis, tilt proposal, orientation, verdict, preview.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Placeholder style (plain wx widgets): the final look follows the design decision of 2026-12-03 (AP3/D2).
// The algorithms live in src/d5x/fiveaxis (d5x_fiveaxis, unit tested); this panel only collects the
// part from the plater, runs the analysis in a worker thread and shows the result.
#pragma once

#include "d5x/fiveaxis/FiveAxis.hpp"

#include "libslic3r/Geometry.hpp"

#include <wx/panel.h>
#include <wx/timer.h>

#include <atomic>
#include <memory>
#include <thread>
#include <vector>

class TabCtrl; // OrcaSlicer widget, global namespace
class wxBookCtrlBase;
class wxButton;
class wxCheckBox;
class wxChoice;
class wxDataViewListCtrl;
class wxSlider;
class wxSpinCtrlDouble;
class wxStaticText;
class wxTextCtrl;

namespace Slic3r {
namespace D5X {

// Page id of the tab in MainFrame's notebook (namespaced, cannot collide with TAB_ID_*).
constexpr const char *TAB_ID_FIVE_AXIS = "d5x_five_axis";

class FiveAxisPreview;

class FiveAxisPanel : public wxPanel
{
public:
    explicit FiveAxisPanel(wxWindow *parent);
    ~FiveAxisPanel() override;

private:
    void build_ui();
    void refresh_objects();
    bool collect_part(int obj_idx, FiveAxis::Mesh &out, std::string &err) const;
    FiveAxis::AnalysisSettings settings_from_ui() const;
    void start_analysis(bool orient, FiveAxis::OrientMode mode);
    void on_analysis_done(std::shared_ptr<FiveAxis::Analysis> a, bool orient);
    void reverify_plan();
    void show_result();
    void apply_orientation(const FiveAxis::Mat3d &R);
    void undo_orientation();
    void save_report();
    void set_busy(bool busy, const wxString &what = wxEmptyString);

    // settings
    wxChoice         *m_object     = nullptr;
    wxSpinCtrlDouble *m_threshold  = nullptr;
    wxCheckBox       *m_tilt       = nullptr;
    wxCheckBox       *m_supports   = nullptr;
    wxSlider         *m_quality    = nullptr;
    wxCheckBox       *m_use_twin   = nullptr;
    wxTextCtrl       *m_twin_url   = nullptr;
    wxButton         *m_analyse    = nullptr;
    wxStaticText     *m_status     = nullptr;
    wxBookCtrlBase   *m_book       = nullptr;
    TabCtrl          *m_tabs       = nullptr;
    // page "Analysis & tilt"
    wxDataViewListCtrl *m_segments = nullptr;
    wxSpinCtrlDouble   *m_theta    = nullptr;
    wxSpinCtrlDouble   *m_phi      = nullptr;
    wxButton           *m_apply    = nullptr;
    wxButton           *m_undo     = nullptr;
    wxButton           *m_redo     = nullptr;
    wxButton           *m_check    = nullptr;
    // page "Orientation"
    wxButton     *m_orient_normal = nullptr;
    wxButton     *m_orient_five   = nullptr;
    wxButton     *m_orient_undo   = nullptr;
    wxStaticText *m_orient_info   = nullptr;
    // page "Preview"
    FiveAxisPreview *m_preview = nullptr;
    wxSlider        *m_frame   = nullptr;
    wxButton        *m_play    = nullptr;
    wxTimer          m_timer;
    wxTimer          m_autotest; // D5X_FIVEAXIS_AUTOTEST: automated GUI smoke test / screenshot
    // verdict
    wxStaticText *m_verdict = nullptr;
    wxTextCtrl   *m_reasons = nullptr;
    wxButton     *m_save    = nullptr;

    FiveAxis::MachineLimits m_limits;
    FiveAxis::Analysis      m_analysis;
    FiveAxis::PlanEditor    m_editor;
    bool                    m_have_result = false;
    int                     m_obj_idx     = -1;
    std::string             m_obj_name;

    struct OrientUndo
    {
        int                      obj_idx;
        Geometry::Transformation before; // instance 0 before the automatic orientation
    };
    std::vector<OrientUndo> m_orient_undo_stack;

    std::thread       m_worker;
    std::atomic<bool> m_busy{false};
    std::shared_ptr<std::atomic<bool>> m_alive;
};

} // namespace D5X
} // namespace Slic3r
