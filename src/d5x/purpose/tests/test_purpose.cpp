// D5XSlicer (DTC) - tests of 1.3/1.4/1.5 (purpose, support interface, tool events). No Catch2 needed.
// License: AGPL-3.0, see LICENSE.txt.
#include "d5x/purpose/Purpose.hpp"
#include "d5x/purpose/ToolEvents.hpp"

#include <cmath>
#include <cstdio>
#include <string>

using namespace Slic3r::D5X::Purpose;

static int g_fail = 0, g_ok = 0;
#define CHECK(c)                                                                                                                                     \
    do {                                                                                                                                             \
        if (c)                                                                                                                                       \
            ++g_ok;                                                                                                                                  \
        else {                                                                                                                                       \
            ++g_fail;                                                                                                                                \
            std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #c);                                                                                \
        }                                                                                                                                            \
    } while (0)

static void test_default_heads()
{
    auto h = default_heads(); // A3
    CHECK(h.size() == 10);
    CHECK(h[0].nozzle == 0.25 && h[9].nozzle == 1.0);
    int half = 0;
    for (auto &x : h)
        half += x.nozzle == 0.5;
    CHECK(half == 6);
}

static void test_propose_threshold_and_nearest()
{
    auto h = default_heads();
    std::vector<Need> n = {{Kind::OuterWall, 0.5, "PLA", "", 1.0},
                           {Kind::Infill, 1.0, "PLA", "", 1.0},
                           {Kind::SmallDetail, 0.25, "PLA", "", 0.92},
                           {Kind::SmallDetail, 0.25, "PLA", "", 0.79}, // A5: below 80 % -> neutral
                           {Kind::InnerWall, 0.4, "PLA", "", 1.0}};    // A6: 0.4 not fitted -> nearest 0.5 + warning
    auto a = propose(h, n);
    CHECK(a[0].tool >= 1 && a[0].tool <= 6 && a[0].state == State::Proposed && a[0].exact);
    CHECK(a[1].tool == 9);
    CHECK(a[2].tool == 0);
    CHECK(a[3].tool == -1 && a[3].state == State::Neutral);
    CHECK(a[4].tool >= 1 && a[4].tool <= 6 && !a[4].exact && a[4].warning.find("0.40") != std::string::npos);
    // nozzle 0.75: between 0.5 and 1.0, equally far -> walls take the bigger one, details the smaller one
    CHECK(nearest_head(h, 0.75) == 9);
    CHECK(nearest_head(h, 0.75, {}, {}, true).value() >= 1);
    // removed nozzle is never proposed
    h[0].fitted = false;
    CHECK(nearest_head(h, 0.25).value() != 0);
}

static void test_click_and_options()
{
    auto h = default_heads();
    h[3].material = "PETG";
    auto a = propose(h, {{Kind::OuterWall, 0.5, "PLA", "", 1.0}, {Kind::SupportInterface, 0.5, "PETG", "", 1.0}, {Kind::Support, 0.5, "", "", 0.5}});
    CHECK(a[1].tool == 3);
    CHECK(apply_click(a, Kind::OuterWall, h));            // confirm
    CHECK(a[0].state == State::Confirmed);
    CHECK(apply_click(a, Kind::OuterWall, h, 7));         // T7 -> filament 6
    CHECK(a[0].tool == 7 && a[0].state == State::Changed);
    CHECK(!apply_click(a, Kind::OuterWall, h, 12));       // no such head
    CHECK(!apply_click(a, Kind::OuterWall, h, 4));
    CHECK(!apply_click(a, Kind::OuterWall, h, 5));
    CHECK(a[0].tool == 7);
    auto o = to_options(a);
    CHECK(o.size() == 2); // support was neutral (50 %)
    CHECK(o[0].first == "outer_wall_filament_id" && o[0].second == "6");
    CHECK(o[1].first == "support_interface_filament" && o[1].second == "4");
}

static void test_change_rule()
{
    CHECK(!change_in_layer(5.0, false));   // A4: 5 s saved < 13 s change
    CHECK(change_in_layer(40.0, false));
    CHECK(change_in_layer(0.0, true));     // colour/material demands it
}

