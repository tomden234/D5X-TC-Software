// D5X: colour space conversions and colour difference (CIEDE2000) for the D5X colour tools (AP4).
// Copyright (c) 2026 D5X-TC project. License: AGPL-3.0 (same as OrcaSlicer, see LICENSE.txt).
//
// Dependency-free (C++17 standard library only) so the algorithms can be unit tested without
// building OrcaSlicer. sRGB uses the IEC 61966-2-1 transfer curve, CIELAB uses the D65 white
// point and the 2 degree observer, CIEDE2000 follows Sharma, Wu, Dalal (2005).
#pragma once

#include <array>
#include <cstdint>
#include <string>

namespace Slic3r { namespace D5X { namespace Color {

// 8 bit sRGB colour as stored by OrcaSlicer ("#RRGGBB").
struct Rgb8
{
    std::uint8_t r = 0, g = 0, b = 0;
    constexpr Rgb8() = default;
    constexpr Rgb8(std::uint8_t r_, std::uint8_t g_, std::uint8_t b_) : r(r_), g(g_), b(b_) {}
    bool operator==(const Rgb8 &o) const { return r == o.r && g == o.g && b == o.b; }
    bool operator!=(const Rgb8 &o) const { return !(*this == o); }
    bool operator<(const Rgb8 &o) const { return pack() < o.pack(); }
    std::uint32_t pack() const { return (std::uint32_t(r) << 16) | (std::uint32_t(g) << 8) | std::uint32_t(b); }
};

// CIELAB (D65, 2 degree observer).
struct Lab
{
    double L = 0., a = 0., b = 0.;
};

// Linear-light RGB in [0, 1] (no gamma).
using LinearRgb = std::array<double, 3>;

// Parses "#RRGGBB", "RRGGBB", "#RRGGBBAA" (alpha ignored) and "#RGB". Returns false on any other input.
bool parse_hex(const std::string &text, Rgb8 &out);
// "#RRGGBB" in upper case, the form OrcaSlicer writes into filament_colour.
std::string to_hex(const Rgb8 &c);

double     srgb_to_linear(double c01);
double     linear_to_srgb(double c01);
LinearRgb  to_linear(const Rgb8 &c);
// Clamps to [0, 1] and rounds to the nearest 8 bit value.
Rgb8       from_linear(const LinearRgb &c);

Lab  to_lab(const Rgb8 &c);
Lab  linear_to_lab(const LinearRgb &c);
// Inverse of to_lab(); out-of-gamut values are clamped per channel.
Rgb8 lab_to_rgb(const Lab &lab);

// CIE76 (Euclidean distance in CIELAB).
double delta_e76(const Lab &x, const Lab &y);
// CIEDE2000 with the parametric factors kL, kC, kH (all 1 for the reference conditions).
double ciede2000(const Lab &x, const Lab &y, double kL = 1., double kC = 1., double kH = 1.);
double ciede2000(const Rgb8 &x, const Rgb8 &y);

}}} // namespace Slic3r::D5X::Color
