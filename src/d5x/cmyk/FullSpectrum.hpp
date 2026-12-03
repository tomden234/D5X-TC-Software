// D5XSlicer (D5X-TC) - AP12 "Full Spectrum" mode: as many clearly different mixed colours as possible
// from a few primary filaments (thin alternating layers, FullSpectrum style).
//   * select_primaries(): which k filaments of the set reproduce a list of target colours best
//   * make_palette():     n mixed colours that are as far apart as possible (farthest point selection
//                         in CIEDE2000) -> Orca mixed slots without knowing the model colours yet
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

#include "RecipeSolver.hpp"

#include <vector>

namespace Slic3r { namespace D5X { namespace Cmyk {

// OrcaSlicer 2.5 limits a project to 32 filaments including mixed slots (TriangleSelector
// EnforcerBlockerType::ExtruderMax); 8 are the physical tools of the D5X-TC.
constexpr int MAX_MIXED_SLOTS = 32 - MAX_TOOLS;

struct PrimaryChoice
{
    std::vector<int> tools;           // sorted tool indices
    double           mean_de00 = 0.;  // over the targets, best recipe per target (slider 0)
    double           max_de00 = 0.;
    size_t           recipes = 0;     // printable recipes of this choice
};

// All subsets with `count` tools of the set, best (mean, then max dE00) first; at most `keep` results.
// Targets empty: throws std::runtime_error.
std::vector<PrimaryChoice> select_primaries(const FilamentSet &set, const std::vector<Rgb> &targets_srgb, int count,
                                            const SolveOptions &options, size_t keep = 5);

// Up to `count` mixed recipes (no pure filaments), each at least `min_de00` away from the pure filaments
// and from the other palette colours. Greedy farthest point selection: the first entries cover the
// gamut coarsely, later ones refine it. `min_distance` per entry is stored in Candidate::de00.
std::vector<Candidate> make_palette(const RecipeTable &table, int count, double min_de00 = 3.0);

}}} // namespace Slic3r::D5X::Cmyk
