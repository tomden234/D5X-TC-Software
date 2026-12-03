// D5XSlicer (D5X-TC) - AP12 CMYK-like colour printing with thin alternating layers.
// Target colour -> mixing recipe. All recipes up to max_components tools and max_cycle layers per
// cycle are enumerated once per filament set (a few thousand), predicted with MixModel, and searched
// with the cost
//     cost = dE00(target, prediction) + lambda(slider) * tool changes per layer
// The slider is the G7 control "Farbtreue <-> wenig Wechsel" (0 = only colour fidelity counts,
// 1 = as few changes as possible). lambda(s) = lambda0 * s / (1 - s): at s = 0.5 a recipe that saves
// one tool change per layer may be lambda0 dE00 worse.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

#include "ColorSpace.hpp"
#include "FilamentSet.hpp"
#include "MixModel.hpp"
#include "Recipe.hpp"

#include <vector>

namespace Slic3r { namespace D5X { namespace Cmyk {

struct SolveOptions
{
    int              max_components = 3;   // 1..4 tools in one recipe
    int              max_cycle = 10;       // Orca snaps mixed ratios to denominators <= 10
    int              max_run_layers = 0;   // > 0: reject recipes whose longest stripe is longer (layers)
    double           lambda0 = 4.0;        // dE00 per (change per layer) at slider 0.5
    std::vector<int> tools;                // allowed tools, empty = all tools of the set
};

// lambda(slider); slider is clamped to [0, 1]; returns a very large value at 1.
double change_penalty(double slider, double lambda0);

struct Candidate
{
    Recipe recipe;
    Rgb    srgb;                 // predicted side-wall colour
    Lab    lab;
    double changes_per_layer = 0.;
    double de00 = 0.;            // to the target of the last solve (0 in the table)
    double cost = 0.;
};

struct SolveResult
{
    Candidate              best;          // minimum cost for the requested slider
    Candidate              most_faithful; // minimum dE00 (slider 0)
    Candidate              fewest_changes;// minimum changes, then minimum dE00 (slider 1)
    std::vector<Candidate> pareto;        // non-dominated (dE00, changes per layer), sorted by changes
};

class RecipeTable
{
public:
    RecipeTable(const FilamentSet &set, const SolveOptions &options);

    const std::vector<Candidate> &entries() const { return m_entries; }
    const FilamentSet            &set() const { return m_set; }
    const SolveOptions           &options() const { return m_options; }

    SolveResult solve(const Rgb &target_srgb, double slider) const;

private:
    FilamentSet            m_set;
    SolveOptions           m_options;
    std::vector<Candidate> m_entries;
};

// All compositions of n into k positive parts (helper, exposed for tests).
std::vector<std::vector<int>> compositions(int n, int k);

}}} // namespace Slic3r::D5X::Cmyk
