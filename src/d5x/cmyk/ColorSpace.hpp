// D5XSlicer (D5X-TC) - AP12 CMYK-like colour printing with thin alternating layers.
// Colour spaces and colour difference: sRGB <-> linear RGB <-> CIE XYZ (D65) <-> CIELAB, CIEDE2000.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

#include <string>

namespace Slic3r { namespace D5X { namespace Cmyk {

// Three channels in [0, 1]. Whether the values are gamma encoded (sRGB) or linear light is stated
// by every function that takes or returns an Rgb.
struct Rgb
{
    double r = 0.;
    double g = 0.;
    double b = 0.;
};

// CIELAB (D65 white, 2 degree observer). L in [0, 100].
struct Lab
{
    double L = 0.;
    double a = 0.;
    double b = 0.;
};

// "#RRGGBB" or "RRGGBB" (case insensitive) -> sRGB in [0, 1]. Returns false on malformed input.
bool   parse_hex(const std::string &hex, Rgb &srgb_out);
// sRGB in [0, 1] (clamped) -> "#RRGGBB".
std::string to_hex(const Rgb &srgb);

// IEC 61966-2-1 transfer function.
double srgb_to_linear(double v);
double linear_to_srgb(double v);
Rgb    srgb_to_linear(const Rgb &srgb);
Rgb    linear_to_srgb(const Rgb &linear);

// Linear sRGB primaries, D65.
Lab linear_to_lab(const Rgb &linear);
Rgb lab_to_linear(const Lab &lab);
Lab srgb_to_lab(const Rgb &srgb);
Rgb lab_to_srgb(const Lab &lab);

// True when all channels are within [-eps, 1 + eps].
bool in_unit_cube(const Rgb &c, double eps = 1e-9);
Rgb  clamp01(const Rgb &c);

// CIE 1976 colour difference (Euclidean distance in CIELAB).
double delta_e76(const Lab &x, const Lab &y);
// CIEDE2000 colour difference (Sharma, Wu, Dalal 2005), kL = kC = kH = 1.
double delta_e2000(const Lab &x, const Lab &y);

}}} // namespace Slic3r::D5X::Cmyk
