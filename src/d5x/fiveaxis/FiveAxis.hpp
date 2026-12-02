// D5XSlicer (D5X-TC) - 5-axis module: one call for the whole analysis (used by the tab and the CLI).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

#include "Feasibility.hpp"
#include "Orient.hpp"
#include "Overhang.hpp"
#include "Report.hpp"
#include "TiltPlanner.hpp"
#include "Twin.hpp"

namespace Slic3r {
namespace D5X {
namespace FiveAxis {

struct AnalysisSettings
{
    PlannerSettings planner;
    bool            orient      = false;
    OrientMode      orient_mode = OrientMode::Normal;
    OrientSettings  orient_settings;
    bool            verify       = true; // check with the twin (if a transport is given)
    bool            verify_auto  = true; // verify settings from planner.quality
    VerifySettings  verify_settings;
};

struct Analysis
{
    Mesh           mesh; // analysed part (bed coordinates, after the orientation if applied)
    OverhangResult overhang;
    TiltPlan       plan;
    PlanVerdict    verdict;
    OrientResult   orient;
    bool           orientation_applied = false;
};

// twin may be nullptr: then only the slicer-side precheck runs (verdict at most yellow, `twin_unavailable`).
Analysis run_analysis(const Mesh &part_bed, const AnalysisSettings &s, const MachineLimits &limits, ITwinTransport *twin);

// Re-runs precheck (+ twin) for an edited plan.
void reverify(Analysis &a, const AnalysisSettings &s, const MachineLimits &limits, ITwinTransport *twin);

} // namespace FiveAxis
} // namespace D5X
} // namespace Slic3r
