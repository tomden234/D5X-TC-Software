// D5XSlicer (D5X-TC) - speed modes "silent / standard / sport / turbo": the maths, without GUI.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// A mode scales the speed and acceleration settings of the process preset relative to the values of
// the saved preset (so switching back is exact), and clamps the result to the limits of the printer
// preset (machine limits) and of the machine description I1 (resources/d5x/machine/d5x_machine.json,
// sections "printing" and "dynamics.planner"). First layer, bridge and overhang settings are not
// touched. Printing speeds stay limited by the material flow (filament_max_volumetric_speed), which
// Orca applies when slicing.
#pragma once

#include <string>
#include <vector>

namespace Slic3r { namespace D5X { namespace speed {

enum class Mode { silent, standard, sport, turbo };
inline constexpr int MODE_COUNT = 4;

struct Factors
{
    double speed;
    double accel;
};
Factors factors(Mode mode);

// Which limit applies to a setting.
enum class Kind { speed, outer_wall_speed, top_surface_speed, travel_speed, accel, travel_accel };

struct Key
{
    const char *name; // option key of the process preset
    Kind        kind;
};
// The settings a mode changes.
const std::vector<Key> &keys();

// Upper limits, mm/s and mm/s^2. 0 = no limit.
struct Limits
{
    double max_speed            = 0;
    double max_travel_speed     = 0;
    double max_outer_wall_speed = 0;
    double max_top_speed        = 0;
    double max_accel            = 0;
    double max_travel_accel     = 0;
};

// Machine limits of the printer preset (machine_max_speed_x/y, machine_max_acceleration_extruding/travel).
struct MachineLimits
{
    double speed_x         = 0;
    double speed_y         = 0;
    double accel_extruding = 0;
    double accel_travel    = 0;
};

// Limits of the machine description (content of d5x_machine.json). Unreadable text: no limits.
Limits limits_from_machine_json(const std::string &json_text);

// The stricter of both.
Limits restrict_limits(Limits limits, const MachineLimits &machine);

// Value of a setting in `mode`, from its value in the saved preset. Standard returns `saved`; so do
// 0 ("not set") and non-finite values (nil). A faster mode never raises a value above the limit (a
// saved value already above it stays), a slower mode is clamped to the limit. Result in whole units,
// at least 1.
double scale(double saved, Kind kind, Mode mode, const Limits &limits);

}}} // namespace Slic3r::D5X::speed
