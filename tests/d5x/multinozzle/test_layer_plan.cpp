// D5XSlicer (D5X-TC) - AP11 unit tests: nozzle limits, layer height tools, infill combination plan.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include <catch2/catch_test_macros.hpp>
#include <catch2/matchers/catch_matchers_floating_point.hpp>

#include <random>
#include <vector>

#include "d5x/multinozzle/MultiNozzle.hpp"

using namespace Slic3r::D5X::MultiNozzle;
using Catch::Matchers::WithinAbs;

namespace {

// D5X-TC multi-nozzle setup: T0-T5 0.4, T6 1.0, T7 0.2 (min 20 %, max 75 % of the nozzle).
std::vector<ToolNozzle> d5x_nozzles()
{
    std::vector<ToolNozzle> n(8, ToolNozzle{0.4, 0.08, 0.3});
    n[6] = ToolNozzle{1.0, 0.2, 0.75};
    n[7] = ToolNozzle{0.2, 0.04, 0.15};
    return n;
}

RegionUse region(unsigned int walls, unsigned int sparse, bool combine, unsigned int solid = 0, unsigned int top = 0, unsigned int bottom = 0)
{
    RegionUse r;
    r.tool = {walls, walls, sparse, solid, top, bottom};
    r.used.fill(true);
    r.infill_combination = combine;
    return r;
}

// Orca's original loop from PrintObject::combine_infill() (v2.5.3), verbatim apart from the types.
std::vector<std::size_t> orca_combine(const std::vector<PlanLayer> &layers, double nozzle_diameter)
{
    const double             EPSILON = 1e-4;
    std::vector<std::size_t> combine(layers.size(), 0);
    double                   current_height = 0.;
    std::size_t              num_layers     = 0;
    for (std::size_t layer_idx = 0; layer_idx < layers.size(); ++layer_idx) {
        if (layers[layer_idx].first_layer)
            continue;
        if (current_height + layers[layer_idx].height >= nozzle_diameter + EPSILON) {
            combine[layer_idx - 1] = num_layers;
            current_height         = 0.;
            num_layers             = 0;
        }
        current_height += layers[layer_idx].height;
        ++num_layers;
    }
    combine[layers.size() - 1] = num_layers;
    return combine;
}

std::vector<PlanLayer> uniform_layers(std::size_t n, double h, double first = 0.2)
{
    std::vector<PlanLayer> layers(n, PlanLayer{h, false});
    layers.front() = PlanLayer{first, true};
    return layers;
}

} // namespace

TEST_CASE("Layer height limits follow Orca's rules per nozzle", "[d5x][multinozzle][plan]")
{
    CHECK_THAT(min_layer_height(ToolNozzle{0.4, 0., 0.}), WithinAbs(0.07, 1e-9));  // Orca default
    CHECK_THAT(max_layer_height(ToolNozzle{0.4, 0., 0.}), WithinAbs(0.30, 1e-9));  // 75 % of the nozzle
    CHECK_THAT(max_layer_height(ToolNozzle{1.0, 0., 0.}), WithinAbs(0.75, 1e-9));
    CHECK_THAT(min_layer_height(ToolNozzle{1.0, 0.2, 0.6}), WithinAbs(0.2, 1e-9));
    CHECK_THAT(max_layer_height(ToolNozzle{1.0, 0.2, 0.6}), WithinAbs(0.6, 1e-9));
    CHECK_THAT(min_layer_height(ToolNozzle{0.2, 0.005, 0.}), WithinAbs(0.01, 1e-9)); // clamped to MIN_LAYER_HEIGHT
    CHECK_THAT(max_layer_height(ToolNozzle{0.2, 0.2, 0.1}), WithinAbs(0.2, 1e-9));   // never below the minimum
}

