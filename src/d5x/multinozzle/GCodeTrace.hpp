// D5XSlicer (D5X-TC) - AP11 G-code trace of a multi-tool print and the height rule check.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// A small, dependency free reader for the G-code Orca writes for the D5X-TC (Klipper flavour,
// tool change = "T<n>" line, relative or absolute E). It is used by the unit tests, by the report
// tool d5x_multinozzle_report and by the comparison in docs/d5x/MEHRDUESEN.md.
#pragma once

#include <cstddef>
#include <iosfwd>
#include <map>
#include <string>
#include <vector>

#include "d5x/multinozzle/ToolSequence.hpp"

namespace Slic3r {
namespace D5X {
namespace MultiNozzle {

// One extruding move.
struct Extrusion
{
    int         tool  = -1;  // 0-based tool, -1 = none selected yet
    int         layer = -1;  // 0-based layer index (from the layer change tags), -1 = before the first
    double      z     = 0.;  // nozzle tip height while extruding, mm
    double      x0 = 0., y0 = 0., x1 = 0., y1 = 0.;
    double      e      = 0.; // filament length, mm
    double      height = 0.; // extrusion height from the "; LAYER_HEIGHT:" / ";HEIGHT:" tag, 0 = unknown
    double      width  = 0.; // line width from the "; LINE_WIDTH:" / ";WIDTH:" tag, 0 = unknown
    std::string role;        // from the "; FEATURE:" / ";TYPE:" tag
};

struct GCodeTrace
{
    std::vector<Extrusion>   extrusions;
    LayerTools               layer_tools;     // per layer the tools in print order (as printed)
    std::vector<double>      layer_z;         // per layer the Z of the layer change tag
    std::size_t              tool_changes = 0; // "T<n>" to a different tool after the first pick-up
    std::map<int, double>    filament_mm;     // per tool extruded filament length
    std::map<std::string, std::string> stats; // "; key = value" lines of Orca's footer (time, weight, ...)

    // Orca's estimated print time in seconds from the footer, -1 if missing.
    double estimated_time_s() const;
    // Total filament weight in g from the footer, -1 if missing.
    double filament_weight_g() const;
};

GCodeTrace parse_gcode(std::istream &in);
GCodeTrace parse_gcode_file(const std::string &path);

// "1d 2h 3m 4s" (Orca's time format) -> seconds; -1 if not parsable.
double parse_orca_time(const std::string &text);

// Height rule (AP11): a tool may only extrude at height z where no material that is already printed
// within its nozzle tip radius is higher than z (+ tolerance). This rules out that a large nozzle
// prints infill below (and so runs into) walls that a fine nozzle has printed before.
struct HeightRuleParams
{
    std::map<int, double> tip_radius_mm;      // per tool; missing tools use default_tip_radius_mm
    double default_tip_radius_mm = 1.0;      // ASSUMED (nozzle tip flat of the INDX tools unknown)
    double tolerance_mm          = 0.02;
    double cell_mm               = 0.5;      // grid resolution of the height map
};

struct HeightViolation
{
    std::size_t extrusion = 0; // index into GCodeTrace::extrusions
    int         tool      = -1;
    double      z         = 0.;
    double      obstacle_top = 0.;
    double      x = 0., y = 0.;
};

std::vector<HeightViolation> check_height_rule(const std::vector<Extrusion> &extrusions, const HeightRuleParams &params);

// Default tip radius assumption from the nozzle diameter: 1.25 x diameter, at least 0.5 mm.
double assumed_tip_radius(double nozzle_diameter);

} // namespace MultiNozzle
} // namespace D5X
} // namespace Slic3r
