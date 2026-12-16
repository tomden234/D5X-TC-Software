// Physical nozzle docks of the DTC (5X). Filament slots stay contiguous inside the slicer.
#pragma once
#include <array>
#include <cstddef>
#include <string_view>

namespace Slic3r::D5X {

inline constexpr std::string_view printer_model = "DTC (5X)";
inline constexpr std::array<int, 8> print_docks{{0, 1, 2, 3, 6, 7, 8, 9}};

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
