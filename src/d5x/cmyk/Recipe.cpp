// D5XSlicer (D5X-TC) - AP12 mixing recipes.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "Recipe.hpp"
#include "FilamentSet.hpp"

#include <algorithm>
#include <map>
#include <numeric>
#include <sstream>

namespace Slic3r { namespace D5X { namespace Cmyk {

int Recipe::cycle() const
{
    int n = 0;
    for (const RecipeComponent &c : components)
        n += c.weight;
    return n;
}

double Recipe::fraction(size_t i) const
{
    const int n = cycle();
    return (i < components.size() && n > 0) ? double(components[i].weight) / double(n) : 0.;
}

bool Recipe::valid() const
{
    if (components.empty())
        return false;
    for (size_t i = 0; i < components.size(); ++i) {
        const RecipeComponent &c = components[i];
        if (c.weight <= 0 || c.tool < 0 || c.tool >= MAX_TOOLS)
            return false;
        if (i > 0 && components[i - 1].tool >= c.tool)
            return false;
    }
    return true;
}

std::vector<int> Recipe::sequence() const
{
    // Same rule as ToolOrdering::resolve_mixed_filaments() (deficit round-robin, first maximum wins),
    // in exact integer units of 1/cycle layer instead of Orca's 1e-6 mm.
    const int n = cycle();
    std::vector<int> seq;
    if (n <= 0)
        return seq;
    std::vector<long long> accum(components.size(), 0);
    seq.reserve(size_t(n));
    for (int step = 0; step < n; ++step) {
        for (size_t k = 0; k < components.size(); ++k)
            accum[k] += components[k].weight;
        size_t sel = 0;
        for (size_t k = 1; k < components.size(); ++k)
            if (accum[k] > accum[sel])
                sel = k;
        accum[sel] -= n;
        seq.push_back(components[sel].tool);
    }
    return seq;
}

int Recipe::changes_per_cycle() const
{
    const std::vector<int> seq = sequence();
    if (seq.size() < 2)
        return 0;
    int changes = 0;
    for (size_t i = 0; i < seq.size(); ++i)
        if (seq[i] != seq[(i + 1) % seq.size()])
            ++changes;
    return changes;
}

double Recipe::changes_per_layer() const
{
    const int n = cycle();
    return n > 0 ? double(changes_per_cycle()) / double(n) : 0.;
}

int Recipe::longest_run() const
{
    const std::vector<int> seq = sequence();
    if (seq.empty())
        return 0;
    if (components.size() == 1)
        return int(seq.size());
    // Unroll twice so that runs across the cycle boundary are seen.
    std::vector<int> twice(seq);
    twice.insert(twice.end(), seq.begin(), seq.end());
    int best = 1, run = 1;
    for (size_t i = 1; i < twice.size(); ++i) {
        run = (twice[i] == twice[i - 1]) ? run + 1 : 1;
        best = std::max(best, run);
    }
    return std::min(best, int(seq.size()));
}

Recipe Recipe::reduced() const
{
    int g = 0;
    for (const RecipeComponent &c : components)
        g = std::gcd(g, c.weight);
    Recipe r = *this;
    if (g > 1)
        for (RecipeComponent &c : r.components)
            c.weight /= g;
    return r;
}

std::string Recipe::to_string() const
{
    std::ostringstream ss;
    for (size_t i = 0; i < components.size(); ++i) {
        if (i)
            ss << ' ';
        ss << 'T' << components[i].tool << ':' << components[i].weight;
    }
    return ss.str();
}

bool Recipe::operator==(const Recipe &o) const
{
    if (components.size() != o.components.size())
        return false;
    for (size_t i = 0; i < components.size(); ++i)
        if (components[i].tool != o.components[i].tool || components[i].weight != o.components[i].weight)
            return false;
    return true;
}

Recipe make_recipe(std::vector<RecipeComponent> parts)
{
    std::map<int, int> merged;
    for (const RecipeComponent &p : parts)
        if (p.weight > 0)
            merged[p.tool] += p.weight;
    Recipe r;
    for (const auto &[tool, weight] : merged)
        r.components.push_back({tool, weight});
    return r;
}

}}} // namespace Slic3r::D5X::Cmyk
