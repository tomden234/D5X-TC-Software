// D5X: KI-Teileerkennung (AP5) - see SegmentPaint.hpp.
// License: AGPL-3.0, same as OrcaSlicer (see LICENSE.txt).
#include "d5x/segmentation/SegmentPaint.hpp"

#include "libslic3r/Model.hpp"
#include "libslic3r/TriangleSelector.hpp"

#include <stdexcept>

namespace Slic3r {
namespace D5X {

std::string validate_facet_states(const ModelVolume& volume, const std::vector<int>& facet_states, int max_state)
{
    if (max_state < 1 || max_state > int(EnforcerBlockerType::ExtruderMax))
        return "max_state out of range";
    const size_t triangles = volume.mesh().its.indices.size();
    if (facet_states.size() != triangles)
        return "facet_states has " + std::to_string(facet_states.size()) + " entries, the volume has " +
               std::to_string(triangles) + " triangles";
    for (size_t i = 0; i < facet_states.size(); ++i) {
        const int s = facet_states[i];
        if (s < -1 || s > max_state)
            return "facet_states[" + std::to_string(i) + "] = " + std::to_string(s) + " is outside -1.." +
                   std::to_string(max_state);
    }
    return {};
}

SegmentPaintResult apply_facet_states(ModelVolume& volume, const std::vector<int>& facet_states, bool keep_existing,
                                      int max_state)
{
    const std::string error = validate_facet_states(volume, facet_states, max_state);
    if (!error.empty())
        throw std::invalid_argument(error);

    SegmentPaintResult result;
    result.triangles = int(facet_states.size());

    // Same sequence as TextureDisplacementBakeJob::finalize(): selector on the volume mesh,
    // optionally seeded with the existing paint, then whole original triangles are set.
    TriangleSelector selector(volume.mesh());
    if (keep_existing) {
        const TriangleSelector::TriangleSplittingData& existing = volume.mmu_segmentation_facets.get_data();
        if (!existing.bitstream.empty())
            selector.deserialize(existing, false);
    }
    for (size_t i = 0; i < facet_states.size(); ++i) {
        const int s = facet_states[i];
        if (s < 0) {
            ++result.kept;
            continue;
        }
        // set_facet() also merges an earlier split of this triangle back into one triangle.
        selector.set_facet(int(i), EnforcerBlockerType(s));
        if (s == 0)
            ++result.cleared;
        else
            ++result.painted;
    }
    volume.mmu_segmentation_facets.set(selector);
    return result;
}

} // namespace D5X
} // namespace Slic3r
