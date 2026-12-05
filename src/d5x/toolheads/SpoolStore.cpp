// D5XSlicer (D5X-TC) - toolheads tab: spool weights, see SpoolStore.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "SpoolStore.hpp"

#include <nlohmann/json.hpp>

#include <algorithm>
#include <cmath>
#include <utility>

namespace Slic3r { namespace D5X { namespace Toolheads {

namespace {
bool valid_tool(int tool) { return tool >= 0 && tool < SpoolStore::MAX_TOOLS; }
} // namespace

Spool SpoolStore::spool(int tool) const
{
    const auto it = m_spools.find(tool);
    return it == m_spools.end() ? Spool() : it->second;
}

void SpoolStore::set(int tool, double remaining_g, double capacity_g)
{
    if (!valid_tool(tool))
        return;
    Spool s;
    s.capacity_g  = std::isfinite(capacity_g) && capacity_g > 0. ? std::min(capacity_g, 100000.) : 1000.;
    s.remaining_g = std::isfinite(remaining_g) && remaining_g >= 0. ? std::min(remaining_g, 100000.) : -1.;
    m_spools[tool] = s;
}

bool SpoolStore::book(const std::map<int, double> &used_g, const std::string &label)
{
    Booking b;
    b.label = label;
    for (const auto &[tool, grams] : used_g) {
        const auto it = m_spools.find(tool);
        if (it == m_spools.end() || !it->second.known() || !(grams > 0.) || !std::isfinite(grams))
            continue;
        const double taken = std::min(grams, it->second.remaining_g);
        it->second.remaining_g -= taken;
        b.grams[tool] = taken;
    }
    if (b.grams.empty())
        return false;
    m_history.push_back(std::move(b));
    if (m_history.size() > HISTORY_SIZE)
        m_history.erase(m_history.begin());
    return true;
}

bool SpoolStore::undo_last()
{
    if (m_history.empty())
        return false;
    for (const auto &[tool, grams] : m_history.back().grams) {
        const auto it = m_spools.find(tool);
        if (it != m_spools.end() && it->second.known())
            it->second.remaining_g += grams;
    }
    m_history.pop_back();
    return true;
}

void SpoolStore::swap_tools(int a, int b)
{
    if (!valid_tool(a) || !valid_tool(b) || a == b)
        return;
    const Spool sa = spool(a), sb = spool(b);
    m_spools[a] = sb;
    m_spools[b] = sa;
    for (Booking &booking : m_history) {
        std::map<int, double> grams;
        for (const auto &[tool, g] : booking.grams)
            grams[tool == a ? b : tool == b ? a : tool] = g;
        booking.grams = std::move(grams);
    }
}

std::string SpoolStore::to_json() const
{
    nlohmann::json j;
    j["version"] = 1;
    j["spools"]  = nlohmann::json::array();
    for (const auto &[tool, s] : m_spools)
        j["spools"].push_back({{"tool", tool}, {"remaining_g", s.remaining_g}, {"capacity_g", s.capacity_g}});
    j["history"] = nlohmann::json::array();
    for (const Booking &b : m_history) {
        nlohmann::json grams = nlohmann::json::array();
        for (const auto &[tool, g] : b.grams)
            grams.push_back({{"tool", tool}, {"g", g}});
        j["history"].push_back({{"label", b.label}, {"grams", grams}});
    }
    return j.dump(2);
}

bool SpoolStore::from_json(const std::string &text)
{
    try {
        const nlohmann::json j = nlohmann::json::parse(text);
        if (!j.is_object() || j.value("version", 0) != 1)
            return false;
        SpoolStore read;
        for (const auto &s : j.at("spools"))
            read.set(s.at("tool").get<int>(), s.at("remaining_g").get<double>(), s.at("capacity_g").get<double>());
        for (const auto &h : j.at("history")) {
            Booking b;
            b.label = h.at("label").get<std::string>();
            for (const auto &g : h.at("grams"))
                if (const int tool = g.at("tool").get<int>(); valid_tool(tool))
                    b.grams[tool] = g.at("g").get<double>();
            read.m_history.push_back(std::move(b));
        }
        *this = std::move(read);
        return true;
    } catch (const nlohmann::json::exception &) {
        return false;
    }
}

RotationEstimate estimate_from_rotation(double feed_mm, double angle_deg, double core_diameter_mm, double full_diameter_mm,
                                        double full_g, double angle_error_deg)
{
    RotationEstimate e;
    const double core = core_diameter_mm / 2., full = full_diameter_mm / 2.;
    if (!(feed_mm > 0.) || !(angle_deg > 0.) || !(core > 0.) || !(full > core) || !(full_g > 0.))
        return e;
    const double angle = angle_deg * 3.14159265358979323846 / 180.;
    const double r     = feed_mm / angle;
    const double area  = full * full - core * core;
    e.valid            = true;
    e.radius_mm        = r;
    e.remaining_g      = full_g * std::min(1., std::max(0., (r * r - core * core) / area));
    // dm/dr = full_g * 2r / area, dr / r = d(angle) / angle
    e.uncertainty_g    = full_g * 2. * r * r / area * (std::max(0., angle_error_deg) / angle_deg);
    return e;
}

}}} // namespace Slic3r::D5X::Toolheads
