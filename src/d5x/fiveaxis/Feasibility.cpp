// D5XSlicer (D5X-TC) - 5-axis module: feasibility verdict (green / yellow / red) with reasons.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "Feasibility.hpp"

#include <nlohmann/json.hpp>

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <map>
#include <set>

namespace Slic3r {
namespace D5X {
namespace FiveAxis {

using json = nlohmann::json;

const char *to_string(Level l)
{
    switch (l) {
    case Level::Green: return "green";
    case Level::Yellow: return "yellow";
    default: return "red";
    }
}

namespace {
struct CodeInfo
{
    const char *severity;
    const char *text;
};
// Slicer-side codes (the twin codes of DT1 come with their own text from the service).
const std::map<std::string, CodeInfo> &codes()
{
    static const std::map<std::string, CodeInfo> c = {
        {"overhang_residual", {"warning", "Restueberhang wird mit normalen Stuetzen gedruckt"}},
        {"overhang_unresolved", {"error", "Ueberhang durch Kippen nicht loesbar und Stuetzen abgeschaltet"}},
        {"tilt_conflict", {"info", "Auch mit der groessten Neigung der Maschine (Bett + Kopf) keine Aufbaurichtung fuer alle Ueberhaenge - Stuetzen oder andere Orientierung"}},
        {"tilt_limited", {"info", "Neigung an dieser Stelle/Hoehe durch Kopf-, Bett- oder Plattengrenze begrenzt (weiter zur Mitte oder hoeher setzen hilft)"}},
        {"tilt_disabled", {"info", "Kippen abgeschaltet"}},
        {"head_tilt_limit", {"error", "Kopfneigung ueber der CAD-Sollgrenze an dieser Stelle (Vorpruefung)"}},
        {"indx_plate_clearance", {"error", "Relativneigung Duese/Platte zu gross fuer diese Hoehe (INDX-Koerper, Vorpruefung)"}},
        {"bed_tilt_limit", {"error", "Bettneigung ueber der Grenze (Vorpruefung)"}},
        {"build_volume_part", {"error", "Bauteil liegt ausserhalb des Bauraums"}},
        {"near_limit", {"warning", "Pose weniger als 2 Grad vor einer Grenze"}},
        {"manual_override", {"info", "Von Hand geaendert"}},
        {"twin_unavailable", {"warning", "Digital Twin nicht erreichbar - nicht geprueft"}},
        {"twin_error", {"warning", "Digital Twin meldet einen Fehler - nicht vollstaendig geprueft"}},
        {"printed_part_points", {"info", "Gedrucktes Teil nur an Konturpunkten geprueft (POST /collision)"}},
        {"printed_part_skipped", {"info", "Kollision mit dem gedruckten Teil nicht geprueft"}},
        {"no_section", {"info", "Pruefschicht ohne Schnittkontur uebersprungen"}},
    };
    return c;
}

int severity_rank(const std::string &s) { return s == "error" ? 2 : s == "warning" ? 1 : 0; }

void add_reason(SegmentVerdict &sv, int seg, const std::string &code, const std::string &text, const std::string &detail,
                const std::string &source, const Vec3d *pt = nullptr, const std::string &severity = "")
{
    // twin details carry sample values (e.g. "A1: 56.2 > 55 deg"): one entry per code, first detail kept
    for (auto &r : sv.reasons)
        if (r.code == code && r.source == source && (source == "twin" || r.detail == detail)) {
            ++r.count;
            return;
        }
    Reason r;
    r.code     = code;
    r.severity = severity.empty() ? reason_severity(code) : severity;
    r.text     = text.empty() ? reason_text(code) : text;
    r.detail   = detail;
    r.source   = source;
    r.segment  = seg;
    if (pt) {
        r.has_point = true;
        r.point_bed = *pt;
    }
    sv.reasons.push_back(r);
}

std::string fmt(const char *f, double a, double b = 0.0, double c = 0.0)
{
    char buf[256];
    std::snprintf(buf, sizeof(buf), f, a, b, c);
    return buf;
}

std::vector<double> check_heights(const Segment &s, int n)
{
    const double h   = s.z_to - s.z_from;
    const double eps = std::min(0.2, h / 4.0);
    std::vector<double> z;
    if (n <= 1 || h <= 2 * eps)
        z.push_back(s.z_from + 0.5 * h);
    else
        for (int k = 0; k < n; ++k)
            z.push_back(s.z_from + eps + (h - 2 * eps) * k / (n - 1));
    return z;
}

bool section_centre(const Mesh &mesh, double z, Vec3d &c)
{
    auto pts = section_points(mesh, Vec3d::UnitZ(), z);
    if (pts.empty())
        return false;
    c = Vec3d::Zero();
    for (const auto &p : pts)
        c += p;
    c /= double(pts.size());
    c.z() = z;
    return true;
}

// Extreme points of the section of the mesh with the plane (d, d.c) in `n` directions of that plane.
std::vector<Vec3d> outline(const Mesh &mesh, const Vec3d &d, const Vec3d &c, int n)
{
    auto pts = section_points(mesh, d, d.dot(c));
    std::vector<Vec3d> out;
    if (pts.empty())
        return out;
    Vec3d e1 = Vec3d::UnitZ().cross(d);
    if (e1.norm() < 1e-9)
        e1 = Vec3d::UnitX();
    e1.normalize();
    Vec3d e2 = d.cross(e1).normalized();
    for (int j = 0; j < n; ++j) {
        double a = 2.0 * kPi * j / n;
        Vec3d  u = std::cos(a) * e1 + std::sin(a) * e2;
        size_t best = 0;
        double bv   = -1e300;
        for (size_t i = 0; i < pts.size(); ++i) {
            double v = u.dot(pts[i]);
            if (v > bv) {
                bv   = v;
                best = i;
            }
        }
        if (out.empty() || (out.back() - pts[best]).norm() > 1e-6)
            out.push_back(pts[best]);
    }
    if (out.size() > 1 && (out.front() - out.back()).norm() < 1e-6)
        out.pop_back();
    return out;
}

json vec(const Vec3d &v, double scale = 1000.0)
{
    return json::array({std::round(v.x() * scale) / scale, std::round(v.y() * scale) / scale, std::round(v.z() * scale) / scale});
}

json mesh_json(const Mesh &m)
{
    json v = json::array(), f = json::array();
    for (const auto &p : m.vertices)
        v.push_back(vec(p));
    for (const auto &t : m.faces)
        f.push_back(json::array({t[0], t[1], t[2]}));
    return json{{"vertices", v}, {"faces", f}};
}

bool post(ITwinTransport &t, const std::string &path, const json &body, json &out, std::string &err, int &requests)
{
    int         st = 0;
    std::string resp;
    ++requests;
    if (!t.request("POST", path, body.dump(), st, resp, err))
        return false;
    if (st != 200) {
        err = "POST " + path + ": HTTP " + std::to_string(st) + " " + resp.substr(0, 200);
        return false;
    }
    try {
        out = json::parse(resp);
    } catch (const std::exception &e) {
        err = "POST " + path + ": " + e.what();
        return false;
    }
    return true;
}
} // namespace

const char *reason_text(const std::string &code)
{
    auto it = codes().find(code);
    return it == codes().end() ? "" : it->second.text;
}

const char *reason_severity(const std::string &code)
{
    auto it = codes().find(code);
    return it == codes().end() ? "error" : it->second.severity; // unknown = twin code = error
}

VerifySettings verify_settings_for_quality(double q)
{
    q = std::clamp(q, 0.0, 1.0);
    VerifySettings s;
    s.checkpoints = 2 + int(std::lround(3.0 * q));
    s.points      = 8 + int(std::lround(8.0 * q));
    s.part_points = 4 + int(std::lround(4.0 * q));
    s.step_mm     = 15.0 + (5.0 - 15.0) * q;
    return s;
}

void precheck(const TiltPlan &plan, const MachineLimits &L, PlanVerdict &v)
{
    v.segments.assign(plan.segments.size(), SegmentVerdict());
    v.reasons.clear();
    for (size_t i = 0; i < plan.segments.size(); ++i) {
        const Segment &s  = plan.segments[i];
        SegmentVerdict &sv = v.segments[i];
        const int       id = int(i);
        const double    th = s.pose.theta;
        if (s.r_bed_max > 0.5 * L.build_diameter + 1e-6 || s.z_to > L.build_height + 1e-6)
            add_reason(sv, id, "build_volume_part", "", fmt("r=%.1f mm, z=%.1f mm", s.r_bed_max, s.z_to), "slicer");
        const double plate = L.plate_relative_tilt_limit(s.z_from);
        if (th > plate + 0.01)
            add_reason(sv, id, "indx_plate_clearance", "", fmt("Neigung %.1f > %.1f Grad bei h=%.1f mm", th, plate, s.z_from), "slicer");
        if (s.pose.bed_tilt > L.bed_tilt_max + 1e-6)
            add_reason(sv, id, "bed_tilt_limit", "", fmt("%.1f > %.1f Grad", s.pose.bed_tilt, L.bed_tilt_max), "slicer");
        if (th > L.bed_tilt_max + 1e-9) {
            const double rw = L.world_radius_estimate(s.r_bed_max, s.z_to, s.pose.bed_tilt);
            const double hl = L.head_tilt_limit(rw);
            if (s.pose.p > hl + 0.01)
                add_reason(sv, id, "head_tilt_limit", "", fmt("Kopf %.1f > %.1f Grad bei r ~ %.0f mm", s.pose.p, hl, rw), "slicer");
        }
        const double adm = admissible_tilt(L, s.r_bed_max, s.z_from, s.z_to);
        if (th > 1e-6 && th <= adm + 0.01 && adm - th < 2.0)
            add_reason(sv, id, "near_limit", "", fmt("Neigung %.1f, zulaessig %.1f Grad", th, adm), "slicer");
        if (s.supports_needed) {
            const std::string d = fmt("%.0f mm2", s.residual_area) + (s.residual_cause.empty() ? "" : ", Ursache: " + s.residual_cause);
            add_reason(sv, id, plan.settings.supports_enabled ? "overhang_residual" : "overhang_unresolved", "", d, "slicer");
        }
        if (!s.residual_cause.empty() && s.residual_cause != "manual" && s.supports_needed)
            add_reason(sv, id, s.residual_cause, "", "", "slicer");
        if (s.source == "manual")
            add_reason(sv, id, "manual_override", "", "", "slicer");
    }
    finalize_verdict(v);
}

void nominal_keyframes(const Mesh &mesh, const TiltPlan &plan, const VerifySettings &vs, PlanVerdict &v)
{
    v.keyframes.clear();
    for (size_t i = 0; i < plan.segments.size(); ++i) {
        const Segment &s = plan.segments[i];
        for (double z : check_heights(s, vs.checkpoints)) {
            Keyframe k;
            k.z       = z;
            k.segment = int(i);
            if (!section_centre(mesh, z, k.tcp_bed))
                k.tcp_bed = Vec3d(0, 0, z);
            k.a = s.pose.a;
            k.b = s.pose.b;
            k.p = s.pose.p;
            k.q = s.pose.q;
            v.keyframes.push_back(k);
        }
    }
}

void verify_with_twin(const Mesh &mesh, const TiltPlan &plan, ITwinTransport &twin, const VerifySettings &vs, PlanVerdict &v)
{
    const auto t0 = std::chrono::steady_clock::now();
    if (v.segments.size() != plan.segments.size())
        v.segments.assign(plan.segments.size(), SegmentVerdict());
    v.verify       = vs;
    v.twin         = probe_twin(twin);
    v.twin_checked = false;
    v.keyframes.clear();
    if (!v.twin.available) {
        for (size_t i = 0; i < v.segments.size(); ++i)
            add_reason(v.segments[i], int(i), "twin_unavailable", "", v.twin.error.empty() ? twin.url() : v.twin.error, "slicer");
        nominal_keyframes(mesh, plan, vs, v);
        finalize_verdict(v);
        return;
    }
    v.twin_checked = true;
    for (size_t i = 0; i < plan.segments.size(); ++i) {
        const Segment  &s  = plan.segments[i];
        SegmentVerdict &sv = v.segments[i];
        const int       id = int(i);
        sv.twin_checked    = true;
        const Vec3d d      = s.pose.build_dir.normalized();
        for (double z : check_heights(s, vs.checkpoints)) {
            Vec3d c;
            if (!section_centre(mesh, z, c)) {
                add_reason(sv, id, "no_section", "", fmt("z=%.2f", z), "slicer");
                continue;
            }
            std::vector<Vec3d> loop = outline(mesh, d, c, vs.points);
            if (loop.empty()) {
                add_reason(sv, id, "no_section", "", fmt("z=%.2f", z), "slicer");
                continue;
            }
            ++sv.checkpoints;
            Keyframe kf;
            kf.z       = z;
            kf.segment = id;
            kf.tcp_bed = c;
            kf.a       = s.pose.a;
            kf.b       = s.pose.b;
            kf.p       = s.pose.p;
            kf.q       = s.pose.q;
            kf.checked = true;
            std::set<std::string> kcodes;

            // already printed part: everything below the current layer plane, near the checked area
            Mesh part;
            if (vs.printed_part) {
                double reach = 0.0;
                for (const auto &p : loop)
                    reach = std::max(reach, (p - c).norm());
                part = clip_below(mesh, d, d.dot(c));
                double rad = vs.part_radius + reach;
                Mesh   near = near_faces(part, c, rad);
                while (int(near.faces.size()) > vs.max_part_faces && rad > 10.0) {
                    rad *= 0.7;
                    near = near_faces(part, c, rad);
                }
                part = near;
            }

            // 1. outline path: kinematics + CAD collision (+ printed part if the twin accepts it)
            json body = {{"points_bed", json::array()}, {"normals_bed", json::array({vec(d, 1e6)})},
                         {"bed_angles", json::array({json::array({s.pose.a, s.pose.b})})}, {"tool", 3},
                         {"step", vs.step_mm}, {"collision", vs.collision}, {"stop_at_first", false}};
            for (const auto &p : loop)
                body["points_bed"].push_back(vec(p));
            body["points_bed"].push_back(vec(loop.front()));
            if (vs.printed_part && v.twin.path_printed_part && !part.empty()) {
                body["printed_part"] = mesh_json(part);
                sv.printed_part_mode = "path";
            }
            json        r;
            std::string err;
            if (post(twin, "/reachable_path", body, r, err, v.requests)) {
                sv.samples += r.value("samples", 0);
                for (const auto &f : r.value("failures", json::array())) {
                    Vec3d pt(0, 0, 0);
                    if (f.contains("point_bed") && f["point_bed"].size() == 3)
                        pt = Vec3d(f["point_bed"][0].get<double>(), f["point_bed"][1].get<double>(), f["point_bed"][2].get<double>());
                    for (const auto &rs : f.value("reasons", json::array())) {
                        std::string code = rs.value("code", "unknown");
                        std::string det  = rs.value("detail", ""); // names the bodies / joint
                        add_reason(sv, id, code, rs.value("text", ""), det, "twin", &pt, "error");
                        kcodes.insert(code);
                    }
                }
            } else {
                add_reason(sv, id, "twin_error", "", err, "slicer");
                kcodes.insert("twin_error");
            }

            // 2. printed part at outline points (fallback: DT2's /reachable_path has no printed_part)
            if (vs.printed_part && !v.twin.path_printed_part && !part.empty()) {
                sv.printed_part_mode = "points";
                const int n = std::max(1, std::min(vs.part_points, int(loop.size())));
                for (int k = 0; k < n; ++k) {
                    const Vec3d &p   = loop[size_t(k) * loop.size() / size_t(n)];
                    Mesh         loc = near_faces(part, p, vs.part_radius);
                    if (loc.empty())
                        continue;
                    json cb = {{"point_bed", vec(p)}, {"normal_bed", vec(d, 1e6)}, {"bed_angles", json::array({s.pose.a, s.pose.b})},
                               {"tool", 3}, {"collision", true}, {"printed_part", mesh_json(loc)}, {"distances", false}};
                    json cr;
                    if (!post(twin, "/collision", cb, cr, err, v.requests)) {
                        add_reason(sv, id, "twin_error", "", err, "slicer");
                        kcodes.insert("twin_error");
                        break;
                    }
                    ++sv.samples;
                    for (const auto &pr : cr.value("pairs", json::array())) {
                        if (pr.value("b", "") != "part")
                            continue; // CAD bodies are covered by the path check
                        add_reason(sv, id, "collision", "Kollision mit dem bereits gedruckten Teil",
                                   pr.value("a", "?") + " / gedrucktes Teil", "twin", &p, "error");
                        kcodes.insert("collision");
                    }
                }
            } else if (!vs.printed_part) {
                add_reason(sv, id, "printed_part_skipped", "", "", "slicer");
            }

            // 3. exact pose for the animation (parasitic yaw and centre shift of the 3-PRS bed), at the drawn point c
            if (vs.exact_state) {
                json rb = {{"point_bed", vec(c)}, {"normal_bed", vec(d, 1e6)},
                           {"bed_angles", json::array({s.pose.a, s.pose.b})}, {"tool", 3}, {"collision", false}};
                json rr;
                if (post(twin, "/reachable", rb, rr, err, v.requests) && rr.contains("state")) {
                    const auto &st     = rr["state"];
                    kf.twin_state      = true;
                    kf.twin_head_tilt  = st.value("head_tilt", 0.0);
                    if (st.contains("tcp_world"))
                        kf.twin_tcp_world = Vec3d(st["tcp_world"][0].get<double>(), st["tcp_world"][1].get<double>(), st["tcp_world"][2].get<double>());
                    if (st.contains("bed")) {
                        kf.twin_yaw = st["bed"].value("yaw_parasitic", 0.0);
                        if (st["bed"].contains("centre_world"))
                            kf.twin_bed_centre = Vec3d(st["bed"]["centre_world"][0].get<double>(), st["bed"]["centre_world"][1].get<double>(),
                                                       st["bed"]["centre_world"][2].get<double>());
                    }
                }
            }
            kf.ok    = kcodes.empty();
            kf.codes = std::vector<std::string>(kcodes.begin(), kcodes.end());
            v.keyframes.push_back(kf);
        }
        if (sv.printed_part_mode == "points")
            add_reason(sv, id, "printed_part_points", "", "", "slicer");
    }
    v.duration_s = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    finalize_verdict(v);
}

void finalize_verdict(PlanVerdict &v)
{
    v.level = Level::Green;
    std::map<std::string, Reason>          sum;
    std::map<std::string, std::set<int>>   segs;
    std::vector<std::string>               order;
    for (size_t i = 0; i < v.segments.size(); ++i) {
        SegmentVerdict &sv = v.segments[i];
        int rank = 0;
        for (const auto &r : sv.reasons) {
            rank = std::max(rank, severity_rank(r.severity));
            std::string key = r.code + "|" + r.severity;
            if (!sum.count(key)) {
                Reason s  = r;
                s.segment = -1;
                s.detail.clear();
                s.count   = 0;
                sum[key]  = s;
                order.push_back(key);
            }
            sum[key].count += r.count;
            segs[key].insert(int(i));
        }
        sv.level    = Level(rank);
        sv.fallback = sv.level == Level::Red ? "supports_at_0deg" : "none";
        v.level     = Level(std::max(int(v.level), rank));
    }
    v.reasons.clear();
    for (const auto &k : order) {
        Reason r = sum[k];
        std::string d = "Abschnitte ";
        bool first = true;
        for (int s : segs[k]) {
            d += (first ? "" : ", ") + std::to_string(s);
            first = false;
        }
        r.detail = d;
        v.reasons.push_back(r);
    }
    std::stable_sort(v.reasons.begin(), v.reasons.end(),
                     [](const Reason &a, const Reason &b) { return severity_rank(a.severity) > severity_rank(b.severity); });
}

} // namespace FiveAxis
} // namespace D5X
} // namespace Slic3r
