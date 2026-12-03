// D5X: colour reduction (AP4). License: AGPL-3.0.
#include "ColorReduction.hpp"

#include <algorithm>
#include <limits>
#include <map>
#include <numeric>

namespace Slic3r { namespace D5X { namespace Color {

namespace {

// Distance table source x palette (CIEDE2000).
std::vector<std::vector<double>> distance_table(const std::vector<Lab> &a, const std::vector<Lab> &b)
{
    std::vector<std::vector<double>> d(a.size(), std::vector<double>(b.size(), 0.));
    for (size_t i = 0; i < a.size(); ++i)
        for (size_t j = 0; j < b.size(); ++j)
            d[i][j] = ciede2000(a[i], b[j]);
    return d;
}

// Nearest active target for every source; returns total weighted cost.
double assign(const std::vector<std::vector<double>> &d, const std::vector<double> &w, const std::vector<bool> &active,
              std::vector<int> &out)
{
    out.assign(d.size(), -1);
    double total = 0.;
    for (size_t i = 0; i < d.size(); ++i) {
        double best = std::numeric_limits<double>::max();
        for (size_t j = 0; j < active.size(); ++j)
            if (active[j] && d[i][j] < best) {
                best   = d[i][j];
                out[i] = int(j);
            }
        if (out[i] >= 0) total += w[i] * best;
    }
    return total;
}

} // namespace

std::vector<WeightedColor> merge_duplicates(const std::vector<WeightedColor> &sources)
{
    std::vector<WeightedColor>      out;
    std::map<std::uint32_t, size_t> index;
    for (const WeightedColor &s : sources) {
        if (!(s.weight > 0.)) continue;
        auto it = index.find(s.color.pack());
        if (it == index.end()) {
            index.emplace(s.color.pack(), out.size());
            out.push_back(s);
        } else
            out[it->second].weight += s.weight;
    }
    return out;
}

ReductionResult map_to_palette(const std::vector<WeightedColor> &sources, const std::vector<Rgb8> &palette,
                               std::size_t max_targets, const std::vector<bool> *enabled)
{
    ReductionResult res;
    std::vector<Lab> src_lab, pal_lab;
    std::vector<double> w;
    for (const WeightedColor &s : sources) {
        src_lab.push_back(to_lab(s.color));
        w.push_back(std::max(0., s.weight));
    }
    for (const Rgb8 &p : palette) pal_lab.push_back(to_lab(p));
    const auto d = distance_table(src_lab, pal_lab);

    std::vector<bool> active(palette.size(), true);
    if (enabled)
        for (size_t j = 0; j < active.size() && j < enabled->size(); ++j) active[j] = (*enabled)[j];

    std::vector<int> asg;
    assign(d, w, active, asg);

    auto used_count = [&](const std::vector<int> &a) {
        std::vector<bool> used(palette.size(), false);
        for (int t : a)
            if (t >= 0) used[size_t(t)] = true;
        // An active target nobody uses is dropped right away, it cannot help.
        for (size_t j = 0; j < used.size(); ++j)
            if (!used[j]) active[j] = false;
        return size_t(std::count(used.begin(), used.end(), true));
    };

    if (max_targets > 0) {
        size_t n_used = used_count(asg);
        while (n_used > max_targets) {
            // Remove the active target whose removal increases the weighted error least.
            double best_cost = std::numeric_limits<double>::max();
            int    best_j    = -1;
            for (size_t j = 0; j < active.size(); ++j) {
                if (!active[j]) continue;
                active[j] = false;
                std::vector<int> tmp;
                const double     cost = assign(d, w, active, tmp);
                active[j] = true;
                if (cost < best_cost - 1e-12) {
                    best_cost = cost;
                    best_j    = int(j);
                }
            }
            if (best_j < 0) break;
            active[size_t(best_j)] = false;
            assign(d, w, active, asg);
            n_used = used_count(asg);
        }
    }

    res.assignment = asg;
    res.delta_e.assign(sources.size(), 0.);
    double wsum = 0.;
    std::vector<bool> used(palette.size(), false);
    for (size_t i = 0; i < sources.size(); ++i) {
        if (asg[i] < 0) continue;
        used[size_t(asg[i])] = true;
        res.delta_e[i] = d[i][size_t(asg[i])];
        res.weighted_mean_delta_e += w[i] * res.delta_e[i];
        wsum += w[i];
        if (w[i] > 0.) // a colour without area is not printed and must not look like an error
            res.max_delta_e = std::max(res.max_delta_e, res.delta_e[i]);
    }
    if (wsum > 0.) res.weighted_mean_delta_e /= wsum;
    for (size_t j = 0; j < used.size(); ++j)
        if (used[j]) res.used_targets.push_back(int(j));
    return res;
}

std::vector<Rgb8> suggest_palette(const std::vector<WeightedColor> &sources_in, std::size_t k, std::vector<int> *assignment)
{
    // Work on unique colours; map back at the end.
    const std::vector<WeightedColor> uniq = merge_duplicates(sources_in);
    if (assignment) assignment->assign(sources_in.size(), -1);
    if (uniq.empty() || k == 0) return {};

    std::vector<Lab>    lab;
    std::vector<double> w;
    for (const WeightedColor &s : uniq) {
        lab.push_back(to_lab(s.color));
        w.push_back(s.weight);
    }
    const size_t n = uniq.size();
    k = std::min(k, n);

    // Pairwise distances (n is the number of distinct colours, small in practice: painted
    // models use <= 32 states; textures are pre-clustered by OrcaSlicer's texture import).
    std::vector<std::vector<double>> d = distance_table(lab, lab);

    // Deterministic seeding: heaviest colour first, then the colour with the largest
    // weight * distance to the chosen set (weighted farthest point).
    std::vector<size_t> medoids;
    medoids.push_back(size_t(std::max_element(w.begin(), w.end()) - w.begin()));
    std::vector<double> mind(n);
    for (size_t i = 0; i < n; ++i) mind[i] = d[i][medoids[0]];
    while (medoids.size() < k) {
        size_t best = n;
        double best_score = -1.;
        for (size_t i = 0; i < n; ++i) {
            const double score = w[i] * mind[i];
            if (score > best_score + 1e-12) {
                best_score = score;
                best       = i;
            }
        }
        if (best == n || best_score <= 0.) break;
        medoids.push_back(best);
        for (size_t i = 0; i < n; ++i) mind[i] = std::min(mind[i], d[i][best]);
    }

    // Voronoi iteration (alternating k-medoids).
    std::vector<int> label(n, 0);
    for (int iter = 0; iter < 50; ++iter) {
        for (size_t i = 0; i < n; ++i) {
            double best = std::numeric_limits<double>::max();
            for (size_t m = 0; m < medoids.size(); ++m)
                if (d[i][medoids[m]] < best) {
                    best     = d[i][medoids[m]];
                    label[i] = int(m);
                }
        }
        bool changed = false;
        for (size_t m = 0; m < medoids.size(); ++m) {
            double best_cost = std::numeric_limits<double>::max();
            size_t best_c    = medoids[m];
            for (size_t c = 0; c < n; ++c) {
                if (label[c] != int(m)) continue;
                double cost = 0.;
                for (size_t i = 0; i < n; ++i)
                    if (label[i] == int(m)) cost += w[i] * d[i][c];
                if (cost < best_cost - 1e-9) {
                    best_cost = cost;
                    best_c    = c;
                }
            }
            if (best_c != medoids[m]) {
                medoids[m] = best_c;
                changed    = true;
            }
        }
        if (!changed) break;
    }

    std::vector<Rgb8> out;
    for (size_t m : medoids) out.push_back(uniq[m].color);
    if (assignment) {
        std::vector<Lab> pal;
        for (const Rgb8 &c : out) pal.push_back(to_lab(c));
        for (size_t i = 0; i < sources_in.size(); ++i) {
            const Lab l   = to_lab(sources_in[i].color);
            double    best = std::numeric_limits<double>::max();
            for (size_t m = 0; m < pal.size(); ++m) {
                const double de = ciede2000(l, pal[m]);
                if (de < best) {
                    best             = de;
                    (*assignment)[i] = int(m);
                }
            }
        }
    }
    return out;
}

}}} // namespace Slic3r::D5X::Color
