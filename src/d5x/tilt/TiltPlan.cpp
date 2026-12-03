// D5XSlicer (D5X-TC) - tilt plan read from the analysis report (interface I5, STUB until AP7 delivers it).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "d5x/tilt/TiltPlan.hpp"

#include <algorithm>
#include <cmath>
#include <fstream>
#include <sstream>
#include <stdexcept>

#include <nlohmann/json.hpp>

namespace Slic3r {
namespace D5X {

static Vec3 direction_from_json(const nlohmann::json &r)
{
    if (r.contains("build_direction")) {
        const auto &d = r.at("build_direction");
        return Vec3(d.at(0).get<double>(), d.at(1).get<double>(), d.at(2).get<double>());
    }
    // alternative: tilt/azimuth of the build direction in the bed frame
    const double tilt = r.value("tilt_deg", 0.0), az = r.value("azimuth_deg", 0.0);
    return rot_tilt(az, tilt) * Vec3::UnitZ();
}

// AP7 analysis report, draft 0.1.0 (one object per report)
static TiltPlan from_ap7(const nlohmann::json &j)
{
    TiltPlan p;
    p.schema  = j.value("schema", std::string());
    p.version = j.value("schema_version", std::string());
    p.format  = "ap7-0.1";
    if (j.contains("settings")) {
        const auto &s      = j.at("settings");
        p.tilt_enabled     = s.value("tilt_enabled", true);
        p.supports_enabled = s.value("supports_enabled", true);
        p.overhang_limit   = s.value("overhang_threshold_deg", 45.0);
        p.quality_vs_time  = s.value("quality", 0.5);
    }
    TiltObjectPlan op;
    op.id = 0;
    if (j.contains("object")) {
        const auto &o = j.at("object");
        op.name       = o.value("name", std::string());
        if (o.contains("bbox_bed"))
            for (const char *k : {"min", "max"})
                for (const auto &v : o.at("bbox_bed").at(k))
                    op.bbox_bed.push_back(v.get<double>());
    }
    std::string red;
    const auto &segs = j.at("tilt_plan").at("segments");
    for (const auto &sg : segs) {
        TiltRegionPlan rp;
        rp.id                   = sg.value("id", int(op.regions.size()));
        const auto &bd          = sg.at("build_direction").at("vector");
        rp.build_direction      = Vec3(bd[0].get<double>(), bd[1].get<double>(), bd[2].get<double>()).normalized();
        rp.start_z              = sg.value("z_from_mm", 0.0);
        rp.supports_needed      = sg.value("supports_needed", false);
        if (sg.contains("verdict")) {
            const auto &v = sg.at("verdict");
            rp.level      = v.value("level", std::string());
            rp.verdict    = rp.level;
            if (v.value("fallback", std::string("none")) != "none" && red.empty())
                red = "I5 segment " + std::to_string(rp.id) + ": verdict " + rp.level + ", fallback " + v.value("fallback", std::string());
        }
        // consecutive bands with (almost) the same direction form one region
        if (!op.regions.empty() && std::acos(std::clamp(rp.build_direction.dot(op.regions.back().build_direction), -1.0, 1.0)) < 0.5 * kDeg) {
            op.regions.back().supports_needed = op.regions.back().supports_needed || rp.supports_needed;
            continue;
        }
        if (op.regions.empty())
            rp.start_z = -1.0;
        op.regions.push_back(rp);
    }
    if (op.regions.empty())
        op.regions.push_back(TiltRegionPlan{});
    const std::string level = j.contains("feasibility") ? j.at("feasibility").value("level", std::string()) : std::string();
    if (!red.empty() || level == "red") {
        op.verdict        = "support";
        op.verdict_reason = red.empty() ? "I5 feasibility level red" : red;
    } else {
        op.verdict = op.regions.size() > 1 ? "tilt" : "support";
    }
    p.objects.push_back(op);
    return p;
}

TiltPlan TiltPlan::load(const std::string &path)
{
    std::ifstream f(path, std::ios::binary);
    if (!f)
        throw std::runtime_error("D5X: cannot open tilt plan (I5) " + path);
    nlohmann::json j;
    try {
        f >> j;
    } catch (const std::exception &e) {
        throw std::runtime_error("D5X: invalid JSON in tilt plan " + path + ": " + e.what());
    }
    if (j.value("schema", std::string()) == "d5x.i5.analysis_report") {
        TiltPlan p;
        try {
            p = from_ap7(j);
        } catch (const std::exception &e) {
            throw std::runtime_error("D5X: AP7 analysis report " + path + ": " + e.what());
        }
        p.source_file     = path;
        const std::string err = p.validate();
        if (!err.empty())
            throw std::runtime_error("D5X: AP7 analysis report " + path + ": " + err);
        return p;
    }
    TiltPlan p;
    p.source_file = path;
    p.format      = "ap8-stub";
    try {
        p.schema  = j.value("schema", std::string());
        p.version = j.value("version", std::string());
        if (p.schema != "d5x-i5-analysis")
            throw std::runtime_error("schema is '" + p.schema + "', expected 'd5x.i5.analysis_report' (AP7) or 'd5x-i5-analysis' (AP8 stub)");
        if (j.contains("settings")) {
            const auto &s     = j.at("settings");
            p.tilt_enabled    = s.value("tilt_enabled", true);
            p.overhang_limit  = s.value("overhang_limit_deg", 45.0);
            p.quality_vs_time = s.value("quality_vs_time", 0.5);
        }
        for (const auto &o : j.at("objects")) {
            TiltObjectPlan op;
            op.id      = o.value("id", int(p.objects.size()));
            op.name    = o.value("name", std::string());
            op.verdict = o.value("verdict", std::string("tilt"));
            for (const auto &r : o.at("regions")) {
                TiltRegionPlan rp;
                rp.id              = r.value("id", int(op.regions.size()));
                rp.build_direction = direction_from_json(r).normalized();
                rp.verdict         = r.value("verdict", std::string());
                if (r.contains("start")) {
                    const auto &st  = r.at("start");
                    rp.start_offset = st.value("offset_mm", 0.0);
                }
                if (r.contains("transition")) {
                    const auto &t   = r.at("transition");
                    rp.transition   = t.value("type", std::string("fan"));
                    rp.hinge_margin = t.value("hinge_margin_mm", -1.0);
                }
                op.regions.push_back(rp);
            }
            p.objects.push_back(op);
        }
    } catch (const std::exception &e) {
        throw std::runtime_error("D5X: tilt plan " + path + ": " + e.what());
    }
    const std::string err = p.validate();
    if (!err.empty())
        throw std::runtime_error("D5X: tilt plan " + path + ": " + err);
    return p;
}

TiltPlan TiltPlan::flat()
{
    TiltPlan p;
    p.schema       = "d5x-i5-analysis";
    p.version      = "0.1-stub";
    p.tilt_enabled = false;
    TiltObjectPlan o;
    o.verdict = "support";
    o.regions.push_back(TiltRegionPlan{});
    p.objects.push_back(o);
    return p;
}

std::string TiltPlan::validate() const
{
    std::ostringstream err;
    for (const auto &o : objects) {
        if (o.regions.empty()) {
            err << "object " << o.id << " has no regions";
            return err.str();
        }
        if ((o.regions.front().build_direction - Vec3::UnitZ()).norm() > 1e-6) {
            err << "object " << o.id << ": region 0 must have build direction [0, 0, 1] (it starts on the bed)";
            return err.str();
        }
        for (size_t k = 1; k < o.regions.size(); ++k) {
            const auto &r = o.regions[k];
            if (r.transition != "fan") {
                err << "object " << o.id << " region " << r.id << ": transition '" << r.transition
                    << "' not supported (only 'fan')";
                return err.str();
            }
            if (r.build_direction.z() < 0.05) {
                err << "object " << o.id << " region " << r.id << ": build direction points downwards or sideways";
                return err.str();
            }
            if (r.start_offset <= 0.0 && r.start_z <= 0.0) {
                err << "object " << o.id << " region " << r.id << ": start offset (stub) or z_from (AP7) must be > 0";
                return err.str();
            }
        }
    }
    return std::string();
}

} // namespace D5X
} // namespace Slic3r
