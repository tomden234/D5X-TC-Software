// D5XSlicer (D5X-TC) - AP3 theme ("V3 Luftig": off-white, petrol, orange, light and dark).
// OrcaSlicer paints with fixed light-theme colours and translates them to dark ones in two places
// (StateColor.cpp, BitmapCache.cpp). This module is the third column of that table: for an Orca colour
// it returns the D5X colour. The values come from resources/d5x/themes/d5x_theme.json (design tokens
// of package D2); built-in copies are used when the file is missing or a token is broken.
// Colours are 0xRRGGBB. Standard library only in this header.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

#include <cstdint>
#include <map>
#include <string>
#include <vector>

namespace Slic3r { namespace D5X { namespace Theme {

using Rgb = std::uint32_t;

constexpr Rgb PETROL       = 0x0A7A80; // main accent (D2-F3), carries white text in both modes
constexpr Rgb PETROL_HOVER = 0x08696E;

struct Entry
{
    Rgb         orca_light; // colour written in Orca's code
    Rgb         orca_dark;  // Orca's dark translation of it
    Rgb         light;      // D5X colours
    Rgb         dark;
    const char *token_light; // keys below "color.light" / "color.dark" in the token file, empty = fixed
    const char *token_dark;
};

// The active table (built-in values until load() was successful).
const std::vector<Entry> &table();

// Reads the token file. Unknown or malformed tokens keep the built-in value. Returns the number of
// tokens taken from the file, -1 when the file cannot be read or parsed.
int load(const std::string &json_path);

// Colour to paint for a colour that comes from Orca's code or from an earlier translation.
Rgb map_color(Rgb color, bool dark);
// Reverse direction: the light D5X colour for a dark one (used when the user switches to the light theme).
Rgb to_light(Rgb color);

// Adds the accent colours to the text replacements BitmapCache applies to an SVG file.
void add_svg_replacements(std::map<std::string, std::string> &replaces, bool dark);

std::string to_hex(Rgb color); // "#RRGGBB"
double      contrast(Rgb a, Rgb b); // WCAG 2.1 contrast ratio

}}} // namespace Slic3r::D5X::Theme
