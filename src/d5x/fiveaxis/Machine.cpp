// D5XSlicer (D5X-TC) - 5-axis module: machine limits used by the slicer-side pre-checks.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "Machine.hpp"
#include "Geometry.hpp"

#include <nlohmann/json.hpp>

#include <algorithm>
#include <cmath>
#include <fstream>

namespace Slic3r {
namespace D5X {
namespace FiveAxis {

double MachineLimits::head_tilt_limit(double r) const
{
    for (size_t i = 0; i < head_tilt.size(); ++i) {
        bool inside = (i == 0) ? (r < head_tilt[i].r_max) : (r <= head_tilt[i].r_max);
        if (inside)
            return head_tilt[i].tilt;
    }
    return 0.0;
}

double MachineLimits::plate_relative_tilt_limit(double h) const
{
    if (h >= plate_full_height)
        return 1e9;
    double t = std::clamp(h / plate_full_height, 0.0, 1.0);
    return plate_tilt_at_zero + t * (plate_full_tilt - plate_tilt_at_zero);
}

double MachineLimits::world_radius_estimate(double r_bed, double h, double bed_tilt_deg) const
{
    double t = std::clamp(bed_tilt_deg, 0.0, 90.0);
    double shift = bed_tilt_max > 0.0 ? bed_centre_shift_at_max * std::min(1.0, t / bed_tilt_max) : 0.0;
    return r_bed + std::max(0.0, h) * std::sin(deg2rad(t)) + shift;
}

bool MachineLimits::load_i1(const std::string &path, MachineLimits &out, std::string &error)
{
    std::ifstream in(path);
    if (!in) {
        error = "cannot open " + path;
        return false;
    }
    nlohmann::json j;
    try {
        in >> j;
    } catch (const std::exception &e) {
        error = std::string("I1 parse error: ") + e.what();
        return false;
    }
    MachineLimits m = out;
    try {
        m.machine           = j.value("machine", m.machine);
        m.cad_revision      = j.value("cad_revision", m.cad_revision);
        m.i1_schema_version = j.value("schema_version", m.i1_schema_version);
        if (j.contains("build_volume")) {
            m.build_diameter = j["build_volume"].value("diameter", m.build_diameter);
            m.build_height   = j["build_volume"].value("height", m.build_height);
        }
        if (j.contains("bed")) {
            m.bed_tilt_max = j["bed"].value("tilt_max", m.bed_tilt_max);
            if (j["bed"].value("kinematics", std::string()) == "fixed")
                m.bed_tilt_max = 0.0;
        }
        if (j.contains("hexapod") && j["hexapod"].contains("target_head_tilt")) {
            std::vector<HeadTiltBand> bands;
            for (const auto &b : j["hexapod"]["target_head_tilt"])
                bands.push_back({b.at("r_max").get<double>(), b.at("tilt").get<double>()});
            if (!bands.empty())
                m.head_tilt = bands;
        }
        if (j.contains("hexapod") && !j["hexapod"].value("head_tilt_enabled", true)) {
            m.head_tilt_enabled = false;
            m.head_tilt         = {{1e9, 0.0}};
        }
        if (j.contains("geometry"))
            m.clearance_min = j["geometry"].value("clearance_min", m.clearance_min);
    } catch (const std::exception &e) {
        error = std::string("I1 field error: ") + e.what();
        return false;
    }
    m.loaded_from_i1 = true;
    m.source         = path;
    out              = m;
    return true;
}

} // namespace FiveAxis
} // namespace D5X
} // namespace Slic3r
