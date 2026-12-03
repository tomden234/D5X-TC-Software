// D5XSlicer (D5X-TC) - unit tests of the 5-axis module (Catch2 v3).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include <catch2/catch_all.hpp>

#include "d5x/fiveaxis/FiveAxis.hpp"

#include <nlohmann/json.hpp>

#include <cmath>
#include <cstdio>
#include <map>

using namespace Slic3r::D5X::FiveAxis;
using Catch::Approx;

namespace {
double angle(const Vec3d &a, const Vec3d &b) { return rad2deg(std::acos(std::clamp(a.normalized().dot(b.normalized()), -1.0, 1.0))); }

double volume(const Mesh &m)
{
    double v = 0.0;
    for (const auto &f : m.faces)
        v += m.vertices[f[0]].dot(m.vertices[f[1]].cross(m.vertices[f[2]])) / 6.0;
    return v;
}

// Scripted twin for the verdict tests.
class MockTwin : public ITwinTransport
{
public:
    bool                               up = true;
    std::map<std::string, std::string> answers; // path -> JSON
    std::vector<std::string>           paths;
    std::vector<std::string>           bodies;
    std::string url() const override { return "mock://twin"; }
    bool request(const std::string &method, const std::string &path, const std::string &body, int &status, std::string &resp,
                 std::string &err) override
    {
        if (!up) {
            err = "connection refused";
            return false;
        }
        paths.push_back(method + " " + path);
        bodies.push_back(body);
        status = 200;
        if (path == "/health")
            resp = R"({"ok": true, "version": "0.2.0", "machine": "D5X-TC", "cad_revision": "v12 0112"})";
        else if (path == "/openapi.json")
            resp = R"({"components": {"schemas": {"PathRequest": {"properties": {"points_bed": {}}}}}})";
        else if (answers.count(path))
            resp = answers[path];
        else if (path == "/reachable_path")
            resp = R"({"ok": true, "samples": 10, "failures": []})";
        else if (path == "/collision")
            resp = R"({"ok": true, "pairs": [], "min_distance": null})";
        else if (path == "/reachable")
            resp = R"({"ok": true, "reasons": [], "metrics": {}, "state": {"head_tilt": 15.2, "tcp_world": [1, 2, 3], "bed": {"yaw_parasitic": 0.4, "centre_world": [0, 5, 0]}}})";
        else
            status = 404;
        return true;
    }
};
} // namespace

// ------------------------------------------------------------------ geometry and conventions
TEST_CASE("Box mesh is closed, outward and has the right size", "[d5x][fiveaxis][geometry]")
{
    Mesh m = make_box(Vec3d(0, 0, 0), Vec3d(10, 20, 30));
    REQUIRE(m.faces.size() == 12);
    CHECK(volume(m) == Approx(6000.0));
    CHECK(total_area(m) == Approx(2 * (200 + 300 + 600)));
    auto nb = face_neighbours(m);
    for (const auto &n : nb)
        for (int g : n)
            CHECK(g >= 0);
}

TEST_CASE("Sample parts are closed solids with positive volume", "[d5x][fiveaxis][geometry]")
{
    for (const auto &name : sample_names()) {
        Mesh m = make_sample(name);
        INFO(name);
        REQUIRE(!m.empty());
        CHECK(volume(m) > 0.0);
        auto nb = face_neighbours(m);
        for (const auto &n : nb)
            for (int g : n)
                CHECK(g >= 0);
        CHECK(bbox(m).min.z() == Approx(0.0).margin(1e-9));
    }
    // ledge: column 20x20x40 + cantilever 30x20x6 on top (+x) = 20*20*46 + 30*20*6
    CHECK(volume(make_sample("ledge")) == Approx(20 * 20 * 46 + 30 * 20 * 6));
}

