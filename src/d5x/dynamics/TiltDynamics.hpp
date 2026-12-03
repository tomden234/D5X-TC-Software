// D5XSlicer (D5X-TC) - dynamic tilting: smooth angle profiles along the tool path (work package AP10).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// The AP8 tilt slicer gives every move a target pose. In a transition fan the build direction steps once
// per layer (at the layer change), in rigid pieces it is constant. Printed like that, bed and head move in
// short bursts at every layer change, and the firmware has to stop or slow down there (jumps of the angular
// rates at the junctions, I1 dynamics.planner). AP10 replaces the staircase by smooth angle profiles over
// the print time, so bed and head tilt continuously while the nozzle prints (R1-F14):
//
//  * The machine channels A, B (bed angles, deg) and I, J (projection of the head tool axis,
//    sin P cos Q and sin P sin Q, the space in which the AP9 firmware interpolates the head, AP9-F3) are
//    smoothed with three cascaded centred moving averages of widths T1 >= T2 = T1/2 >= T3 = T1/4 over the
//    nominal print time (move durations from the planned feed rates, relative to the bed). For a target
//    step D the result has |rate| <= D/T1, |accel| <= D/(T1 T2), |jerk| <= D/(T1 T2 T3) (bounded jerk,
//    "S-curve"), and a staircase with one step per layer becomes a continuous ramp through the layers.
//  * Hard boundaries (first move after D5X_TILT ON, D5X_PARK_BED or a tool change; last move before them)
//    are pinned: the averaging windows shrink there, so these poses stay exactly as planned by AP8.
//  * The result is checked against the limits at the planned speed: bed tilt rate/acceleration/jerk (on
//    |(dA, dB)|), head axis rate/acceleration/jerk, bed slider speed (3-PRS, closed-form kinematics). A
//    violation first widens the filter of that segment (as long as the tool axis stays within the allowed
//    deviation from the layer orientation); what remains slows the moves around it down (feed factor).
//  * E6 (quality vs time) sets the filter width, the fraction of the limits used for planning and the
//    allowed deviation (DynamicSettings::from_quality).
// The caller recomputes X Y Z (world, RTCP) from the smoothed bed angles for every point, so the nozzle tip
// stays exactly on the sliced path in the bed frame; only the orientation of bed and head is smoothed.
// The module depends on Eigen and nlohmann only (no libslic3r), see tests/test_dynamics.cpp.
#pragma once

#include <array>
#include <string>
#include <vector>

#include <nlohmann/json.hpp>

#include "d5x/kinematics/D5XKinematics.hpp"

namespace Slic3r {
namespace D5X {

// ------------------------------------------------------------------------------------------ limits
// Dynamic limits of the tilt axes. Sources (later ones win): built-in defaults = I1 1.1.0
// dynamics.planner (DT2, assumed), the machine description given to the slicer, the payload table of the
// twin (bed tilt rate/acceleration for the mass of the printed part).
struct TiltLimits
{
    double bed_rate     = 8.0;    // deg/s, bed tilt |(dA/dt, dB/dt)|
    double bed_accel    = 80.0;   // deg/s^2
    double bed_jerk     = 800.0;  // deg/s^3 (not in I1: assumed 10 x accel per second)
    double head_rate    = 20.0;   // deg/s, angular speed of the head tool axis
    double head_accel   = 200.0;  // deg/s^2
    double head_jerk    = 2000.0; // deg/s^3 (assumed like the bed)
    double slider_speed = 50.0;   // mm/s, bed slider (ball screw) speed
    double corner_rate  = 1.0;    // deg/s, firmware: allowed jump of the angular rate at a junction
    double max_velocity = 300.0;  // mm/s, toolhead speed cap (timing of the travel moves)
    bool   jerk_assumed = true;
    std::string source  = "built-in defaults (I1 1.1.0 dynamics.planner, DT2, assumed)";

