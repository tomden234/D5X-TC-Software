// D5XSlicer (D5X-TC) - tests of dynamic tilting (AP10): smoothing of the angle profiles, limits, E6 slider,
// payload table. No libslic3r, no twin.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
//   d5x_dynamics_test <d5x_machine.json> [d5x_tilt_limits.json]
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <string>
#include <vector>

#include "d5x/dynamics/TiltDynamics.hpp"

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

// Synthetic fan like AP8: square loops of side `side` printed at `speed`, `layers` layers, the build
// direction steps by `step` deg per layer at the layer change (about the bed y axis = target B), the
// bed takes up to `cap` deg, the head the rest (towards +x). Before and after: `pre`/`post` layers at the
// start/end angle (rigid pieces).
struct Fan
{
    double side = 12, speed = 50, step = 0.76, cap = 29.5;
    int    layers = 59, pre = 5, post = 5, per_side = 4;
};

static std::vector<DynPoint> make_fan(const Rtcp &rtcp, const Fan &f, double &total_angle)
{
    std::vector<DynPoint> pts;
    const int L = f.pre + f.layers + f.post;
    total_angle = f.step * f.layers;
    for (int l = 0; l < L; ++l) {
        const int    k     = std::clamp(l - f.pre, 0, f.layers);
        const double tilt  = f.step * k;                  // build direction tilt towards +x
        const Vec3   d     = rot_tilt(0.0, tilt) * Vec3::UnitZ();
        const TiltSplit ts = split_tilt(rtcp, d, std::min(tilt, f.cap));
        // layer change like AP8: a short travel to the loop start carries the new orientation
        {
            DynPoint dp;
            dp.p_bed   = Vec3(-f.side / 2, -f.side / 2, 0) + (10.0 + 0.2 * l) * d;
            dp.A       = ts.a;
            dp.B       = ts.b;
            dp.I       = ts.axis_world.x();
            dp.J       = ts.axis_world.y();
            dp.n_bed   = d;
            dp.len     = pts.empty() ? 0.0 : (dp.p_bed - pts.back().p_bed).norm();
            dp.feed    = 150.0;
            dp.extrude = false;
            dp.segment_start = pts.empty();
            pts.push_back(dp);
        }
        for (int s = 0; s < 4; ++s)
            for (int q = 0; q < f.per_side; ++q) {
                const double u = double(s) + double(q + 1) / f.per_side;
                // square loop in the bed frame, 0.2 mm per layer along the build direction
                const double a = f.side / 2;
                Vec3 p;
                if (u <= 1) p = Vec3(-a + 2 * a * u, -a, 0);
                else if (u <= 2) p = Vec3(a, -a + 2 * a * (u - 1), 0);
                else if (u <= 3) p = Vec3(a - 2 * a * (u - 2), a, 0);
                else p = Vec3(-a, a - 2 * a * (u - 3), 0);
                p += (10.0 + 0.2 * l) * d;
                DynPoint dp;
                dp.p_bed   = p;
                dp.A       = ts.a;
                dp.B       = ts.b;
                dp.I       = ts.axis_world.x();
                dp.J       = ts.axis_world.y();
                dp.n_bed   = d;
                dp.len     = (p - pts.back().p_bed).norm();
                dp.feed    = f.speed;
                dp.extrude = true;
                pts.push_back(dp);
            }
    }
    return pts;
}

static double bed_tilt_of(const Rtcp &rtcp, double a, double b) { return rtcp.bed().pose(a, b).tilt; }