TEST_CASE("STL round trip keeps the mesh", "[d5x][fiveaxis][geometry]")
{
    Mesh        m = make_sample("yfork");
    std::string err;
    const std::string path = "d5x_fiveaxis_test_yfork.stl";
    REQUIRE(save_stl(path, m, err));
    Mesh r;
    REQUIRE(load_stl(path, r, err));
    CHECK(r.faces.size() == m.faces.size());
    CHECK(r.vertices.size() == m.vertices.size());
    CHECK(volume(r) == Approx(volume(m)).epsilon(1e-6));
    std::remove(path.c_str());
}

TEST_CASE("clip_below keeps the lower part", "[d5x][fiveaxis][geometry]")
{
    Mesh   m = make_box(Vec3d(-5, -5, 0), Vec3d(5, 5, 10));
    Mesh   c = clip_below(m, Vec3d::UnitZ(), 4.0);
    BBox   b = bbox(c);
    CHECK(b.max.z() == Approx(4.0));
    CHECK(b.min.z() == Approx(0.0));
    // open cut: area = bottom 100 + 4 sides 4*10*4
    CHECK(total_area(c) == Approx(100 + 160));
    // tilted plane through the centre: half of the volume's surface below
    Mesh t = clip_below(m, direction(45, 0), direction(45, 0).dot(Vec3d(0, 0, 5)));
    CHECK(!t.empty());
    for (const auto &v : t.vertices)
        CHECK(direction(45, 0).dot(v) <= direction(45, 0).dot(Vec3d(0, 0, 5)) + 1e-9);
}

TEST_CASE("Rotation conventions match the twin (I1/I3)", "[d5x][fiveaxis][conventions]")
{
    // rot_tilt leans +z towards the azimuth
    Vec3d n = rot_tilt(30, 20) * Vec3d::UnitZ();
    CHECK(n.x() == Approx(std::sin(deg2rad(20)) * std::cos(deg2rad(30))));
    CHECK(n.y() == Approx(std::sin(deg2rad(20)) * std::sin(deg2rad(30))));
    CHECK(n.z() == Approx(std::cos(deg2rad(20))));
    // bed_normal(a, b) = Ry(b) Rx(a) ez = (cos a sin b, -sin a, cos a cos b)
    for (double a : {-25.0, 0.0, 12.0})
        for (double b : {-30.0, 5.0, 17.0}) {
            Vec3d bn = bed_normal(a, b);
            CHECK(bn.x() == Approx(std::cos(deg2rad(a)) * std::sin(deg2rad(b))));
            CHECK(bn.y() == Approx(-std::sin(deg2rad(a))));
            double a2, b2;
            normal_to_ab(bn, a2, b2);
            CHECK(a2 == Approx(a));
            CHECK(b2 == Approx(b));
        }
    double t, p;
    to_theta_phi(direction(33, 250), t, p);
    CHECK(t == Approx(33));
    CHECK(p == Approx(250));
}

// ------------------------------------------------------------------ machine limits
TEST_CASE("Head tilt limit follows the CAD target bands (DT1-F9)", "[d5x][fiveaxis][machine]")
{
    MachineLimits L;
    CHECK(L.head_tilt_limit(0.0) == 35.0);
    CHECK(L.head_tilt_limit(1.0) == 30.0); // first band strict '<'
    CHECK(L.head_tilt_limit(90.0) == 30.0);
    CHECK(L.head_tilt_limit(90.5) == 20.0);
    CHECK(L.head_tilt_limit(175.0) == 20.0);
    CHECK(L.head_tilt_limit(180.0) == 0.0);
    CHECK(L.plate_relative_tilt_limit(0.0) == Approx(9.0));
    CHECK(L.plate_relative_tilt_limit(12.0) == Approx(19.5));
    CHECK(L.plate_relative_tilt_limit(30.0) > 89.0);
    CHECK(L.world_radius_estimate(50, 100, 30) == Approx(50 + 50 + 28));
}

TEST_CASE("I1 file is read", "[d5x][fiveaxis][machine]")
{
#ifdef D5X_I1_PATH
    MachineLimits L;
    std::string   err;
    REQUIRE(MachineLimits::load_i1(D5X_I1_PATH, L, err));
    CHECK(L.loaded_from_i1);
    CHECK(L.bed_tilt_max == 30.0);
    CHECK(L.build_diameter == 420.0);
    REQUIRE(L.head_tilt.size() == 4);
    CHECK(L.head_tilt[2].tilt == 20.0);
    CHECK(L.clearance_min == 2.0);
#else
    SUCCEED("I1 path not configured");
#endif
}

