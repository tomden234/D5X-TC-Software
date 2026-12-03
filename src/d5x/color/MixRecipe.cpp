// D5X: mixed colour recipes (AP4). License: AGPL-3.0.
#include "MixRecipe.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <functional>
#include <numeric>
#include <set>

namespace Slic3r { namespace D5X { namespace Color {

const char *mix_mode_name(MixMode m) { return m == MixMode::Sublayers ? "sublayers" : "alternate_layers"; }

bool parse_mix_mode(const std::string &s, MixMode &out)
{
    if (s == "alternate_layers") { out = MixMode::AlternateLayers; return true; }
    if (s == "sublayers") { out = MixMode::Sublayers; return true; }
    return false;
}

std::string MixModel::name() const { return "yule_nielsen"; }

int MixRecipe::total_weight() const
{
    int s = 0;
    for (const MixComponent &c : components) s += std::max(0, c.weight);
    return s;
}

Rgb8 predict_mix(const std::vector<Rgb8> &colors, const std::vector<double> &weights, const MixModel &model)
{
    if (model.predictor)
        return model.predictor(colors, weights);
    const double n = std::max(1e-3, model.yule_nielsen_n);
    double wsum = 0.;
    LinearRgb acc{ 0., 0., 0. };
    for (size_t i = 0; i < colors.size() && i < weights.size(); ++i) {
        if (!(weights[i] > 0.)) continue;
        const LinearRgb lin = to_linear(colors[i]);
        for (int c = 0; c < 3; ++c) acc[size_t(c)] += weights[i] * std::pow(std::max(0., lin[size_t(c)]), 1. / n);
        wsum += weights[i];
    }
    if (wsum <= 0.) return Rgb8();
    for (double &v : acc) v = std::pow(v / wsum, n);
    return from_linear(acc);
}

Rgb8 predict_mix(const MixRecipe &r, const std::vector<Rgb8> &tool_colors, const MixModel &model)
{
    std::vector<Rgb8>   cols;
    std::vector<double> w;
    for (const MixComponent &c : r.components) {
        if (c.tool < 0 || size_t(c.tool) >= tool_colors.size()) continue;
        cols.push_back(tool_colors[size_t(c.tool)]);
        w.push_back(double(c.weight));
    }
    return predict_mix(cols, w, model);
}

namespace {

int gcd_all(const std::vector<int> &w)
{
    int g = 0;
    for (int x : w) g = std::gcd(g, x);
    return g;
}

void weight_tuples(int k, int max_total, std::vector<std::vector<int>> &out)
{
    std::vector<int> cur(size_t(k), 1);
    // Enumerate compositions with every part >= 1 and sum <= max_total.
    std::function<void(int, int)> rec = [&](int idx, int used) {
        if (idx == k) {
            if (gcd_all(cur) == 1) out.push_back(cur);
            return;
        }
        const int remaining_parts = k - idx - 1;
        for (int v = 1; used + v + remaining_parts <= max_total; ++v) {
            cur[size_t(idx)] = v;
            rec(idx + 1, used + v);
        }
    };
    rec(0, 0);
}

} // namespace

std::vector<MixRecipe> find_mix_recipes(const Rgb8 &target, const std::vector<Rgb8> &tool_colors, const FindOptions &opt,
                                        const std::vector<bool> *enabled)
{
    struct Scored { MixRecipe r; double score; };
    std::vector<Scored> all;
    const Lab tlab = to_lab(target);
    std::vector<int> tools;
    for (size_t i = 0; i < tool_colors.size(); ++i)
        if (!enabled || (i < enabled->size() && (*enabled)[i])) tools.push_back(int(i));

    auto add = [&](const std::vector<int> &ts, const std::vector<int> &ws) {
        MixRecipe r;
        r.has_target = true;
        r.target     = target;
        for (size_t i = 0; i < ts.size(); ++i) r.components.push_back({ ts[i], ws[i] });
        r.predicted = predict_mix(r, tool_colors, opt.model);
        r.delta_e   = ciede2000(to_lab(r.predicted), tlab);
        double score = r.delta_e;
        if (ts.size() > 2) score += opt.component_penalty * double(ts.size() - 2);
        all.push_back({ r, score });
    };

    if (opt.include_single)
        for (int t : tools) add({ t }, { 1 });
    for (int k = 2; k <= std::min(opt.max_components, int(tools.size())); ++k) {
        std::vector<std::vector<int>> wts;
        weight_tuples(k, std::max(k, opt.max_total_weight), wts);
        // Combinations of k tools.
        std::vector<int> idx(static_cast<size_t>(k));
        std::iota(idx.begin(), idx.end(), 0);
        while (true) {
            std::vector<int> ts;
            for (int i : idx) ts.push_back(tools[size_t(i)]);
            for (const auto &w : wts) add(ts, w);
            int pos = k - 1;
            while (pos >= 0 && idx[size_t(pos)] == int(tools.size()) - k + pos) --pos;
            if (pos < 0) break;
            ++idx[size_t(pos)];
            for (int j = pos + 1; j < k; ++j) idx[size_t(j)] = idx[size_t(j - 1)] + 1;
        }
    }
    std::stable_sort(all.begin(), all.end(), [](const Scored &a, const Scored &b) {
        if (std::abs(a.score - b.score) > 1e-9) return a.score < b.score;
        if (a.r.components.size() != b.r.components.size()) return a.r.components.size() < b.r.components.size();
        return a.r.total_weight() < b.r.total_weight();
    });
    std::vector<MixRecipe> out;
    std::set<std::uint32_t> seen_pred;
    for (const Scored &s : all) {
        if (out.size() >= opt.max_results) break;
        // Skip recipes that predict exactly the same colour as a better one.
        if (!seen_pred.insert(s.r.predicted.pack()).second) continue;
        out.push_back(s.r);
    }
    return out;
}

std::vector<int> layer_pattern(const std::vector<MixComponent> &components, std::size_t n_layers)
{
    std::vector<int> out;
    out.reserve(n_layers);
    const int total = std::accumulate(components.begin(), components.end(), 0,
                                      [](int s, const MixComponent &c) { return s + std::max(0, c.weight); });
    if (components.empty() || total <= 0) return std::vector<int>(n_layers, -1);
    std::vector<long long> printed(components.size(), 0);
    for (std::size_t k = 0; k < n_layers; ++k) {
        // Choose the component that is most behind its share after this layer (largest remainder).
        size_t best = 0;
        double best_deficit = -1e300;
        for (size_t i = 0; i < components.size(); ++i) {
            const double share   = double(std::max(0, components[i].weight)) / double(total);
            const double deficit = share * double(k + 1) - double(printed[i]);
            if (deficit > best_deficit + 1e-12) {
                best_deficit = deficit;
                best         = i;
            }
        }
        ++printed[best];
        out.push_back(components[best].tool);
    }
    return out;
}

std::vector<int> layer_period(const std::vector<MixComponent> &components)
{
    int total = 0;
    for (const MixComponent &c : components) total += std::max(0, c.weight);
    return layer_pattern(components, size_t(std::max(0, total)));
}

std::string orca_components(const MixRecipe &r)
{
    std::string s;
    for (size_t i = 0; i < r.components.size(); ++i) {
        if (i) s += ',';
        s += std::to_string(r.components[i].tool + 1);
    }
    return s;
}

std::string orca_ratios(const MixRecipe &r)
{
    const int total = r.total_weight();
    std::string s;
    for (size_t i = 0; i < r.components.size(); ++i) {
        char buf[32];
        std::snprintf(buf, sizeof(buf), "%.4f", total > 0 ? double(r.components[i].weight) / double(total) : 0.);
        if (i) s += ',';
        s += buf;
    }
    return s;
}

std::vector<int> orca_percentages(const MixRecipe &r)
{
    const int total = r.total_weight();
    std::vector<int> pct(r.components.size(), 0);
    if (total <= 0 || r.components.empty()) return pct;
    std::vector<std::pair<double, size_t>> rem;
    int sum = 0;
    for (size_t i = 0; i < r.components.size(); ++i) {
        const double exact = 100. * double(r.components[i].weight) / double(total);
        pct[i] = int(std::floor(exact));
        sum += pct[i];
        rem.emplace_back(exact - pct[i], i);
    }
    std::stable_sort(rem.begin(), rem.end(), [](const auto &a, const auto &b) { return a.first > b.first; });
    for (size_t i = 0; sum < 100 && i < rem.size(); ++i, ++sum) ++pct[rem[i].second];
    return pct;
}

std::string validate_recipe(const MixRecipe &r, int max_tools)
{
    if (r.components.size() < 2) return "a recipe needs at least 2 components";
    if (r.components.size() > size_t(max_tools)) return "too many components";
    std::set<int> seen;
    for (const MixComponent &c : r.components) {
        if (c.tool < 0 || c.tool >= max_tools) return "tool index out of range: " + std::to_string(c.tool);
        if (c.weight < 1) return "weights must be positive integers";
        if (!seen.insert(c.tool).second) return "duplicate tool T" + std::to_string(c.tool);
    }
    return {};
}

std::string describe_recipe(const MixRecipe &r)
{
    std::string tools, weights;
    for (size_t i = 0; i < r.components.size(); ++i) {
        if (i) { tools += " + "; weights += ":"; }
        tools += "T" + std::to_string(r.components[i].tool);
        weights += std::to_string(r.components[i].weight);
    }
    return tools + " \xC2\xB7 " + weights;
}

}}} // namespace Slic3r::D5X::Color
