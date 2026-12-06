// D5XSlicer (D5X-TC) - "Details erkannt": list of embossed logos and text in the Prepare view, with marks on the plate.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

namespace Slic3r { namespace GUI { class GLCanvas3D; struct Camera; } }

namespace Slic3r { namespace D5X { namespace Toolheads {

// Called from GLCanvas3D::_render_overlays (3D view only). Draws into the current ImGui frame.
void render_detail_overlay(GUI::GLCanvas3D &canvas, const GUI::Camera &camera, float scale, float top_margin, float bottom_margin);

}}} // namespace Slic3r::D5X::Toolheads
