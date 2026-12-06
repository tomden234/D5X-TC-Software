// D5XSlicer (D5X-TC) - toolheads: hole and pin detection, see Holes.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "Holes.hpp"

#include "libslic3r/Point.hpp"

#include <algorithm>
#include <cmath>
#include <map>
#include <numeric>
#include <set>

namespace Slic3r { namespace D5X { namespace Toolheads {

std::vector<HoleFeature> find_holes(const indexed_triangle_set &mesh, const HoleOptions &opt)
{
    std::vector<HoleFeature> out;
    const size_t             nf = mesh.indices.size();
    if (nf == 0)
        return out;

    double zlo = 1e30, zhi = -1e30, xlo = 1e30, xhi = -1e30, ylo = 1e30, yhi = -1e30;
    for (const auto &v : mesh.vertices) {
        zlo = std::min(zlo, double(v.z())); zhi = std::max(zhi, double(v.z()));
        xlo = std::min(xlo, double(v.x())); xhi = std::max(xhi, double(v.x()));
        ylo = std::min(ylo, double(v.y())); yhi = std::max(yhi, double(v.y()));
    }
    const double part_min_extent = std::min(xhi - xlo, yhi - ylo);

    // vertical faces, joined where they share an edge
    std::vector<int> parent(nf);
    std::iota(parent.begin(), parent.end(), 0);
    auto find = [&](int a) { while (parent[a] != a) a = parent[a] = parent[parent[a]]; return a; };
    std::vector<char>  vert(nf, 0);
    std::vector<Vec3d> nrm(nf, Vec3d::Zero());
    std::map<std::pair<int, int>, int> edge_face;
    for (size_t i = 0; i < nf; ++i) {
        const auto &t = mesh.indices[i];
        const Vec3d a = mesh.vertices[t[0]].cast<double>(), b = mesh.vertices[t[1]].cast<double>(), c = mesh.vertices[t[2]].cast<double>();
        Vec3d       n = (b - a).cross(c - a);
        const double len = n.norm();
        if (len < 1e-12)
            continue;
        n /= len;
        nrm[i] = n;
        if (std::abs(n.z()) > 0.15)
            continue;
        vert[i] = 1;
        for (int k = 0; k < 3; ++k) {
            const int u = t[k], w = t[(k + 1) % 3];
            const auto key = std::make_pair(std::min(u, w), std::max(u, w));
            auto it = edge_face.find(key);
            if (it == edge_face.end())
                edge_face[key] = int(i);
            else
                parent[find(int(i))] = find(it->second);
        }
    }
    std::map<int, std::vector<int>> comps;
    for (size_t i = 0; i < nf; ++i)
        if (vert[i])
            comps[find(int(i))].push_back(int(i));

    for (const auto &kv : comps) {
        std::set<int> vs;
        for (int f : kv.second)
            for (int k = 0; k < 3; ++k)
                vs.insert(mesh.indices[f][k]);
        if (int(vs.size()) < opt.min_vertices)
            continue;
        double cx = 0., cy = 0., zmin = 1e30, zmax = -1e30;
        for (int v : vs) { cx += mesh.vertices[v].x(); cy += mesh.vertices[v].y(); zmin = std::min(zmin, double(mesh.vertices[v].z())); zmax = std::max(zmax, double(mesh.vertices[v].z())); }
        cx /= double(vs.size()); cy /= double(vs.size());
        double rs = 0.;
        std::vector<double> ang, rad;
        for (int v : vs) {
            const double dx = mesh.vertices[v].x() - cx, dy = mesh.vertices[v].y() - cy, r = std::hypot(dx, dy);
            rad.push_back(r); ang.push_back(std::atan2(dy, dx)); rs += r;
        }
        const double mean = rs / double(rad.size());
        if (mean < opt.min_diameter_mm / 2. || mean > opt.max_diameter_mm / 2.)
            continue;
        double var = 0.;
        for (double r : rad) var += (r - mean) * (r - mean);
        if (std::sqrt(var / double(rad.size())) > opt.max_roundness * mean)
            continue;
        std::sort(ang.begin(), ang.end());
        double gap = ang.front() + 2. * M_PI - ang.back();
        for (size_t i = 1; i < ang.size(); ++i) gap = std::max(gap, ang[i] - ang[i - 1]);
        if (gap > M_PI / 4.) // not all the way round: an arc, not a hole
            continue;
        // normals toward the axis: a hole; away from it: a pin
        double s = 0.;
        for (int f : kv.second) {
            const auto &t = mesh.indices[f];
            const Vec3d m = (mesh.vertices[t[0]].cast<double>() + mesh.vertices[t[1]].cast<double>() + mesh.vertices[t[2]].cast<double>()) / 3.;
            s += nrm[f].x() * (cx - m.x()) + nrm[f].y() * (cy - m.y());
        }
        HoleFeature h;
        h.pin = s < 0.;
        h.cx = cx; h.cy = cy; h.z_min = zmin; h.z_max = zmax;
        h.diameter = 2. * mean;
        h.depth = zmax - zmin;
        h.through = !h.pin && zmin <= zlo + 0.05 && zmax >= zhi - 0.05;
        if (h.depth < 0.3)
            continue;
        if (h.diameter >= 0.8 * part_min_extent) // as wide as the part: its wall, not a hole
            continue;
        if (h.pin && h.diameter >= 0.7 * part_min_extent) // a ring as wide as the part is its outer wall (rim of a bowl)
            continue;
        if (h.pin && zmin <= zlo + 0.3) // a wall that stands on the bed is the outside of the part, not a pin on it
            continue;
        out.push_back(h);
    }
    // concentric holes of the same depth, diameters 5..30 % apart: a thread (crest and root) - one finding
    {
        std::vector<char> gone(out.size(), 0);
        for (size_t i = 0; i < out.size(); ++i)
            for (size_t j = 0; j < out.size(); ++j) {
                HoleFeature &a = out[i], &b = out[j];
                if (i == j || gone[i] || gone[j] || a.pin != b.pin || a.thread || b.thread || b.diameter <= a.diameter)
                    continue;
                const double ratio = (b.diameter - a.diameter) / b.diameter;
                if (std::hypot(a.cx - b.cx, a.cy - b.cy) < 0.3 && ratio >= 0.05 && ratio <= 0.3 && std::abs(a.z_min - b.z_min) < 0.5 && std::abs(a.z_max - b.z_max) < 0.5) {
                    a.thread = true; a.minor_diameter = a.diameter; a.diameter = b.diameter;
                    gone[j] = 1;
                }
            }
        std::vector<HoleFeature> kept;
        for (size_t i = 0; i < out.size(); ++i)
            if (!gone[i]) kept.push_back(out[i]);
        out.swap(kept);
    }
    if (out.size() > size_t(opt.max_features))
        out.clear();
    return out;
}

}}} // namespace Slic3r::D5X::Toolheads
