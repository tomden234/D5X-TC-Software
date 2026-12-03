// D5X: merge colour islands to save tool changes (AP4, slider "colour fidelity <-> fewer changes", G7).
// Copyright (c) 2026 D5X-TC project. License: AGPL-3.0.
//
// An island is a connected patch of one colour. A tool is needed in a layer as long as one island
// of its colour reaches that layer, so islands of one colour whose layer ranges overlap form a
// layer group (e.g. two eyes at the same height). Candidates for merging are
//  - layer groups (all islands of the group into their neighbouring colour),
//  - small islands on their own (area < visible_area_mm2: noise, small dots; removing one may save
//    nothing yet, but it can unlock a group),
//  - specks (area < min_island_area_mm2, about nozzle width squared): always merged below 100 %.
// Every candidate is rated by colour cost per saved tool change:
//   cost   C = sum(w(area) * CIEDE2000(own colour, neighbour colour)),  w(a) = a * min(1, a / visible_area_mm2)
//   saving S = (layers where the colour disappears) - (new (neighbour colour, layer) pairs), at least 1
//   rho      = (C / total area) * layer count / S
// The neighbour colour is the one with the longest common border. Candidates with rho <= lambda are
// merged cheapest first, in rounds until nothing changes. Adaptive slider (default): lambda is the
// rho of the cheapest (100 - fidelity) % of the first round's candidates, so the slider spreads over
// the islands of any model (100 % = nothing, 0 % = everything that saves changes). Alternative
// (adaptive = false), a fixed logarithmic scale:
//   lambda(f) = lambda_min * (lambda_max / lambda_min)^((100 - f) / 100), nothing at f = 100.
// A separate shell of one colour (no neighbour) is never merged.
#pragma once

#include "ColorSpace.hpp"
#include "LabeledMesh.hpp"
#include "ToolChanges.hpp"

#include <vector>

namespace Slic3r { namespace D5X { namespace Color {

struct MergeOptions
{
    double          fidelity_percent    = 100.; // 100 = keep all colours, 0 = fewest tool changes
    bool            adaptive            = true; // slider = quantile of the candidates (see above)
    double          lambda_min          = 0.01; // fixed logarithmic scale: rho accepted just below 100 ...
    double          lambda_max          = 5.;   // ... and at fidelity 0
    double          visible_area_mm2    = 4.;   // smaller islands are single candidates and weigh less
    double          min_island_area_mm2 = 0.2;  // specks below this (~ nozzle width squared) always go below 100 %
    int             max_rounds          = 30;
    LayerSpec       layers;
    PresenceOptions presence;
};

// Fixed (non-adaptive) threshold for opt.fidelity_percent; -1 at 100 %.
double merge_lambda(const MergeOptions &opt);

struct MergeStep
{
    int    seed_face  = -1;    // a face of the island (for applying the step with a bucket fill)
    int    from_label = -1;
    int    to_label   = -1;
    double area       = 0.;
    double delta_e    = 0.;
    int    saving     = 0;     // estimated tool changes saved (booked on the first island of a group)
    int    round      = 0;
    bool   speck      = false;
};

struct MergeResult
{
    std::vector<int>       labels;          // final label per face
    std::vector<MergeStep> steps;           // in application order
    double                 merged_area = 0.;
    // Area-weighted CIEDE2000 between original and final colour, over the whole surface.
    double mean_delta_e = 0.;
    // The same, over the changed faces only.
    double mean_delta_e_changed = 0.;
    int    islands_before = 0;
    int    islands_after  = 0;
    int    rounds         = 0;
    int    candidates     = 0;  // adaptive: number of rated candidates in the first round
    double lambda         = 0.; // threshold used (-1: nothing but specks)
};

// `label_colors[label]` is the colour of every label used in `labels` (CIELAB).
MergeResult merge_islands(const LabeledMesh &mesh, const MeshTopology &topo, const std::vector<int> &labels,
                          const std::vector<Lab> &label_colors, const MergeOptions &opt);

}}} // namespace Slic3r::D5X::Color
