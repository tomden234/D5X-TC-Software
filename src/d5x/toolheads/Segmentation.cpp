// D5XSlicer (DTC) - toolheads: purpose of every triangle, see Segmentation.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Kept close to the reference pruefstand/erkennung.py (same steps, same names in the comments), so a
// change tuned on the test bench can be carried over line by line.
#include "Segmentation.hpp"

#include <Eigen/Dense>

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <limits>
#include <numeric>
#include <tuple>
#include <utility>
#include <vector>

namespace Slic3r { namespace D5X { namespace Toolheads {

namespace {

using V3 = Eigen::Vector3d;

constexpr double  PI_  = 3.14159265358979323846;
constexpr double  INF_ = std::numeric_limits<double>::infinity();
constexpr double  NAN_ = std::numeric_limits<double>::quiet_NaN();
constexpr uint8_t FLAT = 1, FILLET = 2, HOLE = 3, TEXT = 4, LOGO = 5, CURVED = 6;

double deg(double rad) { return rad * 180. / PI_; }
double rad(double deg_) { return deg_ * PI_ / 180.; }

// Connected components of n nodes over the pairs (a[i], b[i]). Labels 0..k-1 numbered in the order
// of the smallest member, like komponenten() in the reference.
std::vector<int> components(int n, const std::vector<int> &a, const std::vector<int> &b)
{
    std::vector<int> p(static_cast<size_t>(n));
    std::iota(p.begin(), p.end(), 0);
    auto find = [&p](int x) {
        while (p[size_t(x)] != x) {
            p[size_t(x)] = p[size_t(p[size_t(x)])];
            x            = p[size_t(x)];
        }
        return x;
    };
    for (size_t i = 0; i < a.size(); ++i) {
        const int ra = find(a[i]), rb = find(b[i]);
        if (ra != rb)
            p[size_t(std::max(ra, rb))] = std::min(ra, rb);
    }
    std::vector<int> root_label(size_t(n), -1), lab(static_cast<size_t>(n));
    int              k = 0;
    for (int i = 0; i < n; ++i) {
        const int r = find(i);
        if (root_label[size_t(r)] < 0)
            root_label[size_t(r)] = k++;
        lab[size_t(i)] = root_label[size_t(r)];
    }
    return lab;
}

int count_of(const std::vector<int> &lab) { return lab.empty() ? 0 : *std::max_element(lab.begin(), lab.end()) + 1; }

// Weighted median of `value` per group (NaN for an empty group), like gruppen_median().
std::vector<double> group_median(const std::vector<int> &g, const std::vector<double> &value, const std::vector<double> &weight, int k)
{
    std::vector<double> out(size_t(k), NAN_);
    std::vector<size_t> o(g.size());
    std::iota(o.begin(), o.end(), size_t(0));
    std::stable_sort(o.begin(), o.end(), [&](size_t x, size_t y) { return g[x] != g[y] ? g[x] < g[y] : value[x] < value[y]; });
    for (size_t s = 0; s < o.size();) {
        size_t e = s;
        double total = 0.;
        while (e < o.size() && g[o[e]] == g[o[s]])
            total += weight[o[e++]];
        double cs = 0.;
        size_t pos = e - 1;
        for (size_t i = s; i < e; ++i) {
            cs += weight[o[i]];
            if (cs >= 0.5 * total) {
                pos = i;
                break;
            }
        }
        out[size_t(g[o[s]])] = value[o[pos]];
        s = e;
    }
    return out;
}

// two unit vectors perpendicular to e (NaN for a zero e, as in the reference)
void basis_of(const V3 &e, V3 &u, V3 &w)
{
    const V3 help = std::abs(e.x()) < 0.9 ? V3(1, 0, 0) : V3(0, 1, 0);
    u = e.cross(help);
    u /= u.norm();
    w = e.cross(u);
}

double median_of(std::vector<double> v)
{
    if (v.empty())
        return NAN_;
    std::sort(v.begin(), v.end());
    const size_t h = v.size() / 2;
    return v.size() % 2 ? v[h] : 0.5 * (v[h - 1] + v[h]);
}

// ------------------------------------------------------------ mesh preparation (netz.vorbereiten)

struct Mesh
{
    std::vector<V3>                 V;
    std::vector<std::array<int, 3>> F;
    std::vector<V3>                 n, c;
    std::vector<double>             a;
    std::vector<int>                orig; // index of the triangle in the input
    std::vector<int>                f1, f2;
    std::vector<double>             ang, elen;
    std::vector<V3>                 edir;
    std::vector<char>               concave;
    int                             open = 0, nonmanifold = 0;
};

bool prepare(const indexed_triangle_set &its, Mesh &g)
{
    const size_t nv = its.vertices.size();
    if (nv == 0 || its.indices.empty())
        return false;
    std::vector<char> ok(nv);
    V3                lo = V3::Constant(INF_), hi = -lo;
    for (size_t i = 0; i < nv; ++i) {
        const V3 v = its.vertices[i].cast<double>();
        ok[i]      = std::isfinite(v.x()) && std::isfinite(v.y()) && std::isfinite(v.z());
        if (ok[i]) {
            lo = lo.cwiseMin(v);
            hi = hi.cwiseMax(v);
        }
    }
    if (!(lo.x() <= hi.x()))
        return false;
    // weld the points on a grid of 1e-7 of the diagonal
    const double tol = std::max((hi - lo).norm() * 1e-7, 1e-9);
    struct Q { int64_t x, y, z; int i; };
    std::vector<Q> q;
    q.reserve(nv);
    for (size_t i = 0; i < nv; ++i) {
        if (!ok[i])
            continue;
        const V3 v = its.vertices[i].cast<double>();
        q.push_back({int64_t(std::llround(v.x() / tol)), int64_t(std::llround(v.y() / tol)), int64_t(std::llround(v.z() / tol)), int(i)});
    }
    std::sort(q.begin(), q.end(), [](const Q &x, const Q &y) { return std::tie(x.x, x.y, x.z, x.i) < std::tie(y.x, y.y, y.z, y.i); });
    std::vector<int> inv(nv, -1);
    for (size_t i = 0; i < q.size(); ++i) {
        if (i == 0 || q[i].x != q[i - 1].x || q[i].y != q[i - 1].y || q[i].z != q[i - 1].z)
            g.V.push_back(its.vertices[size_t(q[i].i)].cast<double>());
        inv[size_t(q[i].i)] = int(g.V.size()) - 1;
    }
    // triangles: drop the ones with bad points, collapsed ones and duplicates (the first one stays)
    struct T { std::array<int, 3> s; int i; };
    std::vector<T>                  cand;
    std::vector<std::array<int, 3>> welded(its.indices.size());
    for (size_t i = 0; i < its.indices.size(); ++i) {
        const auto &t = its.indices[i];
        bool        good = true;
        for (int k = 0; k < 3; ++k) {
            if (t[k] < 0 || size_t(t[k]) >= nv || inv[size_t(t[k])] < 0)
                good = false;
            else
                welded[i][k] = inv[size_t(t[k])];
        }
        if (!good || welded[i][0] == welded[i][1] || welded[i][1] == welded[i][2] || welded[i][0] == welded[i][2])
            continue;
        std::array<int, 3> s = welded[i];
        std::sort(s.begin(), s.end());
        cand.push_back({s, int(i)});
    }
    std::sort(cand.begin(), cand.end(), [](const T &x, const T &y) { return std::tie(x.s, x.i) < std::tie(y.s, y.i); });
    std::vector<int> keep;
    for (size_t i = 0; i < cand.size(); ++i)
        if (i == 0 || cand[i].s != cand[i - 1].s)
            keep.push_back(cand[i].i);
    std::sort(keep.begin(), keep.end());

    V3 wlo = V3::Constant(INF_), whi = -wlo;
    for (const V3 &v : g.V) {
        wlo = wlo.cwiseMin(v);
        whi = whi.cwiseMax(v);
    }
    const double min2 = std::pow((whi - wlo).norm() * 1e-9, 2);
    for (int i : keep) {
        const auto &t  = welded[size_t(i)];
        const V3    cr = (g.V[size_t(t[1])] - g.V[size_t(t[0])]).cross(g.V[size_t(t[2])] - g.V[size_t(t[0])]);
        const double l = cr.norm();
        if (!(l > min2))
            continue;
        g.F.push_back(t);
        g.orig.push_back(i);
        g.n.push_back(cr / l);
        g.a.push_back(0.5 * l);
        g.c.push_back((g.V[size_t(t[0])] + g.V[size_t(t[1])] + g.V[size_t(t[2])]) / 3.);
    }
    const size_t m = g.F.size();
    if (m == 0)
        return false;

    // edges -> pairs of triangles (an edge of more than two triangles makes a chain)
    struct E { int v0, v1, f; };
    std::vector<E> es;
    es.reserve(3 * m);
    for (size_t f = 0; f < m; ++f)
        for (int k = 0; k < 3; ++k) {
            int x = g.F[f][size_t(k)], y = g.F[f][size_t((k + 1) % 3)];
            if (x > y)
                std::swap(x, y);
            es.push_back({x, y, int(f)});
        }
    std::sort(es.begin(), es.end(), [](const E &x, const E &y) { return std::tie(x.v0, x.v1, x.f) < std::tie(y.v0, y.v1, y.f); });
    for (size_t s = 0; s < es.size();) {
        size_t e = s + 1;
        while (e < es.size() && es[e].v0 == es[s].v0 && es[e].v1 == es[s].v1)
            ++e;
        if (e - s == 1)
            ++g.open;
        else if (e - s > 2)
            ++g.nonmanifold;
        for (size_t i = s; i + 1 < e; ++i) {
            const int a_ = es[i].f, b_ = es[i + 1].f;
            g.f1.push_back(a_);
            g.f2.push_back(b_);
            const double cosw = std::clamp(g.n[size_t(a_)].dot(g.n[size_t(b_)]), -1., 1.);
            g.ang.push_back(deg(std::acos(cosw)));
            g.concave.push_back(g.n[size_t(a_)].dot(g.c[size_t(b_)] - g.c[size_t(a_)]) > 0.);
            const V3     kv = g.V[size_t(es[i].v1)] - g.V[size_t(es[i].v0)];
            const double kl = kv.norm();
            g.elen.push_back(kl);
            g.edir.push_back(kv / std::max(kl, 1e-20));
        }
        s = e;
    }
    return true;
}

// ------------------------------------------------------------------------------- detection

struct Geo // result of the curved pieces, used as bases of the relief
{
    std::vector<int>    piece;
    int                 ks = 0;
    std::vector<char>   rev;
    std::vector<double> R, area;
    std::vector<V3>     axis, o3;
    std::vector<uint8_t> cls;
};

struct Planes
{
    std::vector<int>    reg;
    int                 kr = 0;
    std::vector<double> ra;
    std::vector<char>   flat;
    std::vector<V3>     mn_u, rc;
};

// Surface-of-revolution fit per group: axis from the covariance of the normals, circle of the normal
// lines across the axis, radius (concave < 0), relative residual and covered angle.
// s: group of each triangle (indexed by triangle), idx: the triangles taking part.
struct RevFit
{
    std::vector<char>   ok;
    std::vector<double> std_, R, rel, cover;
    std::vector<V3>     e, u, v;
    std::vector<double> ox, oy;
};

RevFit rev_fit(const Mesh &g, const std::vector<int> &s, const std::vector<int> &idx, int ks, const std::vector<double> &sw,
               const std::vector<V3> &ec)
{
    RevFit fit;
    // covariance of the normals, axis = the eigenvector (smallest or largest) with the least spread of n.axis
    std::vector<Eigen::Matrix3d> S(size_t(ks), Eigen::Matrix3d::Zero());
    for (int i : idx) {
        const V3 &nn = g.n[size_t(i)];
        S[size_t(s[size_t(i)])] += g.a[size_t(i)] * nn * nn.transpose();
    }
    std::vector<V3>     cand[2];
    for (int k = 0; k < ks; ++k) {
        const Eigen::Matrix3d M = S[size_t(k)] / std::max(sw[size_t(k)], 1e-30);
        Eigen::SelfAdjointEigenSolver<Eigen::Matrix3d> es(M);
        cand[0].push_back(es.eigenvectors().col(0));
        cand[1].push_back(es.eigenvectors().col(2));
    }
    std::vector<double> best_std(size_t(ks), INF_);
    std::vector<V3>     e(size_t(ks), V3::Zero());
    for (int c = 0; c < 2; ++c) {
        std::vector<double> m1(size_t(ks), 0.), m2(size_t(ks), 0.);
        for (int i : idx) {
            const int    k = s[size_t(i)];
            const double d = g.n[size_t(i)].dot(cand[c][size_t(k)]);
            m1[size_t(k)] += g.a[size_t(i)] * d;
            m2[size_t(k)] += g.a[size_t(i)] * d * d;
        }
        for (int k = 0; k < ks; ++k) {
            const double w  = std::max(sw[size_t(k)], 1e-30);
            const double mu = m1[size_t(k)] / w;
            const double sd = std::sqrt(std::max(m2[size_t(k)] / w - mu * mu, 0.));
            if (c == 0 || sd < best_std[size_t(k)]) {
                best_std[size_t(k)] = sd;
                e[size_t(k)]        = cand[c][size_t(k)];
            }
        }
    }
    std::vector<V3> u(static_cast<size_t>(ks)), v(static_cast<size_t>(ks));
    for (int k = 0; k < ks; ++k)
        basis_of(e[size_t(k)], u[size_t(k)], v[size_t(k)]);

    // point nearest to all normal lines in the plane across the axis
    struct FaceFit { double gw, dx, dy, px, py; };
    std::vector<FaceFit> ff(idx.size());
    std::vector<double>  m11(size_t(ks), 0.), m12(size_t(ks), 0.), m22(size_t(ks), 0.), b1(size_t(ks), 0.), b2(size_t(ks), 0.), sgw(size_t(ks), 0.);
    for (size_t j = 0; j < idx.size(); ++j) {
        const int    i  = idx[j], k = s[size_t(i)];
        const V3    &nn = g.n[size_t(i)];
        const V3     np = nn - nn.dot(e[size_t(k)]) * e[size_t(k)];
        const double nl = np.norm();
        FaceFit     &f  = ff[j];
        f.gw = nl > 0.05 ? g.a[size_t(i)] : 0.;
        f.dx = np.dot(u[size_t(k)]) / std::max(nl, 1e-12);
        f.dy = np.dot(v[size_t(k)]) / std::max(nl, 1e-12);
        f.px = ec[size_t(i)].dot(u[size_t(k)]);
        f.py = ec[size_t(i)].dot(v[size_t(k)]);
        m11[size_t(k)] += f.gw * (1 - f.dx * f.dx);
        m12[size_t(k)] += f.gw * (-f.dx * f.dy);
        m22[size_t(k)] += f.gw * (1 - f.dy * f.dy);
        b1[size_t(k)] += f.gw * ((1 - f.dx * f.dx) * f.px - f.dx * f.dy * f.py);
        b2[size_t(k)] += f.gw * (-f.dx * f.dy * f.px + (1 - f.dy * f.dy) * f.py);
        sgw[size_t(k)] += f.gw;
    }
    std::vector<char>   fit_ok(static_cast<size_t>(ks));
    std::vector<double> ox(static_cast<size_t>(ks)), oy(static_cast<size_t>(ks));
    for (int k = 0; k < ks; ++k) {
        const double det = m11[size_t(k)] * m22[size_t(k)] - m12[size_t(k)] * m12[size_t(k)];
        fit_ok[size_t(k)] = det > 1e-6 * std::pow(std::max(sgw[size_t(k)], 1e-30), 2);
        const double ds   = fit_ok[size_t(k)] ? det : 1.;
        ox[size_t(k)]     = (m22[size_t(k)] * b1[size_t(k)] - m12[size_t(k)] * b2[size_t(k)]) / ds;
        oy[size_t(k)]     = (m11[size_t(k)] * b2[size_t(k)] - m12[size_t(k)] * b1[size_t(k)]) / ds;
    }
    std::vector<double>              Rs(size_t(ks), 0.), res(size_t(ks), 0.);
    std::vector<std::vector<double>> theta(static_cast<size_t>(ks));
    for (size_t j = 0; j < idx.size(); ++j) {
        const int      k  = s[size_t(idx[j])];
        const FaceFit &f  = ff[j];
        const double   rx = f.px - ox[size_t(k)], ry = f.py - oy[size_t(k)];
        Rs[size_t(k)] += f.gw * (rx * f.dx + ry * f.dy);
        const double ab = std::abs(rx * f.dy - ry * f.dx);
        res[size_t(k)] += f.gw * ab * ab;
        if (f.gw > 0)
            theta[size_t(k)].push_back(deg(std::atan2(ry, rx)));
    }
    std::vector<double> R(static_cast<size_t>(ks)), rel(static_cast<size_t>(ks)), cover(size_t(ks), 0.);
    for (int k = 0; k < ks; ++k) {
        const double w = std::max(sgw[size_t(k)], 1e-30);
        R[size_t(k)]   = Rs[size_t(k)] / w;
        rel[size_t(k)] = std::sqrt(res[size_t(k)] / w) / std::max(std::abs(R[size_t(k)]), 1e-9);
        auto &th = theta[size_t(k)];
        if (th.empty())
            continue;
        std::sort(th.begin(), th.end());
        double gap = th.front() + 360. - th.back();
        for (size_t i = 1; i < th.size(); ++i)
            gap = std::max(gap, th[i] - th[i - 1]);
        cover[size_t(k)] = 360. - gap;
    }
    fit.ok    = std::move(fit_ok);
    fit.std_  = std::move(best_std);
    fit.R     = std::move(R);
    fit.rel   = std::move(rel);
    fit.cover = std::move(cover);
    fit.e     = std::move(e);
    fit.u     = std::move(u);
    fit.v     = std::move(v);
    fit.ox    = std::move(ox);
    fit.oy    = std::move(oy);
    return fit;
}

void curved_pieces(const Mesh &g, const SegmentParams &P, std::vector<uint8_t> &labels, Segmentation &out, const Planes &pl,
                   const std::vector<char> &krumm, const std::vector<char> &km, const std::vector<int> &unit, const std::vector<V3> &ec,
                   Geo &geo)
{
    const size_t m  = g.F.size();
    const int    ks = geo.ks;
    const auto  &s  = geo.piece;
    std::vector<int> idx;
    for (size_t i = 0; i < m; ++i)
        if (krumm[i])
            idx.push_back(int(i));
    std::vector<double> sw(size_t(ks), 0.);
    std::vector<int>    cnt(size_t(ks), 0);
    for (int i : idx) {
        sw[size_t(s[size_t(i)])] += g.a[size_t(i)];
        ++cnt[size_t(s[size_t(i)])];
    }

    // edge radius between units (independent of the resolution for facets)
    std::vector<double> r_edge(size_t(ks), INF_);
    {
        std::vector<int>    grp;
        std::vector<double> rv, wv;
        for (size_t e = 0; e < g.f1.size(); ++e) {
            const int e1 = g.f1[e], e2 = g.f2[e];
            if (!km[e] || unit[size_t(e1)] == unit[size_t(e2)] || !(g.ang[e] > 0.05))
                continue;
            V3 d = ec[size_t(e2)] - ec[size_t(e1)];
            d -= d.dot(g.edir[e]) * g.edir[e];
            grp.push_back(s[size_t(e1)]);
            rv.push_back(d.norm() / rad(g.ang[e]));
            wv.push_back(g.elen[e]);
        }
        const auto med = group_median(grp, rv, wv, ks);
        for (int k = 0; k < ks; ++k)
            r_edge[size_t(k)] = std::isnan(med[size_t(k)]) ? INF_ : med[size_t(k)];
    }

    const RevFit fit = rev_fit(g, s, idx, ks, sw, ec);
    const std::vector<double> &R = fit.R, &cover = fit.cover, &ox = fit.ox, &oy = fit.oy;
    const std::vector<V3>     &e = fit.e, &u = fit.u, &v = fit.v;

    geo.rev.assign(size_t(ks), 0);
    geo.cls.assign(size_t(ks), 0);
    std::vector<char>   hole(static_cast<size_t>(ks)), fillet(static_cast<size_t>(ks));
    std::vector<double> radius(static_cast<size_t>(ks));
    for (int k = 0; k < ks; ++k) {
        const bool rv = fit.ok[size_t(k)] && fit.std_[size_t(k)] <= P.rev_tol && fit.rel[size_t(k)] <= P.fit_tol && cnt[size_t(k)] >= 3;
        const bool h  = rv && R[size_t(k)] < 0 && cover[size_t(k)] >= P.hole_cover_deg && 2 * std::abs(R[size_t(k)]) <= P.hole_dmax_mm;
        radius[size_t(k)] = rv ? std::abs(R[size_t(k)]) : r_edge[size_t(k)];
        const bool f  = !h && radius[size_t(k)] <= P.fillet_rmax_mm && !(rv && cover[size_t(k)] > P.fillet_cover_deg);
        const bool empty = !rv && !std::isfinite(r_edge[size_t(k)]);
        geo.rev[size_t(k)] = rv;
        hole[size_t(k)]    = h;
        fillet[size_t(k)]  = f;
        geo.cls[size_t(k)] = empty ? 0 : h ? HOLE : f ? FILLET : CURVED;
    }
    for (int i : idx) {
        uint8_t c = geo.cls[size_t(s[size_t(i)])];
        if (c == 0 && pl.flat[size_t(pl.reg[size_t(i)])])
            c = FLAT; // small planes without curvature information
        labels[size_t(i)] = c;
    }

    geo.R    = R;
    geo.axis = e;
    geo.area = sw;
    geo.o3.resize(static_cast<size_t>(ks));
    for (int k = 0; k < ks; ++k)
        geo.o3[size_t(k)] = ox[size_t(k)] * u[size_t(k)] + oy[size_t(k)] * v[size_t(k)];

    // count the holes: pieces on one axis (bore + countersink) are one hole
    std::vector<int> lk;
    for (int k = 0; k < ks && lk.size() < 300; ++k)
        if (hole[size_t(k)])
            lk.push_back(k);
    if (!lk.empty()) {
        std::vector<V3> el(lk.size());
        for (size_t i = 0; i < lk.size(); ++i) {
            const V3 &x = e[size_t(lk[i])];
            el[i]       = x * (x.z() + 1e-9 >= 0 ? 1. : -1.);
        }
        std::vector<int> ii, jj;
        for (size_t i = 0; i < lk.size(); ++i)
            for (size_t j = i + 1; j < lk.size(); ++j) {
                if (!(std::abs(el[i].dot(el[j])) > 0.999))
                    continue;
                V3 d = geo.o3[size_t(lk[i])] - geo.o3[size_t(lk[j])];
                d -= d.dot(el[i]) * el[i];
                if (d.norm() < 0.2 * std::min(std::abs(R[size_t(lk[i])]), std::abs(R[size_t(lk[j])])) + 0.05) {
                    ii.push_back(int(i));
                    jj.push_back(int(j));
                }
            }
        const auto grp = components(int(lk.size()), ii, jj);
        for (int z = 0; z < count_of(grp); ++z) {
            int best = -1, parts = 0;
            for (size_t i = 0; i < lk.size(); ++i)
                if (grp[i] == z) {
                    ++parts;
                    if (best < 0 || std::abs(R[size_t(lk[i])]) < std::abs(R[size_t(best)]))
                        best = lk[i];
                }
            SegHole h;
            h.diameter  = 2 * std::abs(R[size_t(best)]);
            h.cover_deg = cover[size_t(best)];
            for (int c = 0; c < 3; ++c)
                h.axis[c] = e[size_t(best)][c];
            h.parts = parts;
            out.holes.push_back(h);
        }
    }
    for (int k = 0; k < ks && out.fillets.size() < 500; ++k)
        if (fillet[size_t(k)])
            out.fillets.push_back({radius[size_t(k)], sw[size_t(k)]});
}

void relief(const Mesh &g, const SegmentParams &P, std::vector<uint8_t> &labels, Segmentation &out, const Planes &pl, const Geo *geo, double total)
{
    const size_t m  = g.F.size();
    const int    kr = pl.kr;
    const double base_min = std::max(P.base_min_mm2, P.base_min_share * total);
    // islands: planes bordered only concave (pocket floor) or only convex (plateau)
    std::vector<double> border(size_t(kr), 0.), border_cc(size_t(kr), 0.);
    for (size_t e = 0; e < g.f1.size(); ++e) {
        const int r1 = pl.reg[size_t(g.f1[e])], r2 = pl.reg[size_t(g.f2[e])];
        if (r1 == r2 || !(g.ang[e] >= 20))
            continue;
        border[size_t(r1)] += g.elen[e];
        border[size_t(r2)] += g.elen[e];
        if (g.concave[e]) {
            border_cc[size_t(r1)] += g.elen[e];
            border_cc[size_t(r2)] += g.elen[e];
        }
    }
    double largest = 0.;
    for (int k = 0; k < kr; ++k)
        if (pl.flat[size_t(k)])
            largest = std::max(largest, pl.ra[size_t(k)]);
    std::vector<int> bid(m, -1);
    for (size_t i = 0; i < m; ++i) {
        const int  r      = pl.reg[i];
        const bool island = border[size_t(r)] > 0 && (border_cc[size_t(r)] >= 0.95 * border[size_t(r)] || border_cc[size_t(r)] <= 0.05 * border[size_t(r)]);
        if (pl.flat[size_t(r)] && pl.ra[size_t(r)] >= base_min && !(island && pl.ra[size_t(r)] < P.base_island * largest))
            bid[i] = r;
    }
    // bases: planes (region number), cylinders of large radius (kr + piece number)
    std::vector<char>   b_cyl(size_t(kr), 0);
    std::vector<V3>     b_n = pl.mn_u, b_p = pl.rc;
    std::vector<double> b_R(size_t(kr), 0.);
    int                 nbas = kr;
    if (geo) {
        for (size_t i = 0; i < m; ++i) {
            const int st = geo->piece[i];
            if (st < 0 || bid[i] >= 0)
                continue;
            if (geo->rev[size_t(st)] && geo->R[size_t(st)] > 0 && geo->area[size_t(st)] >= base_min && geo->R[size_t(st)] >= P.cyl_rmin_mm &&
                geo->cls[size_t(st)] == CURVED)
                bid[i] = kr + st;
        }
        nbas = kr + geo->ks;
        b_cyl.resize(size_t(nbas), 1);
        b_n.insert(b_n.end(), geo->axis.begin(), geo->axis.end());
        b_p.insert(b_p.end(), geo->o3.begin(), geo->o3.end());
        b_R.insert(b_R.end(), geo->R.begin(), geo->R.end());
    }
    std::vector<char> kand(m);
    bool              any_kand = false, any_base = false;
    for (size_t i = 0; i < m; ++i) {
        kand[i] = bid[i] < 0 && labels[i] != HOLE;
        any_kand |= bool(kand[i]);
        any_base |= bid[i] >= 0;
    }
    if (!any_kand || !any_base)
        return;
    std::vector<int> idx, local(m, -1);
    for (size_t i = 0; i < m; ++i)
        if (kand[i]) {
            local[i] = int(idx.size());
            idx.push_back(int(i));
        }
    std::vector<int> ea, eb;
    for (size_t e = 0; e < g.f1.size(); ++e)
        if (kand[size_t(g.f1[e])] && kand[size_t(g.f2[e])]) {
            ea.push_back(local[size_t(g.f1[e])]);
            eb.push_back(local[size_t(g.f2[e])]);
        }
    const auto cl = components(int(idx.size()), ea, eb);
    const int  kc = count_of(cl);
    std::vector<int> clus(m, -1);
    for (size_t j = 0; j < idx.size(); ++j)
        clus[size_t(idx[j])] = cl[j];
    // the bordering base with the longest common edge (ties: the lower base number)
    std::vector<std::pair<int64_t, double>> pairs;
    for (size_t e = 0; e < g.f1.size(); ++e)
        for (int side = 0; side < 2; ++side) {
            const int x = side ? g.f2[e] : g.f1[e], y = side ? g.f1[e] : g.f2[e];
            if (kand[size_t(x)] && bid[size_t(y)] >= 0)
                pairs.push_back({int64_t(clus[size_t(x)]) * (nbas + 1) + bid[size_t(y)], g.elen[e]});
        }
    if (pairs.empty())
        return;
    std::sort(pairs.begin(), pairs.end(), [](const auto &x, const auto &y) { return x.first < y.first; });
    std::vector<int>    cbasis(size_t(kc), -1);
    std::vector<double> cbest(size_t(kc), -1.);
    for (size_t s = 0; s < pairs.size();) {
        size_t e   = s;
        double sum = 0.;
        while (e < pairs.size() && pairs[e].first == pairs[s].first)
            sum += pairs[e++].second;
        const int c = int(pairs[s].first / (nbas + 1)), b = int(pairs[s].first % (nbas + 1));
        if (sum > cbest[size_t(c)]) {
            cbest[size_t(c)]  = sum;
            cbasis[size_t(c)] = b;
        }
        s = e;
    }

    // heights over the base (plane: distance, cylinder: radius - R), local base normal, extent in the base
    std::vector<double> hmax(size_t(kc), -INF_), hmin(size_t(kc), INF_);
    std::vector<V3>     nsum(size_t(kc), V3::Zero());
    std::vector<V3>     nloc(idx.size());
    std::vector<double> habs(idx.size(), 0.); // largest |height| of the triangle's corners
    for (size_t j = 0; j < idx.size(); ++j) {
        const int    i  = idx[j], fc = cl[j];
        const int    bf = std::max(cbasis[size_t(fc)], 0);
        const bool   zy = b_cyl[size_t(bf)];
        const V3    &bn = b_n[size_t(bf)], &bp = b_p[size_t(bf)];
        for (int k = 0; k < 3; ++k) {
            const V3     d  = g.V[size_t(g.F[size_t(i)][size_t(k)])] - bp;
            const double he = d.dot(bn);
            const double h  = zy ? (d - he * bn).norm() - b_R[size_t(bf)] : he;
            hmax[size_t(fc)] = std::max(hmax[size_t(fc)], h);
            hmin[size_t(fc)] = std::min(hmin[size_t(fc)], h);
            habs[j]          = std::max(habs[j], std::abs(h));
        }
        V3 dc = g.c[size_t(i)] - bp;
        dc -= dc.dot(bn) * bn;
        dc /= std::max(dc.norm(), 1e-12);
        nloc[j] = zy ? dc : bn;
        nsum[size_t(fc)] += g.a[size_t(i)] * nloc[j];
    }
    std::vector<double> ausd(static_cast<size_t>(kc)), L(static_cast<size_t>(kc)), cu(static_cast<size_t>(kc)), cw(static_cast<size_t>(kc));
    std::vector<int>    sign(static_cast<size_t>(kc));
    std::vector<V3>     bu(static_cast<size_t>(kc)), bw(static_cast<size_t>(kc));
    for (int k = 0; k < kc; ++k) {
        ausd[size_t(k)] = hmax[size_t(k)] - hmin[size_t(k)];
        sign[size_t(k)] = std::abs(hmax[size_t(k)]) >= std::abs(hmin[size_t(k)]) ? 1 : -1;
        V3 nb = nsum[size_t(k)] / std::max(nsum[size_t(k)].norm(), 1e-12);
        if (!nb.allFinite())
            nb = V3(0, 0, 1);
        basis_of(nb, bu[size_t(k)], bw[size_t(k)]);
    }
    std::vector<double> umin(size_t(kc), INF_), umax(size_t(kc), -INF_), wmin(size_t(kc), INF_), wmax(size_t(kc), -INF_);
    std::vector<double> sg(size_t(kc), 0.), mu(size_t(kc), 0.), mw(size_t(kc), 0.);
    for (size_t j = 0; j < idx.size(); ++j) {
        const int i = idx[j], fc = cl[j];
        for (int k = 0; k < 3; ++k) {
            const V3    &p  = g.V[size_t(g.F[size_t(i)][size_t(k)])];
            const double pu = p.dot(bu[size_t(fc)]), pw = p.dot(bw[size_t(fc)]);
            umin[size_t(fc)] = std::min(umin[size_t(fc)], pu);
            umax[size_t(fc)] = std::max(umax[size_t(fc)], pu);
            wmin[size_t(fc)] = std::min(wmin[size_t(fc)], pw);
            wmax[size_t(fc)] = std::max(wmax[size_t(fc)], pw);
            const double gw = g.a[size_t(i)] / 3;
            sg[size_t(fc)] += gw;
            mu[size_t(fc)] += gw * pu;
            mw[size_t(fc)] += gw * pw;
        }
    }
    for (int k = 0; k < kc; ++k) {
        L[size_t(k)]  = std::hypot(umax[size_t(k)] - umin[size_t(k)], wmax[size_t(k)] - wmin[size_t(k)]);
        cu[size_t(k)] = 0.5 * (umin[size_t(k)] + umax[size_t(k)]);
        cw[size_t(k)] = 0.5 * (wmin[size_t(k)] + wmax[size_t(k)]);
        mu[size_t(k)] /= std::max(sg[size_t(k)], 1e-30);
        mw[size_t(k)] /= std::max(sg[size_t(k)], 1e-30);
    }
    // rotated bounding rectangle (main axes of the points in the base)
    std::vector<double> suu(size_t(kc), 0.), sww(size_t(kc), 0.), suw(size_t(kc), 0.);
    auto for_points = [&](auto &&fn) {
        for (size_t j = 0; j < idx.size(); ++j) {
            const int i = idx[j], fc = cl[j];
            for (int k = 0; k < 3; ++k) {
                const V3 &p = g.V[size_t(g.F[size_t(i)][size_t(k)])];
                fn(fc, g.a[size_t(i)] / 3, p.dot(bu[size_t(fc)]) - mu[size_t(fc)], p.dot(bw[size_t(fc)]) - mw[size_t(fc)]);
            }
        }
    };
    for_points([&](int fc, double gw, double du, double dw) {
        suu[size_t(fc)] += gw * du * du;
        sww[size_t(fc)] += gw * dw * dw;
        suw[size_t(fc)] += gw * du * dw;
    });
    std::vector<double> phi(static_cast<size_t>(kc));
    for (int k = 0; k < kc; ++k)
        phi[size_t(k)] = 0.5 * std::atan2(2 * suw[size_t(k)], suu[size_t(k)] - sww[size_t(k)]);
    std::vector<double> e1(size_t(kc), -INF_), e1n(size_t(kc), INF_), e2(size_t(kc), -INF_), e2n(size_t(kc), INF_);
    for_points([&](int fc, double, double du, double dw) {
        const double cp = std::cos(phi[size_t(fc)]), sp = std::sin(phi[size_t(fc)]);
        const double p1 = du * cp + dw * sp, p2 = -du * sp + dw * cp;
        e1[size_t(fc)]  = std::max(e1[size_t(fc)], p1);
        e1n[size_t(fc)] = std::min(e1n[size_t(fc)], p1);
        e2[size_t(fc)]  = std::max(e2[size_t(fc)], p2);
        e2n[size_t(fc)] = std::min(e2n[size_t(fc)], p2);
    });
    // faces at the height of the base (the inside of P, O, A; an island in engraved text) are not part of the letter
    std::vector<char>   on_base(idx.size());
    std::vector<double> afp(size_t(kc), 0.), awand(size_t(kc), 0.);
    for (size_t j = 0; j < idx.size(); ++j) {
        const double dn = std::abs(g.n[size_t(idx[j])].dot(nloc[j]));
        on_base[j]      = habs[j] <= P.base_level_tol_mm && dn > 0.95;
        if (dn > 0.95 && !on_base[j])
            afp[size_t(cl[j])] += g.a[size_t(idx[j])];
        if (dn < 0.5)
            awand[size_t(cl[j])] += g.a[size_t(idx[j])];
    }
    std::vector<double> komplex(static_cast<size_t>(kc)), fill(static_cast<size_t>(kc)), stroke(static_cast<size_t>(kc));
    std::vector<char>   valid(static_cast<size_t>(kc));
    for (int k = 0; k < kc; ++k) {
        const double ext1 = e1[size_t(k)] - e1n[size_t(k)], ext2 = e2[size_t(k)] - e2n[size_t(k)];
        const double umf  = awand[size_t(k)] / std::max(ausd[size_t(k)], 1e-9);
        komplex[size_t(k)] = umf / std::max(2 * (ext1 + ext2), 1e-9);
        fill[size_t(k)]    = afp[size_t(k)] / std::max(ext1 * ext2, 1e-12);
        stroke[size_t(k)]  = 2 * afp[size_t(k)] / std::max(umf, 1e-12);
        valid[size_t(k)]   = cbasis[size_t(k)] >= 0 && ausd[size_t(k)] >= P.relief_hmin_mm && ausd[size_t(k)] <= P.relief_hmax_mm && afp[size_t(k)] > 0 &&
                           awand[size_t(k)] > 0 && L[size_t(k)] <= P.logo_lmax_mm && L[size_t(k)] > ausd[size_t(k)];
    }

    // text: groups of similar neighbouring patches on the same base
    std::vector<char> is_text(size_t(kc), 0);
    std::vector<int>  kandt;
    for (int k = 0; k < kc; ++k)
        if (valid[size_t(k)] && L[size_t(k)] <= P.glyph_lmax_mm)
            kandt.push_back(k);
    if (int(kandt.size()) >= P.text_nmin) {
        std::vector<int64_t> gid(kandt.size());
        for (size_t i = 0; i < kandt.size(); ++i)
            gid[i] = int64_t(cbasis[size_t(kandt[i])]) * 2 + (sign[size_t(kandt[i])] > 0);
        std::vector<int64_t> gids = gid;
        std::sort(gids.begin(), gids.end());
        gids.erase(std::unique(gids.begin(), gids.end()), gids.end());
        for (int64_t G : gids) {
            std::vector<int> mitg;
            for (size_t i = 0; i < kandt.size(); ++i)
                if (gid[i] == G)
                    mitg.push_back(kandt[i]);
            if (int(mitg.size()) < P.text_nmin || mitg.size() > 1500)
                continue;
            std::vector<int> ii, jj;
            for (size_t x = 0; x < mitg.size(); ++x)
                for (size_t y = x + 1; y < mitg.size(); ++y) {
                    const int    a_ = mitg[x], b_ = mitg[y];
                    const double dist = std::hypot(cu[size_t(a_)] - cu[size_t(b_)], cw[size_t(a_)] - cw[size_t(b_)]);
                    const double ref  = std::max(L[size_t(a_)], L[size_t(b_)]);
                    const double hrat = std::max(ausd[size_t(a_)], ausd[size_t(b_)]) / std::max(std::min(ausd[size_t(a_)], ausd[size_t(b_)]), 1e-9);
                    if (dist <= P.text_gap * ref && hrat <= 1.6) {
                        ii.push_back(int(x));
                        jj.push_back(int(y));
                    }
                }
            const auto lab = components(int(mitg.size()), ii, jj);
            for (int z = 0; z < count_of(lab); ++z) {
                std::vector<int> t;
                for (size_t x = 0; x < mitg.size(); ++x)
                    if (lab[x] == z)
                        t.push_back(mitg[x]);
                if (int(t.size()) < P.text_nmin)
                    continue;
                // outliers (a logo next to the text): size and stroke width
                std::vector<double> lt, st;
                for (int k : t) {
                    lt.push_back(L[size_t(k)]);
                    st.push_back(stroke[size_t(k)]);
                }
                const double ml = median_of(lt), ms = median_of(st);
                std::vector<int> keep;
                for (int k : t)
                    if (L[size_t(k)] <= ml * P.text_outlier && L[size_t(k)] >= ml / P.text_outlier &&
                        std::abs(stroke[size_t(k)] / std::max(ms, 1e-9) - 1) <= P.text_stroke_tol)
                        keep.push_back(k);
                t.swap(keep);
                if (int(t.size()) < P.text_nmin)
                    continue;
                const double nt = double(t.size());
                if (t.size() >= 3) { // text stands in a line, studs of a grid fill an area
                    double mx = 0., my = 0.;
                    for (int k : t) {
                        mx += cu[size_t(k)];
                        my += cw[size_t(k)];
                    }
                    mx /= nt;
                    my /= nt;
                    double sxx = 0., syy = 0., sxy = 0.;
                    for (int k : t) {
                        const double dx = cu[size_t(k)] - mx, dy = cw[size_t(k)] - my;
                        sxx += dx * dx;
                        syy += dy * dy;
                        sxy += dx * dy;
                    }
                    sxx /= nt - 1;
                    syy /= nt - 1;
                    sxy /= nt - 1;
                    const double tr = 0.5 * (sxx + syy), dd = std::sqrt(std::max(0.25 * (sxx - syy) * (sxx - syy) + sxy * sxy, 0.));
                    const double ev0 = tr - dd, ev1 = tr + dd;
                    if (std::sqrt(std::max(ev0, 0.) / std::max(ev1, 1e-12)) > P.text_line)
                        continue;
                }
                double lm = 0., am = 0.;
                for (int k : t) {
                    lm += L[size_t(k)];
                    am += afp[size_t(k)];
                }
                lm /= nt;
                am /= nt;
                double lv = 0., av = 0.;
                for (int k : t) {
                    lv += (L[size_t(k)] - lm) * (L[size_t(k)] - lm);
                    av += (afp[size_t(k)] - am) * (afp[size_t(k)] - am);
                }
                const double cv      = std::sqrt(lv / nt) / std::max(lm, 1e-9);
                const double variety = std::sqrt(av / nt) / std::max(am, 1e-9);
                if (cv <= P.text_cv_max && variety >= P.text_variety) {
                    std::vector<double> h, sz, sk;
                    for (int k : t) {
                        is_text[size_t(k)] = 1;
                        h.push_back(ausd[size_t(k)]);
                        sz.push_back(L[size_t(k)]);
                        sk.push_back(stroke[size_t(k)]);
                    }
                    out.texts.push_back({int(t.size()), median_of(h), median_of(sz), median_of(sk), sign[size_t(t[0])] > 0});
                }
            }
        }
    }
    std::vector<char> is_logo(size_t(kc), 0);
    for (int k = 0; k < kc; ++k) {
        is_logo[size_t(k)] = valid[size_t(k)] && !is_text[size_t(k)] && (komplex[size_t(k)] >= P.logo_complex || fill[size_t(k)] <= P.logo_fill) &&
                             L[size_t(k)] >= P.logo_lmin_mm;
        if (is_logo[size_t(k)] && out.logos.size() < 100)
            out.logos.push_back({L[size_t(k)], komplex[size_t(k)], fill[size_t(k)], stroke[size_t(k)], sign[size_t(k)] > 0});
    }
    bool any_relief = false;
    for (size_t j = 0; j < idx.size(); ++j) {
        if (on_base[j])
            continue;
        if (is_text[size_t(cl[j])])
            labels[size_t(idx[j])] = TEXT;
        else if (is_logo[size_t(cl[j])])
            labels[size_t(idx[j])] = LOGO;
        else
            continue;
        any_relief = true;
    }
    // holes that border only text/logo (the middle of a gear logo) belong to the relief
    if (!any_relief)
        return;
    std::vector<int> li, lok(m, -1);
    for (size_t i = 0; i < m; ++i)
        if (labels[i] == HOLE) {
            lok[i] = int(li.size());
            li.push_back(int(i));
        }
    if (li.empty())
        return;
    ea.clear();
    eb.clear();
    for (size_t e = 0; e < g.f1.size(); ++e)
        if (labels[size_t(g.f1[e])] == HOLE && labels[size_t(g.f2[e])] == HOLE) {
            ea.push_back(lok[size_t(g.f1[e])]);
            eb.push_back(lok[size_t(g.f2[e])]);
        }
    const auto lc = components(int(li.size()), ea, eb);
    const int  nl = count_of(lc);
    std::vector<std::array<double, PURPOSE_COUNT>> an(static_cast<size_t>(nl));
    for (auto &x : an)
        x.fill(0.);
    for (size_t e = 0; e < g.f1.size(); ++e)
        for (int side = 0; side < 2; ++side) {
            const int x = side ? g.f2[e] : g.f1[e], y = side ? g.f1[e] : g.f2[e];
            if (labels[size_t(x)] == HOLE && labels[size_t(y)] != HOLE)
                an[size_t(lc[size_t(lok[size_t(x)])])][labels[size_t(y)]] += g.elen[e];
        }
    std::vector<uint8_t> target(size_t(nl), 0);
    for (int k = 0; k < nl; ++k) {
        const auto  &r   = an[size_t(k)];
        const double sum = std::accumulate(r.begin(), r.end(), 0.);
        // (the reference also takes over hole pieces without any other neighbour; those stay holes here)
        if (sum > 0 && r[TEXT] + r[LOGO] >= 0.5 * sum)
            target[size_t(k)] = r[TEXT] >= r[LOGO] ? TEXT : LOGO;
    }
    for (size_t j = 0; j < li.size(); ++j)
        if (target[size_t(lc[j])])
            labels[size_t(li[j])] = target[size_t(lc[j])];
}

} // namespace

const char *purpose_name(Purpose p)
{
    switch (p) {
    case Purpose::Flat: return "Fläche";
    case Purpose::Fillet: return "Rundung";
    case Purpose::Hole: return "Loch";
    case Purpose::Text: return "Schrift";
    case Purpose::Logo: return "Logo";
    case Purpose::Curved: return "Krümmung";
    default: return "unbekannt";
    }
}

const char *purpose_colour(Purpose p)
{
    static const char *c[PURPOSE_COUNT] = {"#888888", "#9aa5b1", "#2f9e44", "#1971c2", "#e8590c", "#c2255c", "#f2c94c"};
    const int i = int(p);
    return i >= 0 && i < PURPOSE_COUNT ? c[i] : c[0];
}

double Segmentation::finest_stroke() const
{
    double f = 0.;
    for (const SegText &t : texts)
        if (t.stroke > 0 && (f == 0. || t.stroke < f))
            f = t.stroke;
    for (const SegLogo &l : logos)
        if (l.stroke > 0 && (f == 0. || l.stroke < f))
            f = l.stroke;
    return f;
}

Segmentation segment(const indexed_triangle_set &its, const SegmentParams &P)
{
    Segmentation out;
    out.purpose.assign(its.indices.size(), Purpose::Unknown);
    Mesh g;
    if (!prepare(its, g))
        return out;
    out.open_edges        = g.open;
    out.nonmanifold_edges = g.nonmanifold;
    const size_t m  = g.F.size();
    const size_t ne = g.f1.size();
    const auto  &f1 = g.f1, &f2 = g.f2;
    std::vector<uint8_t> labels(m, 0);
    const double total = std::accumulate(g.a.begin(), g.a.end(), 0.);

    // ---- A) planes
    Planes pl;
    {
        std::vector<int> ea, eb;
        for (size_t e = 0; e < ne; ++e)
            if (g.ang[e] < P.flat_deg) {
                ea.push_back(f1[e]);
                eb.push_back(f2[e]);
            }
        pl.reg = components(int(m), ea, eb);
    }
    const int kr = pl.kr = count_of(pl.reg);
    const auto &reg = pl.reg;
    pl.ra.assign(size_t(kr), 0.);
    std::vector<V3> mn(size_t(kr), V3::Zero()), cs(size_t(kr), V3::Zero());
    for (size_t i = 0; i < m; ++i) {
        pl.ra[size_t(reg[i])] += g.a[i];
        mn[size_t(reg[i])] += g.a[i] * g.n[i];
        cs[size_t(reg[i])] += g.a[i] * g.c[i];
    }
    pl.mn_u.resize(static_cast<size_t>(kr));
    pl.rc.resize(static_cast<size_t>(kr));
    for (int k = 0; k < kr; ++k) {
        pl.mn_u[size_t(k)] = mn[size_t(k)] / std::max(mn[size_t(k)].norm(), 1e-30);
        pl.rc[size_t(k)]   = cs[size_t(k)] / std::max(pl.ra[size_t(k)], 1e-30);
    }
    std::vector<double> max_dev(size_t(kr), 0.);
    for (size_t i = 0; i < m; ++i)
        max_dev[size_t(reg[i])] = std::max(max_dev[size_t(reg[i])], deg(std::acos(std::clamp(g.n[i].dot(pl.mn_u[size_t(reg[i])]), -1., 1.))));
    pl.flat.resize(static_cast<size_t>(kr));
    for (int k = 0; k < kr; ++k)
        pl.flat[size_t(k)] = max_dev[size_t(k)] <= P.plane_tol_deg;
    // strips of a faceted curve (a bore of 16 strips) are flat as well, but belong to the curve:
    // many flat bends on the border and about as wide as their neighbours
    std::vector<double> rand_all(size_t(kr), 0.), rand_flat(size_t(kr), 0.);
    for (size_t e = 0; e < ne; ++e) {
        const int r1 = reg[size_t(f1[e])], r2 = reg[size_t(f2[e])];
        if (r1 == r2)
            continue;
        rand_all[size_t(r1)] += g.elen[e];
        rand_all[size_t(r2)] += g.elen[e];
        if (g.ang[e] < P.sharp_deg) {
            rand_flat[size_t(r1)] += g.elen[e];
            rand_flat[size_t(r2)] += g.elen[e];
        }
    }
    std::vector<double> width(static_cast<size_t>(kr));
    for (int k = 0; k < kr; ++k)
        width[size_t(k)] = rand_flat[size_t(k)] > 0 ? 2 * pl.ra[size_t(k)] / std::max(rand_flat[size_t(k)], 1e-30) : INF_;
    std::vector<double> nb_width;
    {
        std::vector<int>    grp;
        std::vector<double> val, wt;
        for (size_t e = 0; e < ne; ++e) {
            const int r1 = reg[size_t(f1[e])], r2 = reg[size_t(f2[e])];
            if (r1 == r2 || !(g.ang[e] < P.sharp_deg))
                continue;
            grp.push_back(r1); val.push_back(width[size_t(r2)]); wt.push_back(g.elen[e]);
            grp.push_back(r2); val.push_back(width[size_t(r1)]); wt.push_back(g.elen[e]);
        }
        nb_width = group_median(grp, val, wt, kr);
    }
    std::vector<char> big_flat(static_cast<size_t>(kr));
    for (int k = 0; k < kr; ++k) {
        const double nbw   = std::isnan(nb_width[size_t(k)]) ? 0. : nb_width[size_t(k)];
        const bool   facet = rand_flat[size_t(k)] >= P.facet_border * std::max(rand_all[size_t(k)], 1e-30) && rand_flat[size_t(k)] > 0 &&
                           width[size_t(k)] <= P.facet_ratio * nbw;
        big_flat[size_t(k)] = pl.flat[size_t(k)] && pl.ra[size_t(k)] >= P.plane_min_mm2 && !facet;
    }
    std::vector<int> unit(m);
    std::vector<V3>  ec(m);
    for (size_t i = 0; i < m; ++i) {
        const bool fl = pl.flat[size_t(reg[i])];
        unit[i]       = fl ? reg[i] : kr + int(i); // radius unit: a flat region as a whole, else the triangle
        ec[i]         = fl ? pl.rc[size_t(reg[i])] : g.c[i];
    }

    // ---- A2) cylinders and cones made of irregular sliver triangles (CAD exports): the strips differ
    // too much in width for the facet rule. When a smooth surface (no sharp edge) made of several planes
    // fits a surface of revolution as a whole, its planes are facets. No plane may be a large part of it.
    {
        std::vector<int> ea, eb;
        for (size_t e = 0; e < ne; ++e)
            if (g.ang[e] < P.sharp_deg) {
                ea.push_back(f1[e]);
                eb.push_back(f2[e]);
            }
        const auto smooth = components(int(m), ea, eb);
        const int  kg     = count_of(smooth);
        std::vector<int> sreg(size_t(kr), 0); // a plane lies inside one smooth surface (flat_deg < sharp_deg)
        std::vector<double> sa(size_t(kg), 0.), largest(size_t(kg), 0.);
        for (size_t i = 0; i < m; ++i) {
            sreg[size_t(reg[i])] = smooth[i];
            sa[size_t(smooth[i])] += g.a[i];
        }
        std::vector<int> planes(size_t(kg), 0);
        for (int k = 0; k < kr; ++k)
            if (big_flat[size_t(k)]) {
                ++planes[size_t(sreg[size_t(k)])];
                largest[size_t(sreg[size_t(k)])] = std::max(largest[size_t(sreg[size_t(k)])], pl.ra[size_t(k)]);
            }
        std::vector<int> grp(size_t(kg), -1);
        int              kk = 0;
        for (int k = 0; k < kg; ++k)
            if (planes[size_t(k)] >= 6 && largest[size_t(k)] <= 0.25 * sa[size_t(k)])
                grp[size_t(k)] = kk++;
        if (kk > 0) {
            std::vector<int>    sg(m, -1), idx;
            std::vector<double> swg(size_t(kk), 0.);
            for (size_t i = 0; i < m; ++i)
                if (grp[size_t(smooth[i])] >= 0) {
                    sg[i] = grp[size_t(smooth[i])];
                    idx.push_back(int(i));
                    swg[size_t(sg[i])] += g.a[i];
                }
            const RevFit fit = rev_fit(g, sg, idx, kk, swg, ec);
            for (int i : idx) {
                const int k = sg[size_t(i)];
                if (fit.ok[size_t(k)] && fit.std_[size_t(k)] <= P.rev_tol && fit.rel[size_t(k)] <= std::min(P.fit_tol, 0.07) &&
                    fit.cover[size_t(k)] >= P.fillet_cover_deg && width[size_t(reg[size_t(i)])] <= 0.35 * std::abs(fit.R[size_t(k)]))
                    big_flat[size_t(reg[size_t(i)])] = 0; // only narrow strips (under 20° of the circumference)
            }
        }
    }
    for (size_t i = 0; i < m; ++i)
        if (big_flat[size_t(reg[i])])
            labels[i] = FLAT;

    // ---- B) curved pieces
    std::vector<char> krumm(m), km(ne);
    for (size_t i = 0; i < m; ++i)
        krumm[i] = !big_flat[size_t(reg[i])];
    for (size_t e = 0; e < ne; ++e)
        km[e] = krumm[size_t(f1[e])] && krumm[size_t(f2[e])] && g.ang[e] < P.sharp_deg;
    Geo  geo;
    bool has_geo = false;
    {
        geo.piece.assign(m, -1);
        std::vector<int> idx, local(m, -1), ea, eb;
        for (size_t i = 0; i < m; ++i)
            if (krumm[i]) {
                local[i] = int(idx.size());
                idx.push_back(int(i));
            }
        for (size_t e = 0; e < ne; ++e)
            if (km[e]) {
                ea.push_back(local[size_t(f1[e])]);
                eb.push_back(local[size_t(f2[e])]);
            }
        if (!idx.empty()) {
            const auto lab = components(int(idx.size()), ea, eb);
            for (size_t j = 0; j < idx.size(); ++j)
                geo.piece[size_t(idx[j])] = lab[j];
            geo.ks = count_of(lab);
        }
        if (geo.ks > 0) {
            curved_pieces(g, P, labels, out, pl, krumm, km, unit, ec, geo);
            has_geo = true;
        }
    }

    // ---- D1) bottoms of holes: planes bordered almost only by hole
    {
        std::vector<double> border(size_t(kr), 0.), at_hole(size_t(kr), 0.);
        for (size_t e = 0; e < ne; ++e) {
            const int r1 = reg[size_t(f1[e])], r2 = reg[size_t(f2[e])];
            if (r1 == r2)
                continue;
            border[size_t(r1)] += g.elen[e];
            border[size_t(r2)] += g.elen[e];
            if (labels[size_t(f2[e])] == HOLE)
                at_hole[size_t(r1)] += g.elen[e];
            if (labels[size_t(f1[e])] == HOLE)
                at_hole[size_t(r2)] += g.elen[e];
        }
        std::vector<char> bottom(static_cast<size_t>(kr));
        for (int k = 0; k < kr; ++k)
            bottom[size_t(k)] = pl.flat[size_t(k)] && border[size_t(k)] > 0 && at_hole[size_t(k)] >= 0.9 * border[size_t(k)] && pl.ra[size_t(k)] < 0.25 * total;
        for (size_t i = 0; i < m; ++i)
            if (bottom[size_t(reg[i])])
                labels[i] = HOLE;
    }

    // ---- C) relief: text and logos
    relief(g, P, labels, out, pl, has_geo ? &geo : nullptr, total);

    // ---- D2) smooth unclear triangles
    for (int pass = 0; pass < P.smooth_passes; ++pass) {
        std::vector<std::array<double, PURPOSE_COUNT>> votes(m);
        bool any = false;
        for (auto &v : votes)
            v.fill(0.);
        for (size_t e = 0; e < ne; ++e)
            for (int side = 0; side < 2; ++side) {
                const int x = side ? f2[e] : f1[e], y = side ? f1[e] : f2[e];
                if (labels[size_t(x)] == 0 && labels[size_t(y)] > 0) {
                    votes[size_t(x)][labels[size_t(y)]] += g.elen[e];
                    any = true;
                }
            }
        if (!any)
            break;
        for (size_t i = 0; i < m; ++i) {
            if (labels[i] != 0)
                continue;
            const auto best = std::max_element(votes[i].begin(), votes[i].end());
            if (*best > 0)
                labels[i] = uint8_t(best - votes[i].begin());
        }
    }
    for (size_t i = 0; i < m; ++i)
        if (labels[i] == 0)
            labels[i] = pl.flat[size_t(reg[i])] ? FLAT : CURVED;

    for (size_t i = 0; i < m; ++i) {
        out.purpose[size_t(g.orig[i])] = Purpose(labels[i]);
        out.area[labels[i]] += g.a[i];
    }
    return out;
}

}}} // namespace Slic3r::D5X::Toolheads
