// D5XSlicer (D5X-TC) - 5-axis module: analysis report = interface I5 (JSON, draft 0.1.0).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "Report.hpp"

#include <nlohmann/json.hpp>

#include <chrono>
#include <cmath>
#include <ctime>

namespace Slic3r {
namespace D5X {
namespace FiveAxis {

using ojson = nlohmann::ordered_json;

namespace {
double r(double v, double s = 1000.0) { return std::round(v * s) / s; }
ojson  vec(const Vec3d &v, double s = 1000.0) { return ojson::array({r(v.x(), s), r(v.y(), s), r(v.z(), s)}); }
ojson  mat(const Mat3d &m)
{
    ojson a = ojson::array();
    for (int i = 0; i < 3; ++i)
        a.push_back(ojson::array({r(m(i, 0), 1e9), r(m(i, 1), 1e9), r(m(i, 2), 1e9)}));
    return a;
}

ojson reason_json(const Reason &x)
{
    ojson j;
    j["code"]     = x.code;
    j["severity"] = x.severity;
    j["text"]     = x.text;
    j["detail"]   = x.detail;
    j["source"]   = x.source;
    if (x.segment >= 0)
        j["segment"] = x.segment;
    if (x.has_point)
        j["point_bed"] = vec(x.point_bed);
    j["count"] = x.count;
    return j;
}

ojson candidate_json(const OrientCandidate &c)
{
    ojson j;
    j["up"]                = vec(c.up, 1e6);
    j["rotation"]          = mat(c.R);
    j["score"]             = r(c.score, 1e6);
    j["overhang_area_mm2"] = r(c.overhang_area, 100);
    j["residual_area_mm2"] = r(c.residual_area, 100);
    j["height_mm"]         = r(c.height);
    j["contact_area_mm2"]  = r(c.contact_area, 100);
    j["mean_tilt_deg"]     = r(c.mean_tilt);
    j["tilt_changes"]      = c.tilt_changes;
    return j;
}
} // namespace

std::string utc_now_iso8601()
{
    std::time_t t = std::time(nullptr);
    std::tm     tm{};
#ifdef _WIN32
    gmtime_s(&tm, &t);
#else
    gmtime_r(&t, &tm);
#endif
    char buf[32];
    std::strftime(buf, sizeof(buf), "%Y-%m-%dT%H:%M:%SZ", &tm);
    return buf;
}

std::string build_report_json(const ReportInput &in, int indent)
{
    ojson j;
    j["schema"]         = "d5x.i5.analysis_report";
    j["schema_version"] = kI5SchemaVersion;
    j["status"]         = "draft";
    j["created"]        = in.created_utc.empty() ? utc_now_iso8601() : in.created_utc;
    j["generator"]      = {{"name", "D5XSlicer"}, {"module", "d5x_fiveaxis"}, {"module_version", kModuleVersion}};

    const MachineLimits L = in.limits ? *in.limits : MachineLimits();
    {
        ojson m;
        m["name"]              = L.machine;
        m["cad_revision"]      = L.cad_revision;
        m["i1_schema_version"] = L.i1_schema_version;
        m["i1_source"]         = L.source;
        ojson lim;
        lim["build_diameter_mm"] = L.build_diameter;
        lim["build_height_mm"]   = L.build_height;
        lim["bed_tilt_max_deg"]  = L.bed_tilt_max;
        ojson bands = ojson::array();
        for (const auto &b : L.head_tilt)
            bands.push_back({{"r_max_mm", b.r_max}, {"tilt_deg", b.tilt}});
        lim["head_tilt_bands"]  = bands;
        lim["clearance_min_mm"] = L.clearance_min;
        lim["plate_rule"]       = {{"tilt_at_zero_deg", L.plate_tilt_at_zero}, {"full_height_mm", L.plate_full_height},
                                   {"full_tilt_deg", L.plate_full_tilt}, {"assumed", L.plate_rule_assumed}};
        lim["bed_centre_shift_max_mm"] = {{"value", L.bed_centre_shift_at_max}, {"assumed", true}};
        m["limits"]  = lim;
        j["machine"] = m;
    }
    j["conventions"] = {
        {"frame", "bed coordinates: origin at the bed centre on the print surface, z normal to the bed (I1 frame)"},
        {"units", {{"length", "mm"}, {"angle", "deg"}, {"area", "mm2"}}},
        {"build_direction", "unit vector in bed coordinates; tool axis (nozzle -> up) along it; layers perpendicular to it"},
        {"bed_angles", "A about world X, then B about world Y: n_bed = Ry(B) Rx(A) ez (I3 0.1, DT1-F1)"},
        {"head", "P = tool axis to world vertical (>= 0), Q = azimuth of the tilt, 0 = +X, counter-clockwise (I3 0.1)"},
        {"split_rule", "R1-F9: bed takes min(theta, bed_tilt_max), head the rest"},
        {"pose_nominal", "parasitic yaw and centre shift of the 3-PRS bed neglected; exact values from the twin in animation.keyframes[].twin"},
        {"overhang_angle", "0 = vertical wall, 90 = horizontal downward face (from the vertical, like Orca's support threshold)"}};

    if (in.plan) {
        const auto &s = in.plan->settings;
        j["settings"] = {{"overhang_threshold_deg", s.threshold_deg}, {"tilt_enabled", s.tilt_enabled},
                         {"supports_enabled", s.supports_enabled},    {"quality", r(s.quality)},
                         {"band_height_mm", r(s.band_height)},        {"angle_step_deg", r(s.angle_step)},
                         {"margin_deg", r(s.margin)},                 {"merge_tolerance_deg", r(s.merge_tolerance)},
                         {"min_segment_height_mm", r(s.min_segment_height)}, {"residual_fraction", r(s.residual_fraction, 1e6)},
                         {"split_rule", "bed_first"}};
    }

    if (in.mesh) {
        BBox  b = bbox(*in.mesh);
        ojson o;
        o["name"]        = in.object_name;
        o["source_file"] = in.source_file;
        o["triangles"]   = in.mesh->faces.size();
        o["bbox_bed"]    = {{"min", vec(b.min)}, {"max", vec(b.max)}};
        ojson orient;
        orient["mode"]    = in.orient ? to_string(in.orient->mode) : "none";
        orient["applied"] = in.orientation_applied;
        if (in.orient) {
            orient["rotation"]  = mat(in.orient->best.R);
            orient["undo_rotation"] = mat(in.orient->best.R.transpose());
            orient["improved"]  = in.orient->improved;
            orient["before"]    = candidate_json(in.orient->current);
            orient["after"]     = candidate_json(in.orient->best);
            orient["evaluated"] = in.orient->evaluated;
        }
        o["orientation"] = orient;
        j["object"]      = o;
    }

    if (in.overhang) {
        const auto &ov = *in.overhang;
        ojson       o;
        o["build_direction"]   = vec(ov.build_dir, 1e6);
        o["threshold_deg"]     = ov.threshold_deg;
        o["area_total_mm2"]    = r(ov.area_total, 100);
        o["area_critical_mm2"] = r(ov.area_critical, 100);
        if (in.plan)
            o["area_residual_after_tilt_mm2"] = r(in.plan->area_residual, 100);
        o["max_angle_deg"] = r(ov.max_angle, 100);
        ojson regs         = ojson::array();
        for (const auto &g : ov.regions) {
            ojson x;
            x["id"]              = g.id;
            x["triangles"]       = g.faces.size();
            x["area_mm2"]        = r(g.area, 100);
            x["z_min_mm"]        = r(g.z_min);
            x["z_max_mm"]        = r(g.z_max);
            x["worst_angle_deg"] = r(g.worst_angle, 100);
            x["mean_normal"]     = vec(g.mean_normal, 1e6);
            x["centroid_bed"]    = vec(g.centroid);
            x["required_tilt"]   = {{"theta_deg", r(g.required_theta, 100)}, {"phi_deg", r(g.required_phi, 100)},
                                    {"solvable", g.required_theta >= 0.0}};
            regs.push_back(x);
        }
        o["regions"] = regs;
        if (in.include_face_angles) {
            ojson a = ojson::array(), c = ojson::array();
            for (size_t f = 0; f < ov.angle_deg.size(); ++f) {
                a.push_back(r(ov.angle_deg[f], 10));
                c.push_back(ov.critical[f] ? 1 : 0);
            }
            o["triangle_angles_deg"] = a;
            o["triangle_critical"]   = c;
        }
        j["overhang"] = o;
    }

    if (in.plan) {
        const auto &p = *in.plan;
        ojson       t;
        t["segment_count"]     = p.segments.size();
        t["tilt_changes"]      = p.tilt_changes;
        t["max_bed_tilt_deg"]  = r(p.max_bed_tilt, 100);
        t["max_head_tilt_deg"] = r(p.max_head_tilt, 100);
        ojson segs             = ojson::array();
        for (size_t i = 0; i < p.segments.size(); ++i) {
            const auto &g = p.segments[i];
            ojson       x;
            x["id"]        = g.id;
            x["z_from_mm"] = r(g.z_from);
            x["z_to_mm"]   = r(g.z_to);
            x["source"]    = g.source;
            x["build_direction"] = {{"vector", vec(g.pose.build_dir, 1e6)}, {"theta_deg", r(g.pose.theta, 100)}, {"phi_deg", r(g.pose.phi, 100)}};
            x["pose"] = {{"A", r(g.pose.a, 1000)},
                         {"B", r(g.pose.b, 1000)},
                         {"P", r(g.pose.p, 1000)},
                         {"Q", r(g.pose.q, 1000)},
                         {"bed_tilt_deg", r(g.pose.bed_tilt, 1000)},
                         {"bed_azimuth_deg", r(g.pose.bed_azimuth, 1000)},
                         {"tool_axis_world", vec(g.pose.tool_axis_world, 1e6)},
                         {"nominal", true}};
            x["critical_area_vertical_mm2"] = r(g.critical_area_vertical, 100);
            x["residual_area_mm2"]          = r(g.residual_area, 100);
            x["supports_needed"]            = g.supports_needed;
            x["residual_cause"]             = g.residual_cause;
            x["transition_deg"]             = r(g.transition_deg, 100);
            x["r_bed_max_mm"]               = r(g.r_bed_max, 100);
            if (in.verdict && i < in.verdict->segments.size()) {
                const auto &sv = in.verdict->segments[i];
                ojson       v;
                v["level"]             = to_string(sv.level);
                v["fallback"]          = sv.fallback;
                v["twin_checked"]      = sv.twin_checked;
                v["checkpoints"]       = sv.checkpoints;
                v["samples"]           = sv.samples;
                v["printed_part_mode"] = sv.printed_part_mode;
                ojson rs               = ojson::array();
                for (const auto &rr : sv.reasons)
                    rs.push_back(reason_json(rr));
                v["reasons"]  = rs;
                x["verdict"] = v;
            }
            segs.push_back(x);
        }
        t["segments"]  = segs;
        j["tilt_plan"] = t;
    }

    if (in.verdict) {
        const auto &v = *in.verdict;
        ojson       f;
        f["level"]             = to_string(v.level);
        f["checked_with_twin"] = v.twin_checked;
        f["twin"] = {{"url", v.twin.url},          {"available", v.twin.available},   {"version", v.twin.version},
                     {"machine", v.twin.machine},  {"cad_revision", v.twin.cad_revision}, {"path_printed_part", v.twin.path_printed_part},
                     {"error", v.twin.error}};
        f["verify"] = {{"collision", v.verify.collision},     {"printed_part", v.verify.printed_part},
                       {"checkpoints_per_segment", v.verify.checkpoints}, {"points_per_checkpoint", v.verify.points},
                       {"part_points", v.verify.part_points}, {"step_mm", v.verify.step_mm}, {"part_radius_mm", v.verify.part_radius}};
        f["requests"]   = v.requests;
        f["duration_s"] = r(v.duration_s, 100);
        ojson rs        = ojson::array();
        for (const auto &x : v.reasons)
            rs.push_back(reason_json(x));
        f["reasons"]       = rs;
        f["fallback_rule"] = "I3 3.4: segments with level red are printed at 0 deg with normal supports";
        j["feasibility"]   = f;

        ojson kf = ojson::array();
        for (const auto &k : v.keyframes) {
            ojson x;
            x["z_mm"]    = r(k.z);
            x["segment"] = k.segment;
            x["tcp_bed"] = vec(k.tcp_bed);
            x["A"]       = r(k.a);
            x["B"]       = r(k.b);
            x["P"]       = r(k.p);
            x["Q"]       = r(k.q);
            x["checked"] = k.checked;
            x["ok"]      = k.ok;
            x["codes"]   = k.codes;
            if (k.twin_state)
                x["twin"] = {{"head_tilt_deg", r(k.twin_head_tilt)}, {"yaw_parasitic_deg", r(k.twin_yaw, 1e5)},
                             {"tcp_world", vec(k.twin_tcp_world)}, {"bed_centre_world", vec(k.twin_bed_centre)}};
            kf.push_back(x);
        }
        j["animation"] = {{"keyframes", kf}};
    }
    return j.dump(indent);
}

} // namespace FiveAxis
} // namespace D5X
} // namespace Slic3r