    // Reads dynamics.planner of an I1 file (missing section or values keep the current values).
    void apply_machine_json(const std::string &path);
    nlohmann::json to_json() const;
};

// Bed tilt limits over the payload, computed by the digital twin (tools/make_tilt_limits.py ->
// resources/d5x/machine/d5x_tilt_limits.json): largest tilt rate (and acceleration = rate x accel_per_rate)
// for which the bed motors stay below their limit (safety factor of the twin) while the bed tilts
// 0 -> 30 deg -> 0 in 8 directions with the payload (mass, centre of mass height and radius on the bed).
struct PayloadTable
{
    struct Row
    {
        double mass_kg = 0, com_height = 0, com_radius = 0, rate = 0, accel = 0;
    };
    std::vector<Row> rows;
    std::string      source;
    nlohmann::json   meta;
    bool             loaded = false;

    static PayloadTable load(const std::string &path); // throws std::runtime_error
    // Conservative lookup: the row with the smallest rate among all rows whose mass, height and radius are
    // at least the requested ones; outside the table the last rows are used. Returns false without rows.
    bool lookup(double mass_kg, double com_height, double com_radius, double &rate, double &accel) const;
};

// ------------------------------------------------------------------------------------------ settings
struct DynamicSettings
{
    double quality       = 0.5;   // E6: 0 = time, 1 = quality
    double rate_fraction = 0.75;  // fraction of the limits the slicer plans with
    double smooth_time   = 1.5;   // s: width T1 of the first moving average (T2 = T1/2, T3 = T1/4)
    double smooth_min    = 0.15;  // s: smallest T1 (deviation control)
    double smooth_max    = 12.0;  // s: largest T1 (limit control)
    double max_dev_deg   = 2.0;   // allowed deviation of the tool axis from the layer orientation (extrusion)
    double grid_dt       = 0.005; // s: time grid of the smoothing
    double bed_tilt_max  = 29.5;  // deg: bed tilt cap of the accepted split (checked after smoothing)
    int    max_iter      = 40;

    // E6 slider: quality 0 (time) = wide filter (4 s), plan with 100 % of the limits, 3 deg deviation;
    // quality 1 = narrow filter (0.4 s), 50 % of the limits, 1 deg deviation. Linear in between (filter
    // width geometric).
    static DynamicSettings from_quality(double q);
    nlohmann::json         to_json() const;
};

// ------------------------------------------------------------------------------------------ input / output
// One G1 end point of the program in program order (bed frame).
struct DynPoint
{
    Vec3   p_bed = Vec3::Zero();
    double A = 0, B = 0, I = 0, J = 0; // target channels (deg, deg, -, -)
    Vec3   n_bed = Vec3::UnitZ();      // target tool axis in the bed frame (deviation check)
    double len  = 0;                   // bed-relative length of the move that ends here (mm)
    double feed = 0;                   // planned speed of that move relative to the bed (mm/s)
    bool   extrude       = false;      // the move extrudes (deviation matters)
    bool   segment_start = false;      // first point after a hard boundary (tilt on, park, tool change)
};

struct DynamicResult
{
    bool                ok = true;
    std::string         error;
    std::vector<double> A, B, I, J;     // smoothed channels at the points
    std::vector<double> feed_scale;     // <= 1: factor on the feed of the move ending at the point
    std::vector<double> t;              // nominal time at the points (s)
    std::vector<double> dev_deg;        // angle between smoothed and target tool axis (bed frame)
    nlohmann::json      report;

    // Smoothed channels at nominal time t (A, B, I, J); between grid samples linear.
    std::array<double, 4> at(double t) const;

    // internal: smoothing windows (time grid) for at()
    struct Window
    {
        double t0 = 0, dt = 0;
        std::vector<std::array<double, 4>> v;
    };
    std::vector<Window> windows;
    std::vector<std::array<double, 4>> point_values; // = (A, B, I, J) per point, for times outside windows
};

// Smooths the target channels of the points (see the file comment). `rtcp` gives the 3-PRS bed for the
// slider speeds and the deviation check.
DynamicResult smooth_tilt_dynamics(const Rtcp &rtcp, const std::vector<DynPoint> &pts, const TiltLimits &lim,
                                   const DynamicSettings &set);

// Head axis channels from a world tool axis and back.
inline std::array<double, 2> axis_to_ij(const Vec3 &a) { return {a.x(), a.y()}; }
Vec3 ij_to_axis(double I, double J);

} // namespace D5X
} // namespace Slic3r
