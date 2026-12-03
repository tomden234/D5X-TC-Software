// D5XSlicer (D5X-TC) - AP12 colour model of the layer mixing (see MixModel.hpp).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "MixModel.hpp"

#include <algorithm>
#include <cmath>
#include <sstream>

namespace Slic3r { namespace D5X { namespace Cmyk {

namespace {

double yn_channel(const std::vector<std::pair<double, double>> &weight_value, double n)
{
    double acc = 0.;
    for (const auto &[w, v] : weight_value)
        acc += w * std::pow(std::max(v, 0.), 1. / n);
    return std::pow(acc, n);
}

} // namespace

Rgb mix_wall_linear(const FilamentSet &set, const std::vector<std::pair<int, double>> &tool_fractions)
{
    const double n = std::max(set.params.n, 1.0);
    double total = 0.;
    for (const auto &[tool, frac] : tool_fractions)
        if (set.by_tool(tool) && frac > 0.)
            total += frac;
    if (total <= 0.)
        return {0., 0., 0.};
    std::vector<std::pair<double, double>> r, g, b;
    for (const auto &[tool, frac] : tool_fractions) {
        const Filament *f = set.by_tool(tool);
        if (!f || frac <= 0.)
            continue;
        const Rgb c = f->effective_linear();
        const double w = frac / total;
        r.emplace_back(w, c.r);
        g.emplace_back(w, c.g);
        b.emplace_back(w, c.b);
    }
    return {yn_channel(r, n), yn_channel(g, n), yn_channel(b, n)};
}

Rgb mix_wall_linear(const FilamentSet &set, const Recipe &recipe)
{
    std::vector<std::pair<int, double>> tf;
    for (size_t i = 0; i < recipe.components.size(); ++i)
        tf.emplace_back(recipe.components[i].tool, recipe.fraction(i));
    return mix_wall_linear(set, tf);
}

Rgb mix_top_linear(const FilamentSet &set, const std::vector<int> &tools_bottom_to_top, double layer_h,
                   const Rgb &background_linear)
{
    Rgb R = background_linear;
    for (int tool : tools_bottom_to_top) {
        const Filament *f = set.by_tool(tool);
        if (!f)
            continue;
        const double td = std::max(f->td_mm, 1e-3);
        const double T = std::pow(10., -layer_h / td);
        const double T2 = T * T;
        const Rgb c = f->effective_linear();
        R = {c.r * (1. - T2) + T2 * R.r, c.g * (1. - T2) + T2 * R.g, c.b * (1. - T2) + T2 * R.b};
    }
    return R;
}

Prediction predict(const FilamentSet &set, const Recipe &recipe)
{
    Prediction p;
    const Rgb wall = mix_wall_linear(set, recipe);
    p.wall_srgb = linear_to_srgb(wall);
    p.wall_lab = linear_to_lab(wall);

    const std::vector<int> seq = recipe.sequence();
    const int n = int(seq.size());
    const int top = std::max(1, set.params.top_layers);
    if (n == 0) {
        p.top_srgb_mean = p.wall_srgb;
        return p;
    }
    Rgb sum{0., 0., 0.};
    double de_sum = 0., de_max = 0.;
    // The print may end on any phase of the cycle; the last `top` layers are seq[phase - top + 1 .. phase].
    for (int phase = 0; phase < n; ++phase) {
        std::vector<int> stack;
        for (int k = top - 1; k >= 0; --k)
            stack.push_back(seq[size_t(((phase - k) % n + n) % n)]);
        const Rgb t = mix_top_linear(set, stack, set.params.layer_height_mm, wall);
        sum = {sum.r + t.r, sum.g + t.g, sum.b + t.b};
        const double de = delta_e2000(linear_to_lab(t), p.wall_lab);
        de_sum += de;
        de_max = std::max(de_max, de);
    }
    p.top_srgb_mean = linear_to_srgb({sum.r / n, sum.g / n, sum.b / n});
    p.top_de00_mean = de_sum / n;
    p.top_de00_max = de_max;
    return p;
}

double min_sublayer_height(const Recipe &recipe, double layer_height_mm)
{
    double m = layer_height_mm;
    for (size_t i = 0; i < recipe.components.size(); ++i)
        m = std::min(m, recipe.fraction(i) * layer_height_mm);
    return m;
}

std::string check_compatible(const FilamentSet &set, const Recipe &recipe)
{
    if (!recipe.valid())
        return "invalid recipe";
    const Filament *first = nullptr;
    for (const RecipeComponent &c : recipe.components) {
        const Filament *f = set.by_tool(c.tool);
        if (!f) {
            std::ostringstream ss;
            ss << "tool T" << c.tool << " is not in the filament set";
            return ss.str();
        }
        if (!first) {
            first = f;
            continue;
        }
        if (f->material != first->material)
            return "components have different material types (" + first->material + ", " + f->material + ")";
        if (std::abs(f->nozzle_diameter - first->nozzle_diameter) > 1e-6)
            return "components have different nozzle diameters";
    }
    if (recipe.components.size() > 1 && set.params.layer_height_mm + 1e-9 < set.params.min_layer_height_mm)
        return "layer height is below the minimum layer height";
    return {};
}

}}} // namespace Slic3r::D5X::Cmyk
