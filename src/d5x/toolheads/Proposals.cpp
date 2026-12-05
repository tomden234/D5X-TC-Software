// D5XSlicer (D5X-TC) - toolheads tab: rules of the detail detection, see Proposals.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "Proposals.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>

namespace Slic3r { namespace D5X { namespace Toolheads {

namespace {

// A nozzle prints a single line down to about 85 % of its diameter (Arachne); the D5X profiles use
// lines of about 105 % of the nozzle, two of them make a solid wall.
constexpr double MIN_LINE = 0.85;
constexpr double LINE     = 1.05;

const ToolInfo *find_tool(const std::vector<ToolInfo> &tools, int id)
{
    for (const ToolInfo &t : tools)
        if (t.tool == id)
            return &t;
    return nullptr;
}

// 2 = same type and colour, 1 = same type, 0 = other material
int filament_match(const ToolInfo &a, const ToolInfo &b)
{
    if (a.type != b.type)
        return 0;
    return a.colour == b.colour ? 2 : 1;
}

// The finer tool for features of width `feature`: the largest nozzle that still prints them (fewer
// lines, faster), otherwise the finest one. Among equal nozzles the closest filament wins.
const ToolInfo *pick_fine(const std::vector<ToolInfo> &tools, const ToolInfo &base, double feature)
{
    const ToolInfo *best = nullptr;
    auto better = [&](const ToolInfo &t, const ToolInfo &o) {
        const bool tf = MIN_LINE * t.nozzle <= feature + 1e-9, of = MIN_LINE * o.nozzle <= feature + 1e-9;
        if (tf != of)
            return tf;
        if (std::abs(t.nozzle - o.nozzle) > 1e-6)
            return tf ? t.nozzle > o.nozzle : t.nozzle < o.nozzle;
        return filament_match(t, base) > filament_match(o, base);
    };
    for (const ToolInfo &t : tools)
        if (t.nozzle < base.nozzle - 1e-6 && !t.support_material && (best == nullptr || better(t, *best)))
            best = &t;
    return best;
}

std::string fixed2(double v)
{
    char buf[32];
    std::snprintf(buf, sizeof(buf), "%.2f", v);
    std::string s(buf);
    std::replace(s.begin(), s.end(), ',', '.'); // the C locale of the caller may use a comma
    return s;
}

// A fine nozzle only works with layers up to 75 % of its diameter.
void add_layer_height(Proposal &p, double nozzle, double layer_height)
{
    if (layer_height <= 0.75 * nozzle + 1e-9)
        return;
    const double h = std::floor(0.6 * nozzle * 100. + 1e-6) / 100.;
    p.process.emplace_back("layer_height", fixed2(h));
    p.numbers["layer_height"] = h;
}

// Release pairs for support interfaces: these materials hardly stick to each other.
bool releases_from(const std::string &model, const std::string &interface_type)
{
    auto any = [&](std::initializer_list<const char *> list) {
        for (const char *s : list)
            if (interface_type == s)
                return true;
        return false;
    };
    if (model == "PLA" || model == "PLA-CF")
        return any({"PETG", "PVA", "BVOH"});
    if (model == "PETG" || model == "PETG-CF")
        return any({"PLA", "BVOH"});
    if (model == "ABS" || model == "ASA")
        return any({"HIPS"});
    return false;
}

} // namespace

const char *kind_name(ProposalKind kind)
{
    switch (kind) {
    case ProposalKind::FinePart: return "fine_part";
    case ProposalKind::FineWalls: return "fine_walls";
    case ProposalKind::NoFineNozzle: return "no_fine_nozzle";
    case ProposalKind::CoarseInfill: return "coarse_infill";
    case ProposalKind::EnableSupport: return "enable_support";
    case ProposalKind::SupportInterface: return "support_interface";
    }
    return "";
}

DetailSummary summarize(const PartStats &stats, double nozzle)
{
    DetailSummary s;
    s.lost_fraction = stats.fraction_below(MIN_LINE * nozzle - 1e-4);
    s.fine_fraction = stats.fraction_below(2. * LINE * nozzle - 1e-4);
    s.median_mm     = stats.percentile(0.5);
    s.p05_mm        = stats.percentile(0.05);
    return s;
}

std::vector<Proposal> recommend(const std::vector<ToolInfo> &tools, const std::vector<PartInfo> &parts, const ProcessInfo &process,
                                int sensitivity)
{
    sensitivity = std::min(2, std::max(0, sensitivity));
    const double lost_limit[3] = {0.01, 0.003, 0.001};
    const double fine_limit[3] = {0.20, 0.08, 0.04};

    std::vector<Proposal> out;
    const PartInfo       *biggest        = nullptr;
    double                overhang       = 0.;
    double                infill_width   = 0.; // largest min(size x, size y) of a part with a solid enough body
    double                total_volume   = 0.;

    for (const PartInfo &part : parts) {
        const PartStats &st = part.stats;
        overhang += st.overhang_area_mm2;
        total_volume += st.volume_mm3;
        if (biggest == nullptr || st.volume_mm3 > biggest->stats.volume_mm3)
            biggest = &part;
        const double box = st.size_x * st.size_y * st.size_z;
        if (box > 0. && st.volume_mm3 / box > 0.3)
            infill_width = std::max(infill_width, std::min(st.size_x, st.size_y));

        const ToolInfo *base = find_tool(tools, part.tool);
        if (base == nullptr || !st.valid())
            continue;
        const DetailSummary s     = summarize(st, base->nozzle);
        const bool          lost  = s.lost_fraction >= lost_limit[sensitivity];
        const bool          fine  = s.fine_fraction >= fine_limit[sensitivity];
        if (!lost && !fine)
            continue;

        Proposal p;
        p.object_id = part.object_id;
        p.volume_id = part.volume_id;
        p.numbers   = {{"nozzle", base->nozzle},        {"lost", s.lost_fraction}, {"fine", s.fine_fraction},
                       {"median", s.median_mm},         {"thinnest", st.percentile(0.01)}};
        // The thin features: 5th percentile of what is too thin for two lines.
        const double thin = st.percentile(0.5 * std::max(s.fine_fraction, s.lost_fraction));
        const ToolInfo *t = pick_fine(tools, *base, thin);
        if (t == nullptr) {
            if (!lost)
                continue; // single lines still print; nothing to say without a finer nozzle
            p.kind                  = ProposalKind::NoFineNozzle;
            p.numbers["wanted"]     = thin / MIN_LINE;
            out.push_back(std::move(p));
            continue;
        }
        const bool whole = s.median_mm < 3. * LINE * base->nozzle && (s.fine_fraction >= 0.5 || s.lost_fraction >= 0.15);
        p.kind     = whole ? ProposalKind::FinePart : ProposalKind::FineWalls;
        p.tool     = t->tool;
        p.part_key = whole ? "extruder" : "outer_wall_filament_id";
        p.numbers["fine_nozzle"] = t->nozzle;
        p.numbers["printable"]   = MIN_LINE * t->nozzle;
        p.different_filament     = filament_match(*t, *base) < 2;
        add_layer_height(p, t->nozzle, process.layer_height);
        out.push_back(std::move(p));
    }

    const ToolInfo *main_tool = biggest != nullptr ? find_tool(tools, biggest->tool) : nullptr;
    if (main_tool == nullptr)
        return out;

    // Coarse nozzle for the sparse infill. Thresholds from the AP11 speed study (docs/d5x/MEHRDUESEN.md,
    // section 6, assuming twice the material flow for a 1.0 mm nozzle): worth it from 120 mm width at
    // 15 % infill and from 80 mm at 40 %.
    const bool large = (infill_width >= 120. && process.infill_density >= 0.149) ||
                       (infill_width >= 80. && process.infill_density >= 0.399);
    const ToolInfo *current_infill = find_tool(tools, process.sparse_infill_tool);
    if (large && (current_infill == nullptr || current_infill->nozzle < 1.5 * main_tool->nozzle)) {
        const ToolInfo *coarse = nullptr;
        for (const ToolInfo &t : tools)
            if (t.nozzle >= 1.5 * main_tool->nozzle - 1e-6 && !t.support_material && t.type == main_tool->type &&
                (coarse == nullptr || t.nozzle > coarse->nozzle))
                coarse = &t;
        if (coarse != nullptr) {
            Proposal p;
            p.kind    = ProposalKind::CoarseInfill;
            p.tool    = coarse->tool;
            p.process = {{"sparse_infill_filament_id", std::to_string(coarse->tool)}, {"infill_combination", "1"}};
            p.numbers = {{"fine_nozzle", coarse->nozzle}, {"width", infill_width}, {"density", process.infill_density},
                         {"volume", total_volume / 1000.}};
            p.different_filament = filament_match(*coarse, *main_tool) < 2;
            out.push_back(std::move(p));
        }
    }

    const bool needs_support = overhang >= 150.;
    if (needs_support && !process.support) {
        Proposal p;
        p.kind    = ProposalKind::EnableSupport;
        p.process = {{"enable_support", "1"}};
        p.numbers = {{"overhang", overhang / 100.}};
        out.push_back(std::move(p));
    }
    if ((process.support || needs_support) && process.support_interface_tool == 0) {
        const ToolInfo *best = nullptr;
        for (const ToolInfo &t : tools) {
            if (t.tool == main_tool->tool || (!releases_from(main_tool->type, t.type) && !t.support_material))
                continue;
            if (best == nullptr || (t.support_material && !best->support_material) ||
                (t.support_material == best->support_material &&
                 std::abs(t.nozzle - main_tool->nozzle) < std::abs(best->nozzle - main_tool->nozzle)))
                best = &t;
        }
        if (best != nullptr) {
            Proposal p;
            p.kind    = ProposalKind::SupportInterface;
            p.tool    = best->tool;
            p.process = {{"support_interface_filament", std::to_string(best->tool)},
                         {"support_top_z_distance", "0"},
                         {"support_bottom_z_distance", "0"},
                         {"support_interface_spacing", "0"}};
            if (!process.support)
                p.process.insert(p.process.begin(), {"enable_support", "1"});
            p.numbers            = {{"overhang", overhang / 100.}};
            p.different_filament = true;
            out.push_back(std::move(p));
        }
    }
    return out;
}

}}} // namespace Slic3r::D5X::Toolheads