TEST_CASE("Fixed bed and level head (I1 since 2026-12-03) allow no tilt", "[d5x][fiveaxis][machine]")
{
#ifdef D5X_I1_FIXED_PATH
    MachineLimits L;
    std::string   err;
    REQUIRE(MachineLimits::load_i1(D5X_I1_FIXED_PATH, L, err));
    CHECK(L.bed_tilt_max == 0.0);
    CHECK_FALSE(L.head_tilt_enabled);
    CHECK(L.head_tilt_limit(0.0) == 0.0);
    CHECK(L.head_tilt_limit(150.0) == 0.0);
    CHECK(L.build_diameter == 420.0);
#else
    SUCCEED("I1 path not configured");
#endif
}

// ------------------------------------------------------------------ overhang
TEST_CASE("Overhang angles: box has none, bottom on the plate is not critical", "[d5x][fiveaxis][overhang]")
{
    OverhangResult r = analyse_overhangs(make_sample("box"), OverhangSettings());
    CHECK(r.area_critical == Approx(0.0));
    CHECK(r.regions.empty());
    int on_bed = 0;
    for (char c : r.on_bed)
        on_bed += c;
    CHECK(on_bed == 2);
    CHECK(r.max_angle == Approx(0.0));
}

TEST_CASE("Overhang angles: ledge underside is 90 deg, wedge face 55 deg", "[d5x][fiveaxis][overhang]")
{
    OverhangResult l = analyse_overhangs(make_sample("ledge"), OverhangSettings());
    CHECK(l.area_critical == Approx(30.0 * 20.0));
    REQUIRE(l.regions.size() == 1);
    CHECK(l.regions[0].worst_angle == Approx(90.0));
    CHECK(l.regions[0].z_min == Approx(40.0));
    CHECK(l.regions[0].required_theta == Approx(45.0).margin(1.0));

    OverhangResult w = analyse_overhangs(make_sample("wedge55"), OverhangSettings());
    CHECK(w.max_angle == Approx(55.0).margin(1e-6));
    REQUIRE(w.regions.size() == 1);
    CHECK(w.regions[0].required_theta == Approx(10.0).margin(1.0));
    CHECK(angle_diff_deg(w.regions[0].required_phi, 0.0) < 1.0); // towards +x

    OverhangSettings s60;
    s60.threshold_deg = 60.0;
    CHECK(analyse_overhangs(make_sample("wedge55"), s60).area_critical == Approx(0.0));
}

TEST_CASE("Build direction search finds the smallest tilt", "[d5x][fiveaxis][direction]")
{
    // one face tilted 60 deg from the vertical towards +y
    Vec3d n = Vec3d(0, std::cos(deg2rad(60)), -std::sin(deg2rad(60)));
    std::vector<NormalSample> s{{n, 10.0, true}};
    DirectionQuery q;
    q.step_deg = 1.0;
    DirectionChoice c = find_build_direction(s, q);
    CHECK(c.feasible);
    CHECK(c.theta == Approx(15.0).margin(1.0));
    CHECK(angle_diff_deg(c.phi, 90.0) < 2.5);
    // margin 5 deg: 20 deg tilt
    q.margin_deg = 5.0;
    c            = find_build_direction(s, q);
    CHECK(c.theta == Approx(20.0).margin(1.0));
    // pose limit 10 deg: infeasible, best effort is still at most 10 deg
    q.margin_deg = 0.0;
    q.pose_ok    = [](double t) { return t <= 10.0; };
    c            = find_build_direction(s, q);
    CHECK_FALSE(c.feasible);
    CHECK(c.theta <= 10.0);
}

