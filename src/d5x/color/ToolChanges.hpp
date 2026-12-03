// D5X: tool changes per layer from a labelled mesh, with time and prime estimate (AP4, G7).
// Copyright (c) 2026 D5X-TC project. License: AGPL-3.0.
//
// This is a fast estimate for the live "colour fidelity <-> fewer changes" slider, before slicing.
// Model: a label is present in a layer if one of its triangles crosses the layer's slice plane
// (painted top/bottom surfaces reach `top_depth_mm`/`bottom_depth_mm` into the part, like
// OrcaSlicer's top/bottom shells); the object's own filament (`base_label`) prints walls/infill in
// every layer. Every tool is printed once per layer, and the order inside a layer is chosen to
// minimise changes over the whole print (dynamic programming, like OrcaSlicer's ToolOrdering keeps
// the last tool of a layer first in the next one). The very first tool pick-up is not counted.
// After slicing, OrcaSlicer's own statistics give the exact number.
#pragma once

#include "LabeledMesh.hpp"

#include <array>
#include <map>
#include <vector>

namespace Slic3r { namespace D5X { namespace Color {

struct LayerSpec
{
    double first_layer_height = 0.2; // mm
    double layer_height       = 0.2; // mm
};

struct PresenceOptions
{
    double top_depth_mm        = 0.8; // painted upward-facing surfaces reach this far down
    double bottom_depth_mm     = 0.8; // painted downward-facing surfaces reach this far up
    double horizontal_normal_z = 0.7; // |n_z| above this counts as a top/bottom surface
    int    base_label          = -1;  // label printed in every layer of the object (its own filament); -1 = none
};

struct CostModel
{
    // Assumptions (R1 section 6, AP1): INDX tool change incl. reheating ~12-14 s; prime at the fixed
    // prime station ~13 mg per change (Prusa XL value, no colour purge needed on a tool changer).
    double change_time_s = 14.0;
    double prime_mass_g  = 0.013;
};

// Slice plane heights (middle of each layer), first layer starting at zmin.
std::vector<double> slice_planes(double zmin, double zmax, const LayerSpec &spec);

// Layer index interval [first, last] touched by every face (last < first: none).
std::vector<std::array<int, 2>> face_layer_ranges(const MeshTopology &topo, const std::vector<double> &planes,
                                                  const PresenceOptions &opt);

using LayerSets = std::vector<std::vector<int>>; // per layer: sorted unique labels

LayerSets labels_per_layer(const MeshTopology &topo, const std::vector<int> &labels, const std::vector<double> &planes,
                           const PresenceOptions &opt);

// A virtual (mixed) label resolved to physical labels per layer.
struct MixedLabel
{
    std::vector<int> components;          // physical labels
    std::vector<int> pattern;             // physical label per layer, repeating (alternating layers)
    bool             sublayers = false;   // true: all components in every layer (sub-layer splitting)
};
using MixedMap = std::map<int, MixedLabel>;

LayerSets resolve_mixed(const LayerSets &sets, const MixedMap &mixed);

struct ChangeStats
{
    std::vector<int> changes_per_layer;  // changes needed for the layer (including the change into it)
    std::vector<int> tools_per_layer;    // distinct tools printed in the layer
    std::vector<int> first_tool;         // tool printed first in the layer (-1 for an empty layer)
    std::vector<int> last_tool;          // tool printed last in the layer (-1 for an empty layer)
    int    total_changes      = 0;
    int    max_tools_in_layer = 0;
    int    layers_with_change = 0;
    double time_s             = 0.;   // total_changes * change_time_s
    double prime_g            = 0.;   // total_changes * prime_mass_g
};

ChangeStats count_changes(const LayerSets &tools_per_layer, const CostModel &cost = {});

// Convenience: everything from a labelled mesh.
ChangeStats estimate_changes(const LabeledMesh &mesh, const MeshTopology &topo, const std::vector<int> &labels,
                             const LayerSpec &spec, const PresenceOptions &opt, const CostModel &cost = {},
                             const MixedMap *mixed = nullptr);

}}} // namespace Slic3r::D5X::Color
