// D5XSlicer (D5X-TC) - AP12 CMYK-like colour printing with thin alternating layers.
// Calibration print ("Filamentsatz einlernen"):
//   * wall patches: upright plates printed with a recipe (pure filaments, pairs at 1:3, 1:1, 3:1,
//     the CMY triple and a black/white ramp); their front face is measured;
//   * opacity steps ("Deckkraft-Treppe"): 1, 2, 3, 5 layers of a filament on a contrasting base
//     (black for light filaments, white for black); their top face is measured.
// fit_calibration() takes the measured colours (sRGB, white balanced) and fits
//   1. the effective colour of every filament (pure wall patch),
//   2. the Yule-Nielsen exponent n of the set (golden-section search on the mean dE00 of the mixes),
//   3. the transmission distance TD of every filament (golden-section search on its opacity steps).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

#include "ColorSpace.hpp"
#include "FilamentSet.hpp"
#include "Recipe.hpp"

#include <string>
#include <vector>

namespace Slic3r { namespace D5X { namespace Cmyk {

enum class PatchKind
{
    Wall,  // measure the front face (stripes)
    Top    // measure the top face (opacity step)
};

struct CalibrationPatch
{
    std::string id;           // "W01", "D01", ...
    PatchKind   kind = PatchKind::Wall;
    Recipe      recipe;       // Wall: the mix. Top: the single filament of the cap.
    int         base_tool = -1;   // Top: tool of the base block
    int         cap_layers = 0;   // Top: layers of the cap filament
    std::string label;        // human readable, e.g. "T0:1 T1:3"
    int         row = 0, col = 0;
    double      x_mm = 0., y_mm = 0.;   // centre of the patch on the bed (bed centre = 0,0)
};

struct CalibrationOptions
{
    std::vector<std::pair<int, int>> pair_weights = {{1, 3}, {1, 1}, {3, 1}};
    bool             cmy_triple = true;
    std::vector<int> opacity_steps = {1, 2, 3, 5};
    int              columns = 8;
    double           pitch_mm = 22.;          // grid pitch
    double           wall_width_mm = 16.;
    double           wall_depth_mm = 3.;
    double           wall_height_mm = 12.;
    double           top_size_mm = 16.;
    double           top_base_height_mm = 1.6;
};

struct CalibrationPlan
{
    std::string                   set_id;
    double                        layer_height_mm = 0.1;
    CalibrationOptions            options;
    std::vector<CalibrationPatch> patches;
};

CalibrationPlan make_calibration_plan(const FilamentSet &set, const CalibrationOptions &options = {});

struct Measurement
{
    std::string patch_id;
    Rgb         srgb;
};

struct PatchError
{
    std::string id;
    double      de00_before = 0.;
    double      de00_after = 0.;
};

struct FitResult
{
    FilamentSet             fitted;
    double                  n = 0.;
    double                  mean_de00_before = 0., max_de00_before = 0.;
    double                  mean_de00_after = 0., max_de00_after = 0.;
    int                     used_patches = 0;
    std::vector<PatchError> patches;
    std::vector<std::string> warnings;
};

// Predicted colour (sRGB) of a calibration patch with the given set.
Rgb predict_patch(const FilamentSet &set, const CalibrationPatch &patch, double layer_height_mm);

FitResult fit_calibration(const FilamentSet &set, const CalibrationPlan &plan,
                          const std::vector<Measurement> &measurements, const std::string &date);

}}} // namespace Slic3r::D5X::Cmyk
