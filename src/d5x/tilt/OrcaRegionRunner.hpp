// D5XSlicer (D5X-TC) - runs the normal Orca pipeline on one region mesh and parses the result (AP8).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Pattern of Orca's belt-printer chain (R1 [Q4]) and PancakeSlicer's multiplanar printing: the region
// is transformed into its own frame (build direction = +z), sliced and planned by the unmodified Orca
// pipeline (perimeters, infill, seams, retraction, cooling, speeds), and the planar G-code is parsed
// back into moves that the tilt slicer maps to the bed frame and to machine poses (I3).
#pragma once

#include <string>
#include <vector>

#include "d5x/kinematics/D5XKinematics.hpp"
#include "libslic3r/PrintConfig.hpp"
#include "libslic3r/TriangleMesh.hpp"

namespace Slic3r {
namespace D5X {

struct RegionMove
{
    Vec3        from = Vec3::Zero(); // region frame
    Vec3        to   = Vec3::Zero();
    double      e    = 0.0;  // relative extrusion (mm of filament), may be negative (wipe)
    double      f    = 0.0;  // feed rate (mm/min) in force for this move
    bool        rapid = false; // G0
    int         layer = 0;
    std::string role;        // last ;TYPE: comment
};

struct RegionItem
{
    enum Kind { Move, ExtrudeOnly, Command, Comment, ToolChange };
    Kind        kind = Comment;
    RegionMove  move;        // Move
    double      e = 0.0;     // ExtrudeOnly: retract (<0) / unretract (>0)
    double      f = 0.0;     // ExtrudeOnly: feed
    int         tool = -1;   // ToolChange
    std::string text;        // Command / Comment / original line
};

struct RegionProgram
{
    std::vector<RegionItem> items;
    int                     layers       = 0;
    double                  extruded     = 0.0; // sum of positive E (mm filament)
    std::vector<std::string> dropped;           // commands that were not passed on
    std::string              error;
};

// Parses Orca G-code (Klipper flavour, relative E, absolute XYZ, no arcs). Motion commands other
// than G0/G1 (G2/G3/G28/...) are reported as errors because they cannot be mapped to tilted frames.
RegionProgram parse_region_gcode(const std::string &gcode);

// Slices the mesh (region frame, z >= 0) with the given full print config and returns the G-code
// text, or an empty string and an error message. Runs Print::apply/process/export_gcode in-process.
std::string run_orca(const indexed_triangle_set &mesh, const DynamicPrintConfig &config, std::string &error,
                     const std::string &object_name = "d5x_region");

// Loads a full config: Orca's DynamicPrintConfig::full_print_config() with a settings file applied
// (e.g. the file written by `orca-slicer --export-settings`, a resolved profile) and key=value overrides.
bool load_print_config(const std::string &settings_json, const std::vector<std::pair<std::string, std::string>> &overrides,
                       DynamicPrintConfig &config, std::string &error);

} // namespace D5X
} // namespace Slic3r
