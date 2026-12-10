// D5XSlicer (DTC) - 1.5: tool change display (C1-C3). Events of a sliced G-code file for the time line under the
// preview, the markers in the 3D view and the summary (count + share of the print time).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Pure C++17. Reads the G-code text (Orca output with M73 and the D5X macros of klipper-konzept), so the same
// list feeds the slicer preview, the CLI d5x_tool_events and the digital twin (JSON, same names as the twin's steps).
#pragma once

#include <array>
#include <string>
#include <vector>

namespace Slic3r { namespace D5X { namespace Purpose {

// Tools T0..T9 (10 docks, Tom 2026-12-09). T10 and higher are ignored.
constexpr int kMaxTools = 10;

// C2: all kinds Tom ticked
enum class EventKind { ToolChange = 0, SelfTest, WipePurge, Calibration, FilamentLoad, FilamentUnload, NozzleXY, PausePark, Count };

const char *event_name(EventKind k);     // "tool_change", ... (JSON, twin)
const char *event_label_de(EventKind k); // "Werkzeugwechsel", ...
const char *event_colour(EventKind k);   // marker colour in preview and twin, "#RRGGBB"

struct ToolEvent
{
    EventKind   kind = EventKind::ToolChange;
    std::size_t line = 0;   // 1-based line in the G-code
    int         layer = 0;  // Orca layer number (0 before the first layer)
    double      t_s = 0.0;  // time from print start (s), from M73 R where present
    double      dur_s = 0.0;// assumed duration of the event (s)
    int         from = -1, to = -1; // tools for a change, tool of load/unload/check
    double      x = 0, y = 0, z = 0; // head position before the event (3D marker)
    bool        predicted = false;   // not written in the file, the firmware does it (e.g. XY check after 10 changes)
};

struct EventDurations
{
    double tool_change = 13.0, self_test = 45.0, wipe_purge = 8.0, calibration = 120.0, load = 25.0, unload = 20.0, nozzle_xy = 15.0,
           pause_park = 10.0;
    int    xy_every = 10; // F2: check after 10 changes (firmware, predicted)
};

struct EventSummary
{
    std::array<int, std::size_t(EventKind::Count)>    count{};
    std::array<double, std::size_t(EventKind::Count)> seconds{};
    double print_s = 0.0;           // total print time (M73 / "estimated printing time"), 0 = unknown
    double share(EventKind k) const { return print_s > 0 ? seconds[std::size_t(k)] / print_s : 0.0; }
    double tool_time_share() const; // all events together
};

std::vector<ToolEvent> parse_events(const std::string &gcode, const EventDurations &d = {});
EventSummary           summarize(const std::vector<ToolEvent> &events, double print_s);
double                 print_time_s(const std::string &gcode); // from "; estimated printing time" or the first M73 R

// One JSON document {summary, events}, for the CLI, the preview time line and the twin.
std::string to_json(const std::vector<ToolEvent> &events, const EventSummary &s);

}}} // namespace Slic3r::D5X::Purpose
