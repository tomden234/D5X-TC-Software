// Physical nozzle docks of the DTC (5X). Filament slots stay contiguous inside the slicer.
#pragma once
#include <array>
#include <cstddef>
#include <string_view>

namespace Slic3r::D5X {

inline constexpr std::string_view printer_model = "DTC (5X)";
inline constexpr std::array<int, 8> print_docks{{0, 1, 2, 3, 6, 7, 8, 9}};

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

} // namespace Slic3r::D5X
