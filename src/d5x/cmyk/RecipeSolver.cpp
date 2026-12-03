// D5XSlicer (D5X-TC) - AP12 target colour -> mixing recipe (see RecipeSolver.hpp).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "RecipeSolver.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <numeric>

namespace Slic3r { namespace D5X { namespace Cmyk {

double change_penalty(double slider, double lambda0)
{
    const double s = std::clamp(slider, 0., 1.);
    if (s >= 0.999)
        return 1e6;
    return lambda0 * s / (1. - s);
}

std::vector<std::vector<int>> compositions(int n, int k)
{
    std::vector<std::vector<int>> out;
    if (k <= 0 || n < k)
        return out;
    std::vector<int> cur(size_t(k), 1);
    // Recursive fill: cur[i] >= 1, sum == n.
    struct Rec
    {
        static void run(std::vector<std::vector<int>> &out, std::vector<int> &cur, size_t i, int rest)
        {
            if (i + 1 == cur.size()) {
                cur[i] = rest;
                out.push_back(cur);
                return;
            }
            const int remaining_slots = int(cur.size() - i - 1);
            for (int v = 1; v <= rest - remaining_slots; ++v) {
                cur[i] = v;
                run(out, cur, i + 1, rest - v);
            }
        }
    };
    Rec::run(out, cur, 0, n);
    return out;
}

namespace {

void subsets(const std::vector<int> &tools, size_t k, size_t start, std::vector<int> &cur,
             std::vector<std::vector<int>> &out)
{
    if (cur.size() == k) {
        out.push_back(cur);
        return;
    }
    for (size_t i = start; i < tools.size(); ++i) {
        cur.push_back(tools[i]);
        subsets(tools, k, i + 1, cur, out);
        cur.pop_back();
    }
}

} // namespace

RecipeTable::RecipeTable(const FilamentSet &set, const SolveOptions &options) : m_set(set), m_options(options)
{
    std::vector<int> tools = options.tools.empty() ? set.tools() : options.tools;
    std::sort(tools.begin(), tools.end());
    tools.erase(std::unique(tools.begin(), tools.end()), tools.end());
    tools.erase(std::remove_if(tools.begin(), tools.end(), [&set](int t) { return set.by_tool(t) == nullptr; }),
                tools.end());

    const int kmax = std::clamp(options.max_components, 1, 4);
    const int nmax = std::clamp(options.max_cycle, 1, 10);
    for (int k = 1; k <= kmax && size_t(k) <= tools.size(); ++k) {
        std::vector<std::vector<int>> combos;
        std::vector<int> cur;
        subsets(tools, size_t(k), 0, cur, combos);
        for (const std::vector<int> &combo : combos) {
            for (int n = k; n <= (k == 1 ? 1 : nmax); ++n) {
                for (const std::vector<int> &w : compositions(n, k)) {
                    int g = 0;
                    for (int v : w)
                        g = std::gcd(g, v);
                    if (g != 1)
                        continue; // same ratio exists with a shorter cycle
                    std::vector<RecipeComponent> parts;
                    for (size_t i = 0; i < combo.size(); ++i)
                        parts.push_back({combo[i], w[i]});
                    Recipe r = make_recipe(parts);
                    if (!check_compatible(set, r).empty())
                        continue;
                    if (options.max_run_layers > 0 && r.longest_run() > options.max_run_layers && k > 1)
                        continue;
                    Candidate c;
                    c.recipe = r;
                    const Rgb lin = mix_wall_linear(set, r);
                    c.srgb = linear_to_srgb(lin);
                    c.lab = linear_to_lab(lin);
                    c.changes_per_layer = r.changes_per_layer();
                    m_entries.push_back(std::move(c));
                }
            }
        }
    }
}

SolveResult RecipeTable::solve(const Rgb &target_srgb, double slider) const
{
    SolveResult res;
    if (m_entries.empty())
        return res;
    const Lab target = srgb_to_lab(target_srgb);
    const double lambda = change_penalty(slider, m_options.lambda0);

    std::vector<Candidate> scored = m_entries;
    for (Candidate &c : scored) {
        c.de00 = delta_e2000(target, c.lab);
        c.cost = c.de00 + lambda * c.changes_per_layer;
    }
    auto by_cost = [](const Candidate &a, const Candidate &b) {
        if (a.cost != b.cost)
            return a.cost < b.cost;
        if (a.changes_per_layer != b.changes_per_layer)
            return a.changes_per_layer < b.changes_per_layer;
        return a.recipe.cycle() < b.recipe.cycle();
    };
    res.best = *std::min_element(scored.begin(), scored.end(), by_cost);
    res.most_faithful = *std::min_element(scored.begin(), scored.end(), [](const Candidate &a, const Candidate &b) {
        if (a.de00 != b.de00)
            return a.de00 < b.de00;
        return a.changes_per_layer < b.changes_per_layer;
    });
    res.fewest_changes = *std::min_element(scored.begin(), scored.end(), [](const Candidate &a, const Candidate &b) {
        if (std::abs(a.changes_per_layer - b.changes_per_layer) > 1e-12)
            return a.changes_per_layer < b.changes_per_layer;
        return a.de00 < b.de00;
    });

    // Pareto front of (changes per layer, dE00).
    std::vector<Candidate> sorted = scored;
    std::sort(sorted.begin(), sorted.end(), [](const Candidate &a, const Candidate &b) {
        if (std::abs(a.changes_per_layer - b.changes_per_layer) > 1e-12)
            return a.changes_per_layer < b.changes_per_layer;
        return a.de00 < b.de00;
    });
    double best_de = std::numeric_limits<double>::infinity();
    for (const Candidate &c : sorted) {
        if (c.de00 < best_de - 1e-9) {
            res.pareto.push_back(c);
            best_de = c.de00;
        }
    }
    return res;
}

}}} // namespace Slic3r::D5X::Cmyk
