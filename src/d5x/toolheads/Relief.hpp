// D5XSlicer (D5X-TC) - toolheads: finds embossed or engraved logos and text on the top surfaces of a part.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// UI independent. A "relief" is a flat, upward facing patch that lies slightly above (embossed) or below
// (engraved) a larger flat upward facing surface and inside its outline. Patches that sit close together
// and are about equally high are one feature: three or more of them in a row are text, fewer are a logo.
#pragma once

#include <admesh/stl.h>

#include <string>
#include <vector>

namespace Slic3r { namespace D5X { namespace Toolheads {

enum class ReliefKind { Logo, Text };

struct ReliefFeature
{
    ReliefKind kind     = ReliefKind::Logo;
    bool       engraved = false;
    double     min_x = 0., min_y = 0., max_x = 0., max_y = 0.; // mm, print coordinates
    double     z      = 0.; // height of the feature's top face
    double     height = 0.; // mm above (or below) the surface around it
    double     detail_mm = 0.; // smallest width of a patch: the nozzle has to be finer than this
    int        patches = 0;
    bool       sure = false; // several small patches in a row (stroke width of letters): sure; single, large or edge findings: not sure
};

struct ReliefOptions
{
    double min_height_mm = 0.15; // lower steps are texture, not a logo
    double max_height_mm = 4.;
    double max_area_share = 0.5; // a patch bigger than this share of the surface around it is no relief
    double min_patch_mm2 = 0.5;  // smaller patches are noise
    double max_box_share = 0.15; // a feature as big as this share of the part's footprint is a step or rim
    double max_detail_mm = 40.;  // a 'logo' whose thinnest part is wider than this is a pocket or a plateau
    double min_detail_mm = 0.35; // thinner strokes are mesh noise
    int    max_features  = 40;   // more findings on one part are a pattern (lithophane, texture)
    int    max_patches   = 120;  // more patches in one group are a pattern or noise
};

std::vector<ReliefFeature> find_reliefs(const indexed_triangle_set &mesh, const ReliefOptions &options = {});

}}} // namespace Slic3r::D5X::Toolheads
