// D5XSlicer (D5X-TC) - toolheads tab: which nozzle for which purpose (rules of the detail detection).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// UI independent: a proposal carries codes and numbers, the page words them.
#pragma once

#include "DetailAnalysis.hpp"

#include <cstddef>
#include <map>
#include <string>
#include <utility>
#include <vector>

namespace Slic3r { namespace D5X { namespace Toolheads {

struct ToolInfo
{
    int         tool   = 1; // 1-based filament id (T0 = 1)
    double      nozzle = 0.4;
    std::string type;       // filament type, e.g. "PLA"
    std::string colour;     // "#RRGGBB"
    bool        support_material = false;
};

struct PartInfo
{
    std::size_t object_id = 0, volume_id = 0;
    int         tool = 1;        // filament the part prints with now
    PartStats   stats;
};

struct ProcessInfo
{
    double layer_height           = 0.2;
    double infill_density         = 0.15; // 0..1
    bool   support                = false;
    int    sparse_infill_tool     = 0;    // 0 = the part's tool
    int    support_interface_tool = 0;
};

enum class ProposalKind { FinePart, FineWalls, NoFineNozzle, CoarseInfill, EnableSupport, SupportInterface };

const char *kind_name(ProposalKind kind);

struct Proposal
{
    ProposalKind kind = ProposalKind::FinePart;
    std::size_t  object_id = 0, volume_id = 0; // 0: concerns the whole plate
    int          tool = 0;                     // proposed filament, 0 = none
    std::string  part_key;                     // "extruder" or "outer_wall_filament_id", empty = process settings only
    std::vector<std::pair<std::string, std::string>> process; // print settings (key, serialized value)
    std::map<std::string, double> numbers;     // facts for the explanation
    bool different_filament = false;           // the proposed tool holds another type or colour than the part

    bool applicable() const { return !part_key.empty() || !process.empty(); }
};

struct DetailSummary
{
    double lost_fraction = 0.; // wall area thinner than the nozzle can print
    double fine_fraction = 0.; // wall area too thin for two lines
    double median_mm = 0., p05_mm = 0.;
};

DetailSummary summarize(const PartStats &stats, double nozzle);

// sensitivity: 0 = only clear cases, 1 = normal, 2 = already small details
std::vector<Proposal> recommend(const std::vector<ToolInfo> &tools, const std::vector<PartInfo> &parts, const ProcessInfo &process,
                                int sensitivity = 1);

}}} // namespace Slic3r::D5X::Toolheads
