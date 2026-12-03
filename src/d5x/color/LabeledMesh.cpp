// D5X: labelled mesh topology and islands (AP4). License: AGPL-3.0.
#include "LabeledMesh.hpp"

#include <algorithm>
#include <cmath>
#include <unordered_map>

namespace Slic3r { namespace D5X { namespace Color {

void LabeledMesh::append(const LabeledMesh &other)
{
    const int offset = int(vertices.size());
    vertices.insert(vertices.end(), other.vertices.begin(), other.vertices.end());
    for (const auto &f : other.faces) faces.push_back({ f[0] + offset, f[1] + offset, f[2] + offset });
    labels.insert(labels.end(), other.labels.begin(), other.labels.end());
}

MeshTopology build_topology(const LabeledMesh &mesh)
{
    MeshTopology t;
    const size_t nf = mesh.faces.size();
    t.neighbors.assign(nf, {});
    t.area.assign(nf, 0.);
    t.normal_z.assign(nf, 0.f);
    t.zrange.assign(nf, { 0.f, 0.f });
    bool first = true;

    // Edge key: (min vertex, max vertex) packed into 64 bits.
    std::unordered_map<std::uint64_t, std::vector<int>> edges;
    edges.reserve(nf * 2);
    for (size_t i = 0; i < nf; ++i) {
        const auto &f = mesh.faces[i];
        const Vec3 &a = mesh.vertices[size_t(f[0])], &b = mesh.vertices[size_t(f[1])], &c = mesh.vertices[size_t(f[2])];
        const double ux = double(b[0]) - a[0], uy = double(b[1]) - a[1], uz = double(b[2]) - a[2];
        const double vx = double(c[0]) - a[0], vy = double(c[1]) - a[1], vz = double(c[2]) - a[2];
        const double nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
        const double len = std::sqrt(nx * nx + ny * ny + nz * nz);
        t.area[i]     = 0.5 * len;
        t.normal_z[i] = len > 0. ? float(nz / len) : 0.f;
        t.total_area += t.area[i];
        const float lo = std::min({ a[2], b[2], c[2] }), hi = std::max({ a[2], b[2], c[2] });
        t.zrange[i] = { lo, hi };
        if (first) {
            t.zmin = lo; t.zmax = hi; first = false;
        } else {
            t.zmin = std::min(t.zmin, lo); t.zmax = std::max(t.zmax, hi);
        }
        for (int e = 0; e < 3; ++e) {
            std::uint32_t v0 = std::uint32_t(f[e]), v1 = std::uint32_t(f[(e + 1) % 3]);
            if (v0 == v1) continue;
            if (v0 > v1) std::swap(v0, v1);
            edges[(std::uint64_t(v0) << 32) | v1].push_back(int(i));
        }
    }
    for (const auto &[key, fs] : edges) {
        if (fs.size() < 2) continue;
        const Vec3 &p = mesh.vertices[size_t(key >> 32)], &q = mesh.vertices[size_t(key & 0xffffffffu)];
        const float len = std::sqrt((p[0] - q[0]) * (p[0] - q[0]) + (p[1] - q[1]) * (p[1] - q[1]) + (p[2] - q[2]) * (p[2] - q[2]));
        for (size_t i = 0; i < fs.size(); ++i)
            for (size_t j = i + 1; j < fs.size(); ++j) {
                if (fs[i] == fs[j]) continue;
                t.neighbors[size_t(fs[i])].emplace_back(fs[j], len);
                t.neighbors[size_t(fs[j])].emplace_back(fs[i], len);
            }
    }
    return t;
}

std::vector<Island> find_islands(const LabeledMesh &mesh, const MeshTopology &topo, const std::vector<int> &labels,
                                 std::vector<int> *face_to_island)
{
    const size_t nf = mesh.faces.size();
    std::vector<int> owner(nf, -1);
    std::vector<Island> islands;
    std::vector<int> stack;
    for (size_t seed = 0; seed < nf; ++seed) {
        if (owner[seed] >= 0 || labels[seed] < 0) continue;
        Island isl;
        isl.label = labels[seed];
        isl.zmin  = topo.zrange[seed][0];
        isl.zmax  = topo.zrange[seed][1];
        const int id = int(islands.size());
        owner[seed] = id;
        stack.assign(1, int(seed));
        while (!stack.empty()) {
            const int f = stack.back();
            stack.pop_back();
            isl.faces.push_back(f);
            isl.area += topo.area[size_t(f)];
            isl.zmin = std::min(isl.zmin, topo.zrange[size_t(f)][0]);
            isl.zmax = std::max(isl.zmax, topo.zrange[size_t(f)][1]);
            for (const auto &[n, len] : topo.neighbors[size_t(f)]) {
                const int ln = labels[size_t(n)];
                if (ln == isl.label) {
                    if (owner[size_t(n)] < 0) {
                        owner[size_t(n)] = id;
                        stack.push_back(n);
                    }
                } else if (ln >= 0)
                    isl.border[ln] += len;
            }
        }
        std::sort(isl.faces.begin(), isl.faces.end());
        islands.push_back(std::move(isl));
    }
    if (face_to_island) *face_to_island = std::move(owner);
    return islands;
}

std::vector<double> area_per_label(const MeshTopology &topo, const std::vector<int> &labels)
{
    std::vector<double> out;
    for (size_t i = 0; i < labels.size(); ++i) {
        if (labels[i] < 0) continue;
        if (size_t(labels[i]) >= out.size()) out.resize(size_t(labels[i]) + 1, 0.);
        out[size_t(labels[i])] += topo.area[i];
    }
    return out;
}

}}} // namespace Slic3r::D5X::Color