TEST_CASE("A tool that only prints combined sparse infill does not limit the layer height", "[d5x][multinozzle][plan]")
{
    const std::vector<unsigned int> object_tools{0, 6};
    SECTION("1.0 mm infill tool, combined") {
        CHECK(layer_height_tools(object_tools, {region(0, 6, true)}, {}) == std::vector<unsigned int>{0});
    }
    SECTION("not combined: it prints every layer and limits the layer height like in Orca") {
        CHECK(layer_height_tools(object_tools, {region(0, 6, false)}, {}) == object_tools);
    }
    SECTION("the infill tool also prints a per-layer feature (top surface)") {
        CHECK(layer_height_tools(object_tools, {region(0, 6, true, 0, 6)}, {}) == object_tools);
    }
    SECTION("the infill tool prints the walls of another region") {
        CHECK(layer_height_tools(object_tools, {region(0, 6, true), region(6, 6, true)}, {}) == object_tools);
    }
    SECTION("the infill tool is a volume or painted tool") {
        CHECK(layer_height_tools(object_tools, {region(0, 6, true)}, {6}) == object_tools);
    }
    SECTION("painted lettering tool T7 stays a layer height tool") {
        CHECK(layer_height_tools({0, 6, 7}, {region(0, 6, true), region(7, 6, true, 7, 7, 7)}, {7}) == std::vector<unsigned int>{0, 7});
    }
    SECTION("100 % density: internal solid infill is combined, its tool still prints per layer") {
        RegionUse r       = region(0, 6, true, 6);
        r.sparse_is_solid = true;
        CHECK(layer_height_tools(object_tools, {r}, {}) == object_tools);
    }
    SECTION("never returns an empty list") {
        RegionUse r = region(6, 6, true);
        r.used      = {false, false, true, false, false, false};
        CHECK(layer_height_tools({6}, {r}, {}) == std::vector<unsigned int>{6});
    }
}

TEST_CASE("Combined layer limit: Orca's value for equal nozzles, the infill nozzle for a coarse infill tool", "[d5x][multinozzle][plan]")
{
    const std::vector<ToolNozzle> n = d5x_nozzles();

    SECTION("single nozzle: identical to Orca for every setting") {
        for (const CombinationSetting s : {CombinationSetting{100., true}, CombinationSetting{80., true}, CombinationSetting{0., true},
                                           CombinationSetting{0.3, false}, CombinationSetting{0., false}, CombinationSetting{0.6, false}}) {
            const RegionUse r = region(0, 0, true);
            CHECK_THAT(region_combination_limit(r, n, s), WithinAbs(orca_combination_limit(r, n, s), 1e-12));
            const RegionUse r2 = region(0, 1, true, 2); // other tools, same nozzle size
            CHECK_THAT(region_combination_limit(r2, n, s), WithinAbs(orca_combination_limit(r2, n, s), 1e-12));
        }
        CHECK_THAT(region_combination_limit(region(0, 0, true), n, {100., true}), WithinAbs(0.4, 1e-12));
    }
    SECTION("T6 1.0 mm infill under 0.4 mm walls and solid infill") {
        const RegionUse r = region(0, 6, true);
        CHECK(is_coarse_combining_tool(r, n));
        // Orca takes the smaller nozzle of sparse (1.0) and solid (0.4) infill: 60 % of 0.4
        CHECK_THAT(orca_combination_limit(r, n, {60., true}), WithinAbs(0.24, 1e-12));
        // D5X: 60 % of the 1.0 mm infill nozzle
        CHECK_THAT(region_combination_limit(r, n, {60., true}), WithinAbs(0.6, 1e-12));
        // 100 % would be 1.0 mm: clamped to T6's max layer height (Orca's FIXME)
        CHECK_THAT(region_combination_limit(r, n, {100., true}), WithinAbs(0.75, 1e-12));
        // an absolute setting is never above the nozzle diameter
        CHECK_THAT(region_combination_limit(r, n, {0.5, false}), WithinAbs(0.5, 1e-12));
    }
    SECTION("a finer infill tool keeps Orca's rule") {
        const RegionUse r = region(0, 7, true);
        CHECK_FALSE(is_coarse_combining_tool(r, n));
        CHECK_THAT(region_combination_limit(r, n, {100., true}), WithinAbs(orca_combination_limit(r, n, {100., true}), 1e-12));
    }
    SECTION("100 % density: the internal solid tool prints the combined surfaces") {
        RegionUse r       = region(0, 0, true, 6);
        r.sparse_is_solid = true;
        CHECK(combined_feature(r) == Feature::InternalSolid);
        CHECK_THAT(region_combination_limit(r, n, {60., true}), WithinAbs(0.6, 1e-12));
    }
}

