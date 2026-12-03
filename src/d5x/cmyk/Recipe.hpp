// D5XSlicer (D5X-TC) - AP12 CMYK-like colour printing with thin alternating layers.
// Mixing recipe ("Mischrezept"): which tools, and how many layers of each per repeating cycle.
// This is the integer form of an OrcaSlicer 2.5 mixed filament slot (filament_mixed_components +
// filament_mixed_sublayer_ratios, see OrcaMixedSlots.hpp).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

#include <string>
#include <vector>

namespace Slic3r { namespace D5X { namespace Cmyk {

struct RecipeComponent
{
    int tool = -1;   // physical tool 0..7
    int weight = 0;  // layers of this tool per cycle (> 0)
};

struct Recipe
{
    std::vector<RecipeComponent> components; // sorted by tool, no duplicates

    // Sum of the weights = layers per cycle.
    int    cycle() const;
    double fraction(size_t i) const;
    bool   valid() const;                    // >= 1 component, weights > 0, tools 0..7 and unique
    bool   is_pure() const { return components.size() == 1; }

    // Order of the tools within one cycle as Orca's deficit round-robin prints it for a mixed slot
    // that is alone on its layers (ratios = weight / cycle, ties to the lower tool).
    std::vector<int> sequence() const;
    // Tool changes per cycle when the cycle repeats (cyclic transitions of sequence()).
    int    changes_per_cycle() const;
    double changes_per_layer() const;
    // Longest run of one tool within the repeating sequence, in layers.
    int    longest_run() const;

    // Weights divided by their greatest common divisor (1:1 instead of 2:2).
    Recipe reduced() const;
    // Human readable, e.g. "T0:2 T1:1".
    std::string to_string() const;

    bool operator==(const Recipe &o) const;
};

// Builds a recipe from (tool, weight) pairs; sorts, merges duplicate tools, drops zero weights.
Recipe make_recipe(std::vector<RecipeComponent> parts);

}}} // namespace Slic3r::D5X::Cmyk
