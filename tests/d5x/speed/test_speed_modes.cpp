// D5XSlicer (D5X-TC) - tests of the speed modes.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include <catch2/catch_all.hpp>

#include "d5x/speed/SpeedModes.hpp"

#include <cmath>
#include <fstream>
#include <limits>
#include <set>
#include <sstream>
#include <string>

using namespace Slic3r::D5X::speed;

namespace {

Limits test_limits()
{
    Limits l;
    l.max_speed            = 1000;
    l.max_travel_speed     = 1000;
    l.max_outer_wall_speed = 300;
    l.max_top_speed        = 250;
    l.max_accel            = 12000;
    l.max_travel_accel     = 10000;
    return l;
}

} // namespace

TEST_CASE("Standard returns the saved value, even above a limit", "[d5x_speed]")
{
    const Limits l = test_limits();
    CHECK(scale(450.0, Kind::speed, Mode::standard, l) == 450.0);
    CHECK(scale(5000.0, Kind::speed, Mode::standard, l) == 5000.0);
    CHECK(scale(33.3, Kind::speed, Mode::standard, l) == 33.3);
}

TEST_CASE("Speeds and accelerations scale with their own factor", "[d5x_speed]")
{
    const Limits l = test_limits();
    CHECK(scale(200.0, Kind::speed, Mode::silent, l) == 120.0);
    CHECK(scale(200.0, Kind::speed, Mode::sport, l) == 250.0);
    CHECK(scale(200.0, Kind::speed, Mode::turbo, l) == 300.0);
    CHECK(scale(6000.0, Kind::accel, Mode::silent, l) == 3000.0);
    CHECK(scale(6000.0, Kind::accel, Mode::turbo, l) == 8400.0);
}

TEST_CASE("Faster modes stop at the limit of the setting", "[d5x_speed]")
{
    const Limits l = test_limits();
    CHECK(scale(300.0, Kind::outer_wall_speed, Mode::turbo, l) == 300.0);
    CHECK(scale(220.0, Kind::outer_wall_speed, Mode::turbo, l) == 300.0);
    CHECK(scale(250.0, Kind::top_surface_speed, Mode::sport, l) == 250.0);
    CHECK(scale(1000.0, Kind::travel_speed, Mode::turbo, l) == 1000.0);
    CHECK(scale(9000.0, Kind::accel, Mode::turbo, l) == 12000.0);
    CHECK(scale(10000.0, Kind::travel_accel, Mode::turbo, l) == 10000.0);
}

TEST_CASE("A saved value above the limit is not lowered by a faster mode, and clamped by a slower one", "[d5x_speed]")
{
    const Limits l = test_limits();
    CHECK(scale(520.0, Kind::outer_wall_speed, Mode::sport, l) == 520.0);
    CHECK(scale(900.0, Kind::outer_wall_speed, Mode::silent, l) == 300.0);
    CHECK(scale(400.0, Kind::outer_wall_speed, Mode::silent, l) == 240.0);
}

TEST_CASE("Unset values stay unset, tiny values stay positive", "[d5x_speed]")
{
    const Limits l = test_limits();
    CHECK(scale(0.0, Kind::accel, Mode::turbo, l) == 0.0);
    CHECK(std::isnan(scale(std::numeric_limits<double>::quiet_NaN(), Kind::speed, Mode::turbo, l)));
    CHECK(scale(1.0, Kind::speed, Mode::silent, l) == 1.0);
    CHECK(scale(200.0, Kind::speed, Mode::turbo, Limits{}) == 300.0);
}

TEST_CASE("The limits of the machine description and of the printer preset are combined", "[d5x_speed]")
{
    const Limits j = limits_from_machine_json(R"({"printing":{"outer_wall_speed_max":300,"top_surface_speed_max":250,
        "travel_acceleration":10000},"dynamics":{"planner":{"max_velocity":1000,"max_accel":12000}}})");
    CHECK(j.max_speed == 1000.0);
    CHECK(j.max_outer_wall_speed == 300.0);
    CHECK(j.max_top_speed == 250.0);
    CHECK(j.max_accel == 12000.0);
    CHECK(j.max_travel_accel == 10000.0);

    MachineLimits m;
    m.speed_x         = 800;
    m.speed_y         = 900;
    m.accel_extruding = 20000;
    m.accel_travel    = 8000;
    const Limits r = restrict_limits(j, m);
    CHECK(r.max_speed == 800.0);
    CHECK(r.max_travel_speed == 800.0);
    CHECK(r.max_accel == 12000.0);
    CHECK(r.max_travel_accel == 8000.0);

    CHECK(limits_from_machine_json("not json").max_speed == 0.0);
    CHECK(restrict_limits(Limits{}, m).max_accel == 20000.0);
}

TEST_CASE("The installed machine description has all limits", "[d5x_speed]")
{
    std::ifstream in(D5X_I1_PATH);
    REQUIRE(in.good());
    std::stringstream text;
    text << in.rdbuf();
    const Limits l = limits_from_machine_json(text.str());
    CHECK(l.max_speed > 0);
    CHECK(l.max_outer_wall_speed > 0);
    CHECK(l.max_top_speed > 0);
    CHECK(l.max_accel > 0);
    CHECK(l.max_travel_accel > 0);
}

TEST_CASE("Every setting is listed once; first layer, bridge and overhang are left alone", "[d5x_speed]")
{
    std::set<std::string> names;
    for (const Key &k : keys()) {
        CHECK(names.insert(k.name).second);
        const std::string n = k.name;
        CHECK(n.find("initial_layer") == std::string::npos);
        CHECK(n.find("bridge") == std::string::npos);
        CHECK(n.find("overhang") == std::string::npos);
    }
}
