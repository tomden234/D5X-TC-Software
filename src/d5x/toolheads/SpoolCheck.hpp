// D5XSlicer (D5X-TC) - is there enough filament on every spool for a print?
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// UI independent. The remaining weights can come from several places, so the interface stays open:
//   1. the weights entered in the slicer (SpoolStore),
//   2. a file any other filament management can write (d5x_spool_source.json in the data folder),
//   3. Spoolman, asked through Moonraker.
// A later source replaces an earlier one for the tools it knows.
#pragma once

#include "SpoolStore.hpp"

#include <map>
#include <string>
#include <vector>

namespace Slic3r { namespace D5X { namespace Toolheads {

struct SpoolInfo
{
    double      remaining_g = -1.; // < 0: unknown
    std::string source;            // "slicer", "file", "spoolman"
};
using SpoolMap = std::map<int, SpoolInfo>; // tool index (0-based)

struct SpoolVerdict
{
    enum class State { enough, tight, too_little, unknown };
    int         tool        = 0;
    double      need_g      = 0.;
    double      remaining_g = -1.;
    State       state       = State::unknown;
    std::string source;
};

// What is not in total filament use of the slicer: priming at the station, the first metres of a new spool.
constexpr double SPOOL_RESERVE_G = 5.;

SpoolMap spools_from_store(const SpoolStore &store, const std::map<int, double> &need_g);
// {"tools": {"0": {"remaining_g": 412.5}, ...}}; unreadable text or tools without a weight are ignored.
void     merge_spool_file(SpoolMap &spools, const std::string &json_text);
// Spool id per tool out of the answer of /printer/objects/query for the macros T0, T1, ... (variable spool_id).
std::map<int, int> parse_tool_spool_ids(const std::string &json_text);
// Remaining weight out of Moonraker's /server/spoolman/proxy answer for GET /v1/spool/<id>; < 0: not found.
double   parse_spoolman_remaining(const std::string &json_text);
// "; filament used [g] = 1.20, 0.00, 3.40" of a G-code file, per filament index.
std::map<int, double> parse_used_grams(const std::string &gcode_text);

// One verdict for every tool the print uses, ordered by tool.
std::vector<SpoolVerdict> check_spools(const std::map<int, double> &need_g, const SpoolMap &spools, double reserve_g = SPOOL_RESERVE_G);
// true: at least one spool is (nearly) too small. Unknown weights alone do not hold a print back.
bool spools_need_warning(const std::vector<SpoolVerdict> &verdicts);

}}} // namespace Slic3r::D5X::Toolheads
