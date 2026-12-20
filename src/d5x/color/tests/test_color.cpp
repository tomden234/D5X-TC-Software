// D5X: unit tests of the colour tools library (AP4). License: AGPL-3.0.
// Standalone (no Catch2): run directly or via `ctest -R "^d5x_"`. Exit code 0 = all passed.
#include "d5x/color/ColorJson.hpp"
#include "d5x/color/ColorPlan.hpp"
#include "d5x/color/ColorReduction.hpp"
#include "d5x/color/ColorSpace.hpp"
#include "d5x/color/ImportColours.hpp"
#include "d5x/color/IslandMerge.hpp"
#include "d5x/color/LabeledMesh.hpp"
#include "d5x/color/MixRecipe.hpp"
#include "d5x/color/ToolChanges.hpp"
#include "d5x/color/testmodels/TestModels.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <functional>
#include <numeric>
#include <random>
#include <set>
#include <string>
#include <vector>

using namespace Slic3r::D5X::Color;

namespace {

int g_failed = 0, g_checks = 0;
std::string g_current;

#define CHECK(cond)                                                                                          \
    do {                                                                                                     \
        ++g_checks;                                                                                          \
        if (!(cond)) {                                                                                       \
            ++g_failed;                                                                                      \
            std::printf("  FAIL %s:%d [%s] %s\n", __FILE__, __LINE__, g_current.c_str(), #cond);             \
        }                                                                                                    \
    } while (0)

#define CHECK_NEAR(a, b, tol)                                                                                \
    do {                                                                                                     \
        ++g_checks;                                                                                          \
        const double va_ = double(a), vb_ = double(b);                                                       \
        if (!(std::abs(va_ - vb_) <= (tol))) {                                                               \
            ++g_failed;                                                                                      \
            std::printf("  FAIL %s:%d [%s] %s = %.6f, expected %.6f (tol %g)\n", __FILE__, __LINE__,         \
                        g_current.c_str(), #a, va_, vb_, double(tol));                                       \
        }                                                                                                    \
    } while (0)

struct TestCase { const char *name; std::function<void()> fn; };
std::vector<TestCase> &registry() { static std::vector<TestCase> r; return r; }
struct Registrar { Registrar(const char *n, std::function<void()> f) { registry().push_back({ n, std::move(f) }); } };
#define TEST(name) static void name(); static Registrar reg_##name(#name, name); static void name()

Rgb8 hx(const char *s) { Rgb8 c; parse_hex(s, c); return c; }

// ---------------------------------------------------------------------------------------------- colour space

TEST(hex_parse_and_format)
{
    Rgb8 c;
    CHECK(parse_hex("#1a2B3c", c) && c == Rgb8(0x1A, 0x2B, 0x3C));
    CHECK(parse_hex("FFAA00", c) && c == Rgb8(255, 170, 0));
    CHECK(parse_hex("#FFAA00FF", c) && c == Rgb8(255, 170, 0));
    CHECK(parse_hex(" #0f0 ", c) && c == Rgb8(0, 255, 0));
    CHECK(!parse_hex("#12345", c));
    CHECK(!parse_hex("#GG0000", c));
    CHECK(!parse_hex("", c));
    CHECK(to_hex(Rgb8(0x1A, 0x2B, 0x3C)) == "#1A2B3C");
}

TEST(srgb_to_lab_reference_values)
{
    // Reference values (D65, 2 degree), e.g. Bruce Lindbloom's calculator.
    Lab w = to_lab(Rgb8(255, 255, 255));
    CHECK_NEAR(w.L, 100., 1e-3); CHECK_NEAR(w.a, 0., 1e-2); CHECK_NEAR(w.b, 0., 1e-2);
    Lab k = to_lab(Rgb8(0, 0, 0));
    CHECK_NEAR(k.L, 0., 1e-9);
    Lab r = to_lab(Rgb8(255, 0, 0));
    CHECK_NEAR(r.L, 53.2408, 2e-3); CHECK_NEAR(r.a, 80.0925, 5e-3); CHECK_NEAR(r.b, 67.2032, 5e-3);
    Lab g = to_lab(Rgb8(0, 255, 0));
    CHECK_NEAR(g.L, 87.7347, 2e-3); CHECK_NEAR(g.a, -86.1827, 5e-3); CHECK_NEAR(g.b, 83.1793, 5e-3);
    Lab b = to_lab(Rgb8(0, 0, 255));
    CHECK_NEAR(b.L, 32.2970, 2e-3); CHECK_NEAR(b.a, 79.1875, 5e-3); CHECK_NEAR(b.b, -107.8602, 5e-3);
    Lab grey = to_lab(Rgb8(128, 128, 128));
    CHECK_NEAR(grey.L, 53.5850, 2e-3);
}

TEST(lab_roundtrip)
{
    std::mt19937 rng(3);
    std::uniform_int_distribution<int> d(0, 255);
    int worst = 0;
    for (int i = 0; i < 2000; ++i) {
        const Rgb8 c(std::uint8_t(d(rng)), std::uint8_t(d(rng)), std::uint8_t(d(rng)));
        const Rgb8 back = lab_to_rgb(to_lab(c));
        worst = std::max({ worst, std::abs(int(c.r) - back.r), std::abs(int(c.g) - back.g), std::abs(int(c.b) - back.b) });
    }
    CHECK(worst <= 1);
}

TEST(ciede2000_sharma_reference_pairs)
{
    // Sharma, Wu, Dalal (2005), "The CIEDE2000 color-difference formula: implementation notes,
    // supplementary test data, and mathematical observations", Table 1 (all 34 pairs).
    struct P { double L1, a1, b1, L2, a2, b2, de; };
    const P pairs[] = {
        { 50.0000, 2.6772, -79.7751, 50.0000, 0.0000, -82.7485, 2.0425 },
        { 50.0000, 3.1571, -77.2803, 50.0000, 0.0000, -82.7485, 2.8615 },
        { 50.0000, 2.8361, -74.0200, 50.0000, 0.0000, -82.7485, 3.4412 },
        { 50.0000, -1.3802, -84.2814, 50.0000, 0.0000, -82.7485, 1.0000 },
        { 50.0000, -1.1848, -84.8006, 50.0000, 0.0000, -82.7485, 1.0000 },
        { 50.0000, -0.9009, -85.5211, 50.0000, 0.0000, -82.7485, 1.0000 },
        { 50.0000, 0.0000, 0.0000, 50.0000, -1.0000, 2.0000, 2.3669 },
        { 50.0000, -1.0000, 2.0000, 50.0000, 0.0000, 0.0000, 2.3669 },
        { 50.0000, 2.4900, -0.0010, 50.0000, -2.4900, 0.0009, 7.1792 },
        { 50.0000, 2.4900, -0.0010, 50.0000, -2.4900, 0.0010, 7.1792 },
        { 50.0000, 2.4900, -0.0010, 50.0000, -2.4900, 0.0011, 7.2195 },
        { 50.0000, 2.4900, -0.0010, 50.0000, -2.4900, 0.0012, 7.2195 },
        { 50.0000, -0.0010, 2.4900, 50.0000, 0.0009, -2.4900, 4.8045 },
        { 50.0000, -0.0010, 2.4900, 50.0000, 0.0010, -2.4900, 4.8045 },
        { 50.0000, -0.0010, 2.4900, 50.0000, 0.0011, -2.4900, 4.7461 },
        { 50.0000, 2.5000, 0.0000, 50.0000, 0.0000, -2.5000, 4.3065 },
        { 50.0000, 2.5000, 0.0000, 73.0000, 25.0000, -18.0000, 27.1492 },
        { 50.0000, 2.5000, 0.0000, 61.0000, -5.0000, 29.0000, 22.8977 },
        { 50.0000, 2.5000, 0.0000, 56.0000, -27.0000, -3.0000, 31.9030 },
        { 50.0000, 2.5000, 0.0000, 58.0000, 24.0000, 15.0000, 19.4535 },
        { 50.0000, 2.5000, 0.0000, 50.0000, 3.1736, 0.5854, 1.0000 },
        { 50.0000, 2.5000, 0.0000, 50.0000, 3.2972, 0.0000, 1.0000 },
        { 50.0000, 2.5000, 0.0000, 50.0000, 1.8634, 0.5757, 1.0000 },
        { 50.0000, 2.5000, 0.0000, 50.0000, 3.2592, 0.3350, 1.0000 },
        { 60.2574, -34.0099, 36.2677, 60.4626, -34.1751, 39.4387, 1.2644 },
        { 63.0109, -31.0961, -5.8663, 62.8187, -29.7946, -4.0864, 1.2630 },
        { 61.2901, 3.7196, -5.3901, 61.4292, 2.2480, -4.9620, 1.8731 },
        { 35.0831, -44.1164, 3.7933, 35.0232, -40.0716, 1.5901, 1.8645 },
        { 22.7233, 20.0904, -46.6940, 23.0331, 14.9730, -42.5619, 2.0373 },
        { 36.4612, 47.8580, 18.3852, 36.2715, 50.5065, 21.2231, 1.4146 },
        { 90.8027, -2.0831, 1.4410, 91.1528, -1.6435, 0.0447, 1.4441 },
        { 90.9257, -0.5406, -0.9208, 88.6381, -0.8985, -0.7239, 1.5381 },
        { 6.7747, -0.2908, -2.4247, 5.8714, -0.0985, -2.2286, 0.6377 },
        { 2.0776, 0.0795, -1.1350, 0.9033, -0.0636, -0.5514, 0.9082 },
    };
    int i = 0;
    for (const P &p : pairs) {
        ++i;
        const Lab x{ p.L1, p.a1, p.b1 }, y{ p.L2, p.a2, p.b2 };
        g_current = "ciede2000 pair " + std::to_string(i);
        CHECK_NEAR(ciede2000(x, y), p.de, 1e-4);
        CHECK_NEAR(ciede2000(y, x), p.de, 1e-4); // symmetric
    }
    g_current = "ciede2000";
    CHECK_NEAR(ciede2000(Lab{ 50, 10, 10 }, Lab{ 50, 10, 10 }), 0., 1e-12);
    // CIE76 sanity.
    CHECK_NEAR(delta_e76(Lab{ 0, 0, 0 }, Lab{ 3, 4, 0 }), 5., 1e-12);
}

// ---------------------------------------------------------------------------------------------- reduction

TEST(map_to_palette_nearest_and_limit)
{
    const std::vector<Rgb8> pal = { hx("#FFFFFF"), hx("#000000"), hx("#FF0000"), hx("#0000FF") };
    std::vector<WeightedColor> src = { { hx("#F0F0F0"), 10 }, { hx("#101010"), 5 }, { hx("#E01010"), 8 }, { hx("#1010E0"), 1 } };
    ReductionResult r = map_to_palette(src, pal);
    CHECK((r.assignment == std::vector<int>{ 0, 1, 2, 3 }));
    CHECK(r.used_targets.size() == 4);
    CHECK(r.max_delta_e < 10.);
    // Only 3 tools allowed: the lightest-weight colour (blue, weight 1) has to give way.
    r = map_to_palette(src, pal, 3);
    CHECK(r.used_targets.size() == 3);
    CHECK(r.assignment[0] == 0 && r.assignment[1] == 1 && r.assignment[2] == 2);
    CHECK(r.assignment[3] != 3);
    // Disabled palette entry is never used.
    std::vector<bool> en = { true, true, false, true };
    r = map_to_palette(src, pal, 0, &en);
    CHECK(r.assignment[2] != 2);
    // Weighted mean is between 0 and max.
    CHECK(r.weighted_mean_delta_e >= 0. && r.weighted_mean_delta_e <= r.max_delta_e + 1e-9);
}

TEST(colour_without_area_does_not_count_as_error)
{
    const std::vector<WeightedColor> src{ { hx("#FF0000"), 10. }, { hx("#0000FF"), 0. } };
    const ReductionResult            res = map_to_palette(src, { hx("#FF0000") });
    CHECK(res.max_delta_e < 1e-9);
    CHECK(res.weighted_mean_delta_e < 1e-9);
    CHECK(res.delta_e[1] > 10.);
}

TEST(suggest_palette_picks_one_per_cluster)
{
    // Three clusters (reds, greens, blues), plus heavy weights; expect one medoid per cluster.
    std::vector<WeightedColor> src = {
        { hx("#E00000"), 5 }, { hx("#F01010"), 3 }, { hx("#D00505"), 2 },
        { hx("#00C000"), 4 }, { hx("#10D010"), 4 },
        { hx("#0000E0"), 6 }, { hx("#1010F0"), 1 },
    };
    std::vector<int> asg;
    const auto pal = suggest_palette(src, 3, &asg);
    CHECK(pal.size() == 3);
    CHECK(asg[0] == asg[1] && asg[1] == asg[2]);
    CHECK(asg[3] == asg[4]);
    CHECK(asg[5] == asg[6]);
    CHECK(std::set<int>(asg.begin(), asg.end()).size() == 3);
    // Medoids are source colours; the blue medoid is the heavy one.
    CHECK(pal[size_t(asg[5])] == hx("#0000E0"));
    // k larger than the number of distinct colours.
    CHECK(suggest_palette(src, 20).size() == 7);
    CHECK(suggest_palette({}, 3).empty());
}

TEST(merge_duplicates_sums_weights)
{
    const auto m = merge_duplicates({ { hx("#010203"), 1 }, { hx("#010203"), 2.5 }, { hx("#FFFFFF"), 0 } });
    CHECK(m.size() == 1);
    CHECK_NEAR(m[0].weight, 3.5, 1e-12);
}

// ---------------------------------------------------------------------------------------------- topology/islands

TEST(cube_patch_topology_and_islands)
{
    const auto m = TestModels::cube_with_patch(20.f, 2.f, 1.f, 10.f);
    const MeshTopology t = build_topology(m.mesh);
    CHECK_NEAR(t.total_area, 6. * 400., 1e-3);
    CHECK_NEAR(t.zmin, 0., 1e-6);
    CHECK_NEAR(t.zmax, 20., 1e-6);
    // Closed, welded cube: every face has exactly 3 neighbours.
    bool all3 = true;
    for (const auto &n : t.neighbors) all3 = all3 && n.size() == 3;
    CHECK(all3);
    const auto isl = find_islands(m.mesh, t, m.mesh.labels);
    CHECK(isl.size() == 2);
    const Island &patch = isl[0].label == 2 ? isl[0] : isl[1];
    CHECK_NEAR(patch.area, 4., 1e-4);
    CHECK_NEAR(patch.border.at(1), 8., 1e-4);
    CHECK_NEAR(patch.zmin, 9., 1e-5);
    CHECK_NEAR(patch.zmax, 11., 1e-5);
    const auto apl = area_per_label(t, m.mesh.labels);
    CHECK_NEAR(apl[2], 4., 1e-4);
    CHECK_NEAR(apl[1], 2396., 1e-3);
}

// ---------------------------------------------------------------------------------------------- tool changes

int brute_force_changes(const LayerSets &layers)
{
    // Exhaustive search over the order of tools in every layer (small cases only).
    int best = 1 << 30;
    std::vector<std::vector<int>> perms(layers.size());
    std::function<void(size_t, int, int)> rec = [&](size_t k, int prev, int acc) {
        if (acc >= best) return;
        if (k == layers.size()) { best = acc; return; }
        std::vector<int> s = layers[k];
        if (s.empty()) { rec(k + 1, prev, acc); return; }
        std::sort(s.begin(), s.end());
        do {
            int c = acc, p = prev;
            for (int t : s) {
                if (p >= 0 && p != t) ++c;
                p = t;
            }
            rec(k + 1, p, c);
        } while (std::next_permutation(s.begin(), s.end()));
    };
    rec(0, -1, 0);
    return best;
}

TEST(count_changes_small_cases)
{
    LayerSets L = { { 1 }, { 1, 2 }, { 1, 2 }, { 2 }, { 1 } };
    ChangeStats s = count_changes(L);
    CHECK(s.total_changes == 4);
    CHECK((s.changes_per_layer == std::vector<int>{ 0, 1, 1, 1, 1 }));
    CHECK(s.max_tools_in_layer == 2);
    // Empty layers in between keep the last tool.
    L = { { 3 }, {}, { 3 }, { 3, 5 } };
    s = count_changes(L);
    CHECK(s.total_changes == 1);
    // First layer with 3 tools: 2 changes (the first pick-up is free).
    s = count_changes({ { 1, 2, 3 } });
    CHECK(s.total_changes == 2);
    // Costs.
    CostModel cm;
    cm.change_time_s = 10.;
    cm.prime_mass_g  = 0.02;
    s = count_changes({ { 1 }, { 2 }, { 1 } }, cm);
    CHECK(s.total_changes == 2);
    CHECK_NEAR(s.time_s, 20., 1e-12);
    CHECK_NEAR(s.prime_g, 0.04, 1e-12);
    CHECK(count_changes({}).total_changes == 0);
}

TEST(count_changes_matches_brute_force)
{
    std::mt19937 rng(11);
    std::uniform_int_distribution<int> nl(1, 6), nt(0, 4), tool(0, 4);
    for (int trial = 0; trial < 300; ++trial) {
        LayerSets L(size_t(nl(rng)));
        for (auto &s : L) {
            std::set<int> ss;
            const int n = nt(rng);
            for (int i = 0; i < n; ++i) ss.insert(tool(rng));
            s.assign(ss.begin(), ss.end());
        }
        const ChangeStats st = count_changes(L);
        g_current = "trial " + std::to_string(trial);
        CHECK(st.total_changes == brute_force_changes(L));
        CHECK(std::accumulate(st.changes_per_layer.begin(), st.changes_per_layer.end(), 0) == st.total_changes);
        // The reconstructed sequence is consistent: first/last tools belong to the layer.
        for (size_t k = 0; k < L.size(); ++k)
            if (!L[k].empty()) {
                CHECK(std::binary_search(L[k].begin(), L[k].end(), st.first_tool[k]));
                CHECK(std::binary_search(L[k].begin(), L[k].end(), st.last_tool[k]));
            }
    }
    g_current.clear();
}

TEST(slice_planes_like_orca)
{
    LayerSpec spec;
    spec.first_layer_height = 0.3;
    spec.layer_height = 0.2;
    const auto p = slice_planes(0., 1.1, spec);
    // Layers: 0-0.3, 0.3-0.5, 0.5-0.7, 0.7-0.9, 0.9-1.1.
    CHECK(p.size() == 5);
    CHECK_NEAR(p[0], 0.15, 1e-9);
    CHECK_NEAR(p[1], 0.4, 1e-9);
    CHECK_NEAR(p.back(), 1.0, 1e-9);
}

TEST(cube_patch_changes)
{
    const auto m = TestModels::cube_with_patch(20.f, 2.f, 1.f, 10.f);
    const MeshTopology t = build_topology(m.mesh);
    LayerSpec spec; // 0.2 / 0.2
    PresenceOptions po;
    po.base_label = 1;
    const auto planes = slice_planes(t.zmin, t.zmax, spec);
    CHECK(planes.size() == 100);
    const auto sets = labels_per_layer(t, m.mesh.labels, planes, po);
    int with_patch = 0;
    for (const auto &s : sets) with_patch += std::count(s.begin(), s.end(), 2) ? 1 : 0;
    CHECK(with_patch == 10); // planes 9.1 ... 10.9
    const ChangeStats st = estimate_changes(m.mesh, t, m.mesh.labels, spec, po);
    CHECK(st.total_changes == 10);
    CHECK_NEAR(st.time_s, 140., 1e-9);
    // Painted top surface reaches top_depth into the part.
    auto top = TestModels::cube_with_patch(20.f, 2.f, 1.f, 10.f);
    const MeshTopology tt = build_topology(top.mesh);
    for (size_t f = 0; f < top.mesh.labels.size(); ++f)
        top.mesh.labels[f] = tt.normal_z[f] > 0.9f ? 3 : 1;
    const auto sets2 = labels_per_layer(tt, top.mesh.labels, planes, po);
    int with_top = 0;
    for (const auto &s : sets2) with_top += std::count(s.begin(), s.end(), 3) ? 1 : 0;
    CHECK(with_top == 4); // 0.8 mm = 4 layers of 0.2 mm
}

TEST(mixed_labels_resolve_per_layer)
{
    MixedMap mm;
    MixedLabel ml;
    ml.components = { 1, 4 };
    ml.pattern    = { 1, 4, 1 };
    mm[9] = ml;
    const LayerSets in = { { 9 }, { 9 }, { 9 }, { 2, 9 } };
    const LayerSets out = resolve_mixed(in, mm);
    CHECK((out[0] == std::vector<int>{ 1 }));
    CHECK((out[1] == std::vector<int>{ 4 }));
    CHECK((out[2] == std::vector<int>{ 1 }));
    CHECK((out[3] == std::vector<int>{ 1, 2 }));
    mm[9].sublayers = true;
    CHECK((resolve_mixed(in, mm)[0] == std::vector<int>{ 1, 4 }));
}

// ---------------------------------------------------------------------------------------------- island merge

TEST(island_merge_patch_by_fidelity)
{
    const auto m = TestModels::cube_with_patch(20.f, 2.f, 1.f, 10.f);
    const MeshTopology t = build_topology(m.mesh);
    std::vector<Lab> lab;
    for (const Rgb8 &c : m.label_colors) lab.push_back(to_lab(c));
    MergeOptions mo;
    mo.presence.base_label = 1;
    mo.fidelity_percent = 100.;
    MergeResult r = merge_islands(m.mesh, t, m.mesh.labels, lab, mo);
    CHECK(r.steps.empty());
    CHECK(r.labels == m.mesh.labels);
    CHECK(r.islands_before == 2 && r.islands_after == 2);
    mo.fidelity_percent = 0.;
    r = merge_islands(m.mesh, t, m.mesh.labels, lab, mo);
    CHECK(r.steps.size() == 1);
    CHECK(r.steps[0].from_label == 2 && r.steps[0].to_label == 1);
    CHECK(r.steps[0].saving == 10);
    CHECK_NEAR(r.merged_area, 4., 1e-4);
    CHECK(r.islands_after == 1);
    CHECK(std::all_of(r.labels.begin(), r.labels.end(), [](int l) { return l == 1; }));
    CHECK(r.mean_delta_e > 0.);
    // Close to full fidelity the 2 x 2 mm patch survives.
    mo.fidelity_percent = 90.;
    r = merge_islands(m.mesh, t, m.mesh.labels, lab, mo);
    CHECK(r.steps.empty());
    // Specks below min area go whenever fidelity < 100.
    mo.fidelity_percent = 99.;
    mo.min_island_area_mm2 = 5.;
    r = merge_islands(m.mesh, t, m.mesh.labels, lab, mo);
    CHECK(r.steps.size() == 1);
}

TEST(island_merge_groups_patches_at_same_height)
{
    // Two patches at the same height (e.g. two eyes): removing one alone saves nothing, the pair
    // as a layer group saves the 10 layers.
    auto m = TestModels::cube_with_patch(20.f, 2.f, 1.f, 10.f);
    const MeshTopology t = build_topology(m.mesh);
    for (size_t f = 0; f < m.mesh.faces.size(); ++f) {
        const auto &fc = m.mesh.faces[f];
        float cx = 0, cy = 0, cz = 0;
        for (int v : fc) { cx += m.mesh.vertices[size_t(v)][0] / 3; cy += m.mesh.vertices[size_t(v)][1] / 3; cz += m.mesh.vertices[size_t(v)][2] / 3; }
        if (cy > 9.9f && std::abs(cx) < 1.f && std::abs(cz - 10.f) < 1.f) m.mesh.labels[f] = 2; // back face patch
    }
    std::vector<Lab> lab;
    for (const Rgb8 &c : m.label_colors) lab.push_back(to_lab(c));
    MergeOptions mo;
    mo.presence.base_label = 1;
    mo.fidelity_percent = 0.;
    MergeResult r = merge_islands(m.mesh, t, m.mesh.labels, lab, mo);
    CHECK(r.islands_before == 3);
    CHECK(r.steps.size() == 2);
    CHECK(r.steps[0].round == 0 && r.steps[1].round == 0);
    CHECK(r.steps[0].saving + r.steps[1].saving == 10);
    CHECK(r.islands_after == 1);
    mo.fidelity_percent = 90.;
    r = merge_islands(m.mesh, t, m.mesh.labels, lab, mo);
    CHECK(r.steps.empty());
    // A patch at another height is its own group.
    auto m2 = TestModels::cube_with_patch(20.f, 2.f, 1.f, 10.f);
    for (size_t f = 0; f < m2.mesh.faces.size(); ++f) {
        const auto &fc = m2.mesh.faces[f];
        float cx = 0, cy = 0, cz = 0;
        for (int v : fc) { cx += m2.mesh.vertices[size_t(v)][0] / 3; cy += m2.mesh.vertices[size_t(v)][1] / 3; cz += m2.mesh.vertices[size_t(v)][2] / 3; }
        if (cy > 9.9f && std::abs(cx) < 2.f && std::abs(cz - 15.f) < 1.f) m2.mesh.labels[f] = 2; // 4 x 2 mm: twice the cost
    }
    mo.fidelity_percent = 0.;
    r = merge_islands(m2.mesh, t, m2.mesh.labels, lab, mo);
    CHECK(r.steps.size() == 2);
    CHECK(r.steps[0].saving == 10 && r.steps[1].saving == 10);
    CHECK(r.candidates == 2);
    // Adaptive slider: 50 % fidelity = the cheaper half of the candidates = the smaller patch.
    mo.fidelity_percent = 50.;
    r = merge_islands(m2.mesh, t, m2.mesh.labels, lab, mo);
    CHECK(r.steps.size() == 1);
    CHECK(r.steps.size() == 1 && std::abs(r.steps[0].area - 4.) < 1e-4);
}

TEST(island_merge_never_touches_separate_shell)
{
    // Two separate cubes of different colours: no common border, nothing to merge.
    auto a = TestModels::cube_with_patch(10.f, 0.f, 1.f, 5.f);
    auto b = TestModels::cube_with_patch(10.f, 0.f, 1.f, 5.f);
    for (auto &v : b.mesh.vertices) v[0] += 30.f;
    for (int &l : b.mesh.labels) l = 2;
    LabeledMesh m = a.mesh;
    m.append(b.mesh);
    const MeshTopology t = build_topology(m);
    std::vector<Lab> lab;
    for (const Rgb8 &c : a.label_colors) lab.push_back(to_lab(c));
    MergeOptions mo;
    mo.fidelity_percent = 0.;
    const MergeResult r = merge_islands(m, t, m.labels, lab, mo);
    CHECK(r.islands_before == 2);
    CHECK(r.steps.empty());
}

TEST(minifigure_pipeline)
{
    const auto m = TestModels::minifigure(0.03, 1.f, 7);
    const MeshTopology t = build_topology(m.mesh);
    CHECK(m.mesh.face_count() > 10000);
    std::set<int> used(m.mesh.labels.begin(), m.mesh.labels.end());
    CHECK(used.size() >= 15); // 8 main colours + extras + specks
    // Reduce to the 8 tools of the default palette.
    const auto tools = TestModels::default_tool_palette();
    std::vector<WeightedColor> src;
    const auto apl = area_per_label(t, m.mesh.labels);
    for (size_t l = 0; l < m.label_colors.size(); ++l) src.push_back({ m.label_colors[l], l < apl.size() ? apl[l] : 0. });
    const ReductionResult red = map_to_palette(src, tools);
    // Combined colour table: labels 0..N-1 original, N+t = tool t.
    std::vector<Rgb8> colors = m.label_colors;
    const int base = int(colors.size());
    colors.insert(colors.end(), tools.begin(), tools.end());
    std::vector<int> rmap(m.label_colors.size(), -1);
    for (size_t l = 1; l < m.label_colors.size(); ++l) rmap[l] = base + red.assignment[l];
    // Main colours go to the expected tools.
    CHECK(red.assignment[3] == 2); // red -> T2
    CHECK(red.assignment[5] == 4); // blue -> T4
    CHECK(red.assignment[9] == 2); // dark red folds -> red
    CHECK(red.assignment[11] == 4); // navy shoes -> blue
    PlanSettings ps;
    ps.presence.base_label = -1; // OrcaSlicer default: painted regions fill the whole cross-section
    ps.fidelity_percent = 100.;
    const PlanResult full = run_plan(m.mesh, t, m.mesh.labels, colors, rmap, ps);
    CHECK(full.merge.steps.empty());
    CHECK(full.reduced.total_changes <= full.original.total_changes);
    std::set<int> after(full.labels.begin(), full.labels.end());
    CHECK(after.size() <= 8);
    // Sweep: fewer changes for lower fidelity (monotone), colour error grows.
    const auto sw = sweep_fidelity(m.mesh, t, m.mesh.labels, colors, rmap, ps, 10.);
    CHECK(sw.size() == 11);
    for (size_t i = 1; i < sw.size(); ++i) {
        g_current = "sweep " + std::to_string(i);
        CHECK(sw[i].changes >= sw[i - 1].changes);
        CHECK(sw[i].mean_delta_e <= sw[i - 1].mean_delta_e + 1e-9);
    }
    g_current.clear();
    CHECK(sw.front().changes < sw.back().changes);
    std::printf("  minifigure: %zu faces, original %d / reduced %d changes, sweep f=0: %d, f=50: %d, f=100: %d\n",
                m.mesh.face_count(), full.original.total_changes, full.reduced.total_changes, sw.front().changes,
                sw[5].changes, sw.back().changes);
}

// ---------------------------------------------------------------------------------------------- mixing

TEST(predict_mix_basics)
{
    MixModel lin;
    lin.yule_nielsen_n = 1.;
    // Black + white 1:1 in linear light: 0.5 -> sRGB 188.
    const Rgb8 g = predict_mix({ hx("#000000"), hx("#FFFFFF") }, { 1., 1. }, lin);
    CHECK(g == Rgb8(188, 188, 188));
    // Same colour stays the same, for any n.
    const Rgb8 c = hx("#3A7BC8");
    CHECK(predict_mix({ c, c }, { 2., 1. }) == c);
    // Larger n darkens a black/white mix (scattering).
    const Rgb8 g3 = predict_mix({ hx("#000000"), hx("#FFFFFF") }, { 1., 1. });
    CHECK(g3.r < g.r);
    // Weights 0 are ignored.
    CHECK(predict_mix({ hx("#FF0000"), hx("#00FF00") }, { 1., 0. }) == hx("#FF0000"));
}

TEST(find_mix_recipe_recovers_known_blend)
{
    const auto tools = TestModels::default_tool_palette();
    MixRecipe known;
    known.components = { { 3, 2 }, { 0, 1 } }; // T3 yellow + T0 white, 2:1
    const Rgb8 target = predict_mix(known, tools);
    FindOptions fo;
    const auto res = find_mix_recipes(target, tools, fo);
    CHECK(!res.empty());
    CHECK(res[0].components.size() == 2);
    CHECK(res[0].delta_e < 0.5);
    std::set<std::pair<int, int>> comps;
    for (const auto &c : res[0].components) comps.insert({ c.tool, c.weight });
    CHECK((comps == std::set<std::pair<int, int>>{ { 3, 2 }, { 0, 1 } }));
    // A tool colour itself is matched by the single tool.
    const auto r2 = find_mix_recipes(tools[4], tools, fo);
    CHECK(r2[0].components.size() == 1 && r2[0].components[0].tool == 4);
    // Disabled tools are not used.
    std::vector<bool> en(8, true);
    en[3] = false;
    for (const auto &r : find_mix_recipes(target, tools, fo, &en))
        for (const auto &c : r.components) CHECK(c.tool != 3);
    // Results sorted by score, at most max_results.
    CHECK(res.size() <= fo.max_results);
}

TEST(layer_pattern_spreads_evenly)
{
    CHECK((layer_period({ { 7, 2 }, { 1, 1 } }) == std::vector<int>{ 7, 1, 7 }));
    CHECK((layer_period({ { 0, 3 }, { 5, 2 } }) == std::vector<int>{ 0, 5, 0, 5, 0 }));
    CHECK((layer_period({ { 0, 1 }, { 1, 1 }, { 2, 1 } }) == std::vector<int>{ 0, 1, 2 }));
    const auto p = layer_pattern({ { 4, 3 }, { 6, 1 } }, 400);
    CHECK(std::count(p.begin(), p.end(), 4) == 300);
    // Never more than 3 equal layers in a row for 3:1.
    int run = 0, worst = 0, prev = -1;
    for (int x : p) { run = x == prev ? run + 1 : 1; prev = x; worst = std::max(worst, run); }
    CHECK(worst <= 3);
}

TEST(orca_strings_and_validation)
{
    MixRecipe r;
    r.components = { { 3, 2 }, { 0, 1 } };
    CHECK(orca_components(r) == "4,1");
    CHECK(orca_ratios(r) == "0.6667,0.3333");
    CHECK((orca_percentages(r) == std::vector<int>{ 67, 33 }));
    MixRecipe r3;
    r3.components = { { 0, 1 }, { 1, 1 }, { 2, 1 } };
    const auto p3 = orca_percentages(r3);
    CHECK(std::accumulate(p3.begin(), p3.end(), 0) == 100);
    CHECK(validate_recipe(r).empty());
    MixRecipe bad = r;
    bad.components[1].tool = 3;
    CHECK(!validate_recipe(bad).empty()); // duplicate tool
    bad = r;
    bad.components[0].weight = 0;
    CHECK(!validate_recipe(bad).empty());
    bad = r;
    bad.components[0].tool = 8;
    CHECK(!validate_recipe(bad).empty());
    bad.components = { { 1, 1 } };
    CHECK(!validate_recipe(bad).empty());
    CHECK(describe_recipe(r) == "T3 + T0 \xC2\xB7 2:1");
}

// ---------------------------------------------------------------------------------------------- JSON

TEST(mix_recipes_json_roundtrip)
{
    MixRecipeDocument doc;
    doc.tools.push_back({ 0, hx("#F4F4F2"), "Generic PLA @DTC", "PLA" });
    doc.tools.push_back({ 3, hx("#F2C230"), "Generic PLA @DTC", "PLA" });
    MixRecipe r;
    r.id = "M1";
    r.name = "Hautton \xC3\xA4"; // UTF-8 survives
    r.has_target = true;
    r.target = hx("#F3D27E");
    r.components = { { 3, 2 }, { 0, 1 } };
    r.predicted = predict_mix(r, TestModels::default_tool_palette());
    r.delta_e = ciede2000(r.predicted, r.target);
    r.orca_filament_id = 9;
    doc.recipes.push_back(r);
    doc.recipe_extensions_json.push_back(R"({"ap12":{"cadence_mm":0.08}})");
    MixRecipe m2;
    m2.id = "M2";
    m2.components = { { 2, 1 }, { 3, 1 } };
    m2.mode = MixMode::Sublayers;
    m2.predicted = hx("#E07020");
    doc.recipes.push_back(m2);
    doc.recipe_extensions_json.push_back("");
    const std::string text = mix_recipes_to_json(doc);
    MixRecipeDocument back;
    std::string err;
    CHECK(mix_recipes_from_json(text, back, err));
    CHECK(err.empty());
    CHECK(back.recipes.size() == 2);
    CHECK(back.recipes[0].name == r.name);
    CHECK(back.recipes[0].target == r.target && back.recipes[0].has_target);
    CHECK(back.recipes[0].predicted == r.predicted);
    CHECK(back.recipes[0].orca_filament_id == 9);
    CHECK(back.recipes[0].components.size() == 2 && back.recipes[0].components[0].tool == 3 && back.recipes[0].components[0].weight == 2);
    CHECK(back.recipes[1].mode == MixMode::Sublayers && !back.recipes[1].has_target);
    CHECK(back.recipe_extensions_json[0] == R"({"ap12":{"cadence_mm":0.08}})");
    CHECK(back.tools.size() == 2 && back.tools[1].tool == 3);
    CHECK(text.find("\"layer_period\"") != std::string::npos);
    CHECK(mix_recipes_to_json(back) == text); // stable
}

TEST(mix_recipes_json_rejects_invalid)
{
    MixRecipeDocument d;
    std::string err;
    CHECK(!mix_recipes_from_json("{", d, err));
    CHECK(!mix_recipes_from_json(R"({"format":"x","version":"0.1","recipes":[]})", d, err));
    CHECK(!mix_recipes_from_json(R"({"format":"d5x.mix_recipes","version":"1.0","recipes":[]})", d, err));
    CHECK(mix_recipes_from_json(R"({"format":"d5x.mix_recipes","version":"0.1","recipes":[]})", d, err));
    const char *dup_tool = R"({"format":"d5x.mix_recipes","version":"0.1","recipes":[{"id":"M1","predicted_color":"#000000","components":[{"tool":1,"weight":1},{"tool":1,"weight":2}]}]})";
    CHECK(!mix_recipes_from_json(dup_tool, d, err));
    const char *dup_id = R"({"format":"d5x.mix_recipes","version":"0.1","recipes":[
        {"id":"M1","predicted_color":"#000000","components":[{"tool":1,"weight":1},{"tool":2,"weight":2}]},
        {"id":"M1","predicted_color":"#000000","components":[{"tool":1,"weight":1},{"tool":3,"weight":2}]}]})";
    CHECK(!mix_recipes_from_json(dup_id, d, err));
    const char *bad_color = R"({"format":"d5x.mix_recipes","version":"0.1","recipes":[{"id":"M1","predicted_color":"red","components":[{"tool":1,"weight":1},{"tool":2,"weight":2}]}]})";
    CHECK(!mix_recipes_from_json(bad_color, d, err));
    const char *bad_mode = R"({"format":"d5x.mix_recipes","version":"0.1","recipes":[{"id":"M1","predicted_color":"#000000","mode":"dither","components":[{"tool":1,"weight":1},{"tool":2,"weight":2}]}]})";
    CHECK(!mix_recipes_from_json(bad_mode, d, err));
}

