// D5XSlicer (D5X-TC) - 5-axis module: feasibility verdict (green / yellow / red) with reasons.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Two stages:
//  1. precheck(): slicer-side rules (overhang residual, bed/head/plate limits from I1, manual changes).
//  2. verify_with_twin(): every segment is checked in the digital twin: POST /reachable_path with
//     collision against the CAD geometry along the outline of check layers, the already printed part
//     (mesh below the current layer plane) via /reachable_path (if the twin accepts it) or
//     POST /collision at the outline points, and POST /reachable for the exact pose (animation).
// Reason codes of the twin (DT1: build_volume, bed_tilt, ..., collision) are passed through unchanged;
// the slicer adds its own codes (see reason_text()). Rule: green only if the twin checked everything.
#pragma once

#include "Machine.hpp"
#include "TiltPlanner.hpp"
#include "Twin.hpp"

#include <string>
#include <vector>

namespace Slic3r {
namespace D5X {
namespace FiveAxis {

enum class Level { Green = 0, Yellow = 1, Red = 2 };
const char *to_string(Level l);

struct Reason
{
    std::string code;
    std::string severity; // "error" (red) | "warning" (yellow) | "info"
    std::string text;
    std::string detail;
    std::string source;   // "slicer" | "twin"
    int         segment   = -1;
    bool        has_point = false;
    Vec3d       point_bed = Vec3d::Zero();
    int         count     = 1; // how many samples reported it
};

// German text for a slicer-side reason code ("" for unknown codes).
const char *reason_text(const std::string &code);
// Severity of a reason code: twin codes are errors; slicer codes see reason_text table.
const char *reason_severity(const std::string &code);

struct Keyframe
{
    double z       = 0.0; // check layer height (bed frame, along z)
    int    segment = 0;
    Vec3d  tcp_bed = Vec3d::Zero();
    double a = 0, b = 0, p = 0, q = 0; // nominal pose
    bool   checked = false;  // verified by the twin
    bool   ok      = true;
    std::vector<std::string> codes;
    // exact state from the twin (POST /reachable), if available
    bool   twin_state     = false;
    double twin_head_tilt = 0.0;
    double twin_yaw       = 0.0;
    Vec3d  twin_tcp_world = Vec3d::Zero();
    Vec3d  twin_bed_centre = Vec3d::Zero();
};

struct SegmentVerdict
{
    Level               level = Level::Green;
    std::vector<Reason> reasons;
    bool        twin_checked       = false;
    int         checkpoints        = 0;
    int         samples            = 0;
    std::string printed_part_mode  = "none"; // "path" | "points" | "none"
    std::string fallback           = "none"; // "none" | "supports_at_0deg"
};

struct VerifySettings
{
    bool   collision      = true;  // CAD collision in /reachable_path
    bool   printed_part   = true;  // collision with the already printed part
    int    checkpoints    = 3;     // check layers per segment
    int    points         = 12;    // outline points per check layer
    int    part_points    = 6;     // points with /collision + printed part (fallback mode)
    double step_mm        = 5.0;   // sampling step of /reachable_path
    double part_radius    = 150.0; // only faces of the printed part within this radius are sent
    int    max_part_faces = 60000;
    bool   exact_state    = true;  // POST /reachable per check layer for the exact pose
};
VerifySettings verify_settings_for_quality(double quality);

struct PlanVerdict
{
    Level                       level = Level::Green;
    std::vector<Reason>         reasons;  // summary over all segments
    std::vector<SegmentVerdict> segments;
    std::vector<Keyframe>       keyframes;
    bool                        twin_checked = false;
    TwinInfo                    twin;
    VerifySettings              verify;
    double                      duration_s = 0.0;
    int                         requests   = 0;
};

// Slicer-side rules; resets `v` to the plan (one SegmentVerdict per segment).
void precheck(const TiltPlan &plan, const MachineLimits &limits, PlanVerdict &v);
// Nominal keyframes (no twin): one per check layer.
void nominal_keyframes(const Mesh &mesh, const TiltPlan &plan, const VerifySettings &vs, PlanVerdict &v);
// Twin check of every segment; call after precheck(). If the twin is not available every segment gets
// the warning `twin_unavailable` (at most yellow).
void verify_with_twin(const Mesh &mesh, const TiltPlan &plan, ITwinTransport &twin, const VerifySettings &vs, PlanVerdict &v);
// Recomputes the levels of segments and plan from the reasons and the summary list.
void finalize_verdict(PlanVerdict &v);

} // namespace FiveAxis
} // namespace D5X
} // namespace Slic3r
