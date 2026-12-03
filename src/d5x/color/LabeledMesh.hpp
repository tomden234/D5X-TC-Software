// D5X: triangle mesh with one colour label per triangle, plus topology helpers (AP4).
// Copyright (c) 2026 D5X-TC project. License: AGPL-3.0.
//
// A label is an OrcaSlicer filament id (1-based, the state of the colour painting with the
// volume's own filament resolved); label -1 marks "no colour" (ignored). The mesh must be
// conforming (no T-joints) for the island search: OrcaSlicer's
// TriangleSelector::get_facets_strict() produces exactly that (see PaintingBridge).
#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <map>
#include <vector>

namespace Slic3r { namespace D5X { namespace Color {

using Vec3 = std::array<float, 3>;

struct LabeledMesh
{
    std::vector<Vec3>               vertices; // mm, Z up (print coordinates)
    std::vector<std::array<int, 3>> faces;    // vertex indices
    std::vector<int>                labels;   // one per face

    std::size_t face_count() const { return faces.size(); }
    void        append(const LabeledMesh &other);
};

// Edge adjacency: for every face the list of (neighbour face, shared edge length in mm).
// Faces sharing an edge through a non-manifold edge are all connected with each other.
struct MeshTopology
{
    std::vector<std::vector<std::pair<int, float>>> neighbors;
    std::vector<double>                             area;   // mm^2
    std::vector<float>                              normal_z; // z component of the unit normal (0 for degenerate faces)
    std::vector<std::array<float, 2>>               zrange; // min/max z of each face
    double total_area = 0.;
    float  zmin = 0.f, zmax = 0.f;
};

MeshTopology build_topology(const LabeledMesh &mesh);

// Connected set of faces with the same label.
struct Island
{
    int              label = -1;
    std::vector<int> faces;
    double           area = 0.;            // mm^2
    float            zmin = 0.f, zmax = 0.f; // geometric z range
    std::map<int, double> border;            // neighbouring label -> shared edge length (mm)
};

// Islands of `labels` (one per face); faces with label < 0 are skipped.
std::vector<Island> find_islands(const LabeledMesh &mesh, const MeshTopology &topo, const std::vector<int> &labels,
                                 std::vector<int> *face_to_island = nullptr);

// Sum of face areas per label (index = label, size = max label + 1).
std::vector<double> area_per_label(const MeshTopology &topo, const std::vector<int> &labels);

}}} // namespace Slic3r::D5X::Color