// ------------------------------------------------------------------ pose split (R1-F9)
TEST_CASE("Bed takes the main angle, head the rest (R1-F9, I3 conventions)", "[d5x][fiveaxis][pose]")
{
    Pose p = split_pose(direction(20, 90));
    CHECK(p.bed_tilt == Approx(20.0));
    CHECK(p.p == Approx(0.0).margin(1e-6));
    CHECK(p.tool_axis_world.z() == Approx(1.0));

    Pose q = split_pose(direction(45, 0));
    CHECK(q.bed_tilt == Approx(30.0));
    CHECK(q.p == Approx(15.0).margin(1e-6));
    CHECK(angle_diff_deg(q.q, 0.0) < 1e-6);
    // bed normal leans away from the build direction: azimuth 180, A = 0, B = -30
    CHECK(q.a == Approx(0.0).margin(1e-9));
    CHECK(q.b == Approx(-30.0));
    // the world tool axis = R(A,B) * d and has tilt P
    double t, az;
    to_theta_phi(bed_normal(q.a, q.b), t, az);
    Vec3d tw = rot_tilt(az, t) * q.build_dir;
    CHECK(angle(tw, Vec3d::UnitZ()) == Approx(q.p).margin(1e-6));

    for (double phi : {0.0, 37.0, 123.0, 210.0, 300.0}) {
        Pose x = split_pose(direction(50, phi));
        CHECK(x.bed_tilt == Approx(30.0));
        CHECK(x.p == Approx(20.0).margin(1e-6));
        CHECK(angle_diff_deg(x.q, phi) < 1e-6);
        CHECK(angle(bed_normal(x.a, x.b), Vec3d::UnitZ()) == Approx(30.0).margin(1e-9));
    }
}

// ------------------------------------------------------------------ planner
TEST_CASE("Planner: box needs no tilt", "[d5x][fiveaxis][planner]")
{
    TiltPlan p = plan_tilts(make_sample("box"), PlannerSettings(), MachineLimits());
    REQUIRE(p.segments.size() == 1);
    CHECK(p.segments[0].pose.theta == Approx(0.0));
    CHECK(p.area_residual == Approx(0.0));
    CHECK(p.tilt_changes == 0);
}

TEST_CASE("Planner: ledge gets a 45 deg tilt from the underside upwards", "[d5x][fiveaxis][planner]")
{
    PlannerSettings s;
    s.quality = 0.5;
    TiltPlan p = plan_tilts(make_sample("ledge"), s, MachineLimits());
    REQUIRE(p.segments.size() >= 2);
    CHECK(p.segments.front().pose.theta == Approx(0.0));
    CHECK(p.segments.front().z_from == Approx(0.0));
    const Segment &t = p.segments.back();
    CHECK(t.z_to == Approx(46.0));
    CHECK(t.z_from == Approx(40.0)); // starts at the underside (as late as possible), not at the band border
    CHECK(t.pose.theta >= 45.0 - 1e-6);
    CHECK(t.pose.theta <= 52.0);
    CHECK(t.pose.bed_tilt == Approx(30.0));
    CHECK(t.pose.p == Approx(t.pose.theta - 30.0).margin(1e-6));
    CHECK_FALSE(t.supports_needed);
    CHECK(p.area_residual < 0.05 * 600.0);
}

TEST_CASE("Planner: the tilt starts at the overhang for every quality setting", "[d5x][fiveaxis][planner]")
{
    for (double q : {0.0, 0.3, 0.5, 0.8, 1.0}) {
        PlannerSettings s;
        s.quality  = q;
        TiltPlan p = plan_tilts(make_sample("ledge"), s, MachineLimits());
        INFO("quality " << q);
        REQUIRE(p.segments.size() == 2);
        CHECK(p.segments[1].z_from == Approx(40.0));
        CHECK(p.segments[0].pose.theta == Approx(0.0));
    }
}

