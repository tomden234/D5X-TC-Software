// D5XSlicer (D5X-TC) - AP11 multi-nozzle slicing: different nozzle sizes in one print.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Pure C++17 (no libslic3r types), so it can be unit tested on its own and linked into libslic3r
// without a dependency cycle. The Orca hooks (// D5X: in PrintObject.cpp) convert Orca's config
// objects with OrcaAdapter.hpp and call the functions below.
//
// Model of a D5X-TC multi-nozzle print (see docs/d5x/MEHRDUESEN.md):
//   * every tool T0..T7 has its own nozzle (diameter, min/max layer height),
//   * Orca already assigns a tool per feature ("filament for features") and per painted area, and
//     derives the line width of each feature from the nozzle of its tool,
//   * the object layer height is one value per layer for all tools; a coarse tool that only prints
//     sparse infill uses it every n-th layer: its infill is combined over n layers and printed in the
//     UPPERMOST layer of the group (height rule: no tool ever prints below material that is already
//     there, so the large nozzle never runs into freshly printed walls).
#pragma once

#include <array>
#include <cstddef>
#include <string>
#include <vector>

namespace Slic3r {
namespace D5X {
namespace MultiNozzle {

// Same constants as Orca's Slicing.cpp (MIN_LAYER_HEIGHT, MIN_LAYER_HEIGHT_DEFAULT) and
// libslic3r.h (EPSILON), so that the D5X results match Orca where Orca is not changed.
constexpr double kMinLayerHeight        = 0.01;
constexpr double kMinLayerHeightDefault = 0.07;
constexpr double kEpsilon               = 1e-4;

// Nozzle of one tool as configured in the printer profile.
struct ToolNozzle
{
    double diameter         = 0.4; // mm
    double min_layer_height = 0.;  // mm, 0 = Orca default (0.07 mm)
    double max_layer_height = 0.;  // mm, 0 = Orca default (75 % of the nozzle diameter)
};

// Orca's rules from Slicing.cpp (min_layer_height_from_nozzle / max_layer_height_from_nozzle).
double min_layer_height(const ToolNozzle &nozzle);
double max_layer_height(const ToolNozzle &nozzle);

// The six "filament for features" of Orca's PrintRegionConfig.
enum class Feature : int { OuterWall = 0, InnerWall, SparseInfill, InternalSolid, TopSurface, BottomSurface };
constexpr int kFeatureCount = 6;
const char *feature_name(Feature feature);

// What one print region prints and with which tool.
struct RegionUse
{
    std::array<unsigned int, kFeatureCount> tool{}; // 0-based tool per feature (resolved like Orca)
    std::array<bool, kFeatureCount>         used{}; // feature is printed at all (Orca's rules in
                                                    // PrintRegion::collect_object_printing_extruders)
    bool infill_combination = false;                // Orca option infill_combination
    bool sparse_is_solid    = false;                // sparse_infill_density == 100 %: Orca then combines
                                                    // internal solid surfaces instead of sparse ones
};

// True if `tool` prints sparse infill in `region` and nothing else in it, and the infill is combined
// over several layers. Such a tool only prints on every n-th layer, with the combined height.
bool is_combining_only_tool(const RegionUse &region, unsigned int tool);

// The tools whose min/max layer heights limit the (per layer) object layer height.
//   object_tools   0-based tools Orca collected for the object (PrintObject::object_extruders())
//   regions        the object's print regions
//   volume_tools   0-based tools of volumes and painted areas (they print every feature)
// Tools that print nothing but combined sparse infill are left out: their limit applies to the
// combined layer (region_combination_limit()). If that would leave no tool, object_tools is returned.
std::vector<unsigned int> layer_height_tools(const std::vector<unsigned int> &object_tools,
                                             const std::vector<RegionUse>    &regions,
                                             const std::vector<unsigned int> &volume_tools);

// Orca's "infill_combination_max_layer_height" (FloatOrPercent; 0 or 100 % = nozzle diameter).
struct CombinationSetting
{
    double value   = 100.;
    bool   percent = true;
};

// The feature whose surfaces Orca combines: sparse infill, or internal solid infill when the
// sparse infill density is 100 % (Orca's PrintObject::combine_infill()).
Feature combined_feature(const RegionUse &region);

// The combining tool is coarser than the finest tool that prints a per-layer feature of the region
// (walls, solid infill, top, bottom) - the D5X-TC case "1.0 mm nozzle for the infill".
bool is_coarse_combining_tool(const RegionUse &region, const std::vector<ToolNozzle> &nozzles);

// Maximum height of one combined infill layer of a region (`nozzles` indexed by 0-based tool).
// Orca: the setting relative to the SMALLER nozzle of the sparse and internal solid infill tools.
// D5X:  the setting relative to the nozzle of the tool that prints the combined surfaces
//       (combined_feature()); for a coarse combining tool additionally clamped to that tool's max
//       layer height (the "FIXME limit the layer height to max_layer_height" in Orca's
//       PrintObject::combine_infill()). With equal nozzles both rules give the same value, so
//       single-nozzle prints stay identical to Orca.
double region_combination_limit(const RegionUse &region, const std::vector<ToolNozzle> &nozzles,
                                const CombinationSetting &setting);

// Orca's original rule, for comparisons in tests and reports.
double orca_combination_limit(const RegionUse &region, const std::vector<ToolNozzle> &nozzles,
                              const CombinationSetting &setting);

// One layer of the object as seen by the combination planner.
struct PlanLayer
{
    double height      = 0.2;   // layer thickness, mm
    bool   first_layer = false; // first print layer (Orca: layer->id() == 0), never combined
};

// Orca's grouping (PrintObject::combine_infill()): returns combine[i] = number of layers that end
// at layer i and are printed together in layer i (0 or 1 = no combination). A group always ends
// in its uppermost layer - this is the height rule (see check_height_rule()).
std::vector<std::size_t> plan_infill_combination(const std::vector<PlanLayer> &layers, double limit);

// A group of combined layers [first, last] (indices into the layer list) and its total height.
struct CombinedGroup
{
    std::size_t first = 0;
    std::size_t last  = 0;
    double      height = 0.;
};
std::vector<CombinedGroup> combined_groups(const std::vector<PlanLayer> &layers, const std::vector<std::size_t> &combine);

// Warnings for a multi-nozzle setup (shown by the D5X hook in Print::validate()).
struct AssignmentIssue
{
    enum class Kind {
        LayerTooThick,       // a per-layer feature tool prints layers above its max layer height
        LayerTooThin,        // a per-layer feature tool prints layers below its min layer height
        NoCombination,       // a coarse sparse infill tool, but its infill is not combined
        CombinedTooThin,     // infill combined, but the limit allows less than 2 layers
    };
    Kind         kind;
    unsigned int tool = 0;  // 0-based
    Feature      feature = Feature::SparseInfill;
    double       value = 0.; // the layer height or limit involved, mm
    double       limit = 0.; // the bound that is violated, mm
    std::string  message;    // English, for logs and the Orca warning text
};

// Checks the tools of one region against the object layer height.
//   nozzles       per tool (index = 0-based tool)
//   layer_height  the object layer height (mm)
//   setting       infill combination height setting of the region
std::vector<AssignmentIssue> check_assignment(const RegionUse &region, const std::vector<ToolNozzle> &nozzles,
                                              double layer_height, const CombinationSetting &setting);

} // namespace MultiNozzle
} // namespace D5X
} // namespace Slic3r
