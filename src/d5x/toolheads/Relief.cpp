// D5XSlicer (DTC) - toolheads: relief detection, see Relief.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "Relief.hpp"

#include "libslic3r/Point.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <numeric>

namespace Slic3r { namespace D5X { namespace Toolheads {

namespace {

struct Patch
{
    double min_x = 1e30, min_y = 1e30, max_x = -1e30, max_y = -1e30, z = 0., area = 0.;
    bool   used = false;
    double width() const { return std::min(max_x - min_x, max_y - min_y); }
    double box_area() const { return (max_x - min_x) * (max_y - min_y); }
    bool   inside(const Patch &o, double m = 1e-3) const
    {
        return min_x >= o.min_x - m && max_x <= o.max_x + m && min_y >= o.min_y - m && max_y <= o.max_y + m;
    }
};

struct Dsu
{
    std::vector<int> p;
    explicit Dsu(size_t n) : p(n) { std::iota(p.begin(), p.end(), 0); }
    int  find(int a) { while (p[a] != a) a = p[a] = p[p[a]]; return a; }
    void join(int a, int b) { p[find(a)] = find(b); }
};

} // namespace

std::vector<ReliefFeature> find_reliefs(const indexed_triangle_set &mesh, const ReliefOptions &opt)
{
    std::vector<ReliefFeature> out;
    const size_t               nf = mesh.indices.size();
    if (nf == 0)
        return out;

    double mlo_x = 1e30, mlo_y = 1e30, mhi_x = -1e30, mhi_y = -1e30;
    for (const auto &v : mesh.vertices) {
        mlo_x = std::min(mlo_x, double(v.x())); mhi_x = std::max(mhi_x, double(v.x()));
        mlo_y = std::min(mlo_y, double(v.y())); mhi_y = std::max(mhi_y, double(v.y()));
    }
    const double mesh_box = std::max(1e-6, (mhi_x - mlo_x) * (mhi_y - mlo_y));

    // upward facing faces, joined where they share an edge and have the same height
    std::vector<char>   up(nf, 0);
    std::vector<double> area(nf, 0.), zf(nf, 0.);
    for (size_t i = 0; i < nf; ++i) {
        const auto &t = mesh.indices[i];
        const Vec3d a = mesh.vertices[t[0]].cast<double>(), b = mesh.vertices[t[1]].cast<double>(), c = mesh.vertices[t[2]].cast<double>();
        const Vec3d cr = (b - a).cross(c - a);
        const double len = cr.norm();
        if (!(len > 1e-12))
            continue;
        if (cr.z() / len > 0.98) {
            up[i]   = 1;
            area[i] = 0.5 * len;
            zf[i]   = (a.z() + b.z() + c.z()) / 3.;
        }
    }
    Dsu                                   dsu(nf);
    std::map<std::pair<int, int>, int>    edge_owner;
    for (size_t i = 0; i < nf; ++i) {
        if (!up[i])
            continue;
        const auto &t = mesh.indices[i];
        for (int e = 0; e < 3; ++e) {
            int u = t[e], v = t[(e + 1) % 3];
            if (u > v)
                std::swap(u, v);
            auto it = edge_owner.find({u, v});
            if (it == edge_owner.end())
                edge_owner[{u, v}] = int(i);
            else if (std::abs(zf[i] - zf[size_t(it->second)]) < 0.02)
                dsu.join(int(i), it->second);
        }
    }
    std::map<int, Patch> by_root;
    for (size_t i = 0; i < nf; ++i) {
        if (!up[i])
            continue;
        Patch &p = by_root[dsu.find(int(i))];
        for (int k = 0; k < 3; ++k) {
            const Vec3f &v = mesh.vertices[mesh.indices[i][k]];
            p.min_x = std::min(p.min_x, double(v.x())); p.max_x = std::max(p.max_x, double(v.x()));
            p.min_y = std::min(p.min_y, double(v.y())); p.max_y = std::max(p.max_y, double(v.y()));
        }
        p.z = zf[i];
        p.area += area[i];
    }
    std::vector<Patch> patches;
    for (auto &kv : by_root)
        patches.push_back(kv.second);

    // each small patch whose box lies inside a bigger one at another height is a relief patch
    struct Hit { Patch p; double h; bool engraved; const Patch *base; };
    std::vector<Hit> hits;
    for (const Patch &c : patches) {
        if (c.area < opt.min_patch_mm2)
            continue;
        const Patch *base = nullptr;
        bool         island = false; // an island of the surrounding level (the counter of an engraved 'O') is no relief
        for (const Patch &b : patches)
            if (&b != &c && std::abs(b.z - c.z) < 0.02 && b.area > c.area && c.inside(b) && b.area > 0.3 * b.box_area()) // a thin frame is no container
                island = true;
        if (island)
            continue;
        for (const Patch &b : patches) {
            if (&b == &c || b.area < c.area * 1.0 / opt.max_area_share || !c.inside(b))
                continue;
            const double h = std::abs(c.z - b.z);
            if (h < opt.min_height_mm || h > opt.max_height_mm)
                continue;
            if (!base || h < std::abs(c.z - base->z)) // the nearest surface around it
                base = &b;
        }
        if (base)
            hits.push_back({c, std::abs(c.z - base->z), c.z < base->z, base});
    }

    // a low patch inside a patch that is itself a relief (the hole of a letter, 'D', 'O', 'A') is no engraving
    {
        std::vector<Hit> kept;
        for (const Hit &h : hits) {
            bool inside_relief = false;
            if (h.engraved)
                for (const Hit &o : hits)
                    if (&o.p != &h.p && o.p.z == h.base->z && o.p.area == h.base->area && o.p.min_x == h.base->min_x && o.p.min_y == h.base->min_y)
                        inside_relief = true;
            if (!inside_relief)
                kept.push_back(h);
        }
        hits.swap(kept);
    }

    // group neighbouring patches of the same kind and height
    std::vector<char> done(hits.size(), 0);
    for (size_t i = 0; i < hits.size(); ++i) {
        if (done[i])
            continue;
        std::vector<size_t> group{i};
        done[i] = 1;
        for (size_t g = 0; g < group.size(); ++g)
            for (size_t j = 0; j < hits.size(); ++j) {
                if (done[j] || hits[j].engraved != hits[i].engraved || std::abs(hits[j].h - hits[i].h) > 0.3)
                    continue;
                const Patch &a = hits[group[g]].p, &b = hits[j].p;
                const double reach = 1.5 * std::min(std::max(a.max_x - a.min_x, a.max_y - a.min_y), std::max(b.max_x - b.min_x, b.max_y - b.min_y)); // by the smaller one: a big logo does not swallow a letter
                const double dx = std::max({0., a.min_x - b.max_x, b.min_x - a.max_x});
                const double dy = std::max({0., a.min_y - b.max_y, b.min_y - a.max_y});
                if (std::hypot(dx, dy) <= reach) {
                    done[j] = 1;
                    group.push_back(j);
                }
            }
        ReliefFeature f;
        f.engraved = hits[i].engraved;
        f.min_x = f.min_y = 1e30;
        f.max_x = f.max_y = -1e30;
        f.detail_mm = 1e30;
        double h = 0.;
        for (size_t k : group) {
            const Patch &p = hits[k].p;
            f.min_x = std::min(f.min_x, p.min_x); f.max_x = std::max(f.max_x, p.max_x);
            f.min_y = std::min(f.min_y, p.min_y); f.max_y = std::max(f.max_y, p.max_y);
            f.detail_mm = std::min(f.detail_mm, p.width());
            f.z = std::max(f.z, p.z);
            h += hits[k].h;
        }
        f.height  = h / double(group.size());
        f.patches = int(group.size());
        f.kind    = group.size() >= 3 ? ReliefKind::Text : ReliefKind::Logo;
        const double w = f.max_x - f.min_x, d = f.max_y - f.min_y, aspect = std::max(w, d) / std::max(1e-6, std::min(w, d));
        if (f.kind == ReliefKind::Logo && aspect >= 2. && aspect <= 8.) // letters that grew together form one patch
            f.kind = ReliefKind::Text;
        double biggest = 0.;
        for (size_t k : group) biggest = std::max(biggest, hits[k].p.area);
        const double fbox = (f.max_x - f.min_x) * (f.max_y - f.min_y);
        if (fbox > (group.size() < 3 ? opt.max_box_share : 0.75) * mesh_box)
            continue;
        if (group.size() >= 3 && fbox > opt.max_box_share * mesh_box && biggest > 0.15 * fbox) // a wide row is made of small letters, not of big pockets // as big as the part: a step or a rim, not a detail (a row of letters may span a name tag)
            continue;
        if (f.detail_mm > opt.max_detail_mm || (group.size() < 3 && f.height >= 1.9 && f.detail_mm > 8.)) // wide and deep: a pocket, not a logo
            continue;
        if (f.detail_mm < opt.min_detail_mm || group.size() > size_t(opt.max_patches)) // noise of the mesh / a grid, not letters
            continue;
        if (group.size() < 3 && aspect > 8.) // a long thin rib is geometry, not a logo or text
            continue;
        // sure: a row of small patches with the stroke width of lettering; everything else is a guess
        {
            const double cx = 0.5 * (f.min_x + f.max_x), cy = 0.5 * (f.min_y + f.max_y), mx = 0.5 * (mlo_x + mhi_x), my = 0.5 * (mlo_y + mhi_y);
            const double nx = std::abs(cx - mx) / std::max(1e-6, 0.5 * (mhi_x - mlo_x)), ny = std::abs(cy - my) / std::max(1e-6, 0.5 * (mhi_y - mlo_y));
            const bool   near_edge = std::hypot(nx, ny) > 0.85, big = fbox > 0.1 * mesh_box;
            f.sure = (group.size() >= 3 || (f.kind == ReliefKind::Text && aspect >= 2.)) && f.detail_mm <= 8. && !near_edge && !big;
        }
        out.push_back(f);
    }
    // the same detail seen twice (a two-sided stamp: engraved on one half, raised on the other; or a letter and its counter): one finding
    {
        std::vector<ReliefFeature> uniq;
        for (const ReliefFeature &f : out) {
            bool dup = false;
            for (const ReliefFeature &u : uniq) {
                const double tol = 0.15 * std::max({f.max_x - f.min_x, f.max_y - f.min_y, 2.});
                if (std::abs(u.min_x - f.min_x) <= tol && std::abs(u.max_x - f.max_x) <= tol && std::abs(u.min_y - f.min_y) <= tol && std::abs(u.max_y - f.max_y) <= tol && u.kind == f.kind)
                    dup = true;
                else if (u.engraved != f.engraved && u.kind == f.kind) { // mirrored half: same size, opposite sense
                    const double uw = u.max_x - u.min_x, ud = u.max_y - u.min_y, fw = f.max_x - f.min_x, fd = f.max_y - f.min_y;
                    if (std::abs(uw - fw) <= 0.06 * std::max(uw, fw) + 0.1 && std::abs(ud - fd) <= 0.06 * std::max(ud, fd) + 0.1 && std::abs(u.detail_mm - f.detail_mm) <= 0.1 * std::max(u.detail_mm, f.detail_mm) + 0.05)
                        dup = true;
                }
            }
            if (!dup)
                uniq.push_back(f);
        }
        out.swap(uniq);
    }
    if (out.size() > size_t(opt.max_features)) // a lithophane or a texture: a pattern over the whole surface, not logos
        out.clear();
    for (ReliefFeature &f : out) {
        for (int c = 0; c < 4; ++c) {
            f.corner[c][0] = (c & 1) ? f.max_x : f.min_x;
            f.corner[c][1] = (c & 2) ? f.max_y : f.min_y;
            f.corner[c][2] = f.z;
        }
        // preview: top-down height map of the feature's box (z buffer over all triangles)
        const double w = f.max_x - f.min_x, d = f.max_y - f.min_y, pad = 0.08 * std::max(w, d);
        const double x0 = f.min_x - pad, y0 = f.min_y - pad, W = w + 2 * pad, D = d + 2 * pad;
        const int    N  = 72;
        f.pw = std::max(8, int(std::lround(W >= D ? N : N * W / D)));
        f.ph = std::max(8, int(std::lround(D >= W ? N : N * D / W)));
        std::vector<double> zb(size_t(f.pw) * size_t(f.ph), -1e30);
        for (size_t i = 0; i < nf; ++i) {
            const auto &t = mesh.indices[i];
            const Vec3d p[3] = {mesh.vertices[t[0]].cast<double>(), mesh.vertices[t[1]].cast<double>(), mesh.vertices[t[2]].cast<double>()};
            const double tx0 = std::min({p[0].x(), p[1].x(), p[2].x()}), tx1 = std::max({p[0].x(), p[1].x(), p[2].x()});
            const double ty0 = std::min({p[0].y(), p[1].y(), p[2].y()}), ty1 = std::max({p[0].y(), p[1].y(), p[2].y()});
            if (tx1 < x0 || tx0 > x0 + W || ty1 < y0 || ty0 > y0 + D)
                continue;
            const double den = (p[1].y() - p[2].y()) * (p[0].x() - p[2].x()) + (p[2].x() - p[1].x()) * (p[0].y() - p[2].y());
            if (std::abs(den) < 1e-12)
                continue;
            const int ix0 = std::max(0, int(std::floor((tx0 - x0) / W * f.pw))), ix1 = std::min(f.pw - 1, int(std::ceil((tx1 - x0) / W * f.pw)));
            const int iy0 = std::max(0, int(std::floor((ty0 - y0) / D * f.ph))), iy1 = std::min(f.ph - 1, int(std::ceil((ty1 - y0) / D * f.ph)));
            for (int iy = iy0; iy <= iy1; ++iy)
                for (int ix = ix0; ix <= ix1; ++ix) {
                    const double px = x0 + (ix + 0.5) / f.pw * W, py = y0 + (iy + 0.5) / f.ph * D;
                    const double a = ((p[1].y() - p[2].y()) * (px - p[2].x()) + (p[2].x() - p[1].x()) * (py - p[2].y())) / den;
                    const double b = ((p[2].y() - p[0].y()) * (px - p[2].x()) + (p[0].x() - p[2].x()) * (py - p[2].y())) / den;
                    const double g = 1. - a - b;
                    if (a < -1e-9 || b < -1e-9 || g < -1e-9)
                        continue;
                    double &z = zb[size_t(iy) * size_t(f.pw) + size_t(ix)];
                    z = std::max(z, a * p[0].z() + b * p[1].z() + g * p[2].z());
                }
        }
        double zlo = 1e30, zhi = -1e30;
        for (double z : zb)
            if (z > -1e29) { zlo = std::min(zlo, z); zhi = std::max(zhi, z); }
        // image rows go top-down, the z buffer rows go along +y: the first image row is the largest y,
        // else the preview is upside down (an "M2" reads as "W2")
        f.preview.assign(zb.size(), 0);
        for (int iy = 0; iy < f.ph; ++iy)
            for (int ix = 0; ix < f.pw; ++ix) {
                const double z = zb[size_t(iy) * size_t(f.pw) + size_t(ix)];
                if (z > -1e29)
                    f.preview[size_t(f.ph - 1 - iy) * size_t(f.pw) + size_t(ix)] = (unsigned char) (zhi - zlo < 1e-6 ? 140 : 50 + 205. * (z - zlo) / (zhi - zlo));
            }
    }
    return out;
}

std::vector<ReliefFeature> find_reliefs_all(const indexed_triangle_set &mesh, const ReliefOptions &opt)
{
    std::vector<ReliefFeature> all = find_reliefs(mesh, opt);
    const Vec3d                normals[4] = {Vec3d(1, 0, 0), Vec3d(-1, 0, 0), Vec3d(0, 1, 0), Vec3d(0, -1, 0)};
    for (int s = 0; s < 4; ++s) {
        const Matrix3d R = Eigen::Quaterniond::FromTwoVectors(normals[s], Vec3d::UnitZ()).toRotationMatrix();
        indexed_triangle_set rot = mesh;
        for (auto &v : rot.vertices)
            v = (R * v.cast<double>()).cast<float>();
        double lx = 1e30, ly = 1e30, hx = -1e30, hy = -1e30;
        for (const auto &v : rot.vertices) { lx = std::min(lx, double(v.x())); hx = std::max(hx, double(v.x())); ly = std::min(ly, double(v.y())); hy = std::max(hy, double(v.y())); }
        if (std::min(hx - lx, hy - ly) < 8.) // a side that is only a few mm high or wide (the edge of a plate, a rounded end) carries no lettering
            continue;
        for (ReliefFeature f : find_reliefs(rot, opt)) {
            if (!f.sure) // on the sides only sure findings (a row of lettering); single patches there are mostly curved or faceted walls
                continue;
            f.face = s + 1;
            for (int c = 0; c < 4; ++c) {
                const Vec3d w = R.transpose() * Vec3d(f.corner[c][0], f.corner[c][1], f.corner[c][2]);
                f.corner[c][0] = w.x(); f.corner[c][1] = w.y(); f.corner[c][2] = w.z();
            }
            all.push_back(std::move(f));
        }
    }
    return all;
}

}}} // namespace Slic3r::D5X::Toolheads
