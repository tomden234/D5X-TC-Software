// D5XSlicer (D5X-TC) - AP12 CMYK-like colour printing with thin alternating layers.
// Layer planning of mixed slots ("Wechselschicht-Planung").
//
// OrcaSlicer 2.5 prints a mixed slot without sub-layers by choosing ONE component per layer with a
// deficit round-robin (DRR): each layer every component earns ratio * layer height, the component
// with the largest credit is printed and pays one layer height (ToolOrdering::resolve_mixed_filaments).
// Each slot decides on its own. With several mixed regions on one layer (e.g. a colour gradient made of
// bands) the slots often pick different tools, so the layer needs many tool changes. On the D5X-TC every
// change costs ~14 s plus a prime pellet, so this matters more than the stripe pattern.
//
// pick_component() is the D5X selection rule. It is used by the simulation below AND by the hook in
// ToolOrdering.cpp (D5X_ENABLE), so the simulation predicts exactly what the slicer does:
//   * candidates: the Orca choice (largest credit) plus every component that may be printed now
//     without being over-used by more than `tolerance_layers` layer heights (credit - lh >= -tol);
//   * among them prefer a tool that is printed on this layer anyway (no extra change), then a tool of
//     the previous layer (no change at the layer boundary), then the largest credit.
// The credit of every component stays bounded (>= -(tol + lh)), so the mix ratio is kept over every
// window of a few cycles; only the stripe order changes. tolerance_layers = 0 is Orca's behaviour.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

#include "Recipe.hpp"

#include <cstddef>
#include <vector>

namespace Slic3r { namespace D5X { namespace Cmyk {

struct PickPolicy
{
    double tolerance_layers = 0.;  // 0 = OrcaSlicer behaviour (largest credit only)
    bool   prefer_shared = true;    // prefer tools already printed on this layer
    bool   prefer_previous = true;  // prefer tools printed on the previous layer
};

// Default tolerance of the slicer hook (in layer heights). Overridden by the environment variable
// D5X_CMYK_TOLERANCE (number >= 0; 0 switches the D5X rule off) until the G7 slider of AP4 exists
// as a configuration option (interface wish AP12-S2).
double default_tolerance_layers();

// accum: credits of the components AFTER this layer's ratio * lh was added (Orca's integer units).
// tools: physical tool (0-based) of every component, same order as accum.
// layer_tools / prev_layer_tools: physical tools known to be printed on this / the previous layer.
// Returns the index of the component to print. With tolerance 0 this is exactly Orca's choice.
size_t pick_component(const std::vector<long long> &accum, const std::vector<unsigned int> &tools,
                      long long lh_units, const PickPolicy &policy,
                      const std::vector<unsigned int> &layer_tools,
                      const std::vector<unsigned int> &prev_layer_tools);

// ---- Simulation of a whole print -------------------------------------------------------------------

struct PlanInput
{
    std::vector<Recipe>           slots;        // mixed slots
    std::vector<std::vector<int>> layer_slots;  // per layer: indices into slots present on that layer
    std::vector<std::vector<int>> layer_tools;  // per layer: plain (non-mixed) tools present (may be empty)
    double                        layer_height_mm = 0.1;
    double                        first_layer_height_mm = 0.;  // > 0: height of layer 0 (Orca weights DRR by height)
    bool                          sublayers = false; // Orca "Mixed color sublayer": all components every layer
};

struct LayerPlan
{
    std::vector<int> picks;  // per entry of layer_slots: chosen tool (-1 in sublayer mode)
    std::vector<int> tools;  // distinct tools of the layer, in print order (first = previous layer's last if possible)
    int              changes = 0;
};

struct SlotStats
{
    std::vector<double> target_fraction;
    std::vector<double> realized_fraction;
    double max_fraction_error = 0.;    // |realized - target| over the whole print
    double max_credit_layers = 0.;     // largest |credit| seen, in layer heights (local ratio deviation)
    int    longest_run = 0;            // longest stripe of one tool, layers
    int    layers = 0;
};

struct PlanResult
{
    std::vector<LayerPlan> layers;
    std::vector<SlotStats> slots;
    int    total_changes = 0;          // best order per layer (lower bound for these tool sets)
    int    orca_order_changes = 0;     // upper bound: previous layer's last tool first, then ascending (Orca may reorder better)
    double mean_tools_per_layer = 0.;
};

// Tool changes when every layer is printed in Orca's order (previous last tool first if present,
// the others ascending), as ToolOrdering does without flush-volume differences.
int orca_order_changes(const std::vector<std::vector<int>> &layer_sets);

// Simulates the per-layer choice (Orca integer arithmetic: units of 1e-6 mm) and counts tool changes
// with the best tool order per layer (dynamic programming over the last tool of each layer, i.e. the
// lower bound any reordering can reach for the chosen tool sets).
PlanResult simulate_plan(const PlanInput &input, const PickPolicy &policy);

// Minimal number of tool changes for a sequence of per-layer tool sets (first layer starts without a
// change). Also returns the print order per layer when order_out != nullptr.
int min_changes(const std::vector<std::vector<int>> &layer_sets, std::vector<std::vector<int>> *order_out = nullptr);

}}} // namespace Slic3r::D5X::Cmyk
