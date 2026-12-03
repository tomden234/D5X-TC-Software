// D5X: island merging (AP4). License: AGPL-3.0.
#include "IslandMerge.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <set>

namespace Slic3r { namespace D5X { namespace Color {

double merge_lambda(const MergeOptions &opt)
{
    const double f = std::clamp(opt.fidelity_percent, 0., 100.);
    if (f >= 100.) return -1.;
    const double lo = std::max(1e-9, opt.lambda_min), hi = std::max(lo, opt.lambda_max);
    return lo * std::pow(hi / lo, (100. - f) / 100.);
}

namespace {

// A layer group: the islands of one label whose layer intervals overlap (transitively). Only this
// group provides the label in its layers, so merging the whole group removes the label there.
struct Group
{
    int              label = -1;
    std::vector<int> islands;
    int              k0 = 0, k1 = -1;
};

struct Candidate
{
    std::vector<int> members;     // islands (one label)
    std::vector<int> targets;     // per member
    double           rho    = 0.;
    int              saving = 0;
    bool             speck  = false;
};

constexpr double kInf = std::numeric_limits<double>::max();

} // namespace

MergeResult merge_islands(const LabeledMesh &mesh, const MeshTopology &topo, const std::vector<int> &labels_in,
                          const std::vector<Lab> &label_colors, const MergeOptions &opt)
{
    MergeResult res;
    res.labels = labels_in;
    const double fidelity = std::clamp(opt.fidelity_percent, 0., 100.);
    const bool   active   = fidelity < 100.;
    double       lambda   = merge_lambda(opt); // adaptive: replaced in the first round

    const auto   planes     = slice_planes(topo.zmin, topo.zmax, opt.layers);
    const auto   franges    = face_layer_ranges(topo, planes, opt.presence);
    const int    nlayers    = int(planes.size());
    const double total_area = topo.total_area > 0. ? topo.total_area : 1.;

    auto delta_e = [&](int a, int b) {
        if (a < 0 || b < 0 || size_t(a) >= label_colors.size() || size_t(b) >= label_colors.size()) return 100.;
        return ciede2000(label_colors[size_t(a)], label_colors[size_t(b)]);
    };
    // Visual weight: areas below visible_area_mm2 count proportionally less (a 1 mm^2 dot is hardly
    // visible, a 4 mm^2 eye is a feature).
    auto weighted_area = [&](double area) {
        return opt.visible_area_mm2 > 0. ? area * std::min(1., area / opt.visible_area_mm2) : area;
    };

    int max_label = opt.presence.base_label;
    for (int l : labels_in) max_label = std::max(max_label, l);

    for (int round = 0; round < opt.max_rounds; ++round) {
        std::vector<int>    owner;
        std::vector<Island> islands = find_islands(mesh, topo, res.labels, &owner);
        if (round == 0) res.islands_before = int(islands.size());
        res.islands_after = int(islands.size());
        if (!active || nlayers == 0) break;

        // Layer interval per island (a connected surface covers a contiguous interval).
        std::vector<std::array<int, 2>> irange(islands.size(), { std::numeric_limits<int>::max(), -1 });
        for (size_t i = 0; i < islands.size(); ++i)
            for (int f : islands[i].faces) {
                const auto &r = franges[size_t(f)];
                if (r[1] < r[0]) continue;
                irange[i][0] = std::min(irange[i][0], r[0]);
                irange[i][1] = std::max(irange[i][1], r[1]);
            }
        // Islands per (label, layer); the base label counts as present everywhere.
        std::vector<std::vector<int>> cnt(size_t(max_label + 1), std::vector<int>(size_t(nlayers), 0));
        for (size_t i = 0; i < islands.size(); ++i)
            for (int k = irange[i][0]; k <= irange[i][1]; ++k) ++cnt[size_t(islands[i].label)][size_t(k)];
        if (opt.presence.base_label >= 0)
            for (int &c : cnt[size_t(opt.presence.base_label)]) c += 1;

        // Layer groups per label.
        std::vector<Group> groups;
        {
            std::vector<std::vector<int>> by_label(size_t(max_label + 1));
            for (size_t i = 0; i < islands.size(); ++i)
                if (irange[i][1] >= irange[i][0]) by_label[size_t(islands[i].label)].push_back(int(i));
            for (size_t l = 0; l < by_label.size(); ++l) {
                auto &v = by_label[l];
                std::sort(v.begin(), v.end(), [&](int a, int b) { return irange[size_t(a)][0] < irange[size_t(b)][0]; });
                for (int i : v) {
                    if (groups.empty() || groups.back().label != int(l) || irange[size_t(i)][0] > groups.back().k1) {
                        Group g;
                        g.label = int(l);
                        g.k0    = irange[size_t(i)][0];
                        g.k1    = irange[size_t(i)][1];
                        groups.push_back(g);
                    }
                    Group &g = groups.back();
                    g.islands.push_back(i);
                    g.k1 = std::max(g.k1, irange[size_t(i)][1]);
                }
            }
        }

        // Target of an island: neighbour label with the longest common border (ties: smaller colour error).
        auto best_neighbour = [&](size_t i) {
            int    target   = -1;
            double best_len = -1., best_de = 0.;
            for (const auto &[lab, len] : islands[i].border) {
                const double de = delta_e(islands[i].label, lab);
                if (len > best_len + 1e-9 || (std::abs(len - best_len) <= 1e-9 && de < best_de)) {
                    best_len = len;
                    best_de  = de;
                    target   = lab;
                }
            }
            return target;
        };

        // Saving of relabelling `members` (islands of one label) to `targets` with the current counts:
        // layers where the label disappears minus new (target, layer) pairs.
        auto saving_of = [&](int label, const std::vector<int> &members, const std::vector<int> &targets) {
            int lo = std::numeric_limits<int>::max(), hi = -1;
            for (int i : members) { lo = std::min(lo, irange[size_t(i)][0]); hi = std::max(hi, irange[size_t(i)][1]); }
            if (hi < lo) return 0;
            const size_t n = size_t(hi - lo + 1);
            std::vector<int> removed(n, 0);
            for (int i : members)
                for (int k = irange[size_t(i)][0]; k <= irange[size_t(i)][1]; ++k) ++removed[size_t(k - lo)];
            int s = 0;
            for (size_t k = 0; k < n; ++k)
                if (removed[k] > 0 && cnt[size_t(label)][size_t(lo) + k] == removed[k]) ++s;
            std::set<std::pair<int, int>> added;
            for (size_t m = 0; m < members.size(); ++m) {
                const int i = members[m];
                for (int k = irange[size_t(i)][0]; k <= irange[size_t(i)][1]; ++k)
                    if (cnt[size_t(targets[m])][size_t(k)] == 0) added.insert({ targets[m], k });
            }
            return s - int(added.size());
        };
        auto rho_of = [&](const Candidate &c, int saving) {
            const int label = islands[size_t(c.members.front())].label;
            double cost = 0.;
            for (size_t m = 0; m < c.members.size(); ++m)
                cost += weighted_area(islands[size_t(c.members[m])].area) * delta_e(label, c.targets[m]);
            return (cost / total_area) * double(nlayers) / double(std::max(1, saving));
        };

        std::vector<Candidate> cands;
        for (size_t i = 0; i < islands.size(); ++i) {
            if (islands[i].border.empty()) continue;
            const double a = islands[i].area;
            if (a < opt.min_island_area_mm2) {
                // Speck: cannot be printed cleanly, always merged below 100 %.
                Candidate c;
                c.members = { int(i) };
                c.targets = { best_neighbour(i) };
                c.speck   = true;
                c.rho     = -1.;
                if (c.targets[0] >= 0) cands.push_back(c);
            } else if (a < opt.visible_area_mm2) {
                // Small island on its own (it may share its layers with others and save nothing yet,
                // but removing it can unlock a group; the saving counts at least 1).
                Candidate c;
                c.members = { int(i) };
                c.targets = { best_neighbour(i) };
                if (c.targets[0] < 0) continue;
                c.saving = saving_of(islands[i].label, c.members, c.targets);
                c.rho    = rho_of(c, c.saving);
                cands.push_back(c);
            }
        }
        for (const Group &g : groups) {
            Candidate c;
            c.members = g.islands;
            bool ok = true;
            for (int i : g.islands) {
                const int t = best_neighbour(size_t(i));
                if (t < 0) { ok = false; break; } // a separate shell of one colour cannot be merged
                c.targets.push_back(t);
            }
            if (!ok) continue;
            if (c.members.size() == 1 && islands[size_t(c.members[0])].area < opt.visible_area_mm2) continue; // already a candidate
            c.saving = saving_of(g.label, c.members, c.targets);
            if (c.saving <= 0) continue;
            c.rho = rho_of(c, c.saving);
            cands.push_back(c);
        }

        if (round == 0) {
            if (opt.adaptive) {
                // Slider = quantile of the first round's candidates ordered by rho: at fidelity f the
                // cheapest (100 - f) % of them qualify; 0 % takes everything that saves changes.
                std::vector<double> r;
                for (const Candidate &c : cands)
                    if (!c.speck) r.push_back(c.rho);
                std::sort(r.begin(), r.end());
                const double q = (100. - fidelity) / 100.;
                if (fidelity <= 0.)
                    lambda = kInf;
                else {
                    const size_t take = size_t(std::floor(q * double(r.size()) + 1e-9));
                    lambda = take == 0 ? -1. : r[take - 1];
                }
                res.candidates = int(r.size());
            }
            res.lambda = lambda;
        }

        cands.erase(std::remove_if(cands.begin(), cands.end(), [lambda](const Candidate &c) { return !c.speck && c.rho > lambda; }),
                    cands.end());
        if (cands.empty()) break;
        std::stable_sort(cands.begin(), cands.end(), [](const Candidate &a, const Candidate &b) {
            if (a.speck != b.speck) return a.speck;
            return a.rho < b.rho;
        });

        std::vector<bool> touched(islands.size(), false);
        int merged_this_round = 0;
        for (const Candidate &c : cands) {
            bool blocked = false;
            for (int i : c.members) blocked = blocked || touched[size_t(i)];
            if (blocked) continue;
            const int label  = islands[size_t(c.members.front())].label;
            const int saving = saving_of(label, c.members, c.targets);
            if (!c.speck) {
                // Counts may have changed by an earlier merge in this round: re-check.
                if (c.members.size() > 1 && saving <= 0) continue;
                if (rho_of(c, saving) > lambda) continue;
            }
            for (size_t m = 0; m < c.members.size(); ++m) {
                const size_t  i   = size_t(c.members[m]);
                const Island &isl = islands[i];
                touched[i] = true;
                for (int f : isl.faces)
                    for (const auto &nb : topo.neighbors[size_t(f)]) {
                        const int o = owner[size_t(nb.first)];
                        if (o >= 0) touched[size_t(o)] = true;
                    }
                MergeStep step;
                step.seed_face  = isl.faces.front();
                step.from_label = label;
                step.to_label   = c.targets[m];
                step.area       = isl.area;
                step.delta_e    = delta_e(label, c.targets[m]);
                step.saving     = m == 0 ? saving : 0; // the group's saving is booked on its first island
                step.round      = round;
                step.speck      = c.speck;
                res.steps.push_back(step);
                res.merged_area += isl.area;
                for (int f : isl.faces) res.labels[size_t(f)] = c.targets[m];
                for (int k = irange[i][0]; k <= irange[i][1]; ++k) {
                    --cnt[size_t(label)][size_t(k)];
                    ++cnt[size_t(c.targets[m])][size_t(k)];
                }
            }
            ++merged_this_round;
        }
        res.rounds = round + 1;
        if (merged_this_round == 0) break;
        if (round + 1 == opt.max_rounds) res.islands_after = int(find_islands(mesh, topo, res.labels).size());
    }

    double err = 0., changed_area = 0.;
    for (size_t f = 0; f < res.labels.size(); ++f) {
        if (res.labels[f] == labels_in[f] || labels_in[f] < 0) continue;
        const double de = delta_e(labels_in[f], res.labels[f]);
        err += topo.area[f] * de;
        changed_area += topo.area[f];
    }
    res.mean_delta_e         = err / total_area;
    res.mean_delta_e_changed = changed_area > 0. ? err / changed_area : 0.;
    return res;
}

}}} // namespace Slic3r::D5X::Color
