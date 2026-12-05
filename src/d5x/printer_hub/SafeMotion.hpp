// D5XSlicer (D5X-TC) - printer hub (AP2): the only way the slicer moves the printer.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Rules (KONTEXT rule 7, B13, DT2-F7, I3 section 3):
//  1. Printer state (fresh query right before checking and again right before sending):
//     Klipper ready, no print running, dry run ON (d5x_kinematics.dry_run, I3 D5X_DRY_RUN),
//     every heater target 0, homed, tilt mode off, bed and head at 0 deg (park pose).
//     The assistant never heats, extrudes, homes, changes tools, tilts or parks - that stays with
//     the operator at the printer (Mainsail/display, hand on the emergency stop).
//  2. Every target and every point along every segment (every `twin_step` mm) is checked with the
//     digital twin (POST /reachable, collision: true). Accepted: twin ok; or only "build_volume"
//     (service positions lie outside the print cylinder, as AP9-F11 A); or, for the last
//     segment into/out of an INDX dock only, "collision" whose contacts are all head/nozzle
//     against the static scene inside that dock's zone (the twin scene contains the parked tools,
//     AP2-F6). Anything else blocks the whole move; nothing is sent.
//  3. Conservative speeds (travel 20 mm/s, docking and jogging 5 mm/s, 200 mm/s^2), set with
//     SET_VELOCITY_LIMIT for the move and restored afterwards; absolute G1 X Y Z F only.
//  4. The script is checked once more against a whitelist before it is sent.
#pragma once

#include "Anteach.hpp"
#include "MoonrakerClient.hpp"
#include "TwinClient.hpp"

#include <functional>
#include <map>
#include <string>
#include <vector>

namespace Slic3r {
namespace D5X {
namespace hub {

struct SafetyLimits
{
    double travel_speed{20.0};   // mm/s
    double approach_speed{5.0};  // mm/s, last segment into a dock / onto a point, retract
    double jog_speed{5.0};       // mm/s
    double accel{200.0};         // mm/s^2
    double max_jog{10.0};        // mm per jog and axis
    double lift{20.0};           // mm above purge/wiper/calibration points for the approach
    double twin_step{10.0};      // mm between twin samples on a segment
    double position_tolerance{0.5}; // mm: "head is at the approach point"
    // Zone around a dock (world, relative to the nominal dock tip, y towards the dock row negative)
    double dock_zone_half_x{25.0};  // = half the dock pitch
    double dock_zone_y_out{40.0};   // behind the dock tip (towards the frame)
    double dock_zone_y_in{30.0};    // in front of the dock tip (towards the bed)
    double dock_zone_z_below{10.0};
    double dock_zone_z_above{60.0};
    double max_teach_deviation{30.0}; // mm from nominal; more needs an explicit confirmation (GUI)

