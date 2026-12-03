// D5X: mixed colours from 2-3 tools (alternating layers / sub-layers) as recipes (AP4, G8; base for AP12).
// Copyright (c) 2026 D5X-TC project. License: AGPL-3.0.
//
// A recipe says which tools (T0..T7) are mixed in which integer weights, e.g. "T3 + T0, 2:1".
// OrcaSlicer 2.5.3 already prints such blends ("mixed filament" slots: filament_is_mixed,
// filament_mixed_components, filament_mixed_sublayer_ratios); a recipe maps 1:1 onto such a slot,
// see orca_components() / orca_ratios(). The D5X part is the recipe search for a target colour
// (CIEDE2000 between predicted blend and target) and the layer pattern used for change estimates.
//
// Colour prediction: Yule-Nielsen modified spectral (here: per sRGB channel) Neugebauer/Murray-Davies
// mixing in linear light: R = (sum w_i R_i^(1/n))^n. n = 1 is plain area averaging (thin stripes seen
// side by side), larger n models light scattering inside translucent filament. Default n = 3 as in
// Prusa ColorMix (R1, steckbrief farbmischung). NOT calibrated with Tom's filaments (AP12 measures).
#pragma once

#include "ColorSpace.hpp"

#include <cstddef>
#include <string>
#include <vector>

namespace Slic3r { namespace D5X { namespace Color {

constexpr int kMaxTools = 8; // T0..T7 (D1-F4)

enum class MixMode
{
    AlternateLayers, // whole layers alternate between the components (OrcaSlicer default)
    Sublayers        // each layer is split into sub-layers (OrcaSlicer "enable_mixed_color_sublayer")
};

const char *mix_mode_name(MixMode m);          // "alternate_layers" | "sublayers"
bool        parse_mix_mode(const std::string &s, MixMode &out);

struct MixComponent
{
    int tool   = 0; // 0-based tool index (T0 = 0); OrcaSlicer filament id = tool + 1
    int weight = 1; // positive integer weight
};

struct MixModel
{
    // Optional prediction from outside (AP12: hybrid wall model, see ColorToolsDialog.cpp). Null = Yule-Nielsen with n.
    using Predictor = Rgb8 (*)(const std::vector<Rgb8> &colors, const std::vector<double> &weights);
    Predictor predictor = nullptr;
    double yule_nielsen_n = 3.0;
    std::string name() const; // "yule_nielsen"
};

struct MixRecipe
{
    std::string               id;          // "M1", "M2", ...
    std::string               name;        // e.g. "Hautton"
    bool                      has_target = false;
    Rgb8                      target;      // colour the user asked for
    Rgb8                      predicted;   // predicted colour of the blend
    double                    delta_e = 0.; // CIEDE2000(predicted, target), 0 without target
    std::vector<MixComponent> components;  // 2..kMaxTools components, distinct tools
    MixMode                   mode = MixMode::AlternateLayers;
    int                       orca_filament_id = 0; // 1-based id of the OrcaSlicer mixed slot, 0 = not created yet

    int total_weight() const;
};

Rgb8 predict_mix(const std::vector<Rgb8> &colors, const std::vector<double> &weights, const MixModel &model = {});
Rgb8 predict_mix(const MixRecipe &r, const std::vector<Rgb8> &tool_colors, const MixModel &model = {});

struct FindOptions
{
    int    max_components     = 3;   // 2 or 3 (G8)
    int    max_total_weight   = 6;   // weights a:b(:c) with a+b(+c) <= this
    double component_penalty  = 1.0; // added CIEDE2000 per extra component beyond 2 (more changes)
    std::size_t max_results   = 5;
    bool   include_single     = true; // also report the best single tool (as a 1-component "recipe")
    MixModel model;
};

// Best recipes for `target`, sorted by score (delta_e + penalty). `enabled` (optional) marks loaded tools.
std::vector<MixRecipe> find_mix_recipes(const Rgb8 &target, const std::vector<Rgb8> &tool_colors,
                                        const FindOptions &opt = {}, const std::vector<bool> *enabled = nullptr);

// Tool (component tool index) for each of `n_layers` layers, spreading the weights as evenly as
// possible (largest remainder): 2:1 -> A A B, 3:2 -> A B A B A.
std::vector<int> layer_pattern(const std::vector<MixComponent> &components, std::size_t n_layers);
// One period (length = total weight).
std::vector<int> layer_period(const std::vector<MixComponent> &components);

// OrcaSlicer mixed slot strings: components 1-based ("4,1"), ratios normalised to 1 with 4 decimals
// ("0.6667,0.3333"), percentages for Plater::ensure_mixed_filament() (sum 100).
std::string      orca_components(const MixRecipe &r);
std::string      orca_ratios(const MixRecipe &r);
std::vector<int> orca_percentages(const MixRecipe &r);

// Checks the invariants; returns an empty string when valid, otherwise a message (English).
std::string validate_recipe(const MixRecipe &r, int max_tools = kMaxTools);

// Short human readable form "T3 + T0 · 2:1".
std::string describe_recipe(const MixRecipe &r);

}}} // namespace Slic3r::D5X::Color
