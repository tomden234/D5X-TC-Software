// D5XSlicer (D5X-TC) - dynamic tilting: smooth angle profiles along the tool path (work package AP10).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "d5x/dynamics/TiltDynamics.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <limits>
#include <map>
#include <set>
#include <stdexcept>

namespace Slic3r {
namespace D5X {

Vec3 ij_to_axis(double I, double J)
{
    const double k2 = 1.0 - I * I - J * J;
    return Vec3(I, J, std::sqrt(std::max(0.0, k2)));
}

// ======================================================================== limits
void TiltLimits::apply_machine_json(const std::string &path)
{
    std::ifstream f(path, std::ios::binary);
    if (!f)
        return;
    nlohmann::json j;
    try {
        f >> j;
    } catch (const std::exception &) {
        return;
    }
    if (!j.contains("dynamics") || !j["dynamics"].is_object() || !j["dynamics"].contains("planner"))
        return;
    const auto &p = j["dynamics"]["planner"];
    auto get = [&](const char *k, double &v) {
        if (p.contains(k) && p[k].is_number())
            v = p[k].get<double>();
    };
    get("tilt_rate_max", bed_rate);
    get("tilt_accel_max", bed_accel);
    get("head_tilt_rate_max", head_rate);
    get("head_tilt_accel_max", head_accel);
    get("slider_speed_max", slider_speed);
    get("angular_corner_rate", corner_rate);
    get("max_velocity", max_velocity);
    if (p.contains("tilt_jerk_max") && p.contains("head_tilt_jerk_max")) {
        get("tilt_jerk_max", bed_jerk);
        get("head_tilt_jerk_max", head_jerk);
        jerk_assumed = false;
    } else {
        // not in I1: 10 x the acceleration per second (assumed)
        bed_jerk  = 10.0 * bed_accel;
        head_jerk = 10.0 * head_accel;
    }
    source = "I1 dynamics.planner (" + path + ")";
}

nlohmann::json TiltLimits::to_json() const
{
    return {{"bed_tilt_rate_deg_s", bed_rate},   {"bed_tilt_accel_deg_s2", bed_accel},   {"bed_tilt_jerk_deg_s3", bed_jerk},
            {"head_tilt_rate_deg_s", head_rate}, {"head_tilt_accel_deg_s2", head_accel}, {"head_tilt_jerk_deg_s3", head_jerk},
            {"slider_speed_mm_s", slider_speed}, {"angular_corner_rate_deg_s", corner_rate}, {"max_velocity_mm_s", max_velocity},
            {"jerk_assumed", jerk_assumed},      {"source", source}};
}

PayloadTable PayloadTable::load(const std::string &path)
{
    std::ifstream f(path, std::ios::binary);
    if (!f)
        throw std::runtime_error("D5X: cannot open tilt limit table " + path);
    nlohmann::json j;
    try {
        f >> j;
    } catch (const std::exception &e) {
        throw std::runtime_error("D5X: invalid JSON in " + path + ": " + e.what());
    }
    PayloadTable t;
    t.source = path;
    try {
        if (j.value("schema", std::string()) != "d5x.tilt_limits")
            throw std::runtime_error("schema is not d5x.tilt_limits");
        for (const auto &r : j.at("rows")) {
            Row row;
            row.mass_kg    = r.at("mass_kg").get<double>();
            row.com_height = r.at("com_height_mm").get<double>();
            row.com_radius = r.at("com_radius_mm").get<double>();
            row.rate       = r.at("tilt_rate_max").get<double>();
            row.accel      = r.at("tilt_accel_max").get<double>();
            t.rows.push_back(row);
        }
        t.meta = j;
        t.meta.erase("rows");
    } catch (const std::exception &e) {
        throw std::runtime_error("D5X: tilt limit table " + path + ": " + e.what());
    }
    t.loaded = !t.rows.empty();
    return t;
}

bool PayloadTable::lookup(double mass_kg, double com_height, double com_radius, double &rate, double &accel) const
{
    if (rows.empty())
        return false;
    // grid axes
    std::set<double> ms, hs, rs;
    for (const auto &r : rows) {
        ms.insert(r.mass_kg);
        hs.insert(r.com_height);
        rs.insert(r.com_radius);
    }
    // next grid value at or above the request (the last one when the request is beyond the table)
    auto up = [](const std::set<double> &s, double v) {
        auto it = s.lower_bound(v - 1e-9);
        return it == s.end() ? *s.rbegin() : *it;
    };
    const double mg = up(ms, mass_kg), hg = up(hs, com_height), rg = up(rs, com_radius);
    bool found = false;
    for (const auto &r : rows)
        if (std::abs(r.mass_kg - mg) < 1e-9 && std::abs(r.com_height - hg) < 1e-9 && std::abs(r.com_radius - rg) < 1e-9) {
            if (!found || r.rate < rate) {
                rate  = r.rate;
                accel = r.accel;
            }
            found = true;
        }
    if (!found) {
        // incomplete grid: the most conservative row with at least the requested values
        for (const auto &r : rows)
            if (r.mass_kg >= mg - 1e-9 && r.com_height >= hg - 1e-9 && r.com_radius >= rg - 1e-9 && (!found || r.rate < rate)) {
                rate  = r.rate;
                accel = r.accel;
                found = true;
            }
    }
    return found;
}

// ======================================================================== settings
DynamicSettings DynamicSettings::from_quality(double q)
{
    DynamicSettings s;
    q               = std::clamp(q, 0.0, 1.0);
    s.quality       = q;
    s.smooth_time   = 4.0 * std::pow(0.1, q); // 4 s (time) .. 0.4 s (quality)
    s.rate_fraction = 1.0 - 0.5 * q;          // 100 % .. 50 % of the limits
    s.max_dev_deg   = 3.0 - 2.0 * q;          // 3 deg .. 1 deg
    return s;
}

nlohmann::json DynamicSettings::to_json() const
{
    return {{"quality", quality},           {"rate_fraction", rate_fraction}, {"smooth_time_s", smooth_time},
            {"smooth_time_min_s", smooth_min}, {"smooth_time_max_s", smooth_max}, {"max_deviation_deg", max_dev_deg},
            {"grid_dt_s", grid_dt},          {"bed_tilt_max_deg", bed_tilt_max}};
}

// ======================================================================== result
std::array<double, 4> DynamicResult::at(double tq) const
{
    // inside a smoothing window?
    auto wit = std::upper_bound(windows.begin(), windows.end(), tq, [](double v, const Window &w) { return v < w.t0; });
    if (wit != windows.begin()) {
        const Window &w = *std::prev(wit);
        const double  x = (tq - w.t0) / w.dt;
        if (x >= 0.0 && x <= double(w.v.size() - 1) + 1e-9) {
            const size_t i0 = std::min(size_t(std::floor(x)), w.v.size() - 1);
            const size_t i1 = std::min(i0 + 1, w.v.size() - 1);
            const double u  = x - double(i0);
            std::array<double, 4> o;
            for (int c = 0; c < 4; ++c)
                o[c] = (1.0 - u) * w.v[i0][c] + u * w.v[i1][c];
            return o;
        }
    }
    // between the points: linear in time (the firmware interpolates linearly within a move)
    if (t.empty())
        return {0, 0, 0, 0};
    auto it = std::upper_bound(t.begin(), t.end(), tq);
    if (it == t.begin())
        return point_values.front();
    if (it == t.end())
        return point_values.back();
    const size_t k1 = size_t(it - t.begin()), k0 = k1 - 1;
    const double d  = t[k1] - t[k0];
    const double u  = d > 1e-12 ? (tq - t[k0]) / d : 1.0;
    std::array<double, 4> o;
    for (int c = 0; c < 4; ++c)
        o[c] = (1.0 - u) * point_values[k0][c] + u * point_values[k1][c];
    return o;
}

// ======================================================================== smoothing
namespace {

using Ch = std::array<double, 4>;

// Centred moving average with a half-width of m samples. A hard end shrinks the window symmetrically
// (the end value is kept exactly), a soft end extends the signal by its end value.
void box_pass(const std::vector<double> &in, std::vector<double> &out, int m, bool hard_lo, bool hard_hi)
{
    const int N = int(in.size());
    out.resize(in.size());
    if (N == 0 || m <= 0) {
        out = in;
        return;
    }
    std::vector<double> pre(size_t(N) + 1, 0.0);
    for (int i = 0; i < N; ++i)
        pre[size_t(i) + 1] = pre[size_t(i)] + in[size_t(i)];
    auto sum = [&](int lo, int hi) {
        double s = 0.0;
        if (lo < 0) {
            s += double(-lo) * in.front();
            lo = 0;
        }
        if (hi > N - 1) {
            s += double(hi - (N - 1)) * in.back();
            hi = N - 1;
        }
        if (hi >= lo)
            s += pre[size_t(hi) + 1] - pre[size_t(lo)];
        return s;
    };
    for (int i = 0; i < N; ++i) {
        int h = m;
        if (hard_lo)
            h = std::min(h, i);
        if (hard_hi)
            h = std::min(h, N - 1 - i);
        out[size_t(i)] = sum(i - h, i + h) / double(2 * h + 1);
    }
}

double axis_angle_deg(const Vec3 &u, const Vec3 &v)
{
    return std::atan2(u.cross(v).norm(), u.dot(v)) / kDeg;
}

bool channels_differ(const Ch &a, const Ch &b)
{
    return std::abs(a[0] - b[0]) > 1e-9 || std::abs(a[1] - b[1]) > 1e-9 || std::abs(a[2] - b[2]) > 1e-12 ||
           std::abs(a[3] - b[3]) > 1e-12;
}

struct Peaks
{
    double bed_rate = 0, bed_accel = 0, bed_jerk = 0, head_rate = 0, head_accel = 0, head_jerk = 0, slider = 0;
    void merge(const Peaks &o)
    {
        bed_rate   = std::max(bed_rate, o.bed_rate);
        bed_accel  = std::max(bed_accel, o.bed_accel);
        bed_jerk   = std::max(bed_jerk, o.bed_jerk);
        head_rate  = std::max(head_rate, o.head_rate);
        head_accel = std::max(head_accel, o.head_accel);
        head_jerk  = std::max(head_jerk, o.head_jerk);
        slider     = std::max(slider, o.slider);
    }
    nlohmann::json json() const
    {
        auto r = [](double v) { return std::round(v * 1e4) / 1e4; };
        return {{"bed_tilt_rate_deg_s", r(bed_rate)},   {"bed_tilt_accel_deg_s2", r(bed_accel)},   {"bed_tilt_jerk_deg_s3", r(bed_jerk)},
                {"head_tilt_rate_deg_s", r(head_rate)}, {"head_tilt_accel_deg_s2", r(head_accel)}, {"head_tilt_jerk_deg_s3", r(head_jerk)},
                {"slider_speed_mm_s", r(slider)}};
    }
};

struct Segment
{
    size_t k0 = 0, k1 = 0; // points [k0, k1)
    double T1 = 1.0;
    bool   shrunk = false;
    // results of the last pass
    double                              dev_max = 0; // along the extrusion moves
    std::vector<std::pair<double, double>> viol;     // (time, factor > 1): limits
    std::vector<std::pair<double, double>> dev_viol; // (time, deviation / allowed > 1)
    Peaks                               peaks;
    int                                 windows = 0;
};

} // namespace

DynamicResult smooth_tilt_dynamics(const Rtcp &rtcp, const std::vector<DynPoint> &pts, const TiltLimits &lim, const DynamicSettings &set)
{
    DynamicResult r;
    const size_t  n = pts.size();
    std::vector<Ch> tgt(n);
    for (size_t k = 0; k < n; ++k)
        tgt[k] = {pts[k].A, pts[k].B, pts[k].I, pts[k].J};
    r.feed_scale.assign(n, 1.0);
    r.t.assign(n, 0.0);
    r.dev_deg.assign(n, 0.0);
    std::vector<Ch> out = tgt;

    const double fr = std::clamp(set.rate_fraction, 0.05, 1.0);
    const double L_bed_rate = fr * lim.bed_rate, L_bed_acc = fr * lim.bed_accel, L_bed_jerk = fr * lim.bed_jerk;
    const double L_head_rate = fr * lim.head_rate, L_head_acc = fr * lim.head_accel, L_head_jerk = fr * lim.head_jerk;
    const double L_slider = fr * lim.slider_speed;
    const double vmax     = std::max(1.0, lim.max_velocity);

    std::vector<Segment> segs;
    for (size_t k = 0; k < n; ++k)
        if (k == 0 || pts[k].segment_start) {
            Segment s;
            s.k0 = k;
            s.k1 = n;
            s.T1 = std::clamp(set.smooth_time, set.smooth_min, set.smooth_max);
            segs.push_back(s);
        }
    for (size_t s = 0; s + 1 < segs.size(); ++s)
        segs[s].k1 = segs[s + 1].k0;

    // ---- nominal timeline of the target (before) for the report
    auto timeline = [&](const std::vector<double> &scale) {
        std::vector<double> t(n, 0.0);
        for (size_t k = 1; k < n; ++k) {
            if (pts[k].segment_start) {
                t[k] = t[k - 1] + 1.0; // separate segment, the gap is never smoothed over
                continue;
            }
            double dur;
            if (pts[k].len > 1e-9) {
                const double v = std::min(std::max(pts[k].feed, 1e-3), vmax);
                dur            = pts[k].len / (v * scale[k]);
            } else {
                const double d_bed  = std::hypot(tgt[k][0] - tgt[k - 1][0], tgt[k][1] - tgt[k - 1][1]);
                const double d_head = axis_angle_deg(ij_to_axis(tgt[k - 1][2], tgt[k - 1][3]), ij_to_axis(tgt[k][2], tgt[k][3]));
                dur                 = std::max(d_bed / L_bed_rate, d_head / L_head_rate) / scale[k];
            }
            t[k] = t[k - 1] + std::max(dur, 1e-5);
        }
        return t;
    };
    std::vector<double> scale(n, 1.0);
    const std::vector<double> t_before = timeline(scale);
    double time_before = 0, time_angles = 0, target_rate_bed = 0, target_rate_head = 0;
    for (size_t k = 1; k < n; ++k) {
        if (pts[k].segment_start)
            continue;
        const double d = t_before[k] - t_before[k - 1];
        time_before += d;
        const double d_bed  = std::hypot(tgt[k][0] - tgt[k - 1][0], tgt[k][1] - tgt[k - 1][1]);
        const double d_head = axis_angle_deg(ij_to_axis(tgt[k - 1][2], tgt[k - 1][3]), ij_to_axis(tgt[k][2], tgt[k][3]));
        if (d_bed > 1e-9 || d_head > 1e-9)
            time_angles += d;
        if (d > 1e-12) {
            target_rate_bed  = std::max(target_rate_bed, d_bed / d);
            target_rate_head = std::max(target_rate_head, d_head / d);
        }
    }

    // ---- iterate: smooth, check, adapt
    std::vector<double> t;
    int  iter      = 0;
    bool converged = false;
    for (iter = 0; iter < std::max(1, set.max_iter); ++iter) {
        t = timeline(scale);
        out = tgt;
        r.windows.clear();
        for (auto &sg : segs) {
            sg.viol.clear();
            sg.dev_viol.clear();
            sg.dev_max = 0;
            sg.peaks   = Peaks();
            sg.windows = 0;
            if (sg.k1 - sg.k0 < 2)
                continue;
            const double T1 = sg.T1, T2 = 0.5 * T1, T3 = 0.25 * T1;
            const double W  = 0.5 * (T1 + T2 + T3);
            const double dt = std::max(1e-4, std::min(set.grid_dt, T3 / 8.0));
            // intervals in which the target changes
            std::vector<std::pair<double, double>> iv;
            for (size_t k = sg.k0 + 1; k < sg.k1; ++k)
                if (channels_differ(tgt[k], tgt[k - 1]))
                    iv.emplace_back(t[k - 1], t[k]);
            if (iv.empty())
                continue;
            std::vector<std::pair<double, double>> merged;
            for (const auto &x : iv) {
                if (!merged.empty() && x.first - merged.back().second <= 2.0 * W + 2.0 * dt)
                    merged.back().second = std::max(merged.back().second, x.second);
                else
                    merged.push_back(x);
            }
            const double ts0 = t[sg.k0], ts1 = t[sg.k1 - 1];
            size_t       kk  = sg.k0; // target pointer (monotone)
            size_t       kp  = sg.k0; // output pointer (monotone)
            for (const auto &mw : merged) {
                const double wa = std::max(ts0, mw.first - W - dt), wb = std::min(ts1, mw.second + W + dt);
                const bool   hard_lo = false, hard_hi = false; // segment ends: the signal is extended by its end value (no pinning, no derivative spikes)
                const size_t N   = std::max<size_t>(3, size_t(std::ceil((wb - wa) / dt)) + 1);
                const double dtw = (wb - wa) / double(N - 1);
                if (dtw <= 0)
                    continue;
                // sample the target (piecewise linear in time between the points)
                std::array<std::vector<double>, 4> ch;
                for (auto &c : ch)
                    c.resize(N);
                while (kk + 1 < sg.k1 && t[kk + 1] < wa)
                    ++kk;
                size_t q = kk;
                for (size_t i = 0; i < N; ++i) {
                    const double tau = wa + double(i) * dtw;
                    while (q + 1 < sg.k1 && t[q + 1] <= tau)
                        ++q;
                    Ch v;
                    if (q + 1 >= sg.k1 || tau <= t[q])
                        v = tgt[q];
                    else {
                        const double d = t[q + 1] - t[q];
                        const double u = d > 1e-12 ? std::clamp((tau - t[q]) / d, 0.0, 1.0) : 1.0;
                        for (int c = 0; c < 4; ++c)
                            v[c] = (1.0 - u) * tgt[q][c] + u * tgt[q + 1][c];
                    }
                    for (int c = 0; c < 4; ++c)
                        ch[c][i] = v[c];
                }
                const std::array<std::vector<double>, 4> raw = ch; // target on the grid (deviation check)
                // three cascaded moving averages
                const int m1 = std::max(0, int(std::lround(0.5 * T1 / dtw)));
                const int m2 = std::max(0, int(std::lround(0.5 * T2 / dtw)));
                const int m3 = std::max(0, int(std::lround(0.5 * T3 / dtw)));
                std::vector<double> tmp;
                for (auto &c : ch) {
                    box_pass(c, tmp, m1, hard_lo, hard_hi);
                    box_pass(tmp, c, m2, hard_lo, hard_hi);
                    box_pass(c, tmp, m3, hard_lo, hard_hi);
                    c.swap(tmp);
                }
                // keep the window for at()
                DynamicResult::Window win;
                win.t0 = wa;
                win.dt = dtw;
                win.v.resize(N);
                for (size_t i = 0; i < N; ++i)
                    win.v[i] = {ch[0][i], ch[1][i], ch[2][i], ch[3][i]};
                // values at the points inside the window
                while (kp < sg.k1 && t[kp] < wa)
                    ++kp;
                for (size_t k = kp; k < sg.k1 && t[k] <= wb; ++k) {
                    const double x  = (t[k] - wa) / dtw;
                    const size_t i0 = std::min(size_t(std::max(0.0, std::floor(x))), N - 1), i1 = std::min(i0 + 1, N - 1);
                    const double u  = std::clamp(x - double(i0), 0.0, 1.0);
                    for (int c = 0; c < 4; ++c)
                        out[k][c] = (1.0 - u) * ch[c][i0] + u * ch[c][i1];
                }
                r.windows.push_back(std::move(win));
                ++sg.windows;
                // derivatives over time on the grid
                Peaks pk;
                std::vector<double> fac(N, 1.0);
                std::vector<Vec3>   ax(N);
                for (size_t i = 0; i < N; ++i)
                    ax[i] = ij_to_axis(ch[2][i], ch[3][i]);
                const double rad2deg = 1.0 / kDeg;
                for (size_t i = 0; i + 1 < N; ++i) {
                    const double rb = std::hypot(ch[0][i + 1] - ch[0][i], ch[1][i + 1] - ch[1][i]) / dtw;
                    const double rh = (ax[i + 1] - ax[i]).norm() / dtw * rad2deg;
                    pk.bed_rate     = std::max(pk.bed_rate, rb);
                    pk.head_rate    = std::max(pk.head_rate, rh);
                    fac[i]          = std::max({fac[i], rb / L_bed_rate, rh / L_head_rate});
                }
                for (size_t i = 1; i + 1 < N; ++i) {
                    const double ab = std::hypot(ch[0][i + 1] - 2 * ch[0][i] + ch[0][i - 1], ch[1][i + 1] - 2 * ch[1][i] + ch[1][i - 1]) / (dtw * dtw);
                    const double ah = (ax[i + 1] - 2 * ax[i] + ax[i - 1]).norm() / (dtw * dtw) * rad2deg;
                    pk.bed_accel    = std::max(pk.bed_accel, ab);
                    pk.head_accel   = std::max(pk.head_accel, ah);
                    fac[i]          = std::max({fac[i], std::sqrt(ab / L_bed_acc), std::sqrt(ah / L_head_acc)});
                }
                for (size_t i = 1; i + 2 < N; ++i) {
                    const double jb = std::hypot(ch[0][i + 2] - 3 * ch[0][i + 1] + 3 * ch[0][i] - ch[0][i - 1],
                                                 ch[1][i + 2] - 3 * ch[1][i + 1] + 3 * ch[1][i] - ch[1][i - 1]) / (dtw * dtw * dtw);
                    const double jh = (ax[i + 2] - 3 * ax[i + 1] + 3 * ax[i] - ax[i - 1]).norm() / (dtw * dtw * dtw) * rad2deg;
                    pk.bed_jerk     = std::max(pk.bed_jerk, jb);
                    pk.head_jerk    = std::max(pk.head_jerk, jh);
                    fac[i]          = std::max({fac[i], std::cbrt(jb / L_bed_jerk), std::cbrt(jh / L_head_jerk)});
                }
                // bed slider speeds (3-PRS), sampled every ~20 ms where the bed moves
                {
                    const size_t stride = std::max<size_t>(1, size_t(std::lround(0.02 / dtw)));
                    std::array<double, 3> prev{};
                    bool has_prev = false;
                    size_t i_prev = 0;
                    for (size_t i = 0; i < N; i += stride) {
                        const BedPose bp = rtcp.bed().pose(ch[0][i], ch[1][i]);
                        if (has_prev) {
                            double vs = 0;
                            for (int l = 0; l < 3; ++l)
                                vs = std::max(vs, std::abs(bp.slider[l] - prev[l]) / (double(i - i_prev) * dtw));
                            pk.slider = std::max(pk.slider, vs);
                            const double fs = vs / L_slider;
                            for (size_t j = i_prev; j <= i; ++j)
                                fac[j] = std::max(fac[j], fs);
                        }
                        prev     = bp.slider;
                        has_prev = true;
                        i_prev   = i;
                    }
                }
                sg.peaks.merge(pk);
                for (size_t i = 0; i < N; ++i)
                    if (fac[i] > 1.0 + 1e-3)
                        sg.viol.emplace_back(wa + double(i) * dtw, fac[i]);
                // deviation of the tool axis from the target along the extrusion moves (bed frame), every ~10 ms:
                // smoothed axis vs the target of the same instant (AP8: piecewise linear between the points)
                {
                    const size_t stride = std::max<size_t>(1, size_t(std::lround(0.01 / dtw)));
                    size_t       kd     = std::max(sg.k0, kp > 0 ? kp - 1 : kp);
                    while (kd > sg.k0 && t[kd - 1] >= wa)
                        --kd;
                    for (size_t i = 0; i < N; i += stride) {
                        const double tau = wa + double(i) * dtw;
                        while (kd < sg.k1 && t[kd] < tau)
                            ++kd;
                        if (kd >= sg.k1 || kd == sg.k0 || !pts[kd].extrude)
                            continue;
                        const BedPose bs = rtcp.bed().pose(ch[0][i], ch[1][i]);
                        const BedPose bt = rtcp.bed().pose(raw[0][i], raw[1][i]);
                        const Vec3    ns = bs.R.transpose() * ij_to_axis(ch[2][i], ch[3][i]);
                        const Vec3    nt = bt.R.transpose() * ij_to_axis(raw[2][i], raw[3][i]);
                        const double  d  = axis_angle_deg(ns, nt);
                        sg.dev_max       = std::max(sg.dev_max, d);
                        if (d > set.max_dev_deg)
                            sg.dev_viol.emplace_back(tau, d / set.max_dev_deg);
                    }
                }
            }
            // deviation at the points (report, path dump)
            for (size_t k = sg.k0; k < sg.k1; ++k) {
                if (!channels_differ(out[k], tgt[k])) {
                    r.dev_deg[k] = 0.0;
                    continue;
                }
                const BedPose bp = rtcp.bed().pose(out[k][0], out[k][1]);
                const Vec3    nb = bp.R.transpose() * ij_to_axis(out[k][2], out[k][3]);
                r.dev_deg[k]     = axis_angle_deg(nb, pts[k].n_bed.normalized());
            }
        }
        // ---- adapt
        bool changed = false;
        for (auto &sg : segs) {
            if (sg.dev_max > set.max_dev_deg && sg.T1 > set.smooth_min * 1.0001) {
                sg.T1     = std::max(set.smooth_min, sg.T1 / 1.5);
                sg.shrunk = true;
                changed   = true;
                continue;
            }
            if (!sg.dev_viol.empty()) {
                // narrowest filter and still too far from the layer orientation: slow down the moves with an
                // orientation change next to the violation, so that the change happens inside them
                const double W = 0.5 * 1.75 * sg.T1;
                std::vector<double> need(n, 1.0);
                size_t k = sg.k0 + 1;
                for (const auto &v : sg.dev_viol) {
                    const double lo = v.first - W, hi = v.first + W;
                    while (k < sg.k1 && t[k] < lo)
                        ++k;
                    for (size_t j = k; j < sg.k1 && t[j - 1] <= hi; ++j)
                        if (channels_differ(tgt[j], tgt[j - 1]))
                            need[j] = std::max(need[j], std::min(10.0, v.second));
                }
                for (size_t j = sg.k0 + 1; j < sg.k1; ++j)
                    if (need[j] > 1.0 && scale[j] > 2e-4) {
                        scale[j] = std::max(1e-4, scale[j] / (1.05 * need[j]));
                        changed  = true;
                    }
                if (changed)
                    continue;
            }
            if (sg.viol.empty())
                continue;
            double smax = 1.0;
            for (const auto &v : sg.viol)
                smax = std::max(smax, v.second);
            if (!sg.shrunk && sg.T1 < set.smooth_max - 1e-9) {
                sg.T1   = std::min(set.smooth_max, sg.T1 * std::min(2.0, 1.05 * smax));
                changed = true;
                continue;
            }
            // slow down the moves around the remaining violations: the moves in which the target changes
            // (the smoothed rate is about step / max(T1, duration of the change)), else all moves there
            const double W = 0.5 * 1.75 * sg.T1;
            std::vector<double> need(n, 1.0);
            size_t k = sg.k0 + 1;
            for (const auto &v : sg.viol) {
                const double lo = v.first - W, hi = v.first + W;
                while (k < sg.k1 && t[k] < lo)
                    ++k;
                bool any = false;
                for (size_t j = k; j < sg.k1 && t[j - 1] <= hi; ++j)
                    if (channels_differ(tgt[j], tgt[j - 1])) {
                        need[j] = std::max(need[j], v.second);
                        any     = true;
                    }
                if (!any)
                    for (size_t j = k; j < sg.k1 && t[j - 1] <= hi; ++j)
                        need[j] = std::max(need[j], v.second);
            }
            for (size_t j = sg.k0 + 1; j < sg.k1; ++j)
                if (need[j] > 1.0) {
                    scale[j] = std::max(1e-4, scale[j] / (1.02 * need[j]));
                    changed  = true;
                }
        }
        if (!changed) {
            converged = true;
            break;
        }
    }

    // ---- results
    r.t            = t;
    r.feed_scale   = scale;
    r.point_values = out;
    r.A.resize(n);
    r.B.resize(n);
    r.I.resize(n);
    r.J.resize(n);
    for (size_t k = 0; k < n; ++k) {
        r.A[k] = out[k][0];
        r.B[k] = out[k][1];
        r.I[k] = out[k][2];
        r.J[k] = out[k][3];
    }
    std::sort(r.windows.begin(), r.windows.end(), [](const DynamicResult::Window &a, const DynamicResult::Window &b) { return a.t0 < b.t0; });

    Peaks  peaks;
    double dev_ext = 0, dev_all = 0, remaining = 1.0, t1_min = 1e9, t1_max = 0, tilt_max = 0;
    size_t slowed = 0, windows = 0;
    for (const auto &sg : segs) {
        peaks.merge(sg.peaks);
        dev_ext = std::max(dev_ext, sg.dev_max);
        for (const auto &v : sg.viol)
            remaining = std::max(remaining, v.second);
        if (sg.windows > 0) {
            t1_min = std::min(t1_min, sg.T1);
            t1_max = std::max(t1_max, sg.T1);
        }
        windows += size_t(sg.windows);
    }
    for (size_t k = 0; k < n; ++k) {
        dev_all = std::max(dev_all, r.dev_deg[k]);
        if (scale[k] < 1.0 - 1e-9)
            ++slowed;
    }
    // bed tilt cap of the smoothed angles (the averages stay inside the convex hull of the targets; checked anyway)
    for (size_t k = 0; k < n; ++k)
        if (channels_differ(out[k], tgt[k])) {
            const BedPose bp = rtcp.bed().pose(out[k][0], out[k][1]);
            tilt_max         = std::max(tilt_max, bp.tilt);
            if (!bp.ok || bp.tilt > set.bed_tilt_max + 1e-6) {
                r.ok    = false;
                r.error = "smoothed bed pose outside the limits at point " + std::to_string(k);
            }
        }
    double time_after = 0;
    for (size_t k = 1; k < n; ++k)
        if (!pts[k].segment_start)
            time_after += t[k] - t[k - 1];
    auto rnd = [](double v, double s = 1e4) { return std::round(v * s) / s; };
    r.report = {{"settings", set.to_json()},
                {"limits", lim.to_json()},
                {"planning_limits",
                 {{"bed_tilt_rate_deg_s", L_bed_rate}, {"bed_tilt_accel_deg_s2", L_bed_acc}, {"bed_tilt_jerk_deg_s3", L_bed_jerk},
                  {"head_tilt_rate_deg_s", L_head_rate}, {"head_tilt_accel_deg_s2", L_head_acc}, {"head_tilt_jerk_deg_s3", L_head_jerk},
                  {"slider_speed_mm_s", L_slider}}},
                {"points", n},
                {"segments", segs.size()},
                {"windows", windows},
                {"iterations", iter + (converged ? 1 : 0)},
                {"converged", converged},
                {"smooth_time_s", {{"min", windows ? rnd(t1_min) : 0.0}, {"max", rnd(t1_max)}}},
                {"peaks_smoothed", peaks.json()},
                {"target_staircase",
                 {{"bed_tilt_rate_deg_s", rnd(target_rate_bed)},
                  {"head_tilt_rate_deg_s", rnd(target_rate_head)},
                  {"note", "nominal rate of the unsmoothed AP8 target (angle step within one move); the firmware limits it and stops at the junctions"}}},
                {"remaining_limit_factor", rnd(remaining)},
                {"max_deviation_deg", {{"extrusion", rnd(dev_ext)}, {"points", rnd(dev_all)},
                                       {"note", "extrusion: along the extrusion moves vs the target of the same instant; points: at the G1 end points vs the AP8 pose"}}},
                {"max_bed_tilt_smoothed_deg", rnd(tilt_max)},
                {"slowed_moves", slowed},
                {"nominal_time_s", {{"before", rnd(time_before, 100)}, {"after", rnd(time_after, 100)}, {"with_angle_change_before", rnd(time_angles, 100)}}},
                {"ok", r.ok},
                {"error", r.error}};
    return r;
}

} // namespace D5X
} // namespace Slic3r
