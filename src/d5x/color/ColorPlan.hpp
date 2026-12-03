// D5X: one call for the whole colour pipeline behind the slider (AP4, G7).
// Copyright (c) 2026 D5X-TC project. License: AGPL-3.0.
//
//   original labels --(reduction map: many colours -> tools)--> reduced labels
//                   --(island merge at the slider's fidelity)--> final labels
// with tool change / time / prime estimates for each stage and the colour error against the
// original colours.
#pragma once

#include "ColorSpace.hpp"
#include "IslandMerge.hpp"
#include "LabeledMesh.hpp"
#include "ToolChanges.hpp"

#include <vector>

namespace Slic3r { namespace D5X { namespace Color {

struct PlanSettings
{
    LayerSpec       layers;
    PresenceOptions presence;            // base_label refers to ORIGINAL labels
    CostModel       cost;
    double          fidelity_percent    = 100.;
    bool            adaptive            = true;
    double          lambda_min          = 0.01;
    double          lambda_max          = 5.;
    double          visible_area_mm2    = 4.;
    double          min_island_area_mm2 = 0.2;
    MixedMap        mixed;               // virtual labels (mixed recipes) -> physical labels
};

struct PlanResult
{
    std::vector<int> labels;           // final labels
    ChangeStats      original;          // every original colour as its own tool
    ChangeStats      reduced;           // after the reduction map
    ChangeStats      final_stats;       // after island merging
    MergeResult      merge;
    double           mean_delta_e = 0.; // area-weighted CIEDE2000 original -> final colour, whole surface
    double           max_delta_e  = 0.; // worst face
};

// `label_colors[label]` for every label (original and target labels share one numbering, e.g.
// OrcaSlicer filament ids). `reduction_map[label]` = target label, empty = identity.
PlanResult run_plan(const LabeledMesh &mesh, const MeshTopology &topo, const std::vector<int> &labels,
                    const std::vector<Rgb8> &label_colors, const std::vector<int> &reduction_map,
                    const PlanSettings &settings);

struct SweepPoint
{
    double fidelity = 0.;
    int    changes  = 0;
    double time_s   = 0.;
    double prime_g  = 0.;
    double mean_delta_e = 0.;
    int    islands  = 0;
    double merged_area = 0.;
};

std::vector<SweepPoint> sweep_fidelity(const LabeledMesh &mesh, const MeshTopology &topo, const std::vector<int> &labels,
                                       const std::vector<Rgb8> &label_colors, const std::vector<int> &reduction_map,
                                       PlanSettings settings, double step = 10.);

}}} // namespace Slic3r::D5X::Color
