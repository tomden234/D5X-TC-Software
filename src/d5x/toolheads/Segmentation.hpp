// D5XSlicer (DTC) - toolheads: purpose of every triangle of a part (flat, fillet, hole, text, logo, curved).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// UI independent. This is the C++ form of the reference detection of the D5X test bench
// (d5x-pruefstand, pruefstand/erkennung.py); the defaults of SegmentParams are the values the bench
// tuned on its synthetic parts with exact ground truth. The steps:
//   A) planes: triangles joined over edges that bend less than flat_deg, checked for flatness;
//      flat strips of a faceted curve (a bore made of 16 strips) are told apart by their flat border;
//   B) curved pieces: the rest, joined over edges below sharp_deg. Per piece the axis comes from the
//      covariance of the normals, the centre from the point nearest to all normal lines, giving a
//      signed radius (concave < 0) and how much of the circle is covered: hole, fillet or curve;
//   C) relief: patches next to a large base (plane, or a cylinder of large radius) with a small
//      height. Several similar patches in a line are text, a patch with a complex outline is a logo;
//   D) bottoms of holes, smoothing of what is left.
// Everything is in the units of the mesh (mm); run it on the mesh as it is printed (scaled).
#pragma once

#include <admesh/stl.h>

#include <cstdint>
#include <vector>

namespace Slic3r { namespace D5X { namespace Toolheads {

enum class Purpose : uint8_t { Unknown = 0, Flat = 1, Fillet = 2, Hole = 3, Text = 4, Logo = 5, Curved = 6 };
constexpr int PURPOSE_COUNT = 7;

// short German name and the colour of the purpose in the test bench (#rrggbb)
const char *purpose_name(Purpose p);
const char *purpose_colour(Purpose p);

struct SegmentParams
{
    double flat_deg         = 1.0371;  // a_flach: edges below this bend join triangles into one plane
    double plane_tol_deg    = 7.3326;  // plan_tol: max. deviation of a normal inside a plane
    double sharp_deg        = 36.32;  // a_scharf: edges from this bend on are sharp
    double plane_min_mm2    = 1.7415;  // flaeche_min: smaller planes are no faces of their own
    double facet_border     = 0.12026; // facette_rand: share of flat bends on the border of a facet strip
    double facet_ratio      = 3.6642;  // facette_verh: max. width of a facet / width of its neighbours
    double base_min_mm2     = 35.763;  // basis_min_abs: min. area of a base for relief
    double base_min_share   = 0.025756;// basis_min_rel: ... or this share of the whole surface
    double base_island      = 0.39716; // basis_insel_rel: pocket floor / plateau counts as base from this share of the largest plane
    double rev_tol          = 0.090008;// spread of n.axis for a surface of revolution
    double fit_tol          = 0.13501;// relative residual of the circle fit
    double hole_cover_deg   = 291.63;  // loch_abdeckung: min. covered circumference of a hole
    double hole_dmax_mm     = 20.829;  // loch_dmax: max. hole diameter
    double fillet_rmax_mm   = 17.224;  // rund_rmax: max. radius of a fillet
    double fillet_cover_deg = 298.97;  // rund_abdeckung: max. circumference of a fillet
    double relief_hmin_mm   = 0.079167; // min. relief height
    double relief_hmax_mm   = 2.8735;  // max. relief height
    double glyph_lmax_mm    = 36.348;  // max. size of a letter
    int    text_nmin        = 2;       // min. letters of a text
    double text_cv_max      = 0.54146; // max. size spread of the letters
    double text_variety     = 0.011854; // min. shape variety (against a grid of studs)
    double text_outlier     = 3.0189;  // max. size factor of a letter to the median
    double text_stroke_tol  = 0.3623;  // max. relative deviation of the stroke width to the median
    double text_line        = 0.25517; // max. width/length of the letters' layout (a line, not a grid)
    double text_gap         = 2.3285;  // max. gap between letters / letter size
    double logo_complex     = 1.4285;  // min. perimeter / perimeter of the bounding box of a logo
    double logo_fill        = 0.714; // max. filling of the bounding box of a logo
    double logo_lmin_mm     = 1.0595;  // min. logo size
    double logo_lmax_mm     = 91.444;  // max. relief size
    double cyl_rmin_mm      = 3.8283;  // min. radius of a curved base for text/logo
    double base_level_tol_mm = 0.035106;   // basis_tol: faces of a letter up to this height over the base are the base (inside of P, O, A)
    int    smooth_passes    = 2;       // glaetten: passes that give unclear triangles the majority of their neighbours
};

struct SegHole   { double diameter = 0., cover_deg = 0.; double axis[3] = {0, 0, 1}; int parts = 0; };
struct SegFillet { double radius = 0., area = 0.; };
struct SegText   { int letters = 0; double height = 0., size = 0., stroke = 0.; bool raised = true; };
struct SegLogo   { double size = 0., complexity = 0., fill = 0., stroke = 0.; bool raised = true; };

struct Segmentation
{
    std::vector<Purpose>   purpose;  // one per triangle of the input, Unknown for degenerate or duplicate ones
    std::vector<SegHole>   holes;
    std::vector<SegFillet> fillets;
    std::vector<SegText>   texts;
    std::vector<SegLogo>   logos;
    double area[PURPOSE_COUNT] = {}; // mm2 per purpose
    int    open_edges = 0, nonmanifold_edges = 0;

    // narrowest stroke of text and logos (0: none): the nozzle for them has to be at most half of it
    double finest_stroke() const;
};

Segmentation segment(const indexed_triangle_set &mesh, const SegmentParams &params = {});

}}} // namespace Slic3r::D5X::Toolheads
