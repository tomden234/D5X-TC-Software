// D5X: colour pipeline (AP4). License: AGPL-3.0.
#include "ColorPlan.hpp"

#include <algorithm>

namespace Slic3r { namespace D5X { namespace Color {

PlanResult run_plan(const LabeledMesh &mesh, const MeshTopology &topo, const std::vector<int> &labels,
                    const std::vector<Rgb8> &label_colors, const std::vector<int> &reduction_map,
                    const PlanSettings &s)
{
    PlanResult res;
    std::vector<Lab> lab;
    for (const Rgb8 &c : label_colors) lab.push_back(to_lab(c));

    auto map_label = [&](int l) {
        if (l < 0 || reduction_map.empty() || size_t(l) >= reduction_map.size() || reduction_map[size_t(l)] < 0) return l;
        return reduction_map[size_t(l)];
    };

    std::vector<int> reduced(labels.size());
    for (size_t i = 0; i < labels.size(); ++i) reduced[i] = map_label(labels[i]);

    PresenceOptions pres_orig = s.presence;
    PresenceOptions pres_red  = s.presence;
    pres_red.base_label       = map_label(s.presence.base_label);

    res.original = estimate_changes(mesh, topo, labels, s.layers, pres_orig, s.cost, &s.mixed);
    res.reduced  = estimate_changes(mesh, topo, reduced, s.layers, pres_red, s.cost, &s.mixed);

    MergeOptions mo;
    mo.fidelity_percent    = s.fidelity_percent;
    mo.adaptive            = s.adaptive;
    mo.visible_area_mm2    = s.visible_area_mm2;
    mo.lambda_min          = s.lambda_min;
    mo.lambda_max          = s.lambda_max;
    mo.min_island_area_mm2 = s.min_island_area_mm2;
    mo.layers              = s.layers;
    mo.presence            = pres_red;
    res.merge       = merge_islands(mesh, topo, reduced, lab, mo);
    res.labels      = res.merge.labels;
    res.final_stats = estimate_changes(mesh, topo, res.labels, s.layers, pres_red, s.cost, &s.mixed);

    double err = 0.;
    for (size_t i = 0; i < labels.size(); ++i) {
        const int a = labels[i], b = res.labels[i];
        if (a < 0 || b < 0 || a == b || size_t(a) >= lab.size() || size_t(b) >= lab.size()) continue;
        const double de = ciede2000(lab[size_t(a)], lab[size_t(b)]);
        err += topo.area[i] * de;
        res.max_delta_e = std::max(res.max_delta_e, de);
    }
    res.mean_delta_e = topo.total_area > 0. ? err / topo.total_area : 0.;
    return res;
}

std::vector<SweepPoint> sweep_fidelity(const LabeledMesh &mesh, const MeshTopology &topo, const std::vector<int> &labels,
                                       const std::vector<Rgb8> &label_colors, const std::vector<int> &reduction_map,
                                       PlanSettings settings, double step)
{
    std::vector<SweepPoint> out;
    step = std::max(1., step);
    for (double f = 0.; f <= 100. + 1e-9; f += step) {
        settings.fidelity_percent = std::min(100., f);
        const PlanResult r = run_plan(mesh, topo, labels, label_colors, reduction_map, settings);
        SweepPoint p;
        p.fidelity     = settings.fidelity_percent;
        p.changes      = r.final_stats.total_changes;
        p.time_s       = r.final_stats.time_s;
        p.prime_g      = r.final_stats.prime_g;
        p.mean_delta_e = r.mean_delta_e;
        p.islands      = r.merge.islands_after;
        p.merged_area  = r.merge.merged_area;
        out.push_back(p);
    }
    return out;
}

}}} // namespace Slic3r::D5X::Color
