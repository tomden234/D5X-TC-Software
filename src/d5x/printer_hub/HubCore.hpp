// D5XSlicer (DTC) - printer hub (AP2): common types of the Moonraker connection.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// The printer hub core has no wxWidgets dependency, so it can be tested without the GUI
// (src/d5x/printer_hub/tests). The GUI part lives in src/d5x/printer_hub/gui and is compiled
// into Orca's libslic3r_gui (see CMakeLists.txt in this folder).
#pragma once

#include "../ToolDockIds.hpp"

#include <array>
#include <chrono>
#include <cmath>
#include <string>
#include <utility>
#include <vector>

namespace Slic3r {
namespace D5X {
namespace hub {

// Physical dock numbers. Orca stores only the eight filament slots.
inline constexpr int dock_count = 10;
inline constexpr auto nozzle_docks = print_docks;
inline constexpr bool is_nozzle_dock(long long t)
{
    for (int id : nozzle_docks)
        if (id == t)
            return true;
    return false;
}


// Why a request failed. "offline" = nothing answers at that address (refused, unreachable,
// unknown host); "timeout" = something accepted the connection but did not answer in time.
enum class ErrorKind {
    none,
    bad_url,   // address could not be parsed or uses an unsupported scheme
    offline,   // connection refused / host unreachable / name not resolved
    timeout,   // no (complete) answer within the timeout
    http,      // HTTP status >= 400
    protocol,  // answer is not the expected JSON
    refused,   // refused by the D5X safety rules before anything was sent
};

const char *error_kind_name(ErrorKind kind);

template<class T> struct Result
{
    bool        ok{false};
    T           value{};
    ErrorKind   kind{ErrorKind::none};
    int         http_status{0};
    std::string message;

    static Result success(T v)
    {
        Result r;
        r.ok    = true;
        r.value = std::move(v);
        return r;
    }
    static Result failure(ErrorKind k, std::string msg, int status = 0)
    {
        Result r;
        r.kind        = k;
        r.message     = std::move(msg);
        r.http_status = status;
        return r;
    }
    template<class U> static Result failure_from(const Result<U> &other)
    {
        return failure(other.kind, other.message, other.http_status);
    }
};

struct Empty {};

// Fixed printer address (H4: first a fixed address, discovery later; no access from outside, H5).
// The API key is optional (DT2-F8: none in the LAN); it is only passed on, never stored or logged by D5X code.
struct Endpoint
{
    std::string base_url; // e.g. http://192.168.178.60:7125 (no trailing slash)
    std::string api_key;
};

struct Timeouts
{
    std::chrono::milliseconds connect{std::chrono::seconds(3)};
    std::chrono::milliseconds request{std::chrono::seconds(5)};
    // G-code scripts return when Klipper has queued (not executed) them; a long M400 can still take a while
    std::chrono::milliseconds gcode{std::chrono::seconds(60)};
};

// Webcam as listed by Moonraker (GET /server/webcams/list).
struct Webcam
{
    std::string name;
    std::string location;
    std::string service;      // mjpegstreamer, mjpegstreamer-adaptive, webrtc-camerastreamer, iframe, ...
    bool        enabled{true};
    std::string stream_url;   // may be relative to the printer address
    std::string snapshot_url; // may be relative to the printer address
    bool        flip_horizontal{false};
    bool        flip_vertical{false};
    int         rotation{0};
};

struct HeaterState
{
    bool   present{false};
    double temperature{std::nan("")};
    double target{0.0};
    double power{0.0};
};

// Klipper object names the hub reads. Defaults follow AP9 printer.cfg where it defines them
// ([heater_bed], [heater_generic chamber], [extruder]); the second bed zone and the names of the
// eight INDX tool heaters are assumptions (AP2-F3, AP2-F4) and can be changed in one place.
struct ObjectNames
{
    std::string bed_inner{"heater_bed"};
    std::string bed_outer{"heater_generic bed_outer"};
    std::string chamber{"heater_generic chamber"};
    std::array<std::string, dock_count> tools{{"extruder", "extruder1", "extruder2", "extruder3",
                                      "extruder4", "extruder5", "extruder6", "extruder7", "extruder8", "extruder9"}};

    // All objects the hub subscribes to (Moonraker ignores names Klipper does not know).
    std::vector<std::string> subscription() const;
};

// What the hub shows and what the safety rules look at. Built from the merged Moonraker status.
struct PrinterStatus
{
    // klippy / Moonraker
    std::string klippy_state; // ready, startup, shutdown, error, disconnected (empty = unknown)
    std::string state_message;
    // print job (print_stats, virtual_sdcard, display_status)
    std::string print_state; // standby, printing, paused, complete, cancelled, error
    std::string filename;
    double      progress{0.0}; // 0..1
    double      print_duration{0.0};
    // heaters
    HeaterState                bed_inner, bed_outer, chamber;
    std::array<HeaterState, dock_count> tools{};
    std::string                active_extruder; // toolhead.extruder
    // motion: toolhead.position = [X, Y, Z, E, A, B, P, Q] (AP9 K2, I3: X Y Z = TCP in world coordinates)
    std::vector<double> position;
    std::string         homed_axes;
    double              max_velocity{std::nan("")}; // toolhead limits (restored after anteach moves)
    double              max_accel{std::nan("")};
    // d5x_kinematics (AP9 status object); has_d5x = object present
    bool   has_d5x{false};
    int    tool{-1};
    bool   dry_run_known{false};
    bool   dry_run{false};
    bool   tilt_mode{false};
    bool   d5x_homed{false};
    double chamber_temp_max{55.0};
    // AP13 pellet counter of the prime station (save_variables), -1 = not reported
    long   station_count{-1};
    long   station_limit{-1};
    double eventtime{0.0};

    bool is_printing() const { return print_state == "printing" || print_state == "paused"; }
    bool klippy_ready() const { return klippy_state == "ready"; }
    // Largest heater target (0 = all heaters off); NaN-safe.
    double max_heater_target() const;
    bool   homed_xyz() const;
    // Value i of toolhead.position or NaN.
    double pos(size_t i) const { return i < position.size() ? position[i] : std::nan(""); }
};

} // namespace hub
} // namespace D5X
} // namespace Slic3r
