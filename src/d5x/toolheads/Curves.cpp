// D5XSlicer (D5X-TC) - toolheads: rounded surface detection, see Curves.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "Curves.hpp"

#include "libslic3r/Point.hpp"

#include <algorithm>
#include <cmath>
#include <map>
#include <numeric>

namespace Slic3r { namespace D5X { namespace Toolheads {

std::vector<CurveFeature> find_curves(const indexed_triangle_set &mesh, const CurveOptions &opt)
{
    std::vector<CurveFeature> out;
    const size_t              nf = mesh.indices.size();
    if (nf == 0)
        return out;
    std::vector<Vec3d>  nrm(nf, Vec3d::Zero());
    std::vector<double> area(nf, 0.), slope(nf, 90.);
    std::vector<char>   cand(nf, 0);
    for (size_t i = 0; i < nf; ++i) {
        const auto &t = mesh.indices[i];
        const Vec3d a = mesh.vertices[t[0]].cast<double>(), b = mesh.vertices[t[1]].cast<double>(), c = mesh.vertices[t[2]].cast<double>();
        Vec3d       n = (b - a).cross(c - a);
        const double len = n.norm();
        if (len < 1e-12) continue;
        area[i] = 0.5 * len;
        nrm[i]  = n / len;
        slope[i] = std::acos(std::min(1.0, std::max(-1.0, nrm[i].z()))) * 180. / M_PI; // 0 = facing up
        cand[i]  = nrm[i].z() > 0 && slope[i] >= opt.min_slope_deg && slope[i] <= opt.max_slope_deg;
    }
    std::vector<int> parent(nf);
    std::iota(parent.begin(), parent.end(), 0);
    auto find = [&](int a) { while (parent[a] != a) a = parent[a] = parent[parent[a]]; return a; };
    std::map<std::pair<int, int>, int> edge_face;
    const double cos_step = std::cos(opt.max_step_deg * M_PI / 180.);
    for (size_t i = 0; i < nf; ++i) {
        if (!cand[i]) continue;
        const auto &t = mesh.indices[i];
        for (int k = 0; k < 3; ++k) {
            const int u = t[k], w = t[(k + 1) % 3];
            const auto key = std::make_pair(std::min(u, w), std::max(u, w));
            auto it = edge_face.find(key);
            if (it == edge_face.end())
                edge_face[key] = int(i);
            else if (nrm[i].dot(nrm[it->second]) >= cos_step)
                parent[find(int(i))] = find(it->second);
        }
    }
    struct Acc { double area = 0., x0 = 1e30, y0 = 1e30, x1 = -1e30, y1 = -1e30, z0 = 1e30, z1 = -1e30, s0 = 90., s1 = 0.; int faces = 0; };
    std::map<int, Acc> comps;
    for (size_t i = 0; i < nf; ++i) {
        if (!cand[i]) continue;
        Acc &a = comps[find(int(i))];
        a.area += area[i]; ++a.faces;
        a.s0 = std::min(a.s0, slope[i]); a.s1 = std::max(a.s1, slope[i]);
        for (int k = 0; k < 3; ++k) {
            const auto &v = mesh.vertices[mesh.indices[i][k]];
            a.x0 = std::min(a.x0, double(v.x())); a.x1 = std::max(a.x1, double(v.x()));
            a.y0 = std::min(a.y0, double(v.y())); a.y1 = std::max(a.y1, double(v.y()));
            a.z0 = std::min(a.z0, double(v.z())); a.z1 = std::max(a.z1, double(v.z()));
        }
    }
    for (const auto &kv : comps) {
        const Acc &a = kv.second;
        if (a.area < opt.min_area_mm2 || a.faces < 6 || a.s1 - a.s0 < opt.min_turn_deg)
            continue;
        CurveFeature f;
        f.min_x = a.x0; f.max_x = a.x1; f.min_y = a.y0; f.max_y = a.y1; f.z_min = a.z0; f.z_max = a.z1;
        f.area = a.area; f.flattest_deg = a.s0; f.faces = a.faces;
        out.push_back(f);
    }
    if (out.size() > size_t(opt.max_features)) { // a texture or a scanned surface: curves everywhere
        std::sort(out.begin(), out.end(), [](const CurveFeature &a, const CurveFeature &b) { return a.area > b.area; });
        out.resize(size_t(opt.max_features));
    }
    return out;
}

}}} // namespace Slic3r::D5X::Toolheads
