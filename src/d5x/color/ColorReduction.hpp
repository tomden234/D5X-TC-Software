// D5X: reduction of many model colours to at most N tool colours (AP4).
// Copyright (c) 2026 D5X-TC project. License: AGPL-3.0.
//
// Two building blocks, both measuring colour difference with CIEDE2000:
//  - map_to_palette(): every source colour goes to the nearest palette (tool) colour, optionally
//    limited to at most `max_targets` palette entries (greedy backward elimination of the entry
//    whose removal costs least, weighted by the source weights, e.g. painted area).
//  - suggest_palette(): picks K representative colours out of the source colours (weighted
//    k-medoids in CIELAB), used when the filaments are not loaded yet ("which 8 filaments do I need?").
#pragma once

#include "ColorSpace.hpp"

#include <cstddef>
#include <vector>

namespace Slic3r { namespace D5X { namespace Color {

struct WeightedColor
{
    Rgb8   color;
    double weight = 1.; // e.g. painted surface area in mm^2; must be >= 0
};

struct ReductionResult
{
    std::vector<int>    assignment;   // per source colour: index into the palette, -1 if no palette entry is enabled
    std::vector<double> delta_e;      // per source colour: CIEDE2000 to the assigned palette colour
    std::vector<int>    used_targets; // sorted palette indices that received at least one source colour
    double weighted_mean_delta_e = 0.; // weighted by WeightedColor::weight
    double max_delta_e           = 0.;
};

// `enabled` (optional, same size as palette) excludes palette entries, e.g. empty tool slots.
// max_targets == 0 means "no limit". Ties are broken towards the lower palette index (deterministic).
ReductionResult map_to_palette(const std::vector<WeightedColor> &sources,
                               const std::vector<Rgb8>          &palette,
                               std::size_t                       max_targets = 0,
                               const std::vector<bool>          *enabled     = nullptr);

// Returns at most k colours chosen among the source colours (medoids). Deterministic.
// `assignment` (optional) receives the medoid index for every source colour.
std::vector<Rgb8> suggest_palette(const std::vector<WeightedColor> &sources, std::size_t k,
                                  std::vector<int> *assignment = nullptr);

// Merges identical colours (summing weights) and drops zero weights; keeps first-seen order.
std::vector<WeightedColor> merge_duplicates(const std::vector<WeightedColor> &sources);

}}} // namespace Slic3r::D5X::Color
