// D5X: question when a model with more colours than the DTC (5X) has 0.5 mm heads is imported (Tom 2026-12-20).
// Copyright (c) 2026 DTC project. License: AGPL-3.0.
#pragma once

#include <string>
#include <vector>

class wxWindow;

namespace Slic3r {
class Model;
namespace D5X { namespace Color {

// Called while a file made for another printer is imported on the DTC (5X), before its objects reach the plate.
// model: the objects of the file. file_colours: "filament_colour" of the file, may be empty.
//
// The objects use more colours than the printer has heads with its standard nozzle (six with 0.5 mm): asks
//   - whether the other heads (0.25 mm and 1.0 mm) are used as well or only the six 0.5 mm heads, and
//   - whether the heads keep the colours set in the slicer or take the colours of the model,
// then moves the colours to the heads (filament of objects and parts, colour painting; colours without a head of
// their own go to the most similar colour) and, if chosen, sets the colours of the heads. The two answers are
// remembered ("d5x_import_heads", "d5x_import_colours"). Returns true when the model was changed.
// Six colours or fewer: nothing is asked, the colours go to the six 0.5 mm heads in the order of the file (a
// notification says so). Another printer: nothing is changed.
bool import_model_colours(wxWindow *parent, Model &model, const std::vector<std::string> &file_colours);

}}} // namespace Slic3r::D5X::Color