int main(int argc, char **argv)
{
    if (argc < 2) {
        std::printf("usage: d5x_dynamics_test <d5x_machine.json> [d5x_tilt_limits.json]\n");
        return 2;
    }
    const MachineDesc machine = MachineDesc::load(argv[1]);
    const Rtcp        rtcp(machine);
    TiltLimits        lim;
    lim.apply_machine_json(argv[1]);

    // ------------------------------------------------------------------ E6 mapping
    {
        const DynamicSettings t = DynamicSettings::from_quality(0.0), m = DynamicSettings::from_quality(0.5),
                              q = DynamicSettings::from_quality(1.0);
        CHECK(t.smooth_time > m.smooth_time && m.smooth_time > q.smooth_time, "filter width falls with quality");
        CHECK(t.rate_fraction > q.rate_fraction && std::abs(t.rate_fraction - 1.0) < 1e-12, "rate fraction");
        CHECK(t.max_dev_deg > q.max_dev_deg, "deviation");
        CHECK(std::abs(DynamicSettings::from_quality(7).quality - 1.0) < 1e-12, "clamped");
    }

    // ------------------------------------------------------------------ fan 45 deg (knee), quality 0 / 0.5 / 1
    Fan fan;
    double total = 0;
    const std::vector<DynPoint> pts = make_fan(rtcp, fan, total);
    std::printf("fan: %zu points, %.1f deg in %d layers, %.2f deg per layer\n", pts.size(), total, fan.layers, fan.step);
    double dev_prev = 1e9, rate_prev = 0;
    for (double q : {0.0, 0.5, 1.0}) {
        DynamicSettings set = DynamicSettings::from_quality(q);
        set.bed_tilt_max    = fan.cap + 1e-6;
        const DynamicResult r = smooth_tilt_dynamics(rtcp, pts, lim, set);
        const auto &pk = r.report["peaks_smoothed"];
        const double br = pk["bed_tilt_rate_deg_s"], ba = pk["bed_tilt_accel_deg_s2"], bj = pk["bed_tilt_jerk_deg_s3"];
        const double hr = pk["head_tilt_rate_deg_s"], sl = pk["slider_speed_mm_s"];
        const double dev = r.report["max_deviation_deg"]["extrusion"];
        const double fr  = set.rate_fraction;
        std::printf("quality %.1f: T1 %.2f..%.2f s, bed %.3f deg/s %.3f deg/s2 %.3f deg/s3, head %.3f deg/s, slider %.2f mm/s, "
                    "deviation %.3f deg, staircase %.2f deg/s, time %.1f -> %.1f s, slowed %zu, iterations %d\n",
                    q, double(r.report["smooth_time_s"]["min"]), double(r.report["smooth_time_s"]["max"]), br, ba, bj, hr, sl, dev,
                    double(r.report["target_staircase"]["bed_tilt_rate_deg_s"]), double(r.report["nominal_time_s"]["before"]),
                    double(r.report["nominal_time_s"]["after"]), size_t(r.report["slowed_moves"]), int(r.report["iterations"]));
        CHECK(r.ok, "smoothing failed: %s", r.error.c_str());
        CHECK(br <= fr * lim.bed_rate * 1.01 && ba <= fr * lim.bed_accel * 1.02 && bj <= fr * lim.bed_jerk * 1.05,
              "bed limits q %.1f: %g %g %g", q, br, ba, bj);
        CHECK(hr <= fr * lim.head_rate * 1.01, "head rate %g", hr);
        CHECK(sl <= fr * lim.slider_speed * 1.02, "slider %g", sl);
        CHECK(dev <= set.max_dev_deg + 1e-6, "deviation %g > %g", dev, set.max_dev_deg);
        // the staircase (AP8) has an angle step inside single moves: much faster than the smoothed profile
        CHECK(double(r.report["target_staircase"]["bed_tilt_rate_deg_s"]) > 3.0 * br, "staircase rate");
        // pinned ends: first and last point keep the target exactly
        CHECK(std::abs(r.A.front() - pts.front().A) < 1e-12 && std::abs(r.B.back() - pts.back().B) < 1e-9, "pinned ends");
        // bed angle monotone through the fan (no overshoot), bed tilt never above the cap
        double worst_back = 0, tilt_max = 0;
        for (size_t k = 1; k < pts.size(); ++k) {
            worst_back = std::max(worst_back, r.B[k] - r.B[k - 1]); // B decreases (tilt towards +x needs B < 0)
            tilt_max   = std::max(tilt_max, bed_tilt_of(rtcp, r.A[k], r.B[k]));
        }
        CHECK(worst_back < 1e-9, "B not monotone (%g)", worst_back);
        CHECK(tilt_max <= fan.cap + 1e-6, "bed tilt %g above the cap", tilt_max);
        // at() reproduces the point values
        double at_err = 0;
        for (size_t k = 0; k < pts.size(); k += 7) {
            const auto c = r.at(r.t[k]);
            at_err = std::max({at_err, std::abs(c[0] - r.A[k]), std::abs(c[1] - r.B[k]), std::abs(c[2] - r.I[k]), std::abs(c[3] - r.J[k])});
        }
        CHECK(at_err < 1e-6, "at() %g", at_err);
        // the quality end follows the layer orientation closer, the time end moves more gently
        CHECK(dev <= dev_prev + 1e-9, "deviation should fall with quality (%g > %g)", dev, dev_prev);
        CHECK(br >= rate_prev - 1e-9 || q == 0.0, "peak rate should not fall with quality");
        dev_prev  = dev;
        rate_prev = br;
    }

    // ------------------------------------------------------------------ large step: needs slowing down
    {
        Fan big;
        big.layers = 3;
        big.step   = 10.0; // 10 deg per layer
        big.pre = 2;
        big.post = 2;
        double tot = 0;
        const std::vector<DynPoint> bp = make_fan(rtcp, big, tot);
        DynamicSettings set = DynamicSettings::from_quality(1.0); // narrow filter, 50 % of the limits, 1 deg
        set.bed_tilt_max    = big.cap + 1e-6;
        const DynamicResult r = smooth_tilt_dynamics(rtcp, bp, lim, set);
        const auto &pk = r.report["peaks_smoothed"];
        std::printf("10 deg steps, quality 1: bed %.2f deg/s %.1f deg/s2, slowed %zu moves, remaining factor %.3f, time %.1f -> %.1f s, "
                    "deviation %.2f deg\n",
                    double(pk["bed_tilt_rate_deg_s"]), double(pk["bed_tilt_accel_deg_s2"]), size_t(r.report["slowed_moves"]),
                    double(r.report["remaining_limit_factor"]), double(r.report["nominal_time_s"]["before"]),
                    double(r.report["nominal_time_s"]["after"]), double(r.report["max_deviation_deg"]["extrusion"]));
        CHECK(size_t(r.report["slowed_moves"]) > 0, "large steps must slow moves down");
        CHECK(double(r.report["remaining_limit_factor"]) < 1.10, "limits not reached after slowing down");
        CHECK(double(r.report["nominal_time_s"]["after"]) > double(r.report["nominal_time_s"]["before"]), "time grows");
    }

    // ------------------------------------------------------------------ hard boundary in the middle (park / tool change)
    {
        Fan f2;
        f2.layers = 20;
        double tot = 0;
        std::vector<DynPoint> p2 = make_fan(rtcp, f2, tot);
        const size_t mid = p2.size() / 2;
        p2[mid].segment_start = true;
        p2[mid].len           = 0;
        DynamicSettings set = DynamicSettings::from_quality(0.0);
        const DynamicResult r = smooth_tilt_dynamics(rtcp, p2, lim, set);
        CHECK(int(r.report["segments"]) == 2, "two segments");
        // the boundary separates the smoothing: each half alone gives the same angles
        const std::vector<DynPoint> h1(p2.begin(), p2.begin() + long(mid)), h2(p2.begin() + long(mid), p2.end());
        const DynamicResult r1 = smooth_tilt_dynamics(rtcp, h1, lim, set), r2 = smooth_tilt_dynamics(rtcp, h2, lim, set);
        double d = 0;
        for (size_t k = 0; k < h1.size(); ++k)
            d = std::max({d, std::abs(r.A[k] - r1.A[k]), std::abs(r.B[k] - r1.B[k]), std::abs(r.I[k] - r1.I[k])});
        for (size_t k = 0; k < h2.size(); ++k)
            d = std::max({d, std::abs(r.A[mid + k] - r2.A[k]), std::abs(r.B[mid + k] - r2.B[k]), std::abs(r.I[mid + k] - r2.I[k])});
        CHECK(d < 1e-9, "smoothing crosses the hard boundary (%g)", d);
    }

    // ------------------------------------------------------------------ constant program: nothing changes
    {
        std::vector<DynPoint> c(50);
        for (size_t k = 0; k < c.size(); ++k) {
            c[k].p_bed = Vec3(double(k), 0, 1);
            c[k].A = 3;
            c[k].B = -4;
            c[k].len = k ? 1.0 : 0.0;
            c[k].feed = 20;
            c[k].segment_start = k == 0;
        }
        const DynamicResult r = smooth_tilt_dynamics(rtcp, c, lim, DynamicSettings());
        double d = 0;
        for (size_t k = 0; k < c.size(); ++k)
            d = std::max({d, std::abs(r.A[k] - 3), std::abs(r.B[k] + 4), r.feed_scale[k] - 1.0});
        CHECK(d < 1e-12 && int(r.report["windows"]) == 0, "constant program changed (%g)", d);
    }

    // ------------------------------------------------------------------ payload table (twin)
    {
        PayloadTable t;
        t.rows = {{0, 0, 0, 9.0, 90}, {0, 100, 0, 8.8, 88}, {2, 0, 0, 7.0, 70}, {2, 100, 0, 6.0, 60},
                  {0, 0, 150, 8.5, 85}, {0, 100, 150, 8.0, 80}, {2, 0, 150, 6.5, 65}, {2, 100, 150, 5.0, 50}};
        double rate = 0, acc = 0;
        CHECK(t.lookup(0.0, 0.0, 0.0, rate, acc) && std::abs(rate - 9.0) < 1e-12, "lookup 0");
        CHECK(t.lookup(1.0, 50.0, 10.0, rate, acc) && std::abs(rate - 5.0) < 1e-12, "lookup rounds up (%g)", rate);
        CHECK(t.lookup(1.0, 50.0, 0.0, rate, acc) && std::abs(rate - 6.0) < 1e-12, "lookup middle (%g)", rate);
        CHECK(t.lookup(5.0, 300.0, 200.0, rate, acc) && std::abs(rate - 5.0) < 1e-12, "beyond the table: last row (%g)", rate);
        if (argc > 2) {
            std::ifstream probe(argv[2]);
            if (probe) {
                const PayloadTable real = PayloadTable::load(argv[2]);
                double r0 = 0, a0 = 0, r1 = 0, a1 = 0;
                CHECK(real.lookup(0.0, 0.0, 0.0, r0, a0) && real.lookup(5.0, 100.0, 150.0, r1, a1), "real table lookup");
                CHECK(r0 > 0 && r1 > 0 && r1 <= r0 + 1e-9, "tilt rate falls with the payload (%g -> %g)", r0, r1);
                std::printf("tilt limit table of the twin: %zu rows, empty bed %.2f deg/s, 5 kg at h 100 r 150: %.2f deg/s\n",
                            real.rows.size(), r0, r1);
            } else {
                std::printf("tilt limit table %s not found (skipped)\n", argv[2]);
            }
        }
    }

    std::printf(g_fail ? "d5x_dynamics_test: %d FAILED\n" : "d5x_dynamics_test: OK\n", g_fail);
    return g_fail ? 1 : 0;
}
