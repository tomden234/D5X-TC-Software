// D5XSlicer (D5X-TC) - 5-axis module: analysis report = interface I5 (JSON, draft 0.1.0).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Schema: resources/d5x/i5/analysis_report.schema.json (JSON Schema 2020-12). Consumers: AP8 (tilted
// slicing, G-code after I3), AP10, the 5-axis tab (preview) and the digital twin tools.
#pragma once

#include "Feasibility.hpp"
#include "Orient.hpp"
#include "Overhang.hpp"
#include "TiltPlanner.hpp"

#include <string>

namespace Slic3r {
namespace D5X {
namespace FiveAxis {

constexpr const char *kI5SchemaVersion = "0.1.0";
constexpr const char *kModuleVersion   = "0.1.0";

struct ReportInput
{
    std::string           object_name;
    std::string           source_file;
    std::string           created_utc; // ISO 8601; empty = now
    const Mesh           *mesh     = nullptr; // analysed part in bed coordinates
    const OverhangResult *overhang = nullptr; // for the vertical build direction
    const TiltPlan       *plan     = nullptr;
    const PlanVerdict    *verdict  = nullptr;
    const MachineLimits  *limits   = nullptr;
    const OrientResult   *orient   = nullptr; // optional
    bool                  orientation_applied = false;
    bool                  include_face_angles = false;
};

std::string build_report_json(const ReportInput &in, int indent = 2);
std::string utc_now_iso8601();

} // namespace FiveAxis
} // namespace D5X
} // namespace Slic3r
