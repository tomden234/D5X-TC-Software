// D5XSlicer (D5X-TC) - AP11 multi-nozzle slicing: different nozzle sizes in one print.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "d5x/multinozzle/MultiNozzle.hpp"

#include <algorithm>
#include <cstdio>
#include <limits>
#include <set>

namespace Slic3r {
namespace D5X {
namespace MultiNozzle {

double min_layer_height(const ToolNozzle &nozzle)
{
    return nozzle.min_layer_height == 0. ? kMinLayerHeightDefault : std::max(kMinLayerHeight, nozzle.min_layer_height);
}

double max_layer_height(const ToolNozzle &nozzle)
{
    return std::max(min_layer_height(nozzle), nozzle.max_layer_height == 0. ? 0.75 * nozzle.diameter : nozzle.max_layer_height);
}

const char *feature_name(Feature feature)
{
    switch (feature) {
    case Feature::OuterWall: return "outer wall";
    case Feature::InnerWall: return "inner wall";
    case Feature::SparseInfill: return "sparse infill";
    case Feature::InternalSolid: return "internal solid infill";
    case Feature::TopSurface: return "top surface";
    case Feature::BottomSurface: return "bottom surface";
    }
    return "?";
}

static inline int idx(Feature f) { return static_cast<int>(f); }

// The sparse infill of this region is combined over layers (and therefore not printed per layer).
static bool sparse_is_combined(const RegionUse &region)
{
    return region.infill_combination && !region.sparse_is_solid && region.used[idx(Feature::SparseInfill)];
}

bool is_combining_only_tool(const RegionUse &region, unsigned int tool)
{
    if (!sparse_is_combined(region) || region.tool[idx(Feature::SparseInfill)] != tool)
        return false;
    for (int f = 0; f < kFeatureCount; ++f)
        if (f != idx(Feature::SparseInfill) && region.used[f] && region.tool[f] == tool)
            return false;
    return true;
}

std::vector<unsigned int> layer_height_tools(const std::vector<unsigned int> &object_tools,
                                             const std::vector<RegionUse>    &regions,
                                             const std::vector<unsigned int> &volume_tools)
{
    std::set<unsigned int> per_layer(volume_tools.begin(), volume_tools.end());
    std::set<unsigned int> combining;
    for (const RegionUse &region : regions)
        for (int f = 0; f < kFeatureCount; ++f) {
            if (!region.used[f])
                continue;
            if (f == idx(Feature::SparseInfill) && sparse_is_combined(region))
                combining.insert(region.tool[f]);
            else
                per_layer.insert(region.tool[f]);
        }
    std::vector<unsigned int> out;
    out.reserve(object_tools.size());
    for (unsigned int tool : object_tools)
        if (combining.count(tool) == 0 || per_layer.count(tool) != 0)
            out.push_back(tool);
    return out.empty() ? object_tools : out;
}

Feature combined_feature(const RegionUse &region)
{
    return region.sparse_is_solid ? Feature::InternalSolid : Feature::SparseInfill;
}

static const ToolNozzle &nozzle_of(const std::vector<ToolNozzle> &nozzles, unsigned int tool)
{
    // Orca's ConfigOptionFloats::get_at() returns the first value for an index out of range.
    static const ToolNozzle fallback;
    if (nozzles.empty())
        return fallback;
    return tool < nozzles.size() ? nozzles[tool] : nozzles.front();
}

bool is_coarse_combining_tool(const RegionUse &region, const std::vector<ToolNozzle> &nozzles)
{
    const Feature combined = combined_feature(region);
    const double  d_comb   = nozzle_of(nozzles, region.tool[idx(combined)]).diameter;
    double        d_ref    = std::numeric_limits<double>::max();
    for (int f = 0; f < kFeatureCount; ++f)
        if (region.used[f] && f != idx(Feature::SparseInfill) && f != idx(combined))
            d_ref = std::min(d_ref, nozzle_of(nozzles, region.tool[f]).diameter);
    return d_ref != std::numeric_limits<double>::max() && d_comb > d_ref + kEpsilon;
}

static double apply_setting(double nozzle, const CombinationSetting &setting)
{
    const double abs_value = setting.percent ? nozzle * setting.value * 0.01 : setting.value;
    return abs_value > 0. ? std::min(abs_value, nozzle) : nozzle;
}

double orca_combination_limit(const RegionUse &region, const std::vector<ToolNozzle> &nozzles,
                              const CombinationSetting &setting)
{
    const double nozzle = std::min(nozzle_of(nozzles, region.tool[idx(Feature::SparseInfill)]).diameter,
                                   nozzle_of(nozzles, region.tool[idx(Feature::InternalSolid)]).diameter);
    return apply_setting(nozzle, setting);
}

double region_combination_limit(const RegionUse &region, const std::vector<ToolNozzle> &nozzles,
                                const CombinationSetting &setting)
{
    const ToolNozzle &comb  = nozzle_of(nozzles, region.tool[idx(combined_feature(region))]);
    double            limit = apply_setting(comb.diameter, setting);
    if (is_coarse_combining_tool(region, nozzles))
        limit = std::min(limit, max_layer_height(comb));
    return limit;
}

std::vector<std::size_t> plan_infill_combination(const std::vector<PlanLayer> &layers, double limit)
{
    // Same loop as Orca's PrintObject::combine_infill(): a group is closed when the next layer would
    // exceed the limit; the layers of a group are printed together in the uppermost one.
    std::vector<std::size_t> combine(layers.size(), 0);
    if (layers.empty())
        return combine;
    double      current_height = 0.;
    std::size_t num_layers     = 0;
    for (std::size_t i = 0; i < layers.size(); ++i) {
        if (layers[i].first_layer)
            continue;
        if (current_height + layers[i].height >= limit + kEpsilon) {
            if (i > 0)
                combine[i - 1] = num_layers;
            current_height = 0.;
            num_layers     = 0;
        }
        current_height += layers[i].height;
        ++num_layers;
    }
    combine.back() = num_layers;
    return combine;
}

std::vector<CombinedGroup> combined_groups(const std::vector<PlanLayer> &layers, const std::vector<std::size_t> &combine)
{
    std::vector<CombinedGroup> groups;
    for (std::size_t i = 0; i < combine.size() && i < layers.size(); ++i) {
        if (combine[i] <= 1)
            continue;
        CombinedGroup g;
        g.last  = i;
        g.first = i + 1 - combine[i];
        for (std::size_t j = g.first; j <= g.last; ++j)
            g.height += layers[j].height;
        groups.push_back(g);
    }
    return groups;
}

static std::string format_issue(const char *fmt, unsigned int tool, double d, const char *feature, double value, double limit)
{
    char buf[400];
    std::snprintf(buf, sizeof(buf), fmt, tool, d, feature, value, limit);
    return buf;
}

std::vector<AssignmentIssue> check_assignment(const RegionUse &region, const std::vector<ToolNozzle> &nozzles,
                                              double layer_height, const CombinationSetting &setting)
{
    std::vector<AssignmentIssue>                  issues;
    std::set<std::pair<int, unsigned int>>        seen; // (kind, tool)
    auto add = [&](AssignmentIssue::Kind kind, unsigned int tool, Feature feature, double value, double limit, std::string msg) {
        if (seen.emplace(int(kind), tool).second)
            issues.push_back({kind, tool, feature, value, limit, std::move(msg)});
    };

    const bool combined = sparse_is_combined(region);
    double     finest_wall = std::numeric_limits<double>::max();
    for (Feature wall : {Feature::OuterWall, Feature::InnerWall})
        if (region.used[idx(wall)])
            finest_wall = std::min(finest_wall, nozzle_of(nozzles, region.tool[idx(wall)]).diameter);

    for (int f = 0; f < kFeatureCount; ++f) {
        if (!region.used[f] || (f == idx(Feature::SparseInfill) && combined))
            continue;
        const unsigned int tool = region.tool[f];
        const ToolNozzle  &n    = nozzle_of(nozzles, tool);
        const double       hi   = max_layer_height(n);
        const double       lo   = min_layer_height(n);
        if (layer_height > hi + kEpsilon)
            add(AssignmentIssue::Kind::LayerTooThick, tool, Feature(f), layer_height, hi,
                format_issue("T%u (%.2f mm nozzle) prints the %s with %.3f mm layers, above its maximum layer height of %.3f mm. "
                             "Use a lower layer height or a height range modifier for this part.",
                             tool, n.diameter, feature_name(Feature(f)), layer_height, hi));
        else if (layer_height < lo - kEpsilon)
            add(AssignmentIssue::Kind::LayerTooThin, tool, Feature(f), layer_height, lo,
                format_issue("T%u (%.2f mm nozzle) prints the %s with %.3f mm layers, below its minimum layer height of %.3f mm.",
                             tool, n.diameter, feature_name(Feature(f)), layer_height, lo));
    }

    if (region.used[idx(Feature::SparseInfill)] && !region.sparse_is_solid) {
        const unsigned int tool = region.tool[idx(Feature::SparseInfill)];
        const ToolNozzle  &n    = nozzle_of(nozzles, tool);
        const bool         coarse = finest_wall != std::numeric_limits<double>::max() && n.diameter > 1.5 * finest_wall + kEpsilon;
        if (coarse && !region.infill_combination)
            add(AssignmentIssue::Kind::NoCombination, tool, Feature::SparseInfill, n.diameter, finest_wall,
                format_issue("T%u (%.2f mm nozzle) prints the %s on every layer. Enable \"Infill combination\" so that the "
                             "large nozzle prints thick infill only every n-th layer (%.3f mm nozzle vs. %.3f mm walls).",
                             tool, n.diameter, feature_name(Feature::SparseInfill), n.diameter, finest_wall));
        if (combined) {
            const double limit = region_combination_limit(region, nozzles, setting);
            if (limit < 2. * layer_height - kEpsilon)
                add(AssignmentIssue::Kind::CombinedTooThin, tool, Feature::SparseInfill, limit, 2. * layer_height,
                    format_issue("T%u (%.2f mm nozzle): the %s may be combined up to %.3f mm only, less than two layers (%.3f mm). "
                                 "No layers are combined.",
                                 tool, n.diameter, feature_name(Feature::SparseInfill), limit, 2. * layer_height));
        }
    }
    return issues;
}

} // namespace MultiNozzle
} // namespace D5X
} // namespace Slic3r
