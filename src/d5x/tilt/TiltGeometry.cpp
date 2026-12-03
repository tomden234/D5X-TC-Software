// D5XSlicer (D5X-TC) - geometry of tilted regions: plane cuts, rigid region frames, transition fans (AP8).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "d5x/tilt/TiltGeometry.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <map>
#include <sstream>

#include "libslic3r/ClipperUtils.hpp"
#include "libslic3r/ExPolygon.hpp"
#include "libslic3r/TriangleMeshSlicer.hpp"

namespace Slic3r {
namespace D5X {

static inline Vec3 vd(const stl_vertex &v) { return Vec3(double(v.x()), double(v.y()), double(v.z())); }
static inline stl_vertex vf(const Vec3 &v) { return stl_vertex(float(v.x()), float(v.y()), float(v.z())); }

indexed_triangle_set transformed(const indexed_triangle_set &its, const Mat3 &R, const Vec3 &t)
{
    indexed_triangle_set out;
    out.indices = its.indices;
    out.vertices.reserve(its.vertices.size());
    for (const stl_vertex &v : its.vertices)
        out.vertices.push_back(vf(R * vd(v) + t));
    if (R.determinant() < 0)
        for (auto &f : out.indices)
            std::swap(f[1], f[2]);
    return out;
}

indexed_triangle_set cut_by_plane(const indexed_triangle_set &its, const Vec3 &p, const Vec3 &n, bool keep_positive)
{
    // rotate so that n -> ez and p -> origin, cut at z = 0, rotate back
    const Mat3 Rn = rot_from_n(n.normalized()).transpose();
    indexed_triangle_set local = transformed(its, Rn, -(Rn * p));
    indexed_triangle_set upper, lower;
    cut_mesh(local, 0.f, keep_positive ? &upper : nullptr, keep_positive ? nullptr : &lower, true);
    const indexed_triangle_set &kept = keep_positive ? upper : lower;
    return transformed(kept, Rn.transpose(), p);
}

indexed_triangle_set subdivided(const indexed_triangle_set &its_in, double max_edge, size_t max_triangles)
{
    indexed_triangle_set its = its_in;
    const double         me2 = max_edge * max_edge;
    for (int pass = 0; pass < 64; ++pass) {
        std::map<std::pair<int, int>, int> mid;
        auto key = [](int a, int b) { return a < b ? std::make_pair(a, b) : std::make_pair(b, a); };
        for (const auto &f : its.indices)
            for (int e = 0; e < 3; ++e) {
                const int a = f[e], b = f[(e + 1) % 3];
                if ((vd(its.vertices[a]) - vd(its.vertices[b])).squaredNorm() > me2) {
                    auto k = key(a, b);
                    if (mid.find(k) == mid.end()) {
                        mid[k] = int(its.vertices.size());
                        its.vertices.push_back(vf(0.5 * (vd(its.vertices[a]) + vd(its.vertices[b]))));
                    }
                }
            }
        if (mid.empty())
            break;
        std::vector<stl_triangle_vertex_indices> out;
        out.reserve(its.indices.size() * 3);
        for (const auto &f : its.indices) {
            int m[3];
            int nsplit = 0;
            for (int e = 0; e < 3; ++e) {
                auto it = mid.find(key(f[e], f[(e + 1) % 3]));
                m[e]    = it == mid.end() ? -1 : it->second;
                nsplit += m[e] >= 0;
            }
            if (nsplit == 0) {
                out.push_back(f);
            } else if (nsplit == 3) {
                out.emplace_back(f[0], m[0], m[2]);
                out.emplace_back(m[0], f[1], m[1]);
                out.emplace_back(m[2], m[1], f[2]);
                out.emplace_back(m[0], m[1], m[2]);
            } else {
                // rotate the triangle so that the split edges come first: edge 0 = (a, b) always split
                int r = 0;
                if (nsplit == 1)
                    r = m[0] >= 0 ? 0 : (m[1] >= 0 ? 1 : 2);
                else
                    r = m[2] < 0 ? 0 : (m[0] < 0 ? 1 : 2); // unsplit edge becomes edge 2 = (c, a)
                const int a = f[r], b = f[(r + 1) % 3], c = f[(r + 2) % 3];
                const int mab = m[r], mbc = m[(r + 1) % 3];
                if (nsplit == 1) {
                    out.emplace_back(a, mab, c);
                    out.emplace_back(mab, b, c);
                } else {
                    out.emplace_back(a, mab, mbc);
                    out.emplace_back(mab, b, mbc);
                    out.emplace_back(a, mbc, c);
                }
            }
        }
        its.indices.swap(out);
        if (its.indices.size() > max_triangles)
            break;
    }
    return its;
}

double volume(const indexed_triangle_set &its)
{
    double v = 0;
    for (const auto &f : its.indices) {
        const Vec3 a = vd(its.vertices[f[0]]), b = vd(its.vertices[f[1]]), c = vd(its.vertices[f[2]]);
        v += a.dot(b.cross(c));
    }
    return v / 6.0;
}

std::vector<Vec3> plane_section_points(const indexed_triangle_set &its, const Vec3 &p, const Vec3 &n_in)
{
    const Vec3        n = n_in.normalized();
    std::vector<Vec3> pts;
    for (const auto &f : its.indices)
        for (int e = 0; e < 3; ++e) {
            const Vec3   a  = vd(its.vertices[f[e]]), b = vd(its.vertices[f[(e + 1) % 3]]);
            const double da = n.dot(a - p), db = n.dot(b - p);
            if ((da <= 0 && db > 0) || (da > 0 && db <= 0)) {
                const double t = da / (da - db);
                pts.push_back(a + t * (b - a));
            }
        }
    return pts;
}

// ---------------------------------------------------------------------------- fan
Vec3 FanFrame::normal(double psi) const { return std::cos(psi) * e_n + std::sin(psi) * e_w; }
Vec3 FanFrame::radial(double psi) const { return -std::cos(psi) * e_w + std::sin(psi) * e_n; }

Vec3 FanFrame::to_slab(const Vec3 &x) const
{
    const Vec3   v   = x - h;
    const double s   = v.dot(e_l);
    const double a   = -v.dot(e_w);
    const double b   = v.dot(e_n);
    const double r   = std::hypot(a, b);
    const double psi = std::atan2(b, a);
    return Vec3(r, -s, r_ref * psi) + offset;
}

Vec3 FanFrame::to_bed(const Vec3 &slab) const
{
    const Vec3   q   = slab - offset;
    const double r   = q.x();
    const double s   = -q.y();
    const double psi = q.z() / r_ref;
    return h + r * radial(psi) + s * e_l;
}

bool make_fan(const Vec3 &d_prev_in, const Vec3 &d_next_in, double start_offset, const std::vector<Vec3> &section,
              double margin, double h_nominal, double h_min, double h_max, FanFrame &fan, std::string &msg)
{
    const Vec3 d_prev = d_prev_in.normalized(), d_next = d_next_in.normalized();
    const Vec3 cr     = d_prev.cross(d_next);
    if (cr.norm() < 1e-9) {
        msg = "build directions are parallel, no transition needed";
        return false;
    }
    if (section.empty()) {
        msg = "the part does not cross the start plane of the transition";
        return false;
    }
    fan       = FanFrame();
    fan.e_n   = d_prev;
    fan.e_l   = cr.normalized();
    fan.e_w   = fan.e_l.cross(fan.e_n);
    fan.delta = std::atan2(cr.norm(), d_prev.dot(d_next));
    double w_max = -std::numeric_limits<double>::max(), w_min = std::numeric_limits<double>::max(), s_sum = 0;
    for (const Vec3 &p : section) {
        w_max = std::max(w_max, p.dot(fan.e_w));
        w_min = std::min(w_min, p.dot(fan.e_w));
        s_sum += p.dot(fan.e_l);
    }
    const double width = w_max - w_min;
    if (margin < 0) {
        // thickness ratio r_max / r_min <= h_max / h_min with r_min ~ margin, r_max ~ margin + width
        const double ratio = h_max / std::max(h_min, 1e-3);
        margin = std::max(2.0, 1.15 * width / std::max(ratio - 1.0, 0.1));
    }
    fan.h = start_offset * fan.e_n + (w_max + margin) * fan.e_w + (s_sum / double(section.size())) * fan.e_l;
    // provisional layer count from the start section (refined by fit_fan_layers)
    fan.r_min  = margin;
    fan.r_max  = margin + width;
    fan.layers = std::max(1, int(std::lround(0.5 * (fan.r_min + fan.r_max) * fan.delta / h_nominal)));
    fan.r_ref  = h_nominal / (fan.delta / fan.layers);
    std::ostringstream os;
    os << "fan " << fan.delta / kDeg << " deg, hinge margin " << margin << " mm";
    msg = os.str();
    (void) h_min;
    return true;
}

bool fit_fan_layers(FanFrame &fan, const indexed_triangle_set &fan_volume, double h_nominal, double h_min, double h_max,
                    std::string &msg)
{
    if (fan_volume.vertices.empty()) {
        msg = "empty transition volume";
        return false;
    }
    double r_min = std::numeric_limits<double>::max(), r_max = 0, a_min = std::numeric_limits<double>::max();
    for (const stl_vertex &vf_ : fan_volume.vertices) {
        const Vec3   v = vd(vf_) - fan.h;
        const double a = -v.dot(fan.e_w), b = v.dot(fan.e_n);
        const double r = std::hypot(a, b);
        r_min          = std::min(r_min, r);
        r_max          = std::max(r_max, r);
        a_min          = std::min(a_min, a);
    }
    std::ostringstream os;
    if (a_min < -1e-3 && r_min < 1e-3) {
        msg = "the hinge line lies inside the part";
        return false;
    }
    const double N_lo = std::ceil(r_max * fan.delta / h_max - 1e-9);
    const double N_hi = std::floor(r_min * fan.delta / h_min + 1e-9);
    fan.r_min = r_min;
    fan.r_max = r_max;
    if (N_lo > N_hi || r_min <= 1e-6) {
        os << "layer thickness range: r " << r_min << " .. " << r_max << " mm needs " << N_lo << " .. " << N_hi << " layers";
        msg = os.str();
        return false;
    }
    const double N_nom = std::round(0.5 * (r_min + r_max) * fan.delta / h_nominal);
    fan.layers         = int(std::clamp(N_nom, std::max(1.0, N_lo), N_hi));
    fan.r_ref          = h_nominal / (fan.delta / fan.layers);
    os << "fan " << fan.delta / kDeg << " deg in " << fan.layers << " layers, r " << r_min << " .. " << r_max
       << " mm, thickness " << fan.thickness(r_min) << " .. " << fan.thickness(r_max) << " mm";
    msg = os.str();
    return true;
}

bool build_transition(const indexed_triangle_set &remaining, const Vec3 &d_prev_in, const Vec3 &d_next_in, double c, double margin,
                      double h_nominal, double h_min, double h_max, double max_edge, FanFrame &fan, indexed_triangle_set &fan_volume,
                      indexed_triangle_set &rest, std::string &msg)
{
    const Vec3              d_prev = d_prev_in.normalized(), d_next = d_next_in.normalized();
    const Vec3              p0      = c * d_prev;
    const std::vector<Vec3> section = plane_section_points(remaining, p0, d_prev);
    const indexed_triangle_set upper = cut_by_plane(remaining, p0, d_prev, true);
    for (int attempt = 0; attempt < 12; ++attempt) {
        if (!make_fan(d_prev, d_next, c, section, margin, h_nominal, h_min, h_max, fan, msg))
            return false;
        double w_max = -1e30;
        for (const Vec3 &p : section)
            w_max = std::max(w_max, p.dot(fan.e_w));
        const double used_margin = (fan.h - p0).dot(fan.e_w) - w_max;
        indexed_triangle_set fv = cut_by_plane(upper, fan.h, d_next, false);
        indexed_triangle_set fs = subdivided(fv, max_edge);
        if (fit_fan_layers(fan, fs, h_nominal, h_min, h_max, msg)) {
            fan_volume = std::move(fs);
            rest       = cut_by_plane(upper, fan.h, d_next, true);
            std::ostringstream os;
            os << msg << ", hinge margin " << std::round(used_margin * 10.0) / 10.0 << " mm";
            msg = os.str();
            return true;
        }
        // widen the hinge margin by 40 % and try again
        margin = std::max(2.0, used_margin) * 1.4;
    }
    msg = "transition cannot be built: " + msg;
    return false;
}

bool build_transition_to(const indexed_triangle_set &remaining, const Vec3 &d_prev_in, const Vec3 &d_next_in, double c_delta,
                         double margin, double h_nominal, double h_min, double h_max, double max_edge,
                         const std::function<double(double)> &snap_down, FanFrame &fan, indexed_triangle_set &fan_volume,
                         indexed_triangle_set &rest, double &c0, std::string &msg)
{
    const Vec3 d_prev = d_prev_in.normalized(), d_next = d_next_in.normalized();
    const Vec3 cr     = d_prev.cross(d_next);
    if (cr.norm() < 1e-9) {
        msg = "build directions are parallel, no transition needed";
        return false;
    }
    FanFrame base;
    base.e_n   = d_prev;
    base.e_l   = cr.normalized();
    base.e_w   = base.e_l.cross(base.e_n);
    base.delta = std::atan2(cr.norm(), d_prev.dot(d_next));
    const double sd = std::sin(base.delta), cd = std::cos(base.delta);
    // the part below the end plane decides where the hinge may lie (outside it, on the +e_w side)
    double w_max = -1e30, w_min = 1e30, s_sum = 0;
    size_t n = 0;
    for (const stl_vertex &v : remaining.vertices) {
        const Vec3 p = vd(v);
        if (p.dot(d_next) > c_delta + 1e-6)
            continue;
        w_max = std::max(w_max, p.dot(base.e_w));
        w_min = std::min(w_min, p.dot(base.e_w));
        s_sum += p.dot(base.e_l);
        ++n;
    }
    if (n == 0) {
        msg = "no part below the end plane of the transition";
        return false;
    }
    const double ratio = h_max / std::max(h_min, 1e-3);
    if (margin < 0)
        margin = std::max(2.0, 1.15 * (w_max - w_min) / std::max(ratio - 1.0, 0.1));
    for (int attempt = 0; attempt < 12; ++attempt, margin *= 1.4) {
        double w_h  = w_max + margin;
        const double c0s = snap_down((c_delta - w_h * sd) / cd);
        if (!std::isfinite(c0s)) {
            std::ostringstream os;
            os << "no room for the transition below the band: it would have to start at "
               << (c_delta - w_h * sd) / cd << " mm along the previous direction (hinge margin " << margin << " mm)";
            msg = os.str();
            return false;
        }
        w_h = (c_delta - c0s * cd) / sd; // hinge exactly on both planes
        const Vec3 p0 = c0s * d_prev;
        double w_sec = -1e30;
        for (const Vec3 &p : plane_section_points(remaining, p0, d_prev))
            w_sec = std::max(w_sec, p.dot(base.e_w));
        if (w_sec > w_h - 0.5)
            continue; // hinge inside the start section: more margin
        fan   = base;
        fan.h = c0s * d_prev + w_h * base.e_w + (s_sum / double(n)) * base.e_l;
        const indexed_triangle_set upper = cut_by_plane(remaining, p0, d_prev, true);
        indexed_triangle_set       fs    = subdivided(cut_by_plane(upper, fan.h, d_next, false), max_edge);
        if (fit_fan_layers(fan, fs, h_nominal, h_min, h_max, msg)) {
            fan_volume = std::move(fs);
            rest       = cut_by_plane(upper, fan.h, d_next, true);
            c0         = c0s;
            std::ostringstream os;
            os << msg << ", starts at " << std::round(c0s * 100.0) / 100.0 << " mm, hinge margin "
               << std::round((w_h - w_max) * 10.0) / 10.0 << " mm";
            msg = os.str();
            return true;
        }
    }
    msg = "transition cannot be built: " + msg;
    return false;
}

double band_end_offset(const indexed_triangle_set &part, double z_from, const Vec3 &d_prev, const Vec3 &d_next_in, std::string &rule)
{
    const Vec3 d_next = d_next_in.normalized();
    const Vec3 cr     = d_prev.normalized().cross(d_next);
    const Vec3 e_w    = cr.norm() > 1e-12 ? Vec3(cr.normalized().cross(d_prev.normalized())) : Vec3::UnitX();
    // dense samples of the part just above z_from (section points of a subdivided copy + vertices)
    const indexed_triangle_set sub = subdivided(part, 2.0, 2000000);
    std::vector<Vec3>          up  = plane_section_points(sub, Vec3(0, 0, z_from + 0.05), Vec3::UnitZ());
    for (const stl_vertex &v : sub.vertices)
        if (v.z() >= z_from - 1e-4 && v.z() <= z_from + 0.3)
            up.push_back(vd(v));
    if (up.empty())
        return std::numeric_limits<double>::quiet_NaN();
    // support from below: section 0.5 mm under z_from, grown by 0.4 mm
    const std::vector<ExPolygons> below = slice_mesh_ex(part, {float(z_from - 0.5)});
    const ExPolygons grown = below.empty() ? ExPolygons() : offset_ex(below.front(), float(scaled(0.4)));
    double c_over = std::numeric_limits<double>::max(), w_max = -1e30;
    for (const Vec3 &q : up) {
        w_max = std::max(w_max, q.dot(e_w));
        const Point pt(scaled(q.x()), scaled(q.y()));
        bool supported = false;
        for (const ExPolygon &ex : grown)
            if (ex.contains(pt)) {
                supported = true;
                break;
            }
        if (!supported)
            c_over = std::min(c_over, q.dot(d_next));
    }
    if (c_over < std::numeric_limits<double>::max()) {
        rule = "end plane through the lowest point of the overhang starting at z_from";
        return c_over;
    }
    double c_lead = std::numeric_limits<double>::max();
    for (const Vec3 &q : up)
        if (q.dot(e_w) >= w_max - 0.5)
            c_lead = std::min(c_lead, q.dot(d_next));
    rule = "end plane through the leading edge of the section at z_from (no overhang starts there)";
    return c_lead;
}

indexed_triangle_set fan_to_slab(const indexed_triangle_set &fan_volume, const FanFrame &fan)
{
    indexed_triangle_set out = fan_volume;
    for (stl_vertex &v : out.vertices)
        v = vf(fan.to_slab(vd(v)));
    return out;
}

} // namespace D5X
} // namespace Slic3r