TEST_CASE("Planner: wedge only needs the bed", "[d5x][fiveaxis][planner]")
{
    TiltPlan p = plan_tilts(make_sample("wedge55"), PlannerSettings(), MachineLimits());
    double   max_theta = 0.0;
    for (const auto &g : p.segments) {
        max_theta = std::max(max_theta, g.pose.theta);
        CHECK(g.pose.p == Approx(0.0).margin(1e-9));
    }
    CHECK(max_theta >= 10.0 - 1e-6);
    CHECK(max_theta <= 18.0);
    CHECK(p.segments.front().pose.theta == Approx(0.0)); // the block below the overhang is printed flat
    CHECK(p.area_residual < 1.0);
}

TEST_CASE("Planner: Y fork is solved by tilting along its axis, near the plate the INDX rule limits", "[d5x][fiveaxis][planner]")
{
    TiltPlan p = plan_tilts(make_sample("yfork"), PlannerSettings(), MachineLimits());
    // the two 60 deg faces point to +x and -x: only a tilt about x (towards +-y) helps both
    const Segment &top = p.segments.back();
    CHECK(top.pose.theta >= 35.0 - 1e-6);
    CHECK(top.pose.theta <= 45.0);
    CHECK(std::min(angle_diff_deg(top.pose.phi, 90.0), angle_diff_deg(top.pose.phi, 270.0)) < 15.0);
    CHECK_FALSE(top.supports_needed);
    // between z 15 and 24 the INDX plate rule allows less than the needed 35 deg
    bool limited = false;
    for (const auto &g : p.segments)
        limited = limited || (g.residual_cause == "tilt_limited" && g.z_from < 24.0);
    CHECK(limited);
}

TEST_CASE("Planner: overhang all around (mushroom) is a conflict for any single tilt", "[d5x][fiveaxis][planner]")
{
    TiltPlan p = plan_tilts(make_sample("mushroom"), PlannerSettings(), MachineLimits());
    CHECK(p.area_residual > 100.0);
    bool conflict = false;
    for (const auto &g : p.segments)
        conflict = conflict || g.residual_cause == "tilt_conflict";
    CHECK(conflict);
}

TEST_CASE("Planner: near the bed edge the head cannot help", "[d5x][fiveaxis][planner]")
{
    TiltPlan p = plan_tilts(make_sample("ledge_edge"), PlannerSettings(), MachineLimits());
    for (const auto &g : p.segments)
        CHECK(g.pose.p <= 1e-6); // head limit 0 deg at r > 175
    CHECK(p.area_residual > 100.0);
    CHECK(p.segments.back().residual_cause == "tilt_limited");
}

TEST_CASE("Planner: tilting switched off keeps 0 deg and reports the residual", "[d5x][fiveaxis][planner]")
{
    PlannerSettings s;
    s.tilt_enabled = false;
    TiltPlan p     = plan_tilts(make_sample("ledge"), s, MachineLimits());
    for (const auto &g : p.segments)
        CHECK(g.pose.theta == Approx(0.0));
    CHECK(p.area_residual == Approx(600.0));
}

TEST_CASE("Planner: quality slider - fast gives not more segments than quality", "[d5x][fiveaxis][planner]")
{
    Mesh            m = make_sample("mushroom");
    PlannerSettings fast, fine;
    fast.quality = 0.0;
    fine.quality = 1.0;
    TiltPlan a   = plan_tilts(m, fast, MachineLimits());
    TiltPlan b   = plan_tilts(m, fine, MachineLimits());
    CHECK(a.settings.band_height > b.settings.band_height);
    CHECK(a.segments.size() <= b.segments.size());
}

TEST_CASE("Manual change of a segment can be undone and redone (E5)", "[d5x][fiveaxis][planner]")
{
    Mesh          m = make_sample("ledge");
    MachineLimits L;
    PlanEditor    ed(plan_tilts(m, PlannerSettings(), L));
    const double  before = ed.plan().segments.back().pose.theta;
    const int     last   = int(ed.plan().segments.size()) - 1;
    REQUIRE(ed.set_direction(m, L, last, 10.0, 0.0));
    CHECK(ed.plan().segments.back().pose.theta == Approx(10.0));
    CHECK(ed.plan().segments.back().source == "manual");
    CHECK(ed.plan().segments.back().supports_needed); // 10 deg is not enough for the underside
    REQUIRE(ed.undo());
    CHECK(ed.plan().segments.back().pose.theta == Approx(before));
    CHECK(ed.plan().segments.back().source == "auto");
    REQUIRE(ed.redo());
    CHECK(ed.plan().segments.back().pose.theta == Approx(10.0));
    CHECK_FALSE(ed.redo());
}

