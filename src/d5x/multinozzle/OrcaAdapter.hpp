// D5XSlicer (D5X-TC) - AP11 adapter between Orca's config objects and the multi-nozzle module.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Header only and templated on the Orca types, so d5x_multinozzle itself does not depend on
// libslic3r (no link cycle). Included only by the D5X hooks in Orca files (#ifdef D5X_ENABLE).
// Tool index = filament index: on the D5X-TC every filament slot is one tool.
#pragma once

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <functional>
#include <vector>

#include "d5x/multinozzle/MultiNozzle.hpp"

namespace Slic3r {
namespace D5X {
namespace MultiNozzle {

// Per tool nozzle data of a PrintConfig (nozzle_diameter, min_layer_height, max_layer_height),
// indexed by 0-based filament. On BBL multi-nozzle printers a filament is mapped to its extruder
// through filament_map, exactly like Orca's nozzle_diameter_for_filament() (PrintConfig.cpp).
template<class PrintConfigT>
std::vector<ToolNozzle> nozzles_from_config(const PrintConfigT &config, bool is_bbl_printer = false)
{
    const std::size_t tools = std::max(config.nozzle_diameter.values.size(), config.filament_diameter.values.size());
    std::vector<ToolNozzle> out(tools);
    for (std::size_t i = 0; i < tools; ++i) {
        std::size_t extruder = i;
        if (is_bbl_printer && config.nozzle_diameter.size() > 1 && i < config.filament_map.size())
            extruder = std::size_t(std::max(1, config.filament_map.get_at(i)) - 1);
        out[i].diameter         = config.nozzle_diameter.get_at(extruder);
        out[i].min_layer_height = config.min_layer_height.get_at(extruder);
        out[i].max_layer_height = config.max_layer_height.get_at(extruder);
    }
    return out;
}

// Same rules as Orca's PrintRegion::collect_object_printing_extruders() (PrintRegion.cpp).
template<class PrintRegionConfigT>
RegionUse region_use_from_config(const PrintRegionConfigT &rc, std::size_t num_filaments, bool has_brim)
{
    auto tool_of = [num_filaments](int filament_id) -> unsigned int {
        const int i = std::max(0, filament_id - 1);
        return (std::size_t(i) >= num_filaments) ? 0u : unsigned(i);
    };
    RegionUse r;
    r.tool[int(Feature::OuterWall)]     = tool_of(rc.outer_wall_filament_id.value);
    r.tool[int(Feature::InnerWall)]     = tool_of(rc.inner_wall_filament_id.value);
    r.tool[int(Feature::SparseInfill)]  = tool_of(rc.sparse_infill_filament_id.value);
    r.tool[int(Feature::InternalSolid)] = tool_of(rc.internal_solid_filament_id.value);
    r.tool[int(Feature::TopSurface)]    = tool_of(rc.top_surface_filament_id.value);
    r.tool[int(Feature::BottomSurface)] = tool_of(rc.bottom_surface_filament_id.value);

    const bool walls   = rc.wall_loops.value > 0 || has_brim;
    const double density = rc.sparse_infill_density.value;
    r.used[int(Feature::OuterWall)]     = walls;
    r.used[int(Feature::InnerWall)]     = walls && rc.wall_loops.value > 1;
    r.used[int(Feature::SparseInfill)]  = density > 0;
    r.used[int(Feature::InternalSolid)] = density > 0 || rc.top_shell_layers.value > 0 || rc.bottom_shell_layers.value > 0;
    r.used[int(Feature::TopSurface)]    = rc.top_shell_layers.value > 0;
    r.used[int(Feature::BottomSurface)] = rc.bottom_shell_layers.value > 0;
    r.infill_combination = rc.infill_combination.value;
    r.sparse_is_solid    = std::abs(density - 100.) < kEpsilon;
    return r;
}

template<class PrintRegionConfigT>
CombinationSetting combination_setting_from_config(const PrintRegionConfigT &rc)
{
    CombinationSetting s;
    s.value   = rc.infill_combination_max_layer_height.value;
    s.percent = rc.infill_combination_max_layer_height.percent;
    return s;
}

// PrintObject::all_regions() hands out std::reference_wrapper<const PrintRegion>.
template<class T> const T &unwrap_region(const T &region) { return region; }
template<class T> const T &unwrap_region(const std::reference_wrapper<T> &region) { return region.get(); }

// Tools that limit the layer height of a sliced PrintObject (PrintObject::update_slicing_parameters()).
template<class PrintObjectT>
std::vector<unsigned int> layer_height_tools_of_object(const PrintObjectT &object)
{
    const auto       &print     = *object.print();
    const std::size_t filaments = print.config().filament_diameter.size();
    std::vector<RegionUse>    regions;
    std::vector<unsigned int> volume_tools;
    for (const auto &region : object.all_regions())
        regions.push_back(region_use_from_config(unwrap_region(region).config(), filaments, print.has_brim()));
    for (const auto *volume : object.model_object()->volumes)
        for (int extruder : volume->get_extruders())
            if (extruder > 0)
                volume_tools.push_back(unsigned(extruder - 1));
    return layer_height_tools(object.object_extruders(), regions, volume_tools);
}

} // namespace MultiNozzle
} // namespace D5X
} // namespace Slic3r
