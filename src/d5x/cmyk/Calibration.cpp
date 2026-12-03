// D5XSlicer (D5X-TC) - AP12 calibration print and fit (see Calibration.hpp).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "Calibration.hpp"
#include "MixModel.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdio>
#include <functional>
#include <map>

namespace Slic3r { namespace D5X { namespace Cmyk {

namespace {

std::string lower(std::string s)
{
    for (char &c : s)
        c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    return s;
}

int find_by_name(const FilamentSet &set, const char *name)
{
    for (const Filament &f : set.filaments)
        if (lower(f.name) == name)
            return f.tool;
    return -1;
}

double luminance(const Filament &f)
{
    const Rgb c = f.effective_linear();
    return 0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b;
}

std::string make_id(char prefix, int number)
{
    char buf[16];
    std::snprintf(buf, sizeof(buf), "%c%02d", prefix, number);
    return buf;
}

// Golden-section search for the minimum of f on [a, b].
double golden_min(const std::function<double(double)> &f, double a, double b, int iterations = 60)
{
    const double g = (std::sqrt(5.) - 1.) / 2.;
    double c = b - g * (b - a), d = a + g * (b - a);
    double fc = f(c), fd = f(d);
    for (int i = 0; i < iterations; ++i) {
        if (fc < fd) {
            b = d;
            d = c;
            fd = fc;
            c = b - g * (b - a);
            fc = f(c);
        } else {
            a = c;
            c = d;
            fc = fd;
            d = a + g * (b - a);
            fd = f(d);
        }
    }
    return 0.5 * (a + b);
}

} // namespace

CalibrationPlan make_calibration_plan(const FilamentSet &set, const CalibrationOptions &opt)
{
    CalibrationPlan plan;
    plan.set_id = set.id;
    plan.layer_height_mm = set.params.layer_height_mm;
    plan.options = opt;
    const std::vector<int> tools = set.tools();
    int wall_no = 0, top_no = 0;

    auto add_wall = [&](const Recipe &r) {
        if (!check_compatible(set, r).empty())
            return;
        for (const CalibrationPatch &p : plan.patches)
            if (p.kind == PatchKind::Wall && p.recipe == r)
                return;
        CalibrationPatch p;
        p.id = make_id('W', ++wall_no);
        p.kind = PatchKind::Wall;
        p.recipe = r;
        p.label = r.to_string();
        plan.patches.push_back(p);
    };
    for (int t : tools)
        add_wall(make_recipe({{t, 1}}));
    for (size_t i = 0; i < tools.size(); ++i)
        for (size_t j = i + 1; j < tools.size(); ++j)
            for (const auto &[a, b] : opt.pair_weights)
                add_wall(make_recipe({{tools[i], a}, {tools[j], b}}).reduced());
    if (opt.cmy_triple) {
        const int c = find_by_name(set, "cyan"), m = find_by_name(set, "magenta"), y = find_by_name(set, "yellow");
        if (c >= 0 && m >= 0 && y >= 0)
            add_wall(make_recipe({{c, 1}, {m, 1}, {y, 1}}));
    }

    // Opacity steps on a contrasting base.
    const Filament *darkest = nullptr, *lightest = nullptr;
    for (const Filament &f : set.filaments) {
        if (!darkest || luminance(f) < luminance(*darkest))
            darkest = &f;
        if (!lightest || luminance(f) > luminance(*lightest))
            lightest = &f;
    }
    for (const Filament &f : set.filaments) {
        if (!darkest || !lightest)
            break;
        const Filament *base = (luminance(f) > 0.2 || &f == lightest) ? darkest : lightest;
        if (base == &f)
            base = (&f == darkest) ? lightest : darkest;
        if (base == &f)
            continue;
        for (int k : opt.opacity_steps) {
            CalibrationPatch p;
            p.id = make_id('D', ++top_no);
            p.kind = PatchKind::Top;
            p.recipe = make_recipe({{f.tool, 1}});
            p.base_tool = base->tool;
            p.cap_layers = k;
            char buf[64];
            std::snprintf(buf, sizeof(buf), "T%d x%d on T%d", f.tool, k, base->tool);
            p.label = buf;
            plan.patches.push_back(p);
        }
    }

    // Grid, centred on the bed origin.
    const int cols = std::max(1, opt.columns);
    const int n = int(plan.patches.size());
    const int rows = (n + cols - 1) / cols;
    for (int i = 0; i < n; ++i) {
        CalibrationPatch &p = plan.patches[size_t(i)];
        p.row = i / cols;
        p.col = i % cols;
        p.x_mm = (p.col - (cols - 1) / 2.) * opt.pitch_mm;
        p.y_mm = ((rows - 1) / 2. - p.row) * opt.pitch_mm;
    }
    return plan;
}

Rgb predict_patch(const FilamentSet &set, const CalibrationPatch &patch, double layer_height_mm)
{
    if (patch.kind == PatchKind::Wall)
        return linear_to_srgb(mix_wall_linear(set, patch.recipe));
    const Filament *base = set.by_tool(patch.base_tool);
    const Rgb background = base ? base->effective_linear() : Rgb{0., 0., 0.};
    const int tool = patch.recipe.components.empty() ? -1 : patch.recipe.components.front().tool;
    std::vector<int> stack(size_t(std::max(patch.cap_layers, 0)), tool);
    return linear_to_srgb(mix_top_linear(set, stack, layer_height_mm, background));
}

FitResult fit_calibration(const FilamentSet &set, const CalibrationPlan &plan, const std::vector<Measurement> &measurements,
                          const std::string &date)
{
    FitResult res;
    res.fitted = set;
    std::map<std::string, Rgb> meas;
    for (const Measurement &m : measurements)
        meas[m.patch_id] = m.srgb;
    const double lh = plan.layer_height_mm > 0. ? plan.layer_height_mm : set.params.layer_height_mm;

    // 1. Effective colours from the pure wall patches.
    for (const CalibrationPatch &p : plan.patches) {
        if (p.kind != PatchKind::Wall || !p.recipe.is_pure())
            continue;
        auto it = meas.find(p.id);
        Filament *f = res.fitted.by_tool(p.recipe.components.front().tool);
        if (it == meas.end() || !f) {
            res.warnings.push_back("no measurement for pure patch " + p.id + ", nominal colour kept");
            continue;
        }
        f->measured_srgb = clamp01(it->second);
        f->has_measured = true;
    }

    auto mean_de = [&](const FilamentSet &s, const std::function<bool(const CalibrationPatch &)> &filter) {
        double sum = 0.;
        int n = 0;
        for (const CalibrationPatch &p : plan.patches) {
            if (!filter(p))
                continue;
            auto it = meas.find(p.id);
            if (it == meas.end())
                continue;
            sum += delta_e2000(srgb_to_lab(predict_patch(s, p, lh)), srgb_to_lab(it->second));
            ++n;
        }
        return n ? sum / n : 0.;
    };

    // 2. Yule-Nielsen exponent from the mixed wall patches.
    auto is_mix = [](const CalibrationPatch &p) { return p.kind == PatchKind::Wall && p.recipe.components.size() > 1; };
    bool have_mix = false;
    for (const CalibrationPatch &p : plan.patches)
        if (is_mix(p) && meas.count(p.id))
            have_mix = true;
    if (have_mix) {
        FilamentSet trial = res.fitted;
        res.n = golden_min([&](double n) {
            trial.params.n = n;
            return mean_de(trial, is_mix);
        }, 1.0, 8.0);
        res.fitted.params.n = res.n;
        res.fitted.params.n_assumed = false;
    } else {
        res.n = res.fitted.params.n;
        res.warnings.push_back("no mixed wall patch measured, Yule-Nielsen n kept");
    }

    // 3. Transmission distance of every filament from its opacity steps.
    for (Filament &f : res.fitted.filaments) {
        const int tool = f.tool;
        auto is_step = [tool](const CalibrationPatch &p) {
            return p.kind == PatchKind::Top && !p.recipe.components.empty() && p.recipe.components.front().tool == tool;
        };
        bool have = false;
        for (const CalibrationPatch &p : plan.patches)
            if (is_step(p) && meas.count(p.id))
                have = true;
        if (!have)
            continue;
        FilamentSet trial = res.fitted;
        const double log_td = golden_min([&](double x) {
            trial.by_tool(tool)->td_mm = std::exp(x);
            return mean_de(trial, is_step);
        }, std::log(0.05), std::log(20.));
        f.td_mm = std::exp(log_td);
        f.td_assumed = false;
    }

    // Report.
    double sb = 0., sa = 0.;
    for (const CalibrationPatch &p : plan.patches) {
        auto it = meas.find(p.id);
        if (it == meas.end())
            continue;
        const Lab m = srgb_to_lab(it->second);
        PatchError e;
        e.id = p.id;
        e.de00_before = delta_e2000(srgb_to_lab(predict_patch(set, p, lh)), m);
        e.de00_after = delta_e2000(srgb_to_lab(predict_patch(res.fitted, p, lh)), m);
        sb += e.de00_before;
        sa += e.de00_after;
        res.max_de00_before = std::max(res.max_de00_before, e.de00_before);
        res.max_de00_after = std::max(res.max_de00_after, e.de00_after);
        res.patches.push_back(e);
    }
    res.used_patches = int(res.patches.size());
    if (res.used_patches > 0) {
        res.mean_de00_before = sb / res.used_patches;
        res.mean_de00_after = sa / res.used_patches;
    }
    res.fitted.calibration.date = date;
    res.fitted.calibration.patches = res.used_patches;
    res.fitted.calibration.mean_de00 = res.mean_de00_after;
    res.fitted.calibration.max_de00 = res.max_de00_after;
    return res;
}

}}} // namespace Slic3r::D5X::Cmyk