// ------------------------------------------------------------------ orientation (E9)
TEST_CASE("Normal orientation puts the mushroom cap on the plate", "[d5x][fiveaxis][orient]")
{
    Mesh         m = make_sample("mushroom");
    OrientResult r = auto_orient(m, OrientMode::Normal, OrientSettings(), MachineLimits());
    CHECK(r.improved);
    CHECK(r.current.overhang_area > 500.0);
    CHECK(r.best.overhang_area < 1.0);
    CHECK(angle(r.best.up, -Vec3d::UnitZ()) < 1.0);
    Mesh o = apply_orientation(m, r.best.R);
    CHECK(analyse_overhangs(o, OverhangSettings()).area_critical < 1.0);
    // undo = inverse rotation brings back the original overhang
    Mesh u = apply_orientation(o, r.best.R.transpose());
    CHECK(analyse_overhangs(u, OverhangSettings()).area_critical == Approx(analyse_overhangs(m, OverhangSettings()).area_critical).epsilon(1e-6));
}

TEST_CASE("Five-axis orientation never leaves more residual than the part as it is", "[d5x][fiveaxis][orient]")
{
    Mesh           m = make_sample("yfork");
    OrientSettings s;
    s.directions      = 60;
    s.five_axis_top_k = 6;
    OrientResult r    = auto_orient(m, OrientMode::FiveAxis, s, MachineLimits());
    CHECK(r.best.residual_area <= r.current.residual_area + 1e-6);
    CHECK(r.best.score <= r.current.score + 1e-9);
}

// ------------------------------------------------------------------ verdict
TEST_CASE("Verdict without twin is at most yellow", "[d5x][fiveaxis][verdict]")
{
    AnalysisSettings s;
    Analysis         a = run_analysis(make_sample("box"), s, MachineLimits(), nullptr);
    CHECK(a.verdict.level == Level::Yellow);
    CHECK_FALSE(a.verdict.twin_checked);
    REQUIRE(!a.verdict.reasons.empty());
    CHECK(a.verdict.reasons[0].code == "twin_unavailable");
    CHECK(!a.verdict.keyframes.empty());
}

TEST_CASE("Verdict with a twin that reports no problem is green", "[d5x][fiveaxis][verdict]")
{
    MockTwin         t;
    AnalysisSettings s;
    Analysis         a = run_analysis(make_sample("box"), s, MachineLimits(), &t);
    CHECK(a.verdict.twin_checked);
    CHECK(a.verdict.level == Level::Green);
    // printed part was checked at points (DT2 /reachable_path has no printed_part)
    bool coll = false;
    for (const auto &p : t.paths)
        coll = coll || p == "POST /collision";
    CHECK(coll);
    CHECK(a.verdict.segments[0].printed_part_mode == "points");
    CHECK(a.verdict.keyframes[0].twin_state);
    CHECK(a.verdict.keyframes[0].twin_head_tilt == Approx(15.2));
}

TEST_CASE("Twin failures make the segment red with the DT1 code and fall back to 0 deg", "[d5x][fiveaxis][verdict]")
{
    MockTwin t;
    t.answers["/reachable_path"] =
        R"J({"ok": false, "samples": 10, "failures": [{"segment": 0, "s": 0.5, "point_bed": [1, 2, 3],
            "reasons": [{"code": "joint_effector", "text": "Gelenkgrenze am Kopf (Gelenkkegel)", "detail": "A1: 57.0 > 55 deg"}]}]})J";
    t.answers["/collision"] = R"({"ok": false, "pairs": [{"a": "head", "b": "part", "kind": "collision", "point": [0, 0, 0]}]})";
    AnalysisSettings s;
    Analysis         a = run_analysis(make_sample("ledge"), s, MachineLimits(), &t);
    CHECK(a.verdict.level == Level::Red);
    bool joint = false, part = false;
    for (const auto &r : a.verdict.reasons) {
        joint = joint || r.code == "joint_effector";
        part  = part || r.code == "collision";
    }
    CHECK(joint);
    CHECK(part);
    for (const auto &sv : a.verdict.segments)
        CHECK(sv.fallback == "supports_at_0deg");
}

