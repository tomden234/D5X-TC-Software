// D5XSlicer (D5X-TC) - AP11 unit tests: G-code trace and the height rule.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include <catch2/catch_test_macros.hpp>
#include <catch2/matchers/catch_matchers_floating_point.hpp>

#include <sstream>
#include <string>

#include "d5x/multinozzle/GCodeTrace.hpp"

using namespace Slic3r::D5X::MultiNozzle;
using Catch::Matchers::WithinAbs;

namespace {

GCodeTrace trace_of(const std::string &gcode)
{
    std::istringstream in(gcode);
    return parse_gcode(in);
}

// A square wall loop around (0,0)-(10,10) at height z with tool `tool`.
std::string wall(double z, int tool_hint_unused = 0)
{
    (void) tool_hint_unused;
    std::ostringstream o;
    o << "G1 Z" << z << "\nG1 X0 Y0\nG1 X10 Y0 E0.5\nG1 X10 Y10 E0.5\nG1 X0 Y10 E0.5\nG1 X0 Y0 E0.5\n";
    return o.str();
}

// One infill line through the middle of the square.
std::string infill(double z)
{
    std::ostringstream o;
    o << "G1 Z" << z << "\nG1 X1 Y5\nG1 X9 Y5 E1.2\n";
    return o.str();
}

} // namespace

TEST_CASE("G-code trace reads tools, layers, filament and Orca's footer", "[d5x][multinozzle][trace]")
{
    const std::string g =
        "; HEADER\nM83\nPRINT_START TOOL=0\n"
        "; CHANGE_LAYER\n; Z_HEIGHT: 0.2\n; LAYER_HEIGHT: 0.2\n; FEATURE: Outer wall\n; LINE_WIDTH: 0.4\n" + wall(0.2) +
        "; CHANGE_LAYER\n; Z_HEIGHT: 0.4\n" + wall(0.4) +
        "; CHANGE_LAYER\n; Z_HEIGHT: 0.6\n" + wall(0.6) +
        "; D5X-TC tool change T0 -> T6\nT6\n; FEATURE: Sparse infill\n; LAYER_HEIGHT: 0.6\n; LINE_WIDTH: 1.1\n" + infill(0.6) +
        "; CHANGE_LAYER\n; Z_HEIGHT: 0.8\nT0\n; FEATURE: Outer wall\n; LAYER_HEIGHT: 0.2\n; LINE_WIDTH: 0.4\n" + wall(0.8) +
        "; estimated printing time (normal mode) = 1h 2m 3s\n; total filament used [g] = 1.25\n";
    const GCodeTrace t = trace_of(g);
    CHECK(t.tool_changes == 2);
    REQUIRE(t.layer_tools.size() == 4);
    CHECK(t.layer_tools[0] == std::vector<unsigned int>{0});
    CHECK(t.layer_tools[2] == std::vector<unsigned int>{0, 6});
    CHECK(t.layer_tools[3] == std::vector<unsigned int>{0});
    CHECK_THAT(t.layer_z[2], WithinAbs(0.6, 1e-9));
    CHECK_THAT(t.filament_mm.at(0), WithinAbs(8.0, 1e-9));
    CHECK_THAT(t.filament_mm.at(6), WithinAbs(1.2, 1e-9));
    const Extrusion &inf = t.extrusions[12];
    CHECK(inf.tool == 6);
    CHECK(inf.role == "Sparse infill");
    CHECK_THAT(inf.height, WithinAbs(0.6, 1e-9));
    CHECK_THAT(inf.width, WithinAbs(1.1, 1e-9));
    CHECK_THAT(t.estimated_time_s(), WithinAbs(3723., 1e-9));
    CHECK_THAT(t.filament_weight_g(), WithinAbs(1.25, 1e-9));
}

TEST_CASE("Absolute E and G92 resets", "[d5x][multinozzle][trace]")
{
    const GCodeTrace t = trace_of("M82\nT1\nG92 E0\nG1 Z0.2\nG1 X0 Y0\nG1 X10 Y0 E1\nG1 X10 Y10 E2.5\nG1 E2.0\nG92 E0\nG1 X0 Y10 E0.5\n");
    CHECK(t.tool_changes == 0); // the first T is the pick-up
    REQUIRE(t.extrusions.size() == 3);
    CHECK_THAT(t.filament_mm.at(1), WithinAbs(3.0, 1e-9));
}

TEST_CASE("Orca time strings", "[d5x][multinozzle][trace]")
{
    CHECK_THAT(parse_orca_time("1d 2h 3m 4s"), WithinAbs(93784., 1e-9));
    CHECK_THAT(parse_orca_time("45s"), WithinAbs(45., 1e-9));
    CHECK(parse_orca_time("soon") < 0.);
}

TEST_CASE("Height rule: combined infill in the top layer of its group is allowed", "[d5x][multinozzle][height]")
{
    // D5X order: walls of three layers with T0, then the 0.6 mm infill with T6 at the top layer
    const std::string g = "M83\nT0\n" + wall(0.2) + wall(0.4) + wall(0.6) + "T6\n" + infill(0.6) + "T0\n" + wall(0.8);
    HeightRuleParams p;
    p.tip_radius_mm = {{0, assumed_tip_radius(0.4)}, {6, assumed_tip_radius(1.0)}};
    CHECK(check_height_rule(trace_of(g).extrusions, p).empty());
}

TEST_CASE("Height rule: a large nozzle below fresh walls is a collision", "[d5x][multinozzle][height]")
{
    // wrong order: the walls of three layers first, then the infill at the BOTTOM of the group
    const std::string g = "M83\nT0\n" + wall(0.2) + wall(0.4) + wall(0.6) + "T6\n" + infill(0.2);
    HeightRuleParams p;
    p.tip_radius_mm = {{0, assumed_tip_radius(0.4)}, {6, assumed_tip_radius(1.0)}};
    const auto v = check_height_rule(trace_of(g).extrusions, p);
    REQUIRE(v.size() == 1);
    CHECK(v[0].tool == 6);
    CHECK_THAT(v[0].z, WithinAbs(0.2, 1e-9));
    CHECK_THAT(v[0].obstacle_top, WithinAbs(0.6, 1e-6));
    // with a tip that does not reach the walls (infill line 4 mm away from the walls) it is fine
    HeightRuleParams narrow = p;
    narrow.tip_radius_mm[6] = 1.0;
    const std::string g2    = "M83\nT0\n" + wall(0.2) + wall(0.4) + wall(0.6) + "T6\nG1 Z0.2\nG1 X4 Y4\nG1 X6 Y6 E0.5\n";
    CHECK(check_height_rule(trace_of(g2).extrusions, narrow).empty());
}

TEST_CASE("Tip radius assumption", "[d5x][multinozzle][height]")
{
    CHECK_THAT(assumed_tip_radius(0.2), WithinAbs(0.5, 1e-12));
    CHECK_THAT(assumed_tip_radius(0.4), WithinAbs(0.5, 1e-12));
    CHECK_THAT(assumed_tip_radius(1.0), WithinAbs(1.25, 1e-12));
}
