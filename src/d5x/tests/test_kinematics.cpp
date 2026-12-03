// D5XSlicer (D5X-TC) - test of the slicer RTCP module against the digital twin (AP8).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Reference data: src/d5x/tests/data/kinematics_reference.json, written by
// src/d5x/tools/make_kinematics_reference.py with the Python twin (d5x_twin.kinematics).
// Requirement (AP8 prompt): deviation of the TCP < 0.01 mm. Run:
//   d5x_kinematics_test <kinematics_reference.json> <d5x_machine.json>
#include "d5x/kinematics/D5XKinematics.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <string>

#include <nlohmann/json.hpp>

using namespace Slic3r::D5X;

static int g_fail = 0;
#define CHECK(cond, ...)                                                                                     \
    do {                                                                                                     \
        if (!(cond)) {                                                                                       \
            ++g_fail;                                                                                        \
            std::printf("FAIL %s:%d: %s  ", __FILE__, __LINE__, #cond);                                    \
            std::printf(__VA_ARGS__);                                                                        \
            std::printf("\n");                                                                               \
        }                                                                                                    \
    } while (0)

static Vec3 v3(const nlohmann::json &j) { return Vec3(j[0].get<double>(), j[1].get<double>(), j[2].get<double>()); }

static double angle_deg(const Vec3 &u, const Vec3 &v)
{
    return std::acos(std::clamp(u.normalized().dot(v.normalized()), -1.0, 1.0)) / kDeg;
}

int main(int argc, char **argv)
{
    if (argc < 3) {
        std::printf("usage: d5x_kinematics_test <kinematics_reference.json> <d5x_machine.json>\n");
        return 2;
    }
    nlohmann::json ref;
    {
        std::ifstream f(argv[1], std::ios::binary);
        if (!f) {
            std::printf("cannot open %s\n", argv[1]);
            return 2;
        }
        f >> ref;
    }
    const MachineDesc m = MachineDesc::load(argv[2]);
    const Rtcp        rtcp(m);

    double max_tcp = 0, max_p = 0, max_R = 0, max_slider = 0, max_axis = 0, max_pq = 0, max_yaw = 0;
    int    n = 0, n_ok_mismatch = 0;
    for (const auto &c : ref.at("cases")) {
        const double a = c.at("a"), b = c.at("b");
        const BedPose bp = rtcp.bed().pose(a, b);
        // bed pose
        Mat3 Rref;
        for (int i = 0; i < 3; ++i)
            for (int k = 0; k < 3; ++k)
                Rref(i, k) = c.at("bed_R")[i][k].get<double>();
        max_R   = std::max(max_R, (bp.R - Rref).cwiseAbs().maxCoeff());
        max_p   = std::max(max_p, (bp.p - v3(c.at("bed_p"))).norm());
        max_yaw = std::max(max_yaw, std::abs(bp.yaw - c.at("bed_yaw").get<double>()));
        for (int k = 0; k < 3; ++k)
            max_slider = std::max(max_slider, std::abs(bp.slider[k] - c.at("slider")[k].get<double>()));
        if (bp.ok != c.at("bed_ok").get<bool>())
            ++n_ok_mismatch;
        // RTCP of a bed point and tool axis
        const MachinePose mp = rtcp.pose(v3(c.at("point_bed")), v3(c.at("axis_bed")), a, b);
        max_tcp  = std::max(max_tcp, (mp.tcp_world - v3(c.at("tcp_world"))).norm());
        max_axis = std::max(max_axis, angle_deg(mp.axis_world, v3(c.at("axis_world"))));
        const double dP = std::abs(mp.P - c.at("P").get<double>());
        double dQ = std::abs(mp.Q - c.at("Q").get<double>());
        dQ = std::min(dQ, 360.0 - dQ);
        max_pq = std::max(max_pq, std::max(dP, mp.P > 1e-6 ? dQ : 0.0));
        // round trip world -> bed
        const Vec3 back = rtcp.world_to_bed(mp.tcp_world, a, b);
        CHECK((back - v3(c.at("point_bed"))).norm() < 1e-9, "world_to_bed round trip %g", (back - v3(c.at("point_bed"))).norm());
        ++n;
    }
    std::printf("cases %d: max |tcp| %.3e mm, |p| %.3e mm, |R| %.3e, slider %.3e mm, yaw %.3e deg, axis %.3e deg, P/Q %.3e deg, "
                "ok-flag mismatches %d\n",
                n, max_tcp, max_p, max_R, max_slider, max_yaw, max_axis, max_pq, n_ok_mismatch);
    CHECK(n >= 100, "too few reference cases (%d)", n);
    CHECK(max_tcp < 0.01, "TCP deviation %g mm >= 0.01 mm", max_tcp);
    CHECK(max_p < 0.01, "bed origin deviation %g mm", max_p);
    CHECK(max_slider < 0.01, "slider deviation %g mm", max_slider);
    CHECK(max_R < 1e-6, "rotation deviation %g", max_R);
    CHECK(max_axis < 1e-5, "axis deviation %g deg", max_axis);
    CHECK(max_pq < 1e-6, "P/Q deviation %g deg", max_pq);
    CHECK(n_ok_mismatch == 0, "bed limit flags differ in %d cases", n_ok_mismatch);

    // ---- tilt split (R1-F9): bed first, head the rest
    {
        double worst_axis = 0, worst_res = 0;
        for (int az = 0; az < 360; az += 15)
            for (double tilt : {0.0, 10.0, 30.0, 45.0, 55.0}) {
                const Vec3 d = rot_tilt(az, tilt) * Vec3::UnitZ();
                for (double beta : {0.0, 15.0, 30.0}) {
                    if (beta > tilt)
                        continue;
                    const TiltSplit ts = split_tilt(rtcp, d, beta);
                    // the world axis is the bed rotation of d; bed takes beta, head the rest
                    worst_axis = std::max(worst_axis, angle_deg(ts.axis_world, ts.bed.R * d));
                    worst_res  = std::max(worst_res, std::abs(ts.P - (tilt - beta)));
                    CHECK(std::abs(ts.bed_tilt - beta) < 1e-6, "bed tilt %g != %g", ts.bed_tilt, beta);
                    if (tilt - beta > 1e-3) {
                        // residual head tilt points towards the azimuth of d (vertical plane of d)
                        double dq = std::abs(ts.Q - std::fmod(az + 360.0, 360.0));
                        dq = std::min(dq, 360.0 - dq);
                        CHECK(dq < 1e-6, "head azimuth %g, expected %d", ts.Q, az);
                    }
                }
            }
        std::printf("split: axis consistency %.3e deg, residual head tilt error %.3e deg\n", worst_axis, worst_res);
        CHECK(worst_res < 1e-6, "head tilt residual %g", worst_res);
        // full bed tilt brings a 30 deg build direction exactly vertical
        const TiltSplit full = split_tilt(rtcp, rot_tilt(123.0, 30.0) * Vec3::UnitZ(), 30.0);
        CHECK(full.P < 1e-6 && full.bed.ok, "full bed tilt: P %g ok %d", full.P, int(full.bed.ok));
    }
    // ---- candidates
    {
        auto c = bed_tilt_candidates(45.0, 30.0, 35.0, 5.0);
        CHECK(!c.empty() && std::abs(c.front() - 30.0) < 1e-9 && std::abs(c.back() - 10.0) < 1e-9, "candidates 45/30/35");
        c = bed_tilt_candidates(70.0, 30.0, 20.0, 5.0);
        CHECK(c.empty(), "70 deg must be unreachable with 30 + 20");
        c = bed_tilt_candidates(20.0, 30.0, 35.0, 5.0);
        CHECK(!c.empty() && std::abs(c.front() - 20.0) < 1e-9 && std::abs(c.back()) < 1e-9, "candidates 20 deg");
    }
    // ---- machine description helpers
    CHECK(std::abs(m.head_tilt_target(0.0) - 35.0) < 1e-9 && std::abs(m.head_tilt_target(175.0) - 20.0) < 1e-9 &&
              std::abs(m.head_tilt_target(200.0)) < 1e-9,
          "head tilt target bands");
    // ---- bed limits: 30 deg is allowed in every direction, 31 deg is not
    for (int az = 0; az < 360; az += 10) {
        const auto ab30 = normal_to_ab(rot_tilt(az, 30.0) * Vec3::UnitZ());
        const auto ab31 = normal_to_ab(rot_tilt(az, 31.0) * Vec3::UnitZ());
        CHECK(rtcp.bed().pose(ab30.first, ab30.second).ok, "30 deg at az %d must be ok", az);
        CHECK(!rtcp.bed().pose(ab31.first, ab31.second).ok, "31 deg at az %d must be refused", az);
    }

    // ---- optional third file: current machine with fixed bed and level head (I1 1.2, 2026-12-03)
    if (argc > 3) {
        const MachineDesc fixed = MachineDesc::load(argv[3]);
        const Rtcp        r2(fixed);
        CHECK(fixed.bed.fixed && fixed.bed.tilt_max == 0.0, "fixed bed read from I1");
        CHECK(r2.bed().pose(0.0, 0.0).ok, "flat pose of the fixed bed");
        CHECK(!r2.bed().pose(5.0, 0.0).ok && !r2.bed().pose(0.0, -1.0).ok, "fixed bed refuses tilting");
        CHECK(fixed.head_tilt_target(0.0) == 0.0 && fixed.head_tilt_target(150.0) == 0.0, "head held level");
        const MachinePose mp = r2.pose(Vec3(10, 20, 30), Vec3::UnitZ(), 0.0, 0.0);
        CHECK((mp.tcp_world - Vec3(10, 20, 30)).norm() < 1e-9 && mp.P == 0.0, "fixed bed: world = bed frame");
    }

    std::printf(g_fail ? "d5x_kinematics_test: %d FAILED\n" : "d5x_kinematics_test: OK\n", g_fail);
    return g_fail ? 1 : 0;
}
