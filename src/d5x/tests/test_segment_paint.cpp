// D5X: self-check of AP5 SegmentPaint (labels -> colour painting). No Catch2 needed.
// License: AGPL-3.0, same as OrcaSlicer (see LICENSE.txt).
// Run with: ctest --test-dir <build dir> -C Release -R "^d5x_" --output-on-failure
// NOT BUILT YET (2026-12-02): first compiled with the D5X build.
#include "d5x/segmentation/SegmentPaint.hpp"

#include "libslic3r/Model.hpp"
#include "libslic3r/TriangleMesh.hpp"

#include <cstdio>
#include <stdexcept>
#include <string>
#include <vector>

using namespace Slic3r;

static int failures = 0;
#define CHECK(cond)                                                                \
    do {                                                                           \
        if (!(cond)) {                                                             \
            std::fprintf(stderr, "FAILED %s:%d: %s\n", __FILE__, __LINE__, #cond); \
            ++failures;                                                            \
        }                                                                          \
    } while (0)

int main()
{
    Model        model;
    ModelObject* object = model.add_object();
    ModelVolume* volume = object->add_volume(TriangleMesh(its_make_cube(10., 10., 10.)));
    const int    n      = int(volume->mesh().its.indices.size());
    CHECK(n == 12);

    // wrong length and out-of-range states are rejected
    CHECK(!D5X::validate_facet_states(*volume, std::vector<int>(n - 1, 0)).empty());
    CHECK(!D5X::validate_facet_states(*volume, std::vector<int>(n, 9)).empty());
    CHECK(D5X::validate_facet_states(*volume, std::vector<int>(n, 8)).empty());
    bool thrown = false;
    try {
        D5X::apply_facet_states(*volume, std::vector<int>(n, -2), false);
    } catch (const std::invalid_argument&) {
        thrown = true;
    }
    CHECK(thrown);

    // T0 on two triangles, T7 on two, rest unpainted
    std::vector<int> states(n, 0);
    states[0] = states[1] = 1;
    states[2] = states[3] = 8;
    D5X::SegmentPaintResult r = D5X::apply_facet_states(*volume, states, false);
    CHECK(r.painted == 4 && r.cleared == n - 4 && r.kept == 0);
    // 3MF codes: same table as CONST_FILAMENTS in Model.cpp ("4" = Extruder1, "5C" = Extruder8)
    CHECK(volume->mmu_segmentation_facets.get_triangle_as_string(0) == "4");
    CHECK(volume->mmu_segmentation_facets.get_triangle_as_string(2) == "5C");
    CHECK(volume->mmu_segmentation_facets.get_triangle_as_string(5).empty());
    CHECK(volume->mmu_segmentation_facets.get_facets_strict(*volume, EnforcerBlockerType::Extruder1).indices.size() == 2);

    // keep_existing: -1 keeps T7 on triangle 2, triangle 0 becomes T2
    std::vector<int> update(n, -1);
    update[0] = 3;
    r = D5X::apply_facet_states(*volume, update, true);
    CHECK(r.kept == n - 1 && r.painted == 1);
    CHECK(volume->mmu_segmentation_facets.get_triangle_as_string(0) == "0C");
    CHECK(volume->mmu_segmentation_facets.get_triangle_as_string(2) == "5C");

    if (failures == 0)
        std::printf("d5x_segment_paint: all checks passed\n");
    return failures == 0 ? 0 : 1;
}
