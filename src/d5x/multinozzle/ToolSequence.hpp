// D5XSlicer (D5X-TC) - AP11 tool order per layer with the fewest tool changes, time and waste estimate.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// On the D5X-TC every tool change docks one INDX tool and picks up another (about 12-14 s) and
// primes the new tool at the fixed prime station (no prime tower, R1-F3). So the number of tool
// changes, not the flush volume between filaments, is what a print order should minimise.
#pragma once

#include <cstddef>
#include <vector>

namespace Slic3r {
namespace D5X {
namespace MultiNozzle {

using LayerTools = std::vector<std::vector<unsigned int>>; // per layer: 0-based tools in print order

// Number of tool changes when the layers are printed in the given order, starting with
// `initial_tool` already loaded (< 0: none; the first pick-up is not a change).
std::size_t count_tool_changes(const LayerTools &order, int initial_tool = -1);

struct SequenceResult
{
    LayerTools  order;   // per layer the tools in print order (each tool once per layer)
    std::size_t changes = 0;
};

// Exact minimum over the whole print (dynamic programming over the last tool of every layer):
// a layer with k tools costs k-1 changes if it starts with the tool that ended the layer below,
// else k. Layers without tools are skipped. Ties keep the ascending tool order of Orca.
SequenceResult minimal_change_sequence(const LayerTools &layer_sets, int initial_tool = -1);

// Lower bound of the changes for the given tool sets (equals minimal_change_sequence().changes).
std::size_t minimal_tool_changes(const LayerTools &layer_sets, int initial_tool = -1);

// Cost model of one tool change on the D5X-TC.
struct ChangeCost
{
    double seconds_per_change    = 14.0; // printer profile machine_tool_change_time (AP1/R1: 12-14 s)
    double purge_mm3_per_change  = 28.0; // ASSUMED: 18 mm3 ramming + 10 mm3 purge (Prusa INDX template)
    double filament_density_g_cm3 = 1.24; // PLA (Orca generic)
};

struct ChangeEstimate
{
    std::size_t changes   = 0;
    double      time_s    = 0.;
    double      purge_mm3 = 0.;
    double      purge_g   = 0.;
};

ChangeEstimate estimate_changes(std::size_t changes, const ChangeCost &cost = ChangeCost());

} // namespace MultiNozzle
} // namespace D5X
} // namespace Slic3r