    nlohmann::json to_json() const;
};

// Result of the printer state rules (rule 1). `problems` are short English keys + text.
struct GuardResult
{
    bool                     allowed{false};
    std::vector<std::string> problems; // "key: text"
};

GuardResult check_printer_state(const PrinterStatus &s);

enum class SegmentRole { travel, approach, seat, retract, jog };
const char *segment_role_name(SegmentRole r);

struct Segment
{
    Vec3        from{0, 0, 0}, to{0, 0, 0};
    double      speed{5.0}; // mm/s
    SegmentRole role{SegmentRole::travel};
    int         dock_tool{-1}; // dock contact may be accepted for this dock (seat/retract/jog in a dock zone)
};

struct MovePlan
{
    std::string          goal;     // human readable, e.g. "approach dock_t3"
    std::string          point_id; // anteach point the move belongs to (may be empty)
    std::vector<Segment> segments;
    std::string          error;    // planning refused (empty = ok)
    Vec3                 end() const { return segments.empty() ? Vec3{0, 0, 0} : segments.back().to; }
};

enum class SampleClass { ok, outside_volume, dock_contact, blocked, twin_unavailable };
const char *sample_class_name(SampleClass c);
bool        sample_allowed(SampleClass c);

struct SampleCheck
{
    int         segment{0};
    Vec3        point{0, 0, 0};
    SampleClass cls{SampleClass::blocked};
    std::vector<std::string> codes;
    std::string detail;
    double      min_distance{std::nan("")};
};

// Classifies one twin answer for a sample on `seg` (rule 2).
SampleClass classify(const TwinVerdict &v, const Segment &seg, const MachineNominal &m, const SafetyLimits &lim, std::string *why = nullptr);

// Is p inside the zone of dock t (world)?
bool in_dock_zone(const Vec3 &p, int tool, const MachineNominal &m, const SafetyLimits &lim);
// Dock whose zone contains p, or -1.
int dock_zone_of(const Vec3 &p, const MachineNominal &m, const SafetyLimits &lim);
// Approach point of a dock tip (CAD v15): straight in front of the dock, docks.safe_dx towards the middle (+Y).
// A radial approach would cross the neighbouring docks.
Vec3 dock_approach_point(const Vec3 &tip, const MachineNominal &m);

// --- planning (pure functions; `current` = commanded TCP from toolhead.position)
MovePlan plan_approach(const AnteachPoint &p, const Vec3 &current, const MachineNominal &m, const SafetyLimits &lim);
MovePlan plan_seat(const AnteachPoint &p, const Vec3 &current, const MachineNominal &m, const SafetyLimits &lim);
MovePlan plan_retract(const AnteachPoint &p, const Vec3 &current, const MachineNominal &m, const SafetyLimits &lim);
MovePlan plan_jog(const Vec3 &current, const Vec3 &delta, const MachineNominal &m, const SafetyLimits &lim);

// Sample points of a plan for the twin (first point = current pose).
std::vector<std::pair<int, Vec3>> plan_samples(const MovePlan &plan, const SafetyLimits &lim);

// Motion script: SET_VELOCITY_LIMIT (conservative), G90, G1 X Y Z F per segment, M400, restore limits.
std::string build_motion_script(const MovePlan &plan, const SafetyLimits &lim, double restore_velocity, double restore_accel);

// Rule 4: every line must be one of the allowed forms; speeds within the limits.
bool script_allowed(const std::string &script, const SafetyLimits &lim, std::string *why = nullptr);
// SAVE_VARIABLE lines only (no motion), names [a-z0-9_], numeric values.
bool save_script_allowed(const std::string &script, std::string *why = nullptr);

// Executes moves for the assistant: fresh status -> rules -> twin check of every sample ->
// whitelist -> fresh status again (unchanged position) -> send. Nothing is sent if any step fails.
class SafeMotion
{
public:
    struct Report
    {
        bool                     sent{false};
        bool                     allowed{false};
        std::vector<std::string> problems;
        std::vector<SampleCheck> samples;
        std::string              script;
        PrinterStatus            status_before;
        int                      twin_tool{3};
    };
    using Progress = std::function<void(int done, int total)>;

    SafeMotion(const MoonrakerClient &printer, const TwinClient &twin, MachineNominal machine, SafetyLimits limits = {},
               ObjectNames names = {});

    const SafetyLimits   &limits() const { return m_limits; }
    const MachineNominal &machine() const { return m_machine; }

    // Fresh status from the printer (REST query).
    Result<PrinterStatus> fresh_status() const;

    enum class Goal { approach, seat, retract };
    // Plans from the current position and checks without sending (send = false) or executes.
    Report move_to_point(const AnteachPoint &p, Goal goal, bool send, const Progress &progress = {}) const;
    Report jog(const Vec3 &delta, bool send, const Progress &progress = {}) const;
    Report run_plan(const std::function<MovePlan(const Vec3 &current)> &make_plan, bool send, const Progress &progress) const;

    // Twin check of a single pose (no motion), e.g. "Pruefung aller Punkte".
    SampleCheck check_point(const Vec3 &p, int tool) const;

    // D5X_DRY_RUN ENABLE=1 (switching the dry run on is always allowed; off is never sent by the hub).
    Result<Empty> enable_dry_run() const;
    // SAVE_VARIABLE script (no motion): only when Klipper is ready and no print is running.
    Result<Empty> send_save_variables(const AnteachData &data) const;

private:
    const MoonrakerClient &m_printer;
    const TwinClient      &m_twin;
    MachineNominal         m_machine;
    SafetyLimits           m_limits;
    ObjectNames            m_names;
};

} // namespace hub
} // namespace D5X
} // namespace Slic3r
