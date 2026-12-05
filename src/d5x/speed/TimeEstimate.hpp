// D5XSlicer (D5X-TC) - speed modes: print times of the other modes, estimated from one sliced plate.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// The slicer's time of every move of the sliced mode is the starting point. Per move: the new speed
// follows the speed setting of its role, never above the filament's volumetric limit; a move that was
// already slowed by something else (cooling, overhangs, small perimeters) does not get faster. The
// part of the move time spent at constant speed scales with the speed, the rest (acceleration and
// braking) with speed / acceleration. First layer, bridges, overhangs, retractions, tool changes,
// heating and start code keep their time, and a faster layer is not shorter than the minimum layer
// time of the cooling settings. Standard library only.
#pragma once

#include "SpeedModes.hpp"

#include <array>
#include <string>

namespace Slic3r { namespace D5X { namespace speed {

enum class Role { outer_wall, inner_wall, sparse_infill, solid_infill, top_surface, gap_infill, support, support_interface, travel, fixed };
inline constexpr int ROLE_COUNT = 10;

using PerMode = std::array<double, MODE_COUNT>;

// Speed (mm/s) and acceleration (mm/s^2) setting of every role in every mode, 0 = not known (the
// factors of the mode are used instead).
struct RoleSettings
{
    std::array<PerMode, ROLE_COUNT> speed{};
    std::array<PerMode, ROLE_COUNT> accel{};
};

struct MoveSample
{
    Role     role           = Role::fixed;
    unsigned layer          = 0; // 0 = first layer and start code
    double   time           = 0; // s, as the slicer computed it
    double   length         = 0; // mm
    double   speed          = 0; // mm/s, as written to the G-code
    double   accel          = 0; // mm/s^2
    double   mm3_per_mm     = 0; // 0 for travel
    double   max_volumetric = 0; // mm^3/s of the filament, 0 = none
    double   min_layer_time = 0; // s, cooling of the filament, 0 = off
};

struct Estimate
{
    PerMode seconds{};          // print time per mode; the sliced mode has the slicer's own time
    PerMode flow_limited{};     // share (0..1) of the printing time that the flow keeps below the mode's speed
    double  max_volumetric = 0; // mean limit of the flow limited moves, 0 = none
};

class Estimator
{
public:
    Estimator(const RoleSettings &settings, Mode sliced);
    // Moves in print order.
    void add(const MoveSample &move);
    // total: the slicer's print time of the plate.
    Estimate finish(double total);

private:
    void close_layer();

    RoleSettings m_settings;
    int          m_sliced;
    unsigned     m_layer     = 0;
    double       m_layer_old = 0;
    double       m_layer_min = 0;
    PerMode      m_layer_new{};
    PerMode      m_delta{};
    PerMode      m_limited{};
    double       m_printing   = 0;
    double       m_cap_weight = 0, m_cap_sum = 0;
};

enum class FlowHint { none, turbo_little, faster_little };

// From the shares of an estimate: does the filament flow make Sport and/or Turbo gain little?
FlowHint flow_hint(const PerMode &flow_limited);
// Before slicing: the same from the settings of sparse infill and inner walls and their line cross
// sections (mm^2). max_volumetric 0 = no limit.
FlowHint flow_hint(const RoleSettings &settings, double infill_area, double wall_area, double max_volumetric);

// Cross section of an extruded line, mm^2.
double line_area(double width, double layer_height);

// "<1 min", "45 min", "3 h 05 min", "2 d 4 h".
std::string format_duration(double seconds);

}}} // namespace Slic3r::D5X::speed