TEST(tool_map_json_and_gcode_comment)
{
    ToolMap m;
    m.printer_model  = "DTC";
    m.printer_preset = "DTC 0.4 nozzle";
    const auto pal = TestModels::default_tool_palette();
    for (int t = 0; t < 8; ++t) {
        ToolMapEntry e;
        e.tool = t;
        e.loaded = t != 6;
        e.filament_preset = "Generic PLA @DTC";
        e.filament_type = "PLA";
        e.color = pal[size_t(t)];
        e.nozzle_temperature = 220;
        e.used_in_job = t < 3;
        m.tools.push_back(e);
    }
    const std::string j = tool_map_to_json(m);
    ToolMap back;
    std::string err;
    CHECK(tool_map_from_json(j, back, err));
    CHECK(back.tools.size() == 8);
    CHECK(!back.tools[6].loaded);
    CHECK(back.tools[2].color == pal[2] && back.tools[2].used_in_job);
    CHECK(back.printer_preset == "DTC 0.4 nozzle");
    const std::string c = tool_map_gcode_comment(m);
    CHECK(c.rfind("; d5x_tool_map = {", 0) == 0);
    CHECK(c.find('\n') == std::string::npos);
    // Duplicate tool rejected.
    CHECK(!tool_map_from_json(R"({"format":"d5x.tool_map","version":"0.1","tools":[{"tool":0,"loaded":false},{"tool":0,"loaded":false}]})", back, err));
}

