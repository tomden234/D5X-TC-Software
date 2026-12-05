// D5XSlicer (D5X-TC) - tests of the time estimate of the speed modes.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include <catch2/catch_all.hpp>

#include "d5x/speed/TimeEstimate.hpp"

using namespace Slic3r::D5X::speed;
using Catch::Approx;

namespace {

RoleSettings settings()
{
    RoleSettings s;
    for (int r = 0; r < ROLE_COUNT; ++r) {
        s.speed[r] = {60, 100, 125, 150};
        s.accel[r] = {5000, 10000, 12000, 14000};
    }
    return s;
}

// 1000 mm at 100 mm/s, 10 s cruise plus 0.01 s for accelerating and braking
MoveSample wall(unsigned layer = 1)
{
    MoveSample m;
    m.role       = Role::inner_wall;
    m.layer      = layer;
    m.time       = 10.01;
    m.length     = 1000;
    m.speed      = 100;
    m.accel      = 10000;
    m.mm3_per_mm = 0.1;
    return m;
}

Estimate one(const MoveSample &m, double total = 100)
{
    Estimator e(settings(), Mode::standard);
    e.add(m);
    return e.finish(total);
}

constexpr int SILENT = 0, STANDARD = 1, SPORT = 2, TURBO = 3;

} // namespace

TEST_CASE("The sliced mode keeps the slicer's time, other modes scale the moves", "[d5x_speed]")
{
    const Estimate e = one(wall());
    CHECK(e.seconds[STANDARD] == 100.0);
    CHECK(e.seconds[TURBO] == Approx(100 - 10.01 + 1000.0 / 150 + 0.01 * 1.5 / 1.4));
    CHECK(e.seconds[SILENT] == Approx(100 - 10.01 + 1000.0 / 60 + 0.01 * 0.6 / 0.5));
    CHECK(e.flow_limited[TURBO] == 0.0);
}

TEST_CASE("The volumetric flow caps the faster modes", "[d5x_speed]")
{
    MoveSample m     = wall();
    m.max_volumetric = 10; // exactly 100 mm/s
    const Estimate e = one(m);
    CHECK(e.seconds[SPORT] == Approx(100.0).margin(0.01)); // only the acceleration part shrinks
    CHECK(e.seconds[TURBO] == Approx(100.0).margin(0.01));
    CHECK(e.seconds[SILENT] > 100.0);
    CHECK(e.flow_limited[SPORT] == Approx(1.0));
    CHECK(e.max_volumetric == Approx(10.0));
    CHECK(flow_hint(e.flow_limited) == FlowHint::faster_little);
}

TEST_CASE("First layer, fixed moves and moves slowed by cooling do not get faster", "[d5x_speed]")
{
    CHECK(one(wall(0)).seconds[TURBO] == 100.0);
    MoveSample fixed = wall();
    fixed.role       = Role::fixed;
    CHECK(one(fixed).seconds[TURBO] == 100.0);
    MoveSample slowed = wall();
    slowed.speed      = 40;
    slowed.time       = 25;
    CHECK(one(slowed).seconds[TURBO] == Approx(100.0).margin(0.01));
}

TEST_CASE("A faster layer is not shorter than the minimum layer time", "[d5x_speed]")
{
    MoveSample m     = wall();
    m.min_layer_time = 8;
    CHECK(one(m).seconds[TURBO] == Approx(100 - 10.01 + 8));
    m.min_layer_time = 20; // already below: cooling keeps it as it is
    CHECK(one(m).seconds[TURBO] == Approx(100.0));
}

TEST_CASE("Flow hint from the settings, line area and durations", "[d5x_speed]")
{
    const double area = line_area(0.45, 0.2);
    CHECK(area == Approx(0.0814).margin(0.001));
    CHECK(flow_hint(settings(), area, area, 0) == FlowHint::none);
    CHECK(flow_hint(settings(), area, area, 7) == FlowHint::faster_little);
    CHECK(flow_hint(settings(), area, area, 9.5) == FlowHint::turbo_little);
    CHECK(flow_hint(settings(), area, area, 30) == FlowHint::none);
    CHECK(format_duration(20) == "<1 min");
    CHECK(format_duration(45 * 60) == "45 min");
    CHECK(format_duration(3 * 3600 + 5 * 60) == "3 h 05 min");
    CHECK(format_duration(52 * 3600) == "2 d 4 h");
}
