// D5XSlicer (D5X-TC) - tilt plan read from the analysis report (interface I5, STUB until AP7 delivers it).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// AP7 (5-axis analysis) writes the analysis report I5. While AP7 is not finished, AP8 reads a stub
// with the draft schema src/d5x/tilt/i5_stub/i5_analysis_stub.schema.json (version "0.1-stub").
// Only the part AP8 needs is modelled here: per object a chain of tilt regions.
//
// Region chain (bed frame, mm): region 0 starts on the bed with build direction ez. Region k >= 1
// starts at the layer plane {x : x . d(k-1) = start_offset} of region k-1; between the two the
// slicer inserts a transition ("fan": layer planes rotate about a hinge line outside the part
// from d(k-1) to d(k), so neither region gets a stair-stepped interface).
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
    double      start_offset    = 0.0;           // k >= 1: offset of the start plane along d(k-1)
    std::string transition      = "fan";         // k >= 1: "fan" (only type supported by AP8)
    double      hinge_margin    = -1.0;          // mm; < 0 = automatic
    std::string verdict;                         // from AP7, informative
};

struct TiltObjectPlan
{
    int                         id = 0;
    std::string                 name;
    std::string                 verdict = "tilt"; // "tilt" | "support" | "unprintable" (AP7)
    std::vector<TiltRegionPlan> regions;          // regions[0] is the bed region (ez)
};

struct TiltPlan
{
    std::string                 schema;
    std::string                 version;
    std::string                 source_file;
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
