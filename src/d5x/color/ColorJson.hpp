// D5X: JSON formats of the colour tools (AP4).
// Copyright (c) 2026 D5X-TC project. License: AGPL-3.0.
//
//  - "d5x.mix_recipes" 0.1: mixed colour recipes (I4 draft, schema mischrezept.schema.json). Stored in
//    the 3MF project as model metadata item kMixRecipesMetadataKey (see PaintingBridge), shared with AP12.
//  - "d5x.tool_map" 0.1: which filament sits in which tool T0..T7 (G9: "the assignment goes to the
//    printer"), schema werkzeugzuordnung.schema.json. Transport to the printer is AP2's part.
#pragma once

#include "MixRecipe.hpp"

#include <string>
#include <vector>

namespace Slic3r { namespace D5X { namespace Color {

constexpr const char *kMixRecipesFormat      = "d5x.mix_recipes";
constexpr const char *kToolMapFormat         = "d5x.tool_map";
constexpr const char *kFormatVersion         = "0.1";
constexpr const char *kMixRecipesMetadataKey = "D5X_MixRecipes";

struct ToolSnapshot
{
    int         tool = 0;
    Rgb8        color;
    std::string filament;     // preset name
    std::string type;         // PLA, PETG, ...
};

struct MixRecipeDocument
{
    MixModel                  model;
    bool                      calibrated = false; // prediction calibrated with measured filaments?
    std::vector<ToolSnapshot> tools;              // tool colours the predictions refer to (optional)
    std::vector<MixRecipe>    recipes;
    std::string               extensions_json;    // raw JSON object of unknown top-level "extensions" (kept)
    std::vector<std::string>  recipe_extensions_json; // per recipe, raw JSON object ("" = none)
};

std::string mix_recipes_to_json(const MixRecipeDocument &doc, int indent = 2);
// Returns false and sets `error` on invalid input (syntax, wrong format/version, invalid recipe).
bool mix_recipes_from_json(const std::string &text, MixRecipeDocument &doc, std::string &error);

struct ToolMapEntry
{
    int         tool = 0;
    bool        loaded = true;
    std::string filament_preset;
    std::string filament_type;
    std::string vendor;
    Rgb8        color;
    double      nozzle_diameter    = 0.4;
    int         nozzle_temperature = 0;
    bool        used_in_job        = false;
};

struct ToolMap
{
    std::string               printer_model;   // "D5X-TC"
    std::string               printer_preset;  // "D5X-TC 0.4 nozzle"
    std::string               source = "D5XSlicer";
    std::vector<ToolMapEntry> tools;
    std::vector<MixRecipe>    mixes;           // mixed slots used by the job (optional)
};

std::string tool_map_to_json(const ToolMap &map, int indent = 2);
bool        tool_map_from_json(const std::string &text, ToolMap &map, std::string &error);
// One G-code comment line "; d5x_tool_map = {...}" (compact JSON) for the job header.
std::string tool_map_gcode_comment(const ToolMap &map);

}}} // namespace Slic3r::D5X::Color
