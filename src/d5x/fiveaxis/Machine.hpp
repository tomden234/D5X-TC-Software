// D5XSlicer (D5X-TC) - 5-axis module: machine limits used by the slicer-side pre-checks.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// The exact reachability and collision check is done by the digital twin (d5x-twin serve). The
// slicer only needs a few limits to propose sensible tilts; they are read from I1
// (d5x_machine.json). Values that are not in I1 are marked `assumed` and listed in ERGEBNIS.md.
#pragma once

#include <string>
#include <vector>

namespace Slic3r {
namespace D5X {
namespace FiveAxis {

struct HeadTiltBand
{
    double r_max; // mm, radius of the nozzle tip in the world frame
    double tilt;  // deg, allowed head tilt (CAD target, DT1-F9)
};

struct MachineLimits
{
    std::string machine            = "D5X-TC";
    std::string cad_revision       = "";
    std::string i1_schema_version  = "";
    std::string source             = "built-in defaults (CAD v12, DT1)";
    bool        loaded_from_i1     = false;

    double build_diameter = 420.0; // I1 build_volume
    double build_height   = 500.0;
    double bed_tilt_max   = 30.0;  // I1 bed.tilt_max (3-PRS, any direction); 0 for bed.kinematics "fixed"
    bool   head_tilt_enabled = true; // I1 hexapod.head_tilt_enabled; false = all head tilt bands are 0
    // I1 hexapod.target_head_tilt = CAD target (DT1-F9): 35 deg centre, 30 to r 90, 20 to r 175, 0 at the edge.
    std::vector<HeadTiltBand> head_tilt = {{1.0, 35.0}, {90.0, 30.0}, {175.0, 20.0}, {1e9, 0.0}};
    double clearance_min = 2.0; // I1 geometry.clearance_min (DT1-F6)

    // Not in I1 (assumed, from the CAD study BETT_30GRAD and DT1): directly on the plate the INDX body
    // only allows 9..18 deg relative tilt between nozzle axis and plate; the full 30 deg from about
    // 24 mm part height. Linear in between; above `plate_full_height` the twin alone decides.
    double plate_tilt_at_zero = 9.0;
    double plate_full_height  = 24.0;
    double plate_full_tilt    = 30.0;
    bool   plate_rule_assumed = true;

    // Not in I1 (assumed, DT1): parasitic shift of the bed centre of the 3-PRS bed, up to 28 mm at 30 deg.
    // Used to estimate the world radius of the nozzle conservatively (head tilt limit is a function of it).
    double bed_centre_shift_at_max = 28.0;

    // Head tilt allowed at world radius r (same band rule as d5x_twin Machine.target_head_tilt:
    // first band strict '<', the others '<=').
    double head_tilt_limit(double r_world) const;
    // Allowed relative tilt between tool axis and bed normal at part height h above the plate
    // (INDX plate rule); returns a large value above plate_full_height.
    double plate_relative_tilt_limit(double h) const;
    // Conservative world radius of a point at bed radius r_bed and height h when the bed is tilted by
    // bed_tilt_deg: r_bed + h * sin(tilt) + parasitic centre shift (scaled with the tilt).
    double world_radius_estimate(double r_bed, double h, double bed_tilt_deg) const;

    // Reads the limits from an I1 file. Missing fields keep their defaults. Returns false (and the
    // defaults stay) if the file cannot be read or parsed.
    static bool load_i1(const std::string &path, MachineLimits &out, std::string &error);
};

} // namespace FiveAxis
} // namespace D5X
} // namespace Slic3r
