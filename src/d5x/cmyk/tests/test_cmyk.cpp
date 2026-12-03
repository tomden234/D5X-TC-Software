// D5XSlicer (D5X-TC) - AP12 unit tests of the CMYK library (no Catch2 needed, runs with BUILD_TESTS=OFF).
// Run: ctest --test-dir <build> -C Release -R "^d5x_cmyk" --output-on-failure
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "d5x/cmyk/FullSpectrum.hpp"
#include "d5x/cmyk/Calibration.hpp"
#include "d5x/cmyk/CmykJson.hpp"
#include "d5x/cmyk/ColorSpace.hpp"
#include "d5x/cmyk/CostModel.hpp"
#include "d5x/cmyk/DisplayColor.hpp"
#include "d5x/cmyk/FilamentSet.hpp"
#include "d5x/cmyk/MixModel.hpp"
#include "d5x/cmyk/MixPlanner.hpp"
#include "d5x/cmyk/OrcaMixedSlots.hpp"
#include "d5x/cmyk/Recipe.hpp"
#include "d5x/cmyk/RecipeSolver.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <functional>
#include <map>
#include <numeric>
#include <random>
#include <set>
#include <string>
#include <vector>

using namespace Slic3r::D5X::Cmyk;

namespace {

int g_checks = 0, g_failures = 0;
std::string g_test;

void check(bool ok, const char *expr, const char *file, int line, const std::string &info = {})
{
    ++g_checks;
    if (!ok) {
        ++g_failures;
        std::printf("FAIL [%s] %s:%d: %s %s\n", g_test.c_str(), file, line, expr, info.c_str());
    }
}

#define CHECK(x) check((x), #x, __FILE__, __LINE__)
#define CHECK_INFO(x, info) check((x), #x, __FILE__, __LINE__, (info))
#define CHECK_NEAR(a, b, tol)                                                                              \
    do {                                                                                                   \
        const double _a = (a), _b = (b);                                                                   \
        char _buf[128];                                                                                    \
        std::snprintf(_buf, sizeof(_buf), "(%.6f vs %.6f)", _a, _b);                                       \
        check(std::abs(_a - _b) <= (tol), #a " ~ " #b, __FILE__, __LINE__, _buf);                          \
    } while (0)

struct Test
{
    const char           *name;
    std::function<void()> fn;
};
std::vector<Test> &tests()
{
    static std::vector<Test> t;
    return t;
}
struct Reg
{
    Reg(const char *n, std::function<void()> f) { tests().push_back({n, std::move(f)}); }
};
#define TEST(name)                                                                                         \
    static void name();                                                                                    \
    static Reg reg_##name(#name, name);                                                                    \
    static void name()

// ---------------------------------------------------------------------------------------------------
// Independent copy of OrcaSlicer's whole-layer DRR (ToolOrdering::resolve_mixed_filaments, else branch).
std::vector<int> orca_drr(const Recipe &r, int layers, double lh_mm)
{
    const long long lh_i = std::llround(lh_mm * 1e6);
    std::vector<long long> accum(r.components.size(), 0);
    std::vector<int> out;
    for (int l = 0; l < layers; ++l) {
        for (size_t k = 0; k < accum.size(); ++k)
            accum[k] += std::llround(r.fraction(k) * double(lh_i));
        size_t sel = 0;
        for (size_t k = 1; k < accum.size(); ++k)
            if (accum[k] > accum[sel])
                sel = k;
        accum[sel] -= lh_i;
        out.push_back(r.components[sel].tool);
    }
    return out;
}

Lab lab_hex(const char *hex)
{
    Rgb c;
    parse_hex(hex, c);
    return srgb_to_lab(c);
}

} // namespace

// ---------------------------------------------------------------------------------------------------
TEST(colour_hex_roundtrip)
{
    Rgb c;
    CHECK(parse_hex("#00A0FF", c));
    CHECK_NEAR(c.r, 0., 1e-12);
    CHECK_NEAR(c.g, 160. / 255., 1e-12);
    CHECK_NEAR(c.b, 1., 1e-12);
    CHECK(to_hex(c) == "#00A0FF");
    CHECK(parse_hex("1a2b3c", c));
    CHECK(to_hex(c) == "#1A2B3C");
    CHECK(parse_hex("#1A2B3CFF", c)); // Orca colours with alpha
    CHECK(!parse_hex("#12345", c));
    CHECK(!parse_hex("#GG0000", c));
}

TEST(colour_srgb_lab)
{
    for (int i = 0; i <= 255; i += 5) {
        const double v = i / 255.;
        CHECK_NEAR(linear_to_srgb(srgb_to_linear(v)), v, 1e-12);
    }
    const Lab white = srgb_to_lab({1., 1., 1.});
    CHECK_NEAR(white.L, 100., 1e-3);
    CHECK_NEAR(white.a, 0., 1e-2);
    CHECK_NEAR(white.b, 0., 1e-2);
    const Lab black = srgb_to_lab({0., 0., 0.});
    CHECK_NEAR(black.L, 0., 1e-9);
    const Lab red = srgb_to_lab({1., 0., 0.});
    CHECK_NEAR(red.L, 53.24, 0.05);
    CHECK_NEAR(red.a, 80.09, 0.1);
    CHECK_NEAR(red.b, 67.20, 0.1);
    std::mt19937 rng(7);
    std::uniform_real_distribution<double> u(0., 1.);
    double worst = 0.;
    for (int i = 0; i < 1000; ++i) {
        const Rgb c{u(rng), u(rng), u(rng)};
        const Rgb back = lab_to_srgb(srgb_to_lab(c));
        worst = std::max({worst, std::abs(back.r - c.r), std::abs(back.g - c.g), std::abs(back.b - c.b)});
    }
    CHECK_NEAR(worst, 0., 1e-9);
}

TEST(colour_ciede2000_sharma)
{
    // Test data from Sharma, Wu, Dalal (2005), Table 1.
    struct Pair
    {
        Lab    a, b;
        double de;
    };
    const Pair pairs[] = {
        {{50.0000, 2.6772, -79.7751}, {50.0000, 0.0000, -82.7485}, 2.0425},
        {{50.0000, 3.1571, -77.2803}, {50.0000, 0.0000, -82.7485}, 2.8615},
        {{50.0000, 2.8361, -74.0200}, {50.0000, 0.0000, -82.7485}, 3.4412},
        {{50.0000, -1.3802, -84.2814}, {50.0000, 0.0000, -82.7485}, 1.0000},
        {{50.0000, 0.0000, 0.0000}, {50.0000, -1.0000, 2.0000}, 2.3669},
        {{50.0000, 2.4900, -0.0010}, {50.0000, -2.4900, 0.0009}, 7.1792},
        {{50.0000, 2.4900, -0.0010}, {50.0000, -2.4900, 0.0010}, 7.1792},
        {{50.0000, 2.4900, -0.0010}, {50.0000, -2.4900, 0.0011}, 7.2195},
        {{50.0000, 2.4900, -0.0010}, {50.0000, -2.4900, 0.0012}, 7.2195},
        {{50.0000, 2.5000, 0.0000}, {73.0000, 25.0000, -18.0000}, 27.1492},
        {{50.0000, 2.5000, 0.0000}, {61.0000, -5.0000, 29.0000}, 22.8977},
        {{50.0000, 2.5000, 0.0000}, {56.0000, -27.0000, -3.0000}, 31.9030},
        {{50.0000, 2.5000, 0.0000}, {58.0000, 24.0000, 15.0000}, 19.4535},
        {{50.0000, 2.5000, 0.0000}, {50.0000, 3.1736, 0.5854}, 1.0000},
        {{60.2574, -34.0099, 36.2677}, {60.4626, -34.1751, 39.4387}, 1.2644},
        {{63.0109, -31.0961, -5.8663}, {62.8187, -29.7946, -4.0864}, 1.2630},
        {{2.0776, 0.0795, -1.1350}, {0.9033, -0.0636, -0.5514}, 0.9082},
    };
    for (const Pair &p : pairs) {
        CHECK_NEAR(delta_e2000(p.a, p.b), p.de, 1e-4);
        CHECK_NEAR(delta_e2000(p.b, p.a), p.de, 1e-4);
    }
    CHECK_NEAR(delta_e2000({40, 10, 10}, {40, 10, 10}), 0., 1e-12);
    CHECK_NEAR(delta_e76({0, 0, 0}, {3, 4, 0}), 5., 1e-12);
}

TEST(recipe_sequence_matches_orca_drr)
{
    // Every recipe with up to 4 components and cycles up to 10: one cycle of sequence() prints each
    // tool exactly `weight` times. Orca's DRR works in rounded 1e-6 mm units, which can break ties the
    // other way (5:1 -> 83333/16667), so its sequence may be phase shifted; it must still print every
    // tool weight times per cycle (+-1) and have nearly the same number of tool changes (<= 1 per cycle).
    int checked = 0, identical = 0;
    for (int k = 1; k <= 4; ++k)
        for (int n = k; n <= 10; ++n)
            for (const std::vector<int> &w : compositions(n, k)) {
                std::vector<RecipeComponent> parts;
                for (int i = 0; i < k; ++i)
                    parts.push_back({i * 2, w[size_t(i)]});
                const Recipe r = make_recipe(parts);
                const std::vector<int> seq = r.sequence();
                CHECK(int(seq.size()) == n);
                for (const RecipeComponent &c : r.components)
                    CHECK(std::count(seq.begin(), seq.end(), c.tool) == c.weight);
                const int cycles = 10;
                const std::vector<int> orca = orca_drr(r, cycles * n, 0.1);
                bool same = true;
                for (int l = 0; l < cycles * n; ++l)
                    same = same && orca[size_t(l)] == seq[size_t(l % n)];
                identical += same ? 1 : 0;
                for (int c = 0; c < cycles; ++c)
                    for (const RecipeComponent &rc : r.components) {
                        const auto cnt = std::count(orca.begin() + c * n, orca.begin() + (c + 1) * n, rc.tool);
                        CHECK_INFO(std::abs(int(cnt) - rc.weight) <= 1, r.to_string());
                    }
                int orca_changes = 0;
                for (size_t l = 1; l < orca.size(); ++l)
                    orca_changes += orca[l] != orca[l - 1] ? 1 : 0;
                const int model_changes = cycles * r.changes_per_cycle() - (seq.front() != seq.back() ? 1 : 0);
                // At most one change per cycle difference (tie broken the other way).
                CHECK_INFO(std::abs(orca_changes - model_changes) <= cycles,
                           r.to_string() + " " + std::to_string(orca_changes) + " vs " + std::to_string(model_changes));
                ++checked;
            }
    std::printf("  %d recipes, %d with the identical sequence as Orca\n", checked, identical);
    CHECK(checked > 300);
    CHECK(identical > checked * 9 / 10);
}

TEST(recipe_changes_and_runs)
{
    const Recipe pure = make_recipe({{3, 1}});
    CHECK(pure.changes_per_cycle() == 0);
    CHECK(pure.changes_per_layer() == 0.);
    const Recipe half = make_recipe({{0, 1}, {1, 1}});
    CHECK(half.sequence() == std::vector<int>({0, 1}));
    CHECK(half.changes_per_cycle() == 2);
    CHECK_NEAR(half.changes_per_layer(), 1., 1e-12);
    const Recipe quarter = make_recipe({{0, 1}, {1, 3}});
    CHECK(quarter.changes_per_cycle() == 2);
    CHECK_NEAR(quarter.changes_per_layer(), 0.5, 1e-12);
    CHECK(quarter.longest_run() == 3);
    const Recipe big = make_recipe({{2, 4}, {5, 6}});
    CHECK(big.reduced() == make_recipe({{2, 2}, {5, 3}}));
    CHECK(make_recipe({{1, 2}, {0, 1}, {1, 1}}) == make_recipe({{0, 1}, {1, 3}}));
    CHECK(half.to_string() == "T0:1 T1:1");
    CHECK(!make_recipe({{9, 1}}).valid());
    CHECK(recipe_from_text("T0:1 T1:3") == quarter);
    CHECK(recipe_from_text("1:3,0:1") == quarter);
}

TEST(mix_model_basics)
{
    FilamentSet s = default_cmykw_set();
    // Pure recipe = filament colour.
    for (const Filament &f : s.filaments) {
        const Rgb c = linear_to_srgb(mix_wall_linear(s, make_recipe({{f.tool, 1}})));
        CHECK(to_hex(c) == f.color_hex);
    }
    s.params.wall_model = WallModel::YuleNielsen;
    // n = 1: plain average of linear RGB.
    s.params.n = 1.;
    const Rgb a = s.by_tool(0)->effective_linear(), b = s.by_tool(2)->effective_linear();
    const Rgb m = mix_wall_linear(s, make_recipe({{0, 1}, {2, 1}}));
    CHECK_NEAR(m.r, 0.5 * (a.r + b.r), 1e-12);
    CHECK_NEAR(m.g, 0.5 * (a.g + b.g), 1e-12);
    // Larger n: darker (Yule-Nielsen mean is a power mean with exponent 1/n <= 1).
    s.params.n = 3.;
    const Rgb m3 = mix_wall_linear(s, make_recipe({{0, 1}, {2, 1}}));
    CHECK(m3.r <= m.r + 1e-12 && m3.g <= m.g + 1e-12 && m3.b <= m.b + 1e-12);
    // Cyan + yellow -> green hue, magenta + yellow -> red/orange hue, black + white -> neutral grey.
    const Lab cy = linear_to_lab(m3);
    const double hue_cy = std::atan2(cy.b, cy.a) * 180. / 3.14159265358979;
    CHECK_INFO(hue_cy > 100. && hue_cy < 200., std::to_string(hue_cy));
    const Lab my = linear_to_lab(mix_wall_linear(s, make_recipe({{1, 1}, {2, 1}})));
    const double hue_my = std::atan2(my.b, my.a) * 180. / 3.14159265358979;
    CHECK_INFO(hue_my > 10. && hue_my < 70., std::to_string(hue_my));
    const Lab kw = linear_to_lab(mix_wall_linear(s, make_recipe({{3, 1}, {4, 1}})));
    CHECK(std::abs(kw.a) < 3. && std::abs(kw.b) < 3.);
    CHECK(kw.L > 25. && kw.L < 75.);
    // Lightness grows monotonically with the white share.
    double last_L = -1.;
    for (int w = 0; w <= 9; ++w) {
        const Recipe r = make_recipe({{3, 9 - w}, {4, w}});
        const double L = linear_to_lab(mix_wall_linear(s, r)).L;
        CHECK(L > last_L);
        last_L = L;
    }
}

// Reference values of cpp/test_prusa_fdm_mixer.cpp (prusa-fdm-mixer, MIT, commit bc3e3efb).
TEST(mix_model_prusa_fdm_reference)
{
    struct Ref { const char *a; double ra; const char *b; const char *expected; };
    const Ref refs[] = {
        {"#009bc3", 0.50, "#f6b921", "#519e5f"}, {"#c9378c", 0.50, "#f6b921", "#cc6545"},
        {"#009bc3", 0.50, "#c9378c", "#4a5e94"}, {"#252e2e", 0.50, "#e4e4e5", "#636363"},
        {"#007a9d", 0.50, "#b32326", "#434446"}, {"#007a9d", 0.75, "#f6b921", "#1e7c6f"},
        {"#347644", 0.75, "#e2deda", "#4f7e5a"},
    };
    for (const Ref &r : refs) {
        FilamentSet s;
        Filament a, b;
        a.tool = 0;
        a.color_hex = r.a;
        b.tool = 1;
        b.color_hex = r.b;
        s.filaments = {a, b};
        CHECK(s.params.wall_model == WallModel::PrusaFdm);
        const Lab got = linear_to_lab(mix_wall_linear(s, {{0, r.ra}, {1, 1. - r.ra}}));
        Rgb want;
        CHECK(parse_hex(r.expected, want));
        const double de = delta_e2000(got, srgb_to_lab(want));
        CHECK_INFO(de < 1., std::string(r.a) + " + " + r.b + ": " + std::to_string(de));
        // The same filament listed twice is one component.
        const Lab split = linear_to_lab(mix_wall_linear(s, {{0, r.ra / 2}, {0, r.ra / 2}, {1, 1. - r.ra}}));
        CHECK(delta_e2000(got, split) < 1e-6);
        // Pure filament: unchanged.
        CHECK(to_hex(linear_to_srgb(mix_wall_linear(s, {{0, 1.}, {1, 0.}}))) == to_hex(linear_to_srgb(a.effective_linear())));
    }
}

TEST(wall_model_json)
{
    FilamentSet s = default_cmykw_set();
    CHECK(filament_set_from_json(filament_set_to_json(s)).params.wall_model == WallModel::PrusaFdm);
    s.params.wall_model = WallModel::YuleNielsen;
    CHECK(filament_set_from_json(filament_set_to_json(s)).params.wall_model == WallModel::YuleNielsen);
    auto j = filament_set_to_json(s);
    j["model"]["type"] = "other";
    bool threw = false;
    try {
        filament_set_from_json(j);
    } catch (const std::exception &) {
        threw = true;
    }
    CHECK(threw);
}

TEST(mix_model_top_surface)
{
    FilamentSet s = default_cmykw_set();
    const Rgb bg = s.by_tool(3)->effective_linear(); // black base
    // No cap: background. Thick cap: the cap colour.
    const Rgb none = mix_top_linear(s, {}, 0.1, bg);
    CHECK_NEAR(none.r, bg.r, 1e-12);
    const Rgb thick = mix_top_linear(s, std::vector<int>(60, 4), 0.1, bg);
    const Rgb white = s.by_tool(4)->effective_linear();
    CHECK(delta_e2000(linear_to_lab(thick), linear_to_lab(white)) < 0.5);
    // More layers -> lighter (monotonic).
    double last = -1.;
    for (int k = 0; k <= 8; ++k) {
        const double L = linear_to_lab(mix_top_linear(s, std::vector<int>(size_t(k), 4), 0.1, bg)).L;
        CHECK(L > last);
        last = L;
    }
    // One layer at TD has 10 % transmission -> T^2 = 1 %.
    s.by_tool(4)->td_mm = 0.1;
    const Rgb one = mix_top_linear(s, {4}, 0.1, bg);
    CHECK_NEAR(one.g, white.g * 0.99 + 0.01 * bg.g, 1e-12);
    // Prediction: pure recipe has no top/wall difference; a K/W mix has a visible one.
    const Prediction pp = predict(default_cmykw_set(), make_recipe({{0, 1}}));
    CHECK_NEAR(pp.top_de00_max, 0., 1e-9);
    const Prediction pm = predict(default_cmykw_set(), make_recipe({{3, 1}, {4, 1}}));
    CHECK(pm.top_de00_max > 5.);
}

TEST(compatibility_rules)
{
    FilamentSet s = default_cmykw_set();
    CHECK(check_compatible(s, make_recipe({{0, 1}, {1, 1}})).empty());
    CHECK(!check_compatible(s, make_recipe({{0, 1}, {6, 1}})).empty()); // T6 not in the set
    s.by_tool(1)->material = "PETG";
    CHECK(!check_compatible(s, make_recipe({{0, 1}, {1, 1}})).empty());
    s = default_cmykw_set();
    s.by_tool(1)->nozzle_diameter = 0.6;
    CHECK(!check_compatible(s, make_recipe({{0, 1}, {1, 1}})).empty());
    s = default_cmykw_set();
    s.params.layer_height_mm = 0.06;
    CHECK(!check_compatible(s, make_recipe({{0, 1}, {1, 1}})).empty());
    CHECK(check_compatible(s, make_recipe({{0, 1}})).empty());
    // Sub-layer mode: 1:1 at 0.2 mm -> 0.1 mm sub-layers (ok), 1:3 -> 0.05 mm (below 0.08 mm).
    CHECK_NEAR(min_sublayer_height(make_recipe({{0, 1}, {1, 1}}), 0.2), 0.1, 1e-12);
    CHECK_NEAR(min_sublayer_height(make_recipe({{0, 1}, {1, 3}}), 0.2), 0.05, 1e-12);
    CHECK_NEAR(min_sublayer_height(make_recipe({{0, 1}}), 0.2), 0.2, 1e-12);
}

TEST(solver_finds_exact_recipes)
{
    const FilamentSet s = default_cmykw_set();
    SolveOptions o;
    const RecipeTable table(s, o);
    CHECK(table.entries().size() > 1000);
    // Every enumerated recipe is reduced and compatible, cycles <= 10.
    for (const Candidate &c : table.entries()) {
        CHECK(c.recipe.reduced() == c.recipe);
        CHECK(c.recipe.cycle() <= 10);
        CHECK(c.recipe.components.size() <= 3);
    }
    // Pure filament colour -> that filament.
    for (const Filament &f : s.filaments) {
        Rgb c;
        parse_hex(f.color_hex, c);
        const SolveResult r = table.solve(c, 0.3);
        CHECK_INFO(r.best.recipe == make_recipe({{f.tool, 1}}), r.best.recipe.to_string());
        CHECK(r.best.de00 < 1e-6);
    }
    // The predicted colour of a known recipe is found again (dE ~ 0) at slider 0.
    for (const char *txt : {"T0:1 T2:2", "T1:3 T2:1 T4:2", "T0:1 T1:1 T2:1", "T3:1 T4:4"}) {
        const Recipe want = recipe_from_text(txt);
        const Rgb c = linear_to_srgb(mix_wall_linear(s, want));
        const SolveResult r = table.solve(c, 0.);
        CHECK_INFO(r.most_faithful.de00 < 1e-6, r.most_faithful.recipe.to_string());
    }
}

TEST(solver_slider_tradeoff)
{
    const FilamentSet s = default_cmykw_set();
    const RecipeTable table(s, SolveOptions{});
    const char *targets[] = {"#2E8B57", "#E87722", "#7F3F98", "#8C8C8C", "#C8A2C8", "#556B2F"};
    for (const char *hex : targets) {
        Rgb c;
        parse_hex(hex, c);
        double last_changes = 1e9, last_de = -1.;
        for (double slider : {0.0, 0.2, 0.4, 0.6, 0.8, 1.0}) {
            const SolveResult r = table.solve(c, slider);
            CHECK_INFO(r.best.changes_per_layer <= last_changes + 1e-12, std::string(hex));
            CHECK_INFO(r.best.de00 >= last_de - 1e-9, std::string(hex));
            last_changes = r.best.changes_per_layer;
            last_de = r.best.de00;
        }
        const SolveResult r1 = table.solve(c, 1.0);
        CHECK(r1.best.changes_per_layer == 0.);
        const SolveResult r0 = table.solve(c, 0.0);
        CHECK(r0.best.de00 <= r1.best.de00);
        // Pareto: changes ascending, dE strictly descending.
        for (size_t i = 1; i < r0.pareto.size(); ++i) {
            CHECK(r0.pareto[i].changes_per_layer > r0.pareto[i - 1].changes_per_layer);
            CHECK(r0.pareto[i].de00 < r0.pareto[i - 1].de00);
        }
    }
    // Stripe limit: no recipe with a run longer than 2 layers.
    SolveOptions o;
    o.max_run_layers = 2;
    const RecipeTable limited(s, o);
    for (const Candidate &c : limited.entries())
        CHECK(c.recipe.is_pure() || c.recipe.longest_run() <= 2);
    CHECK(limited.entries().size() < table.entries().size());
    CHECK_NEAR(change_penalty(0.5, 4.), 4., 1e-12);
    CHECK_NEAR(change_penalty(0., 4.), 0., 1e-12);
    CHECK(change_penalty(1., 4.) > 1e5);
}

TEST(planner_tolerance_zero_is_orca)
{
    // With tolerance 0 the D5X rule must pick exactly what Orca picks, slot by slot.
    std::vector<Recipe> slots = {recipe_from_text("T0:1 T1:1"), recipe_from_text("T1:2 T2:1"),
                                 recipe_from_text("T0:1 T2:3 T4:2"), recipe_from_text("T3:1 T4:4")};
    PlanInput in;
    in.slots = slots;
    in.layer_height_mm = 0.1;
    for (int l = 0; l < 200; ++l) {
        std::vector<int> present;
        for (int s = 0; s < 4; ++s)
            if ((l / (s + 1)) % 2 == 0 || s == 0)
                present.push_back(s);
        in.layer_slots.push_back(present);
        in.layer_tools.push_back({});
    }
    PickPolicy off;
    off.tolerance_layers = 0.;
    const PlanResult r = simulate_plan(in, off);
    // Reference: per slot, Orca's DRR over the layers where it is present.
    std::vector<std::vector<int>> expected(slots.size());
    std::vector<int> count(slots.size(), 0);
    for (int s = 0; s < 4; ++s) {
        int n = 0;
        for (const auto &ls : in.layer_slots)
            n += int(std::count(ls.begin(), ls.end(), s));
        expected[size_t(s)] = orca_drr(slots[size_t(s)], n, 0.1);
    }
    bool same = true;
    for (size_t l = 0; l < in.layer_slots.size(); ++l)
        for (size_t i = 0; i < in.layer_slots[l].size(); ++i) {
            const int s = in.layer_slots[l][i];
            same = same && r.layers[l].picks[i] == expected[size_t(s)][size_t(count[size_t(s)]++)];
        }
    CHECK(same);
}

TEST(planner_coordinated_saves_changes)
{
    // Colour gradient made of 6 bands, each a 2-component mix of neighbouring colours,
    // all bands on every layer (like the gradient test model).
    PlanInput in;
    in.slots = {recipe_from_text("T0:3 T4:1"), recipe_from_text("T0:1 T4:1"), recipe_from_text("T0:1 T1:1"),
                recipe_from_text("T1:3 T2:1"), recipe_from_text("T1:1 T2:1"), recipe_from_text("T1:1 T2:3")};
    in.layer_height_mm = 0.1;
    for (int l = 0; l < 300; ++l) {
        in.layer_slots.push_back({0, 1, 2, 3, 4, 5});
        in.layer_tools.push_back({});
    }
    PickPolicy orca;
    orca.tolerance_layers = 0.;
    const PlanResult base = simulate_plan(in, orca);
    double last_changes = base.total_changes;
    for (double tol : {0.5, 1.0, 2.0}) {
        PickPolicy d5x;
        d5x.tolerance_layers = tol;
        const PlanResult r = simulate_plan(in, d5x);
        CHECK_INFO(r.total_changes <= last_changes, std::to_string(tol));
        last_changes = r.total_changes;
        // Bounded credit -> ratio kept: |credit| <= (K - 1) * (tol + 1) layer heights.
        for (const SlotStats &st : r.slots) {
            CHECK_INFO(st.max_credit_layers <= (st.target_fraction.size() - 1) * (tol + 1.) + 1e-6,
                       std::to_string(st.max_credit_layers));
            CHECK(st.max_fraction_error < 0.02);
        }
    }
    PickPolicy d5x;
    d5x.tolerance_layers = 1.;
    const PlanResult r = simulate_plan(in, d5x);
    std::printf("  gradient bands: Orca %d changes, D5X (tol 1) %d changes (%.0f %%)\n", base.total_changes,
                r.total_changes, 100. * r.total_changes / std::max(base.total_changes, 1));
    CHECK(r.total_changes < base.total_changes);
    // Sublayer mode: all components on every layer.
    PlanInput sub = in;
    sub.sublayers = true;
    const PlanResult rs = simulate_plan(sub, orca);
    CHECK(rs.mean_tools_per_layer > base.mean_tools_per_layer);
}

TEST(planner_min_changes_dp)
{
    // DP against brute force over all orders for small random layer sets.
    std::mt19937 rng(42);
    for (int trial = 0; trial < 200; ++trial) {
        const int layers = 1 + int(rng() % 4);
        std::vector<std::vector<int>> sets;
        for (int l = 0; l < layers; ++l) {
            std::vector<int> s;
            for (int t = 0; t < 4; ++t)
                if (rng() % 2)
                    s.push_back(t);
            if (s.empty() && rng() % 3)
                s.push_back(int(rng() % 4));
            sets.push_back(s);
        }
        // Brute force: every permutation of every layer.
        std::function<int(size_t, int)> brute = [&](size_t l, int prev) -> int {
            if (l == sets.size())
                return 0;
            if (sets[l].empty())
                return brute(l + 1, prev);
            std::vector<int> p = sets[l];
            std::sort(p.begin(), p.end());
            int best = 1 << 30;
            do {
                int c = (prev >= 0 && p.front() != prev) ? 1 : 0;
                c += int(p.size()) - 1;
                best = std::min(best, c + brute(l + 1, p.back()));
            } while (std::next_permutation(p.begin(), p.end()));
            return best;
        };
        std::vector<std::vector<int>> order;
        const int dp = min_changes(sets, &order);
        CHECK(dp == brute(0, -1));
        // The returned order realises the count.
        int prev = -1, c = 0;
        for (size_t l = 0; l < order.size(); ++l) {
            if (order[l].empty())
                continue;
            std::vector<int> sorted = order[l];
            std::sort(sorted.begin(), sorted.end());
            std::vector<int> want = sets[l];
            std::sort(want.begin(), want.end());
            want.erase(std::unique(want.begin(), want.end()), want.end());
            CHECK(sorted == want);
            if (prev >= 0 && order[l].front() != prev)
                ++c;
            c += int(order[l].size()) - 1;
            prev = order[l].back();
        }
        CHECK(c == dp);
    }
}

TEST(planner_orca_order)
{
    // Orca: previous layer's last tool first (if present), then ascending.
    CHECK(orca_order_changes({{0, 2, 3, 4}}) == 3);                    // T0 T2 T3 T4
    CHECK(orca_order_changes({{0, 2, 3, 4}, {0, 1, 2, 3, 4}}) == 7);   // ... T4 | T4 T0 T1 T2 T3
    CHECK(orca_order_changes({{1}, {1}, {2}, {}, {2}}) == 1);
    CHECK(orca_order_changes({{3}, {0, 1}}) == 2);                    // T3 | T0 T1
    // Never better than the optimum.
    std::mt19937 rng(5);
    for (int trial = 0; trial < 100; ++trial) {
        std::vector<std::vector<int>> sets(6);
        for (auto &s : sets)
            for (int t = 0; t < 5; ++t)
                if (rng() % 2)
                    s.push_back(t);
        CHECK(orca_order_changes(sets) >= min_changes(sets));
    }
}

TEST(pick_component_rules)
{
    const long long lh = 100000;
    PickPolicy p;
    p.tolerance_layers = 1.;
    // Credits after adding: component 1 is the Orca choice, component 0 is allowed (credit - lh >= -tol).
    const std::vector<long long> accum = {20000, 80000};
    const std::vector<unsigned int> tools = {0, 1};
    CHECK(pick_component(accum, tools, lh, PickPolicy{}, {}, {}) == 1);   // Orca
    CHECK(pick_component(accum, tools, lh, p, {0}, {}) == 0);            // T0 already on the layer
    CHECK(pick_component(accum, tools, lh, p, {}, {0}) == 0);            // T0 on the previous layer
    CHECK(pick_component(accum, tools, lh, p, {}, {}) == 1);             // nothing shared -> largest credit
    // Not allowed when it would be over-used by more than the tolerance.
    const std::vector<long long> low = {-50000, 150000};
    CHECK(pick_component(low, tools, lh, p, {0}, {0}) == 1);
}

TEST(cost_model)
{
    const CostParameters c;
    const CostEstimate e = estimate_cost(100, c);
    CHECK_NEAR(e.change_time_s, 1400., 1e-9);
    CHECK_NEAR(e.prime_time_s, 300., 1e-9);
    CHECK_NEAR(e.total_time_s, 1700., 1e-9);
    CHECK_NEAR(e.waste_g, 1.3, 1e-9);
    // R1 example: 50 mm at 0.1 mm, one change per layer -> 500 changes, 1.94 h at 14 s.
    const CostEstimate h = estimate_cost_for_height(50., 0.1, 1., c);
    CHECK(h.changes == 500);
    CHECK_NEAR(h.change_time_s / 3600., 1.944, 0.001);
}

TEST(calibration_fit_recovers_parameters)
{
    // Ground truth: a "real" set that differs from the nominal one.
    FilamentSet truth = default_cmykw_set();
    truth.params.n = 2.2;
    const double td_true[] = {2.0, 1.4, 5.0, 0.4, 1.2};
    const char *meas_hex[] = {"#1088C0", "#C0107A", "#E8C810", "#202024", "#E6E4DE"};
    for (size_t i = 0; i < truth.filaments.size(); ++i) {
        truth.filaments[i].td_mm = td_true[i];
        parse_hex(meas_hex[i], truth.filaments[i].measured_srgb);
        truth.filaments[i].has_measured = true;
    }
    const FilamentSet nominal = default_cmykw_set();
    const CalibrationPlan plan = make_calibration_plan(nominal);
    int walls = 0, tops = 0;
    for (const CalibrationPatch &p : plan.patches)
        (p.kind == PatchKind::Wall ? walls : tops)++;
    CHECK(walls == 5 + 10 * 3 + 1);
    CHECK(tops == 5 * 4);
    // Ids unique, grid positions unique.
    std::set<std::string> ids;
    std::set<std::pair<int, int>> cells;
    for (const CalibrationPatch &p : plan.patches) {
        ids.insert(p.id);
        cells.insert({p.row, p.col});
    }
    CHECK(ids.size() == plan.patches.size());
    CHECK(cells.size() == plan.patches.size());

    std::mt19937 rng(3);
    std::uniform_int_distribution<int> noise(-1, 1);
    std::vector<Measurement> m;
    for (const CalibrationPatch &p : plan.patches) {
        Rgb c = predict_patch(truth, p, plan.layer_height_mm);
        c = {std::round(c.r * 255. + noise(rng)) / 255., std::round(c.g * 255. + noise(rng)) / 255.,
             std::round(c.b * 255. + noise(rng)) / 255.};
        m.push_back({p.id, clamp01(c)});
    }
    const FitResult fit = fit_calibration(nominal, plan, m, "2026-12-03");
    std::printf("  calibration: n %.3f (true 2.2), dE00 mean %.2f -> %.2f, max %.2f -> %.2f\n", fit.n,
                fit.mean_de00_before, fit.mean_de00_after, fit.max_de00_before, fit.max_de00_after);
    CHECK_NEAR(fit.n, 2.2, 0.15);
    CHECK(fit.mean_de00_after < 1.0);  // measurement noise of +-1/255 per channel alone gives ~0.5
    CHECK(fit.mean_de00_after < fit.mean_de00_before);
    for (size_t i = 0; i < truth.filaments.size(); ++i) {
        const double td = fit.fitted.filaments[i].td_mm;
        CHECK_INFO(std::abs(td - td_true[i]) / td_true[i] < 0.25, truth.filaments[i].name + " " + std::to_string(td));
        CHECK(!fit.fitted.filaments[i].td_assumed);
    }
    CHECK(!fit.fitted.params.n_assumed);
    CHECK(fit.fitted.calibration.date == "2026-12-03");
    CHECK(fit.used_patches == int(plan.patches.size()));
    // JSON round trip of the plan.
    const CalibrationPlan back = calibration_plan_from_json(calibration_plan_to_json(plan));
    CHECK(back.patches.size() == plan.patches.size());
    CHECK(back.patches.back().cap_layers == plan.patches.back().cap_layers);
}

TEST(orca_mixed_slot_text)
{
    const std::vector<Recipe> slots = {recipe_from_text("T0:1 T2:2"), recipe_from_text("T1:1 T3:1 T4:1")};
    const std::vector<std::string> phys = {"#0091D0", "#D4007A", "#F5D400", "#1C1C1C", "#F0F0F0", "#808080", "#808080", "#808080"};
    const OrcaMixedConfig cfg = to_orca_mixed_config(slots, phys, {"#AAAAAA", "#BBBBBB"});
    CHECK(cfg.get("filament_is_mixed") == "0,0,0,0,0,0,0,0,1,1");
    CHECK(cfg.get("filament_mixed_components") == ";;;;;;;;1,3;2,4,5");
    CHECK(cfg.get("filament_mixed_sublayer_ratios") == ";;;;;;;;0.3333,0.6667;0.3333,0.3333,0.3333");
    CHECK(cfg.get("filament_mixed_gradient") == "0,0,0,0,0,0,0,0,0,0");
    CHECK(cfg.get("enable_mixed_color_sublayer") == "0");
    CHECK(cfg.get("filament_colour").rfind("#0091D0;", 0) == 0);
    CHECK(orca_component_text(slots[0]) == "1,3");
}

TEST(json_roundtrip)
{
    FilamentSet s = default_cmykw_rgb_set();
    s.by_tool(2)->has_measured = true;
    parse_hex("#E0C000", s.by_tool(2)->measured_srgb);
    s.calibration.date = "2026-12-03";
    const FilamentSet back = filament_set_from_json(filament_set_to_json(s));
    CHECK(back.filaments.size() == 8);
    CHECK(back.by_tool(2)->has_measured);
    CHECK(to_hex(back.by_tool(2)->measured_srgb) == "#E0C000");
    CHECK(back.calibration.date == "2026-12-03");
    CHECK_NEAR(back.params.n, s.params.n, 1e-12);
    // Invalid input is rejected.
    Json bad = filament_set_to_json(s);
    bad["filaments"][1]["tool"] = 0;
    bool threw = false;
    try {
        filament_set_from_json(bad);
    } catch (const std::exception &) {
        threw = true;
    }
    CHECK(threw);
    // Plan input in the compact "regions" form.
    const Json pj = {{"layer_height_mm", 0.1},
                     {"height_mm", 1.0},
                     {"slots", {"T0:1 T1:1"}},
                     {"regions", {{{"slot", 0}, {"z_from", 0.0}, {"z_to", 0.5}}, {{"tool", 3}, {"z_from", 0.3}, {"z_to", 1.0}}}}};
    const PlanInput in = plan_input_from_json(pj);
    CHECK(in.layer_slots.size() == 10);
    CHECK(in.layer_slots[4] == std::vector<int>({0}));
    CHECK(in.layer_slots[5].empty());
    CHECK(in.layer_tools[2].empty());
    CHECK(in.layer_tools[3] == std::vector<int>({3}));
}

TEST(full_spectrum_primaries)
{
    const FilamentSet set = default_cmykw_rgb_set();
    SolveOptions opt;
    opt.max_cycle = 4;
    // Targets made from T0, T2 and T4 only: exactly these three tools must win with dE00 = 0.
    std::vector<Rgb> targets;
    for (const char *r : {"T0:1 T2:1", "T2:1 T4:3", "T0:1 T2:1 T4:2"})
        targets.push_back(linear_to_srgb(mix_wall_linear(set, recipe_from_text(r))));
    const std::vector<PrimaryChoice> c = select_primaries(set, targets, 3, opt);
    CHECK(c.size() == 5);
    CHECK(c[0].tools == std::vector<int>({0, 2, 4}));
    CHECK(c[0].mean_de00 < 1e-4);
    CHECK(c[1].mean_de00 >= c[0].mean_de00);
    // More primaries never get worse.
    CHECK(select_primaries(set, targets, 4, opt)[0].mean_de00 <= c[0].mean_de00 + 1e-9);
    bool threw = false;
    try {
        select_primaries(set, {}, 3, opt);
    } catch (const std::exception &) {
        threw = true;
    }
    CHECK(threw);
}

TEST(display_color_matches_prediction)
{
    // Same colour as the solver's prediction for the default set, equal colours are one filament.
    const FilamentSet set = default_cmykw_set();
    for (const char *r : {"T0:7 T1:1 T2:2", "T3:7 T4:3", "T1:1 T2:2 T4:2"}) {
        const Recipe rec = recipe_from_text(r);
        std::vector<std::string> hex;
        std::vector<int> w;
        for (const RecipeComponent &c : rec.components) {
            hex.push_back(set.by_tool(c.tool)->color_hex);
            w.push_back(c.weight);
        }
        CHECK(display_color(hex, w) == to_hex(predict(set, rec).wall_srgb));
    }
    CHECK(display_color({"#123456", "#123456"}, {1, 1}) == "#123456");
    CHECK(display_color({"#FF0000", "#00FF00"}, {1, 0}) == "#FF0000");
    CHECK(display_color({}, {}).empty());
    CHECK(display_color({"red", "#00FF00"}, {1, 1}).empty());
}

TEST(full_spectrum_palette)
{
    const FilamentSet set = default_cmykw_set();
    SolveOptions opt;
    opt.max_run_layers = 4;
    const RecipeTable table(set, opt);
    const std::vector<Candidate> pal = make_palette(table, MAX_MIXED_SLOTS, 3.0);
    CHECK(MAX_MIXED_SLOTS == 24);
    CHECK(pal.size() == 24);
    for (size_t i = 0; i < pal.size(); ++i) {
        CHECK(!pal[i].recipe.is_pure());
        CHECK(pal[i].recipe.longest_run() <= 4);
        CHECK(i == 0 || pal[i].de00 <= pal[i - 1].de00 + 0.011); // farthest point: shrinking distances
        for (size_t j = 0; j < i; ++j)
            CHECK(delta_e2000(pal[i].lab, pal[j].lab) >= 3.0);
    }
    // An impossible distance ends the selection early instead of returning duplicates.
    CHECK(make_palette(table, 24, 60.0).size() < 24);
}

int main()
{
    for (const Test &t : tests()) {
        g_test = t.name;
        const int before = g_failures;
        t.fn();
        std::printf("%s %s\n", g_failures == before ? "ok  " : "FAIL", t.name);
    }
    std::printf("%d checks, %d failures, %zu tests\n", g_checks, g_failures, tests().size());
    return g_failures == 0 ? 0 : 1;
}
