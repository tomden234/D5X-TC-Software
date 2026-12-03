// D5XSlicer (D5X-TC) - tilt slicing and I3 G-code output (work package AP8).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Pipeline for one object (bed frame, mm):
//  1. split the part into the region chain of the tilt plan (I5): rigid regions with constant build
//     direction and transition fans between them (TiltGeometry.hpp);
//  2. slice and plan every piece with the unmodified Orca pipeline in the piece's own frame
//     (OrcaRegionRunner.hpp);
//  3. map every move back to the bed frame and give it a machine pose: build direction = tool axis,
//     split between bed and head after R1-F9 (bed first, head the rest), RTCP world coordinates
//     (D5XKinematics.hpp); moves whose pose changes are subdivided until the firmware's linear
//     interpolation (I3: X Y Z linear in world, A B linear, head axis linear in sin P cos Q / sin P sin Q
//     as in AP9) stays within the chord tolerance of the intended bed-frame path;
//  4. check every pose with the digital twin (/reachable_path, batch, incl. collision); if a split is
//     rejected the next split is tried (less bed, more head), and if none passes the object falls back
//     to 0 deg with normal support (I3 section 3.4);
//  5. write I3 G-code (D5X_TILT ON/OFF, A B P Q, D5X_PARK_BED before tool changes).
// AP10 (dynamic tilting, R1-F14): between steps 3 and 4 the angle profiles are smoothed over the print
// time (dynamics/TiltDynamics.hpp): bed and head tilt continuously while printing instead of stepping
// once per layer, within the tilt rate/acceleration/jerk and slider limits of I1 and the twin.
#pragma once

#include <string>
#include <utility>
#include <vector>

#include <nlohmann/json.hpp>

#include "d5x/dynamics/TiltDynamics.hpp"
#include "d5x/kinematics/D5XKinematics.hpp"
#include "d5x/tilt/TiltGeometry.hpp"
#include "d5x/tilt/TiltPlan.hpp"
#include "d5x/tilt/TwinClient.hpp"
#include "libslic3r/PrintConfig.hpp"
#include "libslic3r/TriangleMesh.hpp"

namespace Slic3r {
namespace D5X {

struct TiltSliceOptions
{
    std::string machine_json;   // I1 (empty: built-in v12 values)
    std::string settings_json;  // Orca settings (e.g. orca-slicer --export-settings of the D5X profile)
    std::vector<std::pair<std::string, std::string>> overrides; // key=value applied on top
    // motion / output
    double chord_tol       = 0.01;  // mm: firmware interpolation vs intended bed path
    double axis_tol_deg    = 0.05;  // deg: interpolated tool axis vs intended
    double angle_step_max  = 2.0;   // deg: max change of A, B or the tool axis within one G1
    double lift            = 2.0;   // mm: lift along the tool axis when joining pieces
    double join_feed       = 6000;  // mm/min: travel between pieces (relative to the bed)
    double bed_tilt_margin = 0.5;   // deg below I1 bed.tilt_max
    double candidate_step  = 5.0;   // deg: grid of bed/head split candidates
    double fan_max_edge    = 1.0;   // mm: subdivision of the fan volume before the polar map
    // twin
    bool        twin_enabled    = true;
    std::string twin_url        = "http://127.0.0.1:8765";
    bool        twin_collision  = true;
    double      twin_step       = 5.0;  // mm: sampling of the twin along the path
    double      twin_thin       = 5.0;  // mm: waypoint spacing sent to the twin (corners closer than this are merged)
    int         twin_collision_stride = 10;  // collision pass: every n-th layer (+ first/last layers of each piece)
    double      twin_collision_step   = 50.0; // mm: sampling between the collision waypoints
    bool        allow_unchecked = false; // write tilted G-code even when the twin is not reachable (development only)
    bool        force_fallback  = false; // test switch: behave as if the twin rejected every split
    // fallback (E7/E8): support for overhangs steeper than this angle from the vertical (plan setting,
    // default 45 deg) -> Orca support_threshold_angle = 90 - limit + 1
    double      overhang_limit  = 45.0;
    bool        supports_enabled = true; // E8: normal supports allowed (I5 settings.supports_enabled)
    // AP10: dynamic tilting (R1-F14). false = AP8 output (bed/head angles change once per layer)
    bool        dynamic          = true;
    double      quality          = 0.5;  // E6: 0 = time .. 1 = quality (the CLI takes I5 settings.quality)
    double      smooth_time      = -1;   // s, override of the filter width T1 (< 0: from quality)
    double      rate_fraction    = -1;   // override of the planned fraction of the limits (< 0: from quality)
    double      max_dev_deg      = -1;   // override of the allowed tool-axis deviation (< 0: from quality)
    std::string tilt_limits_json;        // payload table of the twin (d5x_tilt_limits.json); empty: I1 limits only
    double      payload_density  = -1;   // g/cm3 for the payload (< 0: filament_density of the profile)
};

struct PieceInfo
{
    std::string kind;           // "rigid" | "fan"
    int         region = 0;     // region id (fan: id of the region it leads into)
    Vec3        direction = Vec3::UnitZ();
    double      volume_mm3 = 0; // bed-frame volume of the piece
    int         layers = 0;
    double      extruded_mm = 0;
    std::string note;
    FanFrame    fan;
    RigidFrame  rigid;
};

struct TiltSliceResult
{
    bool                   ok = false;
    std::string            error;
    bool                   tilted = false;        // false: flat program (no tilt / fallback)
    bool                   fallback = false;
    std::string            fallback_reason;
    double                 bed_tilt_cap = 0;      // accepted split: max bed tilt (deg)
    std::string            gcode;
    nlohmann::json         report;
    std::vector<PieceInfo> pieces;
    std::string            path_csv;              // optional dump of the intended path (see write_path_csv)
};

// Slices one object (mesh in bed coordinates, z >= 0) after the plan.
TiltSliceResult tilt_slice(const indexed_triangle_set &mesh_bed, const TiltObjectPlan &plan, const TiltSliceOptions &opt,
                           bool tilt_enabled = true);

} // namespace D5X
} // namespace Slic3r