TEST_CASE("Unreachable twin gives twin_unavailable, not a crash", "[d5x][fiveaxis][verdict]")
{
    MockTwin t;
    t.up = false;
    Analysis a = run_analysis(make_sample("ledge"), AnalysisSettings(), MachineLimits(), &t);
    CHECK(a.verdict.level == Level::Yellow);
    CHECK_FALSE(a.verdict.twin_checked);
}

TEST_CASE("Pre-check flags a manual head tilt over the CAD target", "[d5x][fiveaxis][verdict]")
{
    Mesh          m = make_sample("ledge_edge");
    MachineLimits L;
    PlanEditor    ed(plan_tilts(m, PlannerSettings(), L));
    REQUIRE(ed.set_direction(m, L, int(ed.plan().segments.size()) - 1, 45.0, 0.0));
    PlanVerdict v;
    precheck(ed.plan(), L, v);
    CHECK(v.level == Level::Red);
    bool head = false;
    for (const auto &r : v.reasons)
        head = head || r.code == "head_tilt_limit";
    CHECK(head);
}

TEST_CASE("Localhost-only transport refuses other hosts", "[d5x][fiveaxis][twin]")
{
    CHECK(LocalHttpTransport("http://127.0.0.1:8765").valid());
    CHECK(LocalHttpTransport("http://localhost:9000").valid());
    CHECK_FALSE(LocalHttpTransport("http://192.168.1.10:8765").valid());
    CHECK_FALSE(LocalHttpTransport("https://127.0.0.1:8765").valid());
    LocalHttpTransport bad("http://example.com:80");
    int                st;
    std::string        resp, err;
    CHECK_FALSE(bad.request("GET", "/health", "", st, resp, err));
}

// ------------------------------------------------------------------ report (I5)
TEST_CASE("I5 report contains the plan, poses and verdict", "[d5x][fiveaxis][report]")
{
    MockTwin         t;
    AnalysisSettings s;
    Analysis         a = run_analysis(make_sample("ledge"), s, MachineLimits(), &t);
    MachineLimits    L;
    ReportInput      in;
    in.object_name = "ledge";
    in.mesh        = &a.mesh;
    in.overhang    = &a.overhang;
    in.plan        = &a.plan;
    in.verdict     = &a.verdict;
    in.limits      = &L;
    in.created_utc = "2026-12-02T23:00:00Z";
    auto j         = nlohmann::json::parse(build_report_json(in));
    CHECK(j["schema"] == "d5x.i5.analysis_report");
    CHECK(j["schema_version"] == "0.1.0");
    CHECK(j["feasibility"]["level"] == "green");
    const auto &segs = j["tilt_plan"]["segments"];
    REQUIRE(segs.size() == a.plan.segments.size());
    const auto &last = segs.back();
    CHECK(last["pose"]["bed_tilt_deg"].get<double>() == Approx(30.0).margin(0.01));
    CHECK(last["pose"]["P"].get<double>() == Approx(last["build_direction"]["theta_deg"].get<double>() - 30.0).margin(0.01));
    const double A = last["pose"]["A"].get<double>(), B = last["pose"]["B"].get<double>();
    CHECK(angle(bed_normal(A, B), Vec3d::UnitZ()) == Approx(30.0).margin(0.01));
    CHECK(last["verdict"]["level"] == "green");
    CHECK(j["overhang"]["regions"].size() == 1);
    CHECK(j["animation"]["keyframes"].size() == a.verdict.keyframes.size());
}
