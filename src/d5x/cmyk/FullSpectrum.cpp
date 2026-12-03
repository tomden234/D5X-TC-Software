// D5XSlicer (D5X-TC) - AP12 "Full Spectrum" primary selection and palette (see FullSpectrum.hpp).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "FullSpectrum.hpp"

#include <algorithm>
#include <limits>
#include <stdexcept>

namespace Slic3r { namespace D5X { namespace Cmyk {

std::vector<PrimaryChoice> select_primaries(const FilamentSet &set, const std::vector<Rgb> &targets_srgb, int count,
                                            const SolveOptions &options, size_t keep)
{
    if (targets_srgb.empty())
        throw std::runtime_error("select_primaries: no target colours");
    const std::vector<int> pool = options.tools.empty() ? set.tools() : options.tools;
    if (count < 1 || size_t(count) > pool.size())
        throw std::runtime_error("select_primaries: count must be between 1 and the number of filaments");

    // Predict every recipe once: distance to each target, tools as a bit mask.
    const RecipeTable table(set, options);
    std::vector<Lab> targets;
    for (const Rgb &t : targets_srgb)
        targets.push_back(srgb_to_lab(t));
    struct Entry
    {
        unsigned           mask;
        std::vector<float> de;
    };
    std::vector<Entry> entries;
    entries.reserve(table.entries().size());
    for (const Candidate &c : table.entries()) {
        Entry e{0u, {}};
        for (const RecipeComponent &rc : c.recipe.components)
            e.mask |= 1u << rc.tool;
        for (const Lab &t : targets)
            e.de.push_back(float(delta_e2000(t, c.lab)));
        entries.push_back(std::move(e));
    }

    std::vector<PrimaryChoice> out;
    for (unsigned sel = 1; sel < (1u << pool.size()); ++sel) {
        PrimaryChoice choice;
        unsigned      mask = 0;
        for (size_t i = 0; i < pool.size(); ++i)
            if (sel & (1u << i)) {
                choice.tools.push_back(pool[i]);
                mask |= 1u << pool[i];
            }
        if (int(choice.tools.size()) != count)
            continue;
        std::sort(choice.tools.begin(), choice.tools.end());
        std::vector<float> best(targets.size(), std::numeric_limits<float>::max());
        for (const Entry &e : entries) {
            if ((e.mask & ~mask) != 0)
                continue;
            ++choice.recipes;
            for (size_t t = 0; t < best.size(); ++t)
                best[t] = std::min(best[t], e.de[t]);
        }
        if (choice.recipes == 0)
            continue;
        for (float d : best) {
            choice.mean_de00 += double(d) / double(best.size());
            choice.max_de00 = std::max(choice.max_de00, double(d));
        }
        out.push_back(std::move(choice));
    }
    std::sort(out.begin(), out.end(), [](const PrimaryChoice &a, const PrimaryChoice &b) {
        if (a.mean_de00 != b.mean_de00)
            return a.mean_de00 < b.mean_de00;
        if (a.max_de00 != b.max_de00)
            return a.max_de00 < b.max_de00;
        return a.tools < b.tools;
    });
    if (out.size() > keep)
        out.resize(keep);
    return out;
}

std::vector<Candidate> make_palette(const RecipeTable &table, int count, double min_de00)
{
    const std::vector<Candidate> &all = table.entries();
    std::vector<double>           dist(all.size(), std::numeric_limits<double>::max());
    auto                          add = [&](const Lab &lab) {
        for (size_t i = 0; i < all.size(); ++i)
            dist[i] = std::min(dist[i], delta_e2000(lab, all[i].lab));
    };
    // The pure filaments are printable anyway, the palette must add something to them.
    for (const Candidate &c : all)
        if (c.recipe.is_pure())
            add(c.lab);

    std::vector<Candidate> out;
    while (int(out.size()) < count) {
        size_t best = all.size();
        for (size_t i = 0; i < all.size(); ++i) {
            if (all[i].recipe.is_pure() || dist[i] < min_de00)
                continue;
            // Ties (within 0.01 dE00): the recipe with fewer tool changes.
            if (best == all.size() || dist[i] > dist[best] + 0.01 ||
                (dist[i] > dist[best] - 0.01 && all[i].changes_per_layer < all[best].changes_per_layer - 1e-12))
                best = i;
        }
        if (best == all.size())
            break;
        Candidate c = all[best];
        c.de00 = dist[best];
        out.push_back(c);
        add(c.lab);
    }
    return out;
}

}}} // namespace Slic3r::D5X::Cmyk
