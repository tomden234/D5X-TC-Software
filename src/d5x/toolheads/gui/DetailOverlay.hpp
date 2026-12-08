// D5XSlicer (DTC) - "Details erkannt": list of embossed logos and text in the Prepare view, with marks on the plate.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once
#include <string>
#include <vector>

namespace Slic3r { namespace GUI { class GLCanvas3D; struct Camera; } }

namespace Slic3r { namespace D5X { namespace Toolheads {

struct DetailInfo { std::string label, key, title, sub; int kind = 0, pw = 0, ph = 0; std::vector<unsigned char> preview; /*0 text, 1 logo*/ double detail_mm = 0.; bool sure = true; int suggested = -1, chosen = -1; };
struct DetailTool   { int index; double nozzle; std::string colour; };
// shared with the sidebar panel (Filament tab)
const std::vector<DetailInfo> &detail_infos();
const std::vector<DetailTool> &  detail_tools();
int                            detail_revision();
int                            detail_selected();
void                           detail_select(int row);
void                           detail_set_choice(int row, int tool); // tool < 0: back to the suggestion

// Called from GLCanvas3D::_render_overlays (3D view only). Draws into the current ImGui frame.
void render_detail_overlay(GUI::GLCanvas3D &canvas, const GUI::Camera &camera, float scale, float top_margin, float bottom_margin);
// Called from GLCanvas3D::render after the objects (3D view only): every triangle in the colour of its
// purpose, as the test bench shows it. Switched in the "Zwecke" block of the overlay.
void render_purpose_colours(const GUI::GLCanvas3D &canvas);

}}} // namespace Slic3r::D5X::Toolheads
