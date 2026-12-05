// D5XSlicer (D5X-TC) - speed modes, see SpeedModes.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "SpeedModes.hpp"

#include <nlohmann/json.hpp>

#include <algorithm>
#include <cmath>

namespace Slic3r { namespace D5X { namespace speed {

Factors factors(Mode mode)
{
    switch (mode) {
    case Mode::silent: return {0.6, 0.5};
    case Mode::sport: return {1.25, 1.2};
    case Mode::turbo: return {1.5, 1.4};
    case Mode::standard: break;
    }
    return {1.0, 1.0};
}

const std::vector<Key> &keys()
{
    static const std::vector<Key> k = {
        {"outer_wall_speed", Kind::outer_wall_speed},
        {"inner_wall_speed", Kind::speed},
        {"small_perimeter_speed", Kind::speed},
        {"sparse_infill_speed", Kind::speed},
        {"internal_solid_infill_speed", Kind::speed},
        {"top_surface_speed", Kind::top_surface_speed},
        {"gap_infill_speed", Kind::speed},
        {"support_speed", Kind::speed},
        {"support_interface_speed", Kind::speed},
        {"travel_speed", Kind::travel_speed},
        {"default_acceleration", Kind::accel},
        {"outer_wall_acceleration", Kind::accel},
        {"inner_wall_acceleration", Kind::accel},
        {"sparse_infill_acceleration", Kind::accel},
        {"internal_solid_infill_acceleration", Kind::accel},
        {"top_surface_acceleration", Kind::accel},
        {"travel_acceleration", Kind::travel_accel},
    };
    return k;
}

namespace {

// the stricter of two limits, 0 = none
double stricter(double a, double b)
{
    if (a <= 0)
        return b > 0 ? b : 0;
    return b > 0 ? std::min(a, b) : a;
}

double number(const nlohmann::json &j, const char *section, const char *key)
{
    const auto s = j.find(section);
    if (s == j.end() || !s->is_object())
        return 0;
    const auto v = s->find(key);
    return v != s->end() && v->is_number() ? v->get<double>() : 0;
}

} // namespace

Limits limits_from_machine_json(const std::string &json_text)
{
    Limits limits;
    const nlohmann::json j = nlohmann::json::parse(json_text, nullptr, false);
    if (j.is_discarded() || !j.is_object())
        return limits;
    const auto dynamics = j.find("dynamics");
    if (dynamics != j.end() && dynamics->is_object()) {
        const double velocity   = number(*dynamics, "planner", "max_velocity");
        const double accel      = number(*dynamics, "planner", "max_accel");
        limits.max_speed        = velocity;
        limits.max_travel_speed = velocity;
        limits.max_accel        = accel;
        limits.max_travel_accel = accel;
    }
    limits.max_outer_wall_speed = number(j, "printing", "outer_wall_speed_max");
    limits.max_top_speed        = number(j, "printing", "top_surface_speed_max");
    // the travel acceleration of the description is a motor limit found with the digital twin
    limits.max_travel_accel     = stricter(limits.max_travel_accel, number(j, "printing", "travel_acceleration"));
    return limits;
}

Limits restrict_limits(Limits limits, const MachineLimits &machine)
{
    const double speed      = stricter(machine.speed_x, machine.speed_y);
    limits.max_speed        = stricter(limits.max_speed, speed);
    limits.max_travel_speed = stricter(limits.max_travel_speed, speed);
    limits.max_accel        = stricter(limits.max_accel, machine.accel_extruding);
    limits.max_travel_accel = stricter(limits.max_travel_accel, machine.accel_travel);
    return limits;
}

double scale(double saved, Kind kind, Mode mode, const Limits &limits)
{
    if (mode == Mode::standard || !std::isfinite(saved) || saved <= 0)
        return saved;
    const bool   is_accel = kind == Kind::accel || kind == Kind::travel_accel;
    const double factor   = is_accel ? factors(mode).accel : factors(mode).speed;
    double       cap      = 0;
    switch (kind) {
    case Kind::speed: cap = limits.max_speed; break;
    case Kind::outer_wall_speed: cap = stricter(limits.max_speed, limits.max_outer_wall_speed); break;
    case Kind::top_surface_speed: cap = stricter(limits.max_speed, limits.max_top_speed); break;
    case Kind::travel_speed: cap = limits.max_travel_speed; break;
    case Kind::accel: cap = limits.max_accel; break;
    case Kind::travel_accel: cap = limits.max_travel_accel; break;
    }
    double value = std::max(1.0, std::round(saved * factor));
    if (cap > 0 && value > cap)
        value = factor > 1.0 ? std::max(cap, saved) : cap;
    return value;
}

}}} // namespace Slic3r::D5X::speed
