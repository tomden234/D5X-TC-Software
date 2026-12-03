// D5XSlicer (D5X-TC) - tilt plan read from the analysis report (interface I5, STUB until AP7 delivers it).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// AP7 (5-axis analysis) writes the analysis report I5. Two formats are read:
//  * AP7 draft 0.1.0 (schema "d5x.i5.analysis_report", Slicer/02_ergebnisse/AP7/I5_analysebericht.schema.json):
//    one object, tilt_plan.segments[] = horizontal bands z_from..z_to in which the layers are
//    perpendicular to build_direction. AP8 places the transition BELOW z_from so that the band is
//    printed completely with its own direction (start_z below).
//  * AP8 stub 0.1-stub (schema "d5x-i5-analysis", src/d5x/tilt/i5_stub/), written before AP7 existed:
//    the transition STARTS at the layer plane {x : x . d(k-1) = start_offset} of region k-1.
// Only the part AP8 needs is modelled here: per object a chain of tilt regions.
//
// Region chain (bed frame, mm): region 0 starts on the bed with build direction ez. Between region
// k-1 and k the slicer inserts a transition ("fan": layer planes rotate about a hinge line outside
// the part from d(k-1) to d(k), so neither region gets a stair-stepped interface).
#pragma once

#include <string>
#include <vector>

#include "d5x/kinematics/D5XKinematics.hpp"

namespace Slic3r {
namespace D5X {

struct TiltRegionPlan
{
    int         id = 0;
    Vec3        build_direction = Vec3::UnitZ(); // bed frame, unit vector (= tool axis)
    double      start_offset    = 0.0;           // AP8 stub, k >= 1: offset of the transition start plane along d(k-1)
    double      start_z         = -1.0;          // AP7, k >= 1: z_from of the band; region k holds the whole part above it
    bool        supports_needed = false;         // AP7: residual overhang in this band
    std::string level;                           // AP7 verdict level (green/yellow/red)
    std::string transition      = "fan";         // k >= 1: "fan" (only type supported by AP8)
    double      hinge_margin    = -1.0;          // mm; < 0 = automatic
    std::string verdict;                         // from AP7, informative
};

struct TiltObjectPlan
{
    int                         id = 0;
    std::string                 name;
    std::string                 verdict = "tilt"; // "tilt" | "support" | "unprintable" (AP7)
    std::string                 verdict_reason;   // why the analysis chose "support"
    std::vector<double>         bbox_bed;         // AP7: object bbox (min xyz, max xyz) the plan refers to
    std::vector<TiltRegionPlan> regions;          // regions[0] is the bed region (ez)
};

struct TiltPlan
{
    std::string                 schema;
    std::string                 version;
    std::string                 source_file;
    std::string                 format;                    // "ap7-0.1" | "ap8-stub"
    bool                        supports_enabled  = true;  // E8
    bool                        tilt_enabled      = true;  // E7: tilting can be switched off
    double                      overhang_limit    = 45.0;  // E7: default 45 deg
    double                      quality_vs_time   = 0.5;   // E6 (not used by AP8 yet)
    std::vector<TiltObjectPlan> objects;

    // Reads an I5 (stub) file. Throws std::runtime_error with a readable message.
    static TiltPlan load(const std::string &path);
    // Plan without tilting (fallback / tilting switched off).
    static TiltPlan flat();
    // Consistency check: unit directions, increasing offsets, region 0 = ez. Returns "" when ok.
    std::string validate() const;
};

} // namespace D5X
} // namespace Slic3r
