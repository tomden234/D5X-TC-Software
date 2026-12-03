// D5XSlicer (D5X-TC) - AP12 colour model of the layer mixing (see MixModel.hpp).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "MixModel.hpp"

#include <algorithm>
#include <cmath>
#include <map>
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

// Corrections of prusa-fdm-mixer (calibration v7), applied to a Yule-Nielsen prediction.
// Ported from https://github.com/prusa3d/prusa-fdm-mixer, cpp/prusa_fdm_mixer.cpp at commit
// bc3e3efb729403791fab13dfb5b328fc708a4685. Differences: no rounding to 8 bit between the steps and
// the Yule-Nielsen exponent comes from the filament set (3.0 is the value of the original).
// The correction weight N^N * prod(ratio) is 1 for equal shares and 0 for a pure filament. A third
// component with a very small share therefore switches the correction off, as in the original.
//
// Copyright (c) 2026 Ondrej Bartas (Prusa Research s.r.o.) and contributors, MIT License:
// Permission is hereby granted, free of charge, to any person obtaining a copy of this software and
// associated documentation files (the "Software"), to deal in the Software without restriction,
// including without limitation the rights to use, copy, modify, merge, publish, distribute,
// sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is
// furnished to do so, subject to the following conditions:
// The above copyright notice and this permission notice shall be included in all copies or
// substantial portions of the Software.
// THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT
// NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
// NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM,
// DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT
// OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
Rgb prusa_fdm_correction(const Rgb &base_linear, const std::vector<std::pair<double, double>> &fraction_lightness)
{
    double w = 1., l_min = 1e9, l_max = -1e9;
    for (const auto &[frac, L] : fraction_lightness) {
        if (frac >= 0.9999)
            return base_linear;
        w *= frac * double(fraction_lightness.size());
        l_min = std::min(l_min, L);
        l_max = std::max(l_max, L);
    }
    w = std::clamp(w, 0., 1.);
    const double strength = w * 1.375;
    const Lab    base = linear_to_lab(base_linear);

    const double gap = l_max - l_min;
    const double dL = -0.0477 * gap - 2.112 - 0.060 * std::max(0., gap - 15.);
    Lab out = base;
    out.L = base.L + dL * strength;

    const double chroma = std::hypot(base.a, base.b);
    if (chroma >= 0.01) {
        const double scale = std::max(0., chroma + (0.2780 * out.L - 15.580) * strength) / chroma;
        out.a = base.a * scale;
        out.b = base.b * scale;
    }
    const double c = std::hypot(out.a, out.b);
    if (c >= 1.) {
        constexpr double deg = 3.14159265358979323846 / 180.;
        double h = std::atan2(out.b, out.a) / deg;
        if (h < 0.)
            h += 360.;
        // Cyan band, triangular window 180..240 degrees (the original scales it with w, not with strength).
        h += 10.38 * std::max(0., 1. - std::abs(h - 210.) / 30.) * w;
        out.a = c * std::cos(h * deg);
        out.b = c * std::sin(h * deg);
    }
    return clamp01(lab_to_linear(out));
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
    std::map<int, double> merged; // the correction weight depends on the number of different filaments
    for (const auto &[tool, frac] : tool_fractions)
        if (set.by_tool(tool) && frac > 0.)
            merged[tool] += frac;
    std::vector<std::pair<double, double>> r, g, b, lightness;
    for (const auto &[tool, frac] : merged) {
        const Filament *f = set.by_tool(tool);
        const Rgb c = f->effective_linear();
        const double w = frac / total;
        r.emplace_back(w, c.r);
        g.emplace_back(w, c.g);
        b.emplace_back(w, c.b);
        lightness.emplace_back(w, linear_to_lab(c).L);
    }
    const Rgb base{yn_channel(r, n), yn_channel(g, n), yn_channel(b, n)};
    return set.params.wall_model == WallModel::PrusaFdm ? prusa_fdm_correction(base, lightness) : base;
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
