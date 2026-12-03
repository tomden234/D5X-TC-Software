// D5X: procedural test models for the colour tools (AP4): own geometry, AGPL-3.0, no external files.
#pragma once

#include "../ColorSpace.hpp"
#include "../LabeledMesh.hpp"

#include <string>
#include <vector>

namespace Slic3r { namespace D5X { namespace Color { namespace TestModels {

struct ColoredModel
{
    std::string       name;
    LabeledMesh       mesh;
    std::vector<Rgb8> label_colors; // index = label (label 0 unused, labels are 1-based like OrcaSlicer filament ids)
    std::vector<std::string> label_names;
    int               base_label = 1; // the object's own filament
};

// Welds vertices closer than eps (mm) and drops degenerate faces.
void weld(LabeledMesh &mesh, float eps = 1e-4f);

// Minifigure (~ 40 x 20 x 62 mm) painted with 8 main colours, 5 extra shades (e.g. dark red folds,
// navy shoes, orange logo) and `speck_fraction` of the surface as single-cell specks of near colours
// (like a texture import produces). Grid cell ~ `cell` mm.
ColoredModel minifigure(double speck_fraction = 0.03, float cell = 1.0f, unsigned seed = 7);

// Vase (r = 30 mm, h = 80 mm) with a vertical colour gradient through `steps` colours.
ColoredModel gradient_vase(int steps = 40, int segments = 96, float ring_height = 0.5f);

// Cube (size mm) of colour 1 with one square patch of colour 2 (patch mm) on the front face; cell mm.
ColoredModel cube_with_patch(float size = 20.f, float patch = 2.f, float cell = 1.f, float patch_z = 10.f);

// The 8 filaments of the D2 colour editor mock-up (T0..T7): white, black, red, yellow, blue, green,
// wood brown, grey. Index = tool.
std::vector<Rgb8> default_tool_palette();
std::vector<std::string> default_tool_names();

}}}} // namespace Slic3r::D5X::Color::TestModels
