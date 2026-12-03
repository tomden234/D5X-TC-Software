// D5XSlicer (D5X-TC) - AP12 CMYK-like colour printing with thin alternating layers.
// JSON form of filament sets, recipes, calibration plans/results and layer plans.
// Schemas: resources/d5x/cmyk/*.schema.json (AP12 working formats). Recipes are exchanged in AP4's
// shared format "d5x.mix_recipes" (Software/Slicer/02_ergebnisse/AP4/mischrezept.schema.json), see
// ap4_mix_recipes_to_json() and docs/d5x/CMYK_FARBDRUCK.md.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

#include "Calibration.hpp"
#include "FilamentSet.hpp"
#include "MixPlanner.hpp"
#include "Recipe.hpp"
#include "RecipeSolver.hpp"

#include <nlohmann/json.hpp>

#include <string>
#include <vector>

namespace Slic3r { namespace D5X { namespace Cmyk {

using Json = nlohmann::json;

constexpr const char *FILAMENT_SET_SCHEMA = "d5x.cmyk.filamentsatz";
constexpr const char *SOLUTION_SCHEMA = "d5x.cmyk.farbloesung";   // solver output (targets -> candidates)
constexpr int         FORMAT_VERSION = 1;

// One recipe in AP4's shared exchange format "d5x.mix_recipes" 0.1
// (Software/Slicer/02_ergebnisse/AP4/mischrezept.schema.json); AP12 data goes under extensions.ap12.
struct MixRecipeExport
{
    std::string id;              // "M1", ...
    std::string name;
    std::string target_hex;      // empty = manual recipe
    std::string predicted_hex;
    double      de00 = -1.;      // < 0: no target
    Recipe      recipe;          // >= 2 components
    int         orca_filament_id = 0;
    double      changes_per_layer = 0.;
    double      top_de00_mean = -1.;
};
Json ap4_mix_recipes_to_json(const FilamentSet &set, const std::vector<MixRecipeExport> &recipes, double slider);

Json        filament_set_to_json(const FilamentSet &set);
FilamentSet filament_set_from_json(const Json &j);       // throws std::runtime_error

Json   recipe_to_json(const Recipe &r);
Recipe recipe_from_json(const Json &j);                  // {"components":[{"tool":0,"weight":1},...]} or "T0:1 T1:3"
Recipe recipe_from_text(const std::string &text);        // "T0:1 T1:3" or "0:1,1:3"

Json candidate_to_json(const Candidate &c);

Json            calibration_plan_to_json(const CalibrationPlan &plan);
CalibrationPlan calibration_plan_from_json(const Json &j);
std::vector<Measurement> measurements_from_json(const Json &j);  // {"measurements":[{"id":"W01","color":"#..."}]}
Json            fit_result_to_json(const FitResult &r);

PlanInput plan_input_from_json(const Json &j);
Json      plan_result_to_json(const PlanResult &r, const PlanInput &in);

Json load_json_file(const std::string &path);              // throws std::runtime_error
void save_json_file(const std::string &path, const Json &j);

}}} // namespace Slic3r::D5X::Cmyk