static void test_interface_pairs()
{
    CHECK(default_interface_material("PLA") == "PETG"); // B1
    CHECK(default_interface_material("PETG-HF") == "PLA");
    CHECK(pair_rule("PLA", "PETG").verdict == Pair::Good);
    CHECK(pair_rule("PETG", "PETG").verdict == Pair::Bad);   // B2 warning appears
    CHECK(pair_rule("PLA Basic", "PLA+").verdict == Pair::Warn);
    CHECK(pair_rule("ABS", "TPU").verdict == Pair::Bad);
    CHECK(pair_rule("PLA", "PVA").verdict == Pair::Warn);   // B4 later
    CHECK(pair_rule("XYZ", "QQQ").verdict == Pair::Unknown);
}

static void test_bundling()
{
    // B3: support T4 + interface T6 stay together, the layer starts with the tool on the head
    auto o = layer_order({6, 1, 4, 2}, 1, 4, 6);
    CHECK((o == std::vector<int>{1, 2, 4, 6}));
    o = layer_order({6, 1, 4, 2}, 6, 4, 6);
    CHECK(o.front() == 6 && o[1] == 4);
    // across layers: bundled order needs fewer changes than a naive one
    std::vector<std::vector<int>> naive = {{4, 1, 6}, {4, 1, 6}, {4, 1, 6}}, bundled;
    int head = 1;
    for (auto &l : naive) {
        bundled.push_back(layer_order(l, head, 4, 6));
        head = bundled.back().back();
    }
    CHECK(changes_in(bundled, 1) < changes_in(naive, 1));
}

static const char *GCODE = R"(; generated by OrcaSlicer (D5X)
; estimated printing time (normal mode) = 1h 0m 0s
M73 P0 R60
G90
M83
PRINT_START BED=60 EXTRUDER=220 TOOL=0 TOOLS=0,3
;LAYER_CHANGE
G1 X10 Y10 Z0.2
G1 X20 Y10 E1
M73 P10 R54
T3
D5X_PRIME_STATION TOOL=3 MM3=10
G1 X20 Y20 E1
;LAYER_CHANGE
G1 Z0.4
M600
T0
T3
T0
T3
T0
T3
T0
T3
T0
NOZZLE_XY_CHECK T=cur
M73 P90 R6
PRINT_END
)";

static void test_events()
{
    auto ev = parse_events(GCODE);
    auto s  = summarize(ev, print_time_s(GCODE));
    CHECK(std::abs(s.print_s - 3600.0) < 1e-6);
    CHECK(s.count[int(EventKind::ToolChange)] == 10);
    CHECK(s.count[int(EventKind::SelfTest)] == 1);
    CHECK(s.count[int(EventKind::Calibration)] == 1);
    CHECK(s.count[int(EventKind::FilamentLoad)] == 2);   // T0 and T3 fed at the start
    CHECK(s.count[int(EventKind::FilamentUnload)] == 1);
    CHECK(s.count[int(EventKind::WipePurge)] == 1);
    CHECK(s.count[int(EventKind::PausePark)] == 1);
    // XY: 2 at the start (predicted), 1 after the 10th change (predicted), 1 written in the file
    CHECK(s.count[int(EventKind::NozzleXY)] == 4);
    bool all_kinds = true; // C2: every kind appears
    for (int k = 0; k < int(EventKind::Count); ++k)
        all_kinds = all_kinds && s.count[k] > 0;
    CHECK(all_kinds);
    // time and position of the first change
    const ToolEvent *first = nullptr;
    for (auto &e : ev)
        if (e.kind == EventKind::ToolChange) { first = &e; break; }
    CHECK(first && first->from == 0 && first->to == 3 && first->layer == 1 && std::abs(first->t_s - 360.0) < 1e-6 && first->x == 20.0);
    CHECK(std::abs(s.seconds[int(EventKind::ToolChange)] - 130.0) < 1e-6);
    const std::string j = to_json(ev, s);
    CHECK(j.find("\"kind\":\"tool_change\"") != std::string::npos && j.find("Werkzeugwechsel") != std::string::npos);
}

int main()
{
    test_default_heads();
    test_propose_threshold_and_nearest();
    test_click_and_options();
    test_change_rule();
    test_interface_pairs();
    test_bundling();
    test_events();
    std::printf("d5x_purpose: %d ok, %d failed\n", g_ok, g_fail);
    return g_fail ? 1 : 0;
}
