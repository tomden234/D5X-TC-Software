// D5XSlicer (D5X-TC) - AP11 test fixtures: D5X-TC like multi-nozzle configs and test models.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

#include <string>
#include <vector>

#include "libslic3r/Model.hpp"
#include "libslic3r/Print.hpp"
#include "libslic3r/PrintConfig.hpp"
#include "libslic3r/GCode/GCodeProcessor.hpp"

namespace d5xtest {

// Tools of the D5X-TC multi-nozzle setup used in AP11 (profile "D5X-TC Mixed nozzles"):
// T0-T5 0.4 mm, T6 1.0 mm (coarse infill), T7 0.2 mm (lettering). Index = 0-based tool.
constexpr unsigned int kTools      = 8;
constexpr unsigned int kInfillTool = 6;
constexpr unsigned int kFineTool   = 7;

// 8 tools with the nozzles above; walls, solid infill, top/bottom with the object's tool (T0),
// sparse infill with T6, combined over layers up to 60 % of the 1.0 mm nozzle (0.6 mm).
Slic3r::DynamicPrintConfig mixed_config(double layer_height);
// Same printer and process, but all 8 nozzles 0.4 mm and everything printed with T0
// (the single nozzle reference; `combine` switches Orca's infill combination on).
Slic3r::DynamicPrintConfig single_config(double layer_height, bool combine = false);

// A cube (one volume, tool T0).
Slic3r::Model cube_model(double size);
// A sign: plate w x d x h (tool T0) with raised lettering strokes on top (separate volumes, tool T7,
// stroke width 1.2 mm, height `letter_height`). The strokes spell a simple "D5X"-like pattern.
Slic3r::Model sign_model(double w = 60., double d = 30., double h = 4., double letter_height = 1.2);

struct SliceOutput
{
    std::string                                  gcode;
    Slic3r::GCodeProcessorResult                 result;
    std::vector<Slic3r::StringObjectException>   warnings;
};

// Apply, validate (warnings collected), process and export. `print` stays sliced for inspection.
// Throws if validation returns an error.
void slice(Slic3r::Model &model, const Slic3r::DynamicPrintConfig &config, Slic3r::Print &print, SliceOutput &out);

// Estimated print time (normal mode) in s from the processor result.
double print_time_s(const Slic3r::GCodeProcessorResult &result);
// Total extruded filament weight in g (model + support + wipe tower, all tools).
double filament_weight_g(const Slic3r::GCodeProcessorResult &result, const Slic3r::DynamicPrintConfig &config);

// Directory for the comparison report (env D5X_MN_REPORT_DIR), empty if not set.
std::string report_dir();

} // namespace d5xtest
