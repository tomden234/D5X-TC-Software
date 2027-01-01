// Physical nozzle docks of the DTC (5X), CAD v24: T0..T7 from the left. Filament slot n (1..8) is dock T<n-1>.
// The pen has no T number, it is put by hand into one of the docks.
#pragma once
#include <array>
#include <cstddef>
#include <string>
#include <string_view>

namespace Slic3r::D5X {

inline constexpr std::string_view printer_model = "DTC (5X)";
inline constexpr std::array<int, 8> print_docks{{0, 1, 2, 3, 4, 5, 6, 7}};

// True for the printer model of the DTC (5X) system profiles. Older user presets of the same printer still
// carry "D5X..." or "DTC" as printer_model, so those count as well. (The profiles were renamed from "D5X"
// to "DTC (5X)", but four checks still asked for "D5X" and silently switched features off.)
inline constexpr bool is_printer_model(std::string_view model)
{
    return model == printer_model || model.rfind("D5X", 0) == 0 || model.rfind("DTC", 0) == 0;
}

// Filament (1-based) a new object gets: on the DTC the first 0.5 mm head, because slot 1 is the 0.25 mm
// head and cannot print the standard 0.25 mm layers (Tom 2026-12-19).
inline constexpr int default_filament(std::string_view model) { return is_printer_model(model) ? 2 : 1; }
static_assert(default_filament("DTC (5X)") == 2 && default_filament("Bambu Lab X2D") == 1);

inline constexpr int dock_for_slot(int slot)
{
    return slot >= 0 && static_cast<std::size_t>(slot) < print_docks.size() ? print_docks[slot] : -1;
}

inline constexpr int slot_for_dock(int dock)
{
    for (std::size_t slot = 0; slot < print_docks.size(); ++slot)
        if (print_docks[slot] == dock)
            return static_cast<int>(slot);
    return -1;
}

// Saved presets and 3mf projects from the ten-dock layout (nozzles in T0-T3 and T6-T9) carry start and tool
// change G-code that adds 2 to the slot from the fifth head on. Rewrites exactly those template fragments to the
// eight-dock numbering; tool numbers somebody typed by hand stay as they are. Returns true when changed.
inline bool upgrade_dock_gcode(std::string &gcode)
{
    bool changed = false;
    auto replace = [&gcode, &changed](const std::string &from, const std::string &to) {
        for (std::size_t at = gcode.find(from); at != std::string::npos; at = gcode.find(from, at + to.size())) {
            gcode.replace(at, from.size(), to);
            changed = true;
        }
    };
    for (const std::string name : {"initial_tool", "next_extruder"})
        replace("{if " + name + " < 4}{" + name + "}{else}{" + name + " + 2}{endif}", "{" + name + "}");
    for (int slot = 4; slot < 8; ++slot) {
        const std::string n = std::to_string(slot);
        replace("{if is_extruder_used[" + n + "] and initial_tool != " + n + "}," + std::to_string(slot + 2) + "{endif}",
                "{if is_extruder_used[" + n + "] and initial_tool != " + n + "}," + n + "{endif}");
    }
    return changed;
}

} // namespace Slic3r::D5X
