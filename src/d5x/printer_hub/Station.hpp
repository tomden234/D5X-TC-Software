// D5XSlicer (D5X-TC) - prime/wipe station (AP13): waste estimate of a G-code file and bin check.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Counts the D5X_PRIME_STATION calls of the sliced file (printer profile, change_filament_gcode).
// One call = one pellet. The pellet counter of the printer is Klipper's save_variables entry
// d5x_station_count (macro DX_STATION_COUNT), the limit d5x_station_limit (default 10000, assumed).
#pragma once

#include <istream>
#include <string>

namespace Slic3r {
namespace D5X {
namespace hub {

struct StationCost
{
    double seconds_per_visit = 10.5; // drive, prime, wipe, return: digital twin, assumed position (AP13)
    double density_g_cm3     = 1.24; // PLA; used for every material (estimate)
    int    default_limit     = 10000;
};

struct StationEstimate
{
    long   visits    = 0;
    double waste_mm3 = 0.;
    double waste_g   = 0.;
    double time_s    = 0.;
    bool   tower     = false; // the file still contains a prime tower
};

StationEstimate estimate_station(std::istream &gcode, const StationCost &cost = StationCost());
StationEstimate estimate_station_file(const std::string &path_utf8, const StationCost &cost = StationCost());

enum class BinState { unknown, ok, too_full };
// count < 0: counter not known
BinState check_bin(long visits, long count, long limit);

} // namespace hub
} // namespace D5X
} // namespace Slic3r
