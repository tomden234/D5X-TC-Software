// D5XSlicer (D5X-TC) - 5-axis module: tilt proposal per height band / segment.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// The part (in bed coordinates, resting on z = 0) is cut into height bands. For every band the
// planner looks for the smallest tilt of the build direction that keeps all faces of the band
// under the overhang threshold (E7), within what bed and head can do (I1 limits, INDX plate rule).
// Neighbouring bands are merged into segments according to the quality/time slider (E6). Every
// segment gets a nominal machine pose (A, B, P, Q; R1-F9). The segments can be changed by hand and
// the change can be undone (E5). The exact decomposition into tilted layers (transitions without
// gaps or double material) is done by AP8; a segment here means "from z_from to z_to the layers
// are perpendicular to build_dir".
#pragma once

#include "Machine.hpp"
#include "Overhang.hpp"
#include "PoseSplit.hpp"

#include <string>
#include <vector>

namespace Slic3r {
namespace D5X {
namespace FiveAxis {

struct PlannerSettings
{
    double threshold_deg    = 45.0; // E7
    bool   tilt_enabled     = true; // E7: tilting can be switched off
    bool   supports_enabled = true; // E8: normal supports stay an option for what tilting cannot solve
    double quality          = 0.5;  // E6: 0 = fast (few tilt changes), 1 = quality (precise, more changes)

    // Derived from `quality` by resolve() unless set (> 0 / >= 0) before.
    double band_height        = -1.0; // mm
    double angle_step         = -1.0; // deg
    double margin             = -1.0; // deg below the threshold for faces that were critical
    double merge_tolerance    = -1.0; // deg, neighbouring segments closer than this are merged
    double min_segment_height = -1.0; // mm
    double residual_fraction  = -1.0; // accepted residual overhang area per band (fraction of its critical area)

    void resolve();
};

struct Segment
{
    int    id     = 0;
    double z_from = 0.0;
    double z_to   = 0.0;
    Pose   pose;
    std::string source = "auto"; // "auto" | "manual"
    double critical_area_vertical = 0.0; // mm^2 critical for the vertical build direction
    double residual_area          = 0.0; // mm^2 still over the threshold with this build direction
    bool   supports_needed        = false;
    // why a residual remains: "" | "tilt_conflict" (no direction within the largest bed + head tilt of the
    // machine solves the band) | "tilt_limited" (solvable, but not with the head band / INDX plate rule at
    // this radius and height) | "tilt_disabled" | "manual"
    std::string residual_cause;
    double transition_deg = 0.0; // change of build direction from the previous segment
    double r_bed_max      = 0.0; // largest bed radius of the faces in the segment
    std::vector<int> faces;      // faces of the part printed in this segment (not on the plate)
};

struct TiltPlan
{
    PlannerSettings      settings;
    std::vector<Segment> segments;
    double area_critical_vertical = 0.0;
    double area_residual          = 0.0;
    int    tilt_changes           = 0;
    double max_bed_tilt           = 0.0;
    double max_head_tilt          = 0.0;
};

TiltPlan plan_tilts(const Mesh &mesh, const PlannerSettings &settings, const MachineLimits &limits);

// Recomputes residual area, pose and transitions after a change of a segment's build direction.
void refresh_plan(const Mesh &mesh, TiltPlan &plan, const MachineLimits &limits);

// Largest tilt (deg) that bed + head + INDX plate rule allow for a segment (slicer pre-check).
double admissible_tilt(const MachineLimits &limits, double r_bed_max, double z_from, double z_to);

// Manual changes with undo/redo (E5).
class PlanEditor
{
public:
    PlanEditor() = default;
    explicit PlanEditor(TiltPlan plan) : m_plan(std::move(plan)) {}

    const TiltPlan &plan() const { return m_plan; }
    void            reset(TiltPlan plan);
    // Sets the build direction of segment `idx` (theta from the bed normal, phi azimuth, deg).
    bool set_direction(const Mesh &mesh, const MachineLimits &limits, int idx, double theta_deg, double phi_deg);
    bool undo();
    bool redo();
    bool can_undo() const { return !m_undo.empty(); }
    bool can_redo() const { return !m_redo.empty(); }

private:
    TiltPlan              m_plan;
    std::vector<TiltPlan> m_undo;
    std::vector<TiltPlan> m_redo;
};

} // namespace FiveAxis
} // namespace D5X
} // namespace Slic3r
