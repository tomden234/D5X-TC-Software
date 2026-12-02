// D5X: KI-Teileerkennung (AP5) - write per-triangle part colours into the multi-material painting.
// License: AGPL-3.0, same as OrcaSlicer (see LICENSE.txt).
//
// The segmentation runs in Python (plugin + service, d5x_services/segment). Its result is one
// paint state per triangle of a model volume (OrcaSlicer EnforcerBlockerType: 0 = not painted,
// 1 = Extruder1 = T0, ..., 8 = T7; -1 = leave this triangle as it is). This file converts that
// vector into the volume's FacetsAnnotation (mmu_segmentation_facets) via TriangleSelector,
// exactly like TextureDisplacementBakeJob does for baked colours. The 3MF format (paint_color)
// is therefore unchanged and readable by unmodified OrcaSlicer.
#pragma once

#include <string>
#include <vector>

namespace Slic3r {
class ModelVolume;
namespace D5X {

// Highest state the D5X-TC uses (8 tools T0..T7). OrcaSlicer itself allows up to 32.
constexpr int SEGMENT_MAX_STATE = 8;

struct SegmentPaintResult
{
    int triangles = 0; // triangles of the volume
    int painted   = 0; // triangles set to a tool (state 1..max)
    int cleared   = 0; // triangles set to "not painted" (state 0)
    int kept      = 0; // triangles left untouched (state -1)
};

// Empty string if `facet_states` fits `volume` (one entry per triangle, values -1..max_state),
// otherwise a short English error message for the plugin.
std::string validate_facet_states(const ModelVolume& volume, const std::vector<int>& facet_states,
                                  int max_state = SEGMENT_MAX_STATE);

// Apply the states. With keep_existing the current painting is loaded first, so triangles with
// state -1 keep their colour (also partially painted, split triangles); without it every
// triangle starts unpainted. Throws std::invalid_argument if validate_facet_states() fails.
SegmentPaintResult apply_facet_states(ModelVolume& volume, const std::vector<int>& facet_states, bool keep_existing,
                                      int max_state = SEGMENT_MAX_STATE);

} // namespace D5X
} // namespace Slic3r
