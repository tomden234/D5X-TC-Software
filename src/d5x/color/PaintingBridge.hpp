// D5X: bridge between OrcaSlicer's colour painting and the D5X colour library (AP4).
// Copyright (c) 2026 D5X-TC project. License: AGPL-3.0.
//
// Labels are OrcaSlicer filament ids (1-based); the paint state NONE is resolved to the volume's own
// filament. Only public OrcaSlicer APIs are used (TriangleSelector::get_facets_strict for a conforming
// mesh, remap_triangle_state for the reduction, bucket fill for island merges), the 3MF format
// ("paint_color") is unchanged. Mix recipes go into the 3MF as model metadata item
// kMixRecipesMetadataKey (Model::model_info->metadata_items, written/read by bbs_3mf.cpp as it is).
#pragma once

#include "ColorJson.hpp"
#include "IslandMerge.hpp"
#include "LabeledMesh.hpp"
#include "MixRecipe.hpp"
#include "ToolChanges.hpp"

#include <array>
#include <string>
#include <vector>

namespace Slic3r {
class Model;
class ModelObject;
class DynamicPrintConfig;
} // namespace Slic3r

namespace Slic3r { namespace D5X { namespace Color {

struct FaceOrigin
{
    int                  object = -1;   // index into the object list given to extract_painting()
    int                  volume = -1;   // index into ModelObject::volumes
    int                  source = -1;   // original (unsplit) triangle of the volume mesh
    std::array<float, 3> local_centroid{}; // centroid in volume coordinates (seed for a bucket fill)
};

struct PaintedScene
{
    LabeledMesh             mesh;    // world (print) coordinates of instance 0 of every object
    std::vector<FaceOrigin> origin;  // per face
    std::vector<int>        base_labels; // filament ids printed as volume filaments (unpainted state)
};

// Model parts of `objects` (painted or not) as one labelled, conforming mesh.
PaintedScene extract_painting(const std::vector<const ModelObject *> &objects);

// Filament id -> filament id (index = old id, value = new id, <= 0 keeps the id) applied to the
// painting and to the volumes' own filament of `objects`. Returns the number of changed volumes.
int apply_filament_map(const std::vector<ModelObject *> &objects, const std::vector<int> &map);

// Applies island merge steps computed on `scene` (same objects, same painting) with bucket fills, in
// step order. Returns the number of steps applied.
int apply_merge_steps(const std::vector<ModelObject *> &objects, const PaintedScene &scene, const std::vector<MergeStep> &steps);

// Filament ids used by the objects (painting and volume filaments), sorted.
std::vector<int> used_filaments(const std::vector<const ModelObject *> &objects);

// ---- 3MF metadata (I4 draft)
bool load_mix_recipes(const Model &model, MixRecipeDocument &doc, std::string &error); // false: none or invalid
void store_mix_recipes(Model &model, const MixRecipeDocument &doc);                     // empty doc removes the item

// ---- OrcaSlicer mixed filament slots
// Mixed slots of the project config as recipes (id "M<n>", orca_filament_id set). Weights are the
// smallest integers that reproduce the stored ratios within 1 %.
std::vector<MixRecipe> recipes_from_config(const DynamicPrintConfig &project_config, const std::vector<Rgb8> &filament_colors);
// Mixed slots as virtual labels for the change estimate (alternating or sub-layers per OrcaSlicer's
// enable_mixed_color_sublayer).
MixedMap mixed_map_from_recipes(const std::vector<MixRecipe> &recipes, bool sublayers);
// Integer weights for ratios (sum ~1).
std::vector<int> ratios_to_weights(const std::vector<double> &ratios, int max_total = 20);

}}} // namespace Slic3r::D5X::Color