TEST_CASE("Infill combination plan equals Orca's grouping", "[d5x][multinozzle][plan]")
{
    SECTION("0.2 mm layers, 0.6 mm limit: groups of three, printed in the top layer") {
        const auto layers  = uniform_layers(11, 0.2);
        const auto combine = plan_infill_combination(layers, 0.6);
        CHECK(combine == orca_combine(layers, 0.6));
        const auto groups = combined_groups(layers, combine);
        REQUIRE(groups.size() == 3); // [1-3], [4-6], [7-9]
        CHECK(groups[0].first == 1);
        CHECK(groups[0].last == 3);
        CHECK_THAT(groups[0].height, WithinAbs(0.6, 1e-9));
        CHECK(groups[2].last == 9);
        CHECK(combine[10] == 1); // the last layer is alone
    }
    SECTION("0.12 mm layers, 0.6 mm limit: groups of five") {
        const auto layers = uniform_layers(21, 0.12);
        const auto groups = combined_groups(layers, plan_infill_combination(layers, 0.6));
        REQUIRE(groups.size() == 4);
        for (const CombinedGroup &g : groups) {
            CHECK(g.last - g.first + 1 == 5);
            CHECK_THAT(g.height, WithinAbs(0.6, 1e-9));
        }
    }
    SECTION("limit below two layers: nothing is combined") {
        const auto layers = uniform_layers(10, 0.2);
        CHECK(combined_groups(layers, plan_infill_combination(layers, 0.3)).empty());
    }
    SECTION("random layer heights and limits (variable layer height)") {
        std::mt19937                           rng(11);
        std::uniform_real_distribution<double> h(0.05, 0.35), lim(0.1, 1.0);
        std::uniform_int_distribution<int>     len(2, 60);
        for (int trial = 0; trial < 500; ++trial) {
            std::vector<PlanLayer> layers(std::size_t(len(rng)));
            for (PlanLayer &l : layers)
                l.height = h(rng);
            layers.front().first_layer = true;
            const double limit   = lim(rng);
            const auto   combine = plan_infill_combination(layers, limit);
            REQUIRE(combine == orca_combine(layers, limit));
            // height rule: every group ends in its top layer, is below the limit (unless a
            // single layer is thicker), never contains the first layer and groups do not overlap
            std::size_t next_free = 1;
            for (const CombinedGroup &g : combined_groups(layers, combine)) {
                CHECK(g.first >= next_free);
                CHECK(g.height <= limit + 1e-4);
                next_free = g.last + 1;
            }
        }
    }
}

TEST_CASE("Assignment check warns about nozzle and layer height mismatches", "[d5x][multinozzle][plan]")
{
    const std::vector<ToolNozzle> n = d5x_nozzles();
    SECTION("0.2 mm lettering nozzle with 0.2 mm layers") {
        const auto issues = check_assignment(region(7, 6, true, 7, 7, 7), n, 0.2, {60., true});
        REQUIRE(issues.size() == 1);
        CHECK(issues[0].kind == AssignmentIssue::Kind::LayerTooThick);
        CHECK(issues[0].tool == 7);
        CHECK_THAT(issues[0].limit, WithinAbs(0.15, 1e-9));
    }
    SECTION("0.12 mm layers fit every tool of the mixed setup") {
        CHECK(check_assignment(region(7, 6, true, 7, 7, 7), n, 0.12, {60., true}).empty());
        CHECK(check_assignment(region(0, 6, true), n, 0.12, {60., true}).empty());
    }
    SECTION("1.0 mm infill without combination") {
        const auto issues = check_assignment(region(0, 6, false), n, 0.12, {60., true});
        REQUIRE(issues.size() == 2);
        CHECK(issues[0].kind == AssignmentIssue::Kind::LayerTooThin);
        CHECK(issues[1].kind == AssignmentIssue::Kind::NoCombination);
    }
    SECTION("combination limit below two layers") {
        const auto issues = check_assignment(region(0, 6, true), n, 0.2, {0.3, false});
        REQUIRE(issues.size() == 1);
        CHECK(issues[0].kind == AssignmentIssue::Kind::CombinedTooThin);
    }
    SECTION("single 0.4 mm nozzle profiles of AP1 give no warning") {
        for (double lh : {0.12, 0.2, 0.28})
            CHECK(check_assignment(region(0, 0, false), n, lh, {100., true}).empty());
    }
}
