// D5X: tool change estimate (AP4). License: AGPL-3.0.
#include "ToolChanges.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <set>

namespace Slic3r { namespace D5X { namespace Color {

std::vector<double> slice_planes(double zmin, double zmax, const LayerSpec &spec)
{
    std::vector<double> planes;
    const double h0 = std::max(1e-3, spec.first_layer_height), h = std::max(1e-3, spec.layer_height);
    if (!(zmax > zmin)) return planes;
    double top = zmin + h0;
    planes.push_back(zmin + 0.5 * h0);
    // Same rule as OrcaSlicer's generate_object_layers(): stop once the top reaches the object height.
    while (top < zmax - 1e-6) {
        planes.push_back(top + 0.5 * h);
        top += h;
    }
    return planes;
}

std::vector<std::array<int, 2>> face_layer_ranges(const MeshTopology &topo, const std::vector<double> &planes,
                                                  const PresenceOptions &opt)
{
    std::vector<std::array<int, 2>> out(topo.zrange.size(), { 0, -1 });
    for (size_t i = 0; i < topo.zrange.size(); ++i) {
        double lo = topo.zrange[i][0], hi = topo.zrange[i][1];
        const float nz = topo.normal_z[i];
        if (nz > opt.horizontal_normal_z) lo -= opt.top_depth_mm;     // top surface: shells go down
        else if (nz < -opt.horizontal_normal_z) hi += opt.bottom_depth_mm; // bottom surface: shells go up
        // Planes within [lo, hi]; a horizontal face exactly between two planes still claims the nearest one.
        auto first = std::lower_bound(planes.begin(), planes.end(), lo);
        auto last  = std::upper_bound(planes.begin(), planes.end(), hi);
        int  k0 = int(first - planes.begin()), k1 = int(last - planes.begin()) - 1;
        if (k1 < k0 && !planes.empty()) {
            // Thin face between two planes: assign the nearest plane so no colour gets lost.
            const double mid = 0.5 * (lo + hi);
            auto it = std::lower_bound(planes.begin(), planes.end(), mid);
            int  k  = int(it - planes.begin());
            if (k >= int(planes.size())) k = int(planes.size()) - 1;
            if (k > 0 && std::abs(planes[size_t(k - 1)] - mid) < std::abs(planes[size_t(k)] - mid)) --k;
            k0 = k1 = k;
        }
        out[i] = { k0, k1 };
    }
    return out;
}

LayerSets labels_per_layer(const MeshTopology &topo, const std::vector<int> &labels, const std::vector<double> &planes,
                           const PresenceOptions &opt)
{
    const auto ranges = face_layer_ranges(topo, planes, opt);
    int max_label = opt.base_label;
    for (int l : labels) max_label = std::max(max_label, l);
    // Mark presence with difference arrays per label.
    std::vector<std::vector<int>> diff(size_t(max_label + 1), std::vector<int>(planes.size() + 1, 0));
    for (size_t i = 0; i < labels.size(); ++i) {
        if (labels[i] < 0 || ranges[i][1] < ranges[i][0]) continue;
        diff[size_t(labels[i])][size_t(ranges[i][0])] += 1;
        diff[size_t(labels[i])][size_t(ranges[i][1]) + 1] -= 1;
    }
    LayerSets sets(planes.size());
    for (size_t l = 0; l < diff.size(); ++l) {
        int acc = 0;
        for (size_t k = 0; k < planes.size(); ++k) {
            acc += diff[l][k];
            if (acc > 0 || int(l) == opt.base_label) sets[k].push_back(int(l));
        }
    }
    return sets; // already sorted: labels are visited in increasing order
}

LayerSets resolve_mixed(const LayerSets &sets, const MixedMap &mixed)
{
    if (mixed.empty()) return sets;
    LayerSets out(sets.size());
    for (size_t k = 0; k < sets.size(); ++k) {
        std::set<int> s;
        for (int l : sets[k]) {
            auto it = mixed.find(l);
            if (it == mixed.end()) {
                s.insert(l);
                continue;
            }
            const MixedLabel &m = it->second;
            if (m.sublayers || m.pattern.empty())
                s.insert(m.components.begin(), m.components.end());
            else
                s.insert(m.pattern[k % m.pattern.size()]);
        }
        out[k].assign(s.begin(), s.end());
    }
    return out;
}

ChangeStats count_changes(const LayerSets &layers, const CostModel &cost)
{
    ChangeStats st;
    const size_t n = layers.size();
    st.changes_per_layer.assign(n, 0);
    st.tools_per_layer.assign(n, 0);
    st.first_tool.assign(n, -1);
    st.last_tool.assign(n, -1);

    constexpr int kInf = std::numeric_limits<int>::max() / 4;
    // dp over the last tool of the processed layers; back pointers per layer.
    struct Entry { int cost; int prev; };
    std::vector<std::vector<std::pair<int, Entry>>> table(n); // per layer: (end tool, entry)
    std::vector<std::pair<int, Entry>> prev_states;           // previous non-empty layer
    int prev_layer = -1;

    for (size_t k = 0; k < n; ++k) {
        const std::vector<int> &S = layers[k];
        st.tools_per_layer[k] = int(S.size());
        st.max_tools_in_layer = std::max(st.max_tools_in_layer, int(S.size()));
        if (S.empty()) continue;
        const int m = int(S.size());
        std::vector<std::pair<int, Entry>> cur;
        for (int e : S) {
            Entry best{ kInf, -1 };
            if (prev_layer < 0) {
                best = { m - 1, -1 };
            } else {
                for (const auto &[p, ent] : prev_states) {
                    const bool p_in = std::binary_search(S.begin(), S.end(), p);
                    if (p_in && m > 1 && e == p) continue; // p printed first, cannot be last as well
                    const int c = ent.cost + (p_in ? m - 1 : m);
                    if (c < best.cost) best = { c, p };
                }
            }
            if (best.cost < kInf) cur.emplace_back(e, best);
        }
        table[k]    = cur;
        prev_states = cur;
        prev_layer  = int(k);
    }
    if (prev_layer < 0) return st;

    // Back-track the optimal path.
    int end_tool = -1, best = kInf;
    for (const auto &[e, ent] : table[size_t(prev_layer)])
        if (ent.cost < best) { best = ent.cost; end_tool = e; }
    st.total_changes = best;
    for (int k = prev_layer; k >= 0; --k) {
        if (layers[size_t(k)].empty()) continue;
        const auto &row = table[size_t(k)];
        auto it = std::find_if(row.begin(), row.end(), [end_tool](const auto &pe) { return pe.first == end_tool; });
        const Entry ent = it->second;
        const std::vector<int> &S = layers[size_t(k)];
        const int m = int(S.size());
        st.last_tool[size_t(k)] = end_tool;
        if (ent.prev < 0) {
            st.changes_per_layer[size_t(k)] = m - 1;
            // First layer: start with any tool other than the end tool.
            st.first_tool[size_t(k)] = m > 1 ? (S[0] == end_tool ? S[1] : S[0]) : end_tool;
        } else {
            const bool p_in = std::binary_search(S.begin(), S.end(), ent.prev);
            st.changes_per_layer[size_t(k)] = p_in ? m - 1 : m;
            st.first_tool[size_t(k)] = p_in ? ent.prev : (m > 1 ? (S[0] == end_tool ? S[1] : S[0]) : end_tool);
        }
        end_tool = ent.prev;
    }
    for (int c : st.changes_per_layer)
        if (c > 0) ++st.layers_with_change;
    st.time_s  = st.total_changes * cost.change_time_s;
    st.prime_g = st.total_changes * cost.prime_mass_g;
    return st;
}

ChangeStats estimate_changes(const LabeledMesh &mesh, const MeshTopology &topo, const std::vector<int> &labels,
                             const LayerSpec &spec, const PresenceOptions &opt, const CostModel &cost, const MixedMap *mixed)
{
    (void) mesh;
    const auto planes = slice_planes(topo.zmin, topo.zmax, spec);
    LayerSets sets = labels_per_layer(topo, labels, planes, opt);
    if (mixed) sets = resolve_mixed(sets, *mixed);
    return count_changes(sets, cost);
}

}}} // namespace Slic3r::D5X::Color