// ---------------------------------------------------------------------------------------------- import of many colours

TEST(import_slots_of_the_dtc)
{
    // filament slots of the DTC (5X): T0 0.25, T1-T3 and T6-T8 0.5, T9 1.0
    const std::vector<double> nozzles = { 0.25, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 1.0 };
    CHECK((standard_slots(nozzles) == std::vector<int>{ 1, 2, 3, 4, 5, 6 }));
    CHECK((all_slots(nozzles) == std::vector<int>{ 1, 2, 3, 4, 5, 6, 7, 0 })); // then 1.0 mm, the 0.25 mm head last
    CHECK(standard_slots({}).empty());
}

TEST(import_plan_many_colours)
{
    const std::vector<double> nozzles = { 0.25, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 1.0 };
    // 12 colours of a model: two reds, two greens, two blues that are close to each other, six others
    const std::vector<Rgb8> file = { hx("#FF0000"), hx("#F80808"), hx("#00C000"), hx("#08C808"), hx("#0000FF"), hx("#0808F8"),
                                     hx("#FFFF00"), hx("#FF00FF"), hx("#00FFFF"), hx("#000000"), hx("#FFFFFF"), hx("#808080") };
    std::vector<int> used(12);
    std::iota(used.begin(), used.end(), 0);
    const std::vector<Rgb8> ours(8, hx("#26A69A")); // nothing set: all heads have the same colour

    // all eight heads, colours of the model: the three close pairs and one more pair are merged, 8 heads used
    ImportPlan p = plan_import(used, file, all_slots(nozzles), ours, false);
    CHECK(p.slot_of.size() == 12);
    CHECK(p.merged == 4);
    std::set<int> heads;
    for (const auto &[f, slot] : p.slot_of)
        heads.insert(slot);
    CHECK(heads.size() == 8);
    CHECK(p.slot_of[0] == p.slot_of[1]); // the two reds share a head
    CHECK(p.slot_of[2] == p.slot_of[3]);
    CHECK(p.slot_of[4] == p.slot_of[5]);
    CHECK(p.slot_of[0] == 1);            // the first colour gets the first 0.5 mm head
    CHECK(p.model_colour.size() == 8);
    CHECK(p.model_colour[1] == hx("#FF0000"));

    // only the six 0.5 mm heads: slots 1..6, never the 0.25 mm (0) or the 1.0 mm head (7)
    p = plan_import(used, file, standard_slots(nozzles), ours, true);
    CHECK(p.merged == 6);
    heads.clear();
    for (const auto &[f, slot] : p.slot_of)
        heads.insert(slot);
    CHECK((heads == std::set<int>{ 1, 2, 3, 4, 5, 6 }));

    // our colours tell the heads apart: every colour of the model goes to the closest head, each head once
    const std::vector<Rgb8> set = { hx("#101010"), hx("#0000F0"), hx("#00D000"), hx("#F00000"), hx("#FFFF10"), hx("#F000F0"), hx("#10F0F0"), hx("#F0F0F0") };
    p = plan_import({ 0, 2, 4, 9 }, file, all_slots(nozzles), set, true);
    CHECK(p.merged == 0);
    CHECK(p.slot_of[0] == 3); // red
    CHECK(p.slot_of[2] == 2); // green
    CHECK(p.slot_of[4] == 1); // blue
    CHECK(p.slot_of[9] == 0); // black
    // the same four colours, colours of the model: heads in order, 0.5 mm first
    p = plan_import({ 0, 2, 4, 9 }, file, all_slots(nozzles), set, false);
    CHECK(p.slot_of[0] == 1 && p.slot_of[2] == 2 && p.slot_of[4] == 3 && p.slot_of[9] == 4);

    // the file names no colours: in order, the last ones fold together
    p = plan_import(used, {}, standard_slots(nozzles), ours, false);
    CHECK(p.slot_of.size() == 12);
    CHECK(p.model_colour.empty());
    CHECK(p.slot_of[0] == 1 && p.slot_of[5] == 6 && p.slot_of[11] == 6);
    CHECK(plan_import({}, file, standard_slots(nozzles), ours, false).slot_of.empty());
}

} // namespace

int main()
{
    for (const TestCase &t : registry()) {
        const int before = g_failed;
        g_current = t.name;
        std::printf("[ RUN  ] %s\n", t.name);
        t.fn();
        std::printf("[ %s ] %s\n", g_failed == before ? " OK " : "FAIL", t.name);
    }
    std::printf("\n%zu tests, %d checks, %d failed\n", registry().size(), g_checks, g_failed);
    return g_failed == 0 ? 0 : 1;
}
