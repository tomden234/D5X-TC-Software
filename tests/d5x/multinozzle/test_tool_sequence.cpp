// D5XSlicer (D5X-TC) - AP11 unit tests: tool order with the fewest tool changes, change cost.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include <catch2/catch_test_macros.hpp>
#include <catch2/matchers/catch_matchers_floating_point.hpp>

#include <algorithm>
#include <functional>
#include <limits>
#include <random>
#include <set>

#include "d5x/multinozzle/ToolSequence.hpp"

using namespace Slic3r::D5X::MultiNozzle;
using Catch::Matchers::WithinAbs;

namespace {

// Brute force: try every permutation of every layer (small instances only).
std::size_t brute_force(const LayerTools &sets, int initial)
{
    std::size_t best = std::numeric_limits<std::size_t>::max();
    LayerTools  order(sets.size());
    for (std::size_t i = 0; i < sets.size(); ++i) {
        order[i] = sets[i];
        std::sort(order[i].begin(), order[i].end());
    }
    std::function<void(std::size_t)> rec = [&](std::size_t layer) {
        if (layer == sets.size()) {
            best = std::min(best, count_tool_changes(order, initial));
            return;
        }
        std::sort(order[layer].begin(), order[layer].end());
        do {
            rec(layer + 1);
        } while (std::next_permutation(order[layer].begin(), order[layer].end()));
    };
    rec(0);
    return best;
}

} // namespace

TEST_CASE("Tool changes are counted after the first pick-up", "[d5x][multinozzle][tools]")
{
    CHECK(count_tool_changes({{0}, {0}, {0, 6}, {0}}) == 2);
    CHECK(count_tool_changes({{0}, {0}, {6, 0}, {0}}) == 2);
    CHECK(count_tool_changes({{0, 7}, {0, 7}, {0, 7}}) == 5);
    CHECK(count_tool_changes({{0, 7}, {7, 0}, {0, 7}}) == 3);
    CHECK(count_tool_changes({{3}}, 3) == 0);
    CHECK(count_tool_changes({{3}}, 0) == 1);
    CHECK(count_tool_changes({}) == 0);
}

TEST_CASE("Minimal change sequence for multi-nozzle layer plans", "[d5x][multinozzle][tools]")
{
    SECTION("coarse infill every third layer: two changes per group") {
        const LayerTools sets{{0}, {0}, {0}, {0, 6}, {0}, {0}, {0, 6}, {0}, {0}, {0, 6}};
        const auto       r = minimal_change_sequence(sets);
        CHECK(r.changes == 5); // in 6 out 6 in 6 out 6 in 6 (last layer ends with T6)
        CHECK(count_tool_changes(r.order) == r.changes);
    }
    SECTION("two tools on every layer: the order alternates, one change per layer") {
        const LayerTools sets(10, std::vector<unsigned int>{0, 7});
        const auto       r = minimal_change_sequence(sets);
        CHECK(r.changes == 10);
        CHECK(count_tool_changes(sets) == 19); // always ascending: two changes per layer
        CHECK(r.order[0] == std::vector<unsigned int>{0, 7});
        CHECK(r.order[1] == std::vector<unsigned int>{7, 0});
    }
    SECTION("three tools: lettering, walls and coarse infill") {
        const LayerTools sets{{0}, {0, 7}, {0, 7}, {0, 6, 7}, {0, 7}, {0, 7}, {0, 6, 7}};
        const auto       r = minimal_change_sequence(sets);
        CHECK(r.changes == brute_force(sets, -1));
        CHECK(count_tool_changes(r.order) == r.changes);
    }
    SECTION("empty layers keep the loaded tool") {
        const LayerTools sets{{0}, {}, {0}, {}, {6}};
        CHECK(minimal_change_sequence(sets).changes == 1);
    }
    SECTION("initial tool already loaded") {
        CHECK(minimal_change_sequence({{0, 6}}, 6).order[0] == std::vector<unsigned int>{6, 0});
        CHECK(minimal_change_sequence({{0, 6}}, 6).changes == 1);
        CHECK(minimal_change_sequence({{0, 6}}, 3).changes == 2);
    }
    SECTION("random instances against brute force") {
        std::mt19937                       rng(5);
        std::uniform_int_distribution<int> nlayers(1, 6), ntools(0, 3), tool(0, 4), init(-1, 4);
        for (int trial = 0; trial < 400; ++trial) {
            LayerTools sets(std::size_t(nlayers(rng)));
            for (auto &s : sets) {
                std::set<unsigned int> t;
                for (int k = ntools(rng); k > 0; --k)
                    t.insert(unsigned(tool(rng)));
                s.assign(t.begin(), t.end());
            }
            const int  initial = init(rng);
            const auto r       = minimal_change_sequence(sets, initial);
            REQUIRE(r.changes == brute_force(sets, initial));
            REQUIRE(count_tool_changes(r.order, initial) == r.changes);
            for (std::size_t i = 0; i < sets.size(); ++i) {
                std::vector<unsigned int> a = r.order[i], b = sets[i];
                std::sort(a.begin(), a.end());
                REQUIRE(a == b); // every tool of the layer exactly once
            }
        }
    }
}

TEST_CASE("Tool change cost: time and prime station waste", "[d5x][multinozzle][tools]")
{
    const ChangeEstimate e = estimate_changes(10);
    CHECK(e.changes == 10);
    CHECK_THAT(e.time_s, WithinAbs(140., 1e-9));
    CHECK_THAT(e.purge_mm3, WithinAbs(280., 1e-9));
    CHECK_THAT(e.purge_g, WithinAbs(0.3472, 1e-6));
    ChangeCost c;
    c.seconds_per_change  = 12.5;
    c.purge_mm3_per_change = 10.;
    CHECK_THAT(estimate_changes(4, c).time_s, WithinAbs(50., 1e-9));
    CHECK_THAT(estimate_changes(4, c).purge_mm3, WithinAbs(40., 1e-9));
}
