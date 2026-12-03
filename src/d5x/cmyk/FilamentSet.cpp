// D5XSlicer (D5X-TC) - AP12 filament sets.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "FilamentSet.hpp"

#include <algorithm>

namespace Slic3r { namespace D5X { namespace Cmyk {

Rgb Filament::effective_linear() const
{
    if (has_measured)
        return srgb_to_linear(clamp01(measured_srgb));
    Rgb srgb{0.5, 0.5, 0.5};
    parse_hex(color_hex, srgb);
    return srgb_to_linear(srgb);
}

const Filament *FilamentSet::by_tool(int tool) const
{
    for (const Filament &f : filaments)
        if (f.tool == tool)
            return &f;
    return nullptr;
}

Filament *FilamentSet::by_tool(int tool)
{
    for (Filament &f : filaments)
        if (f.tool == tool)
            return &f;
    return nullptr;
}

std::vector<int> FilamentSet::tools() const
{
    std::vector<int> out;
    for (const Filament &f : filaments)
        out.push_back(f.tool);
    std::sort(out.begin(), out.end());
    out.erase(std::unique(out.begin(), out.end()), out.end());
    return out;
}

namespace {

Filament make_filament(int tool, const char *name, const char *hex, double td)
{
    Filament f;
    f.tool = tool;
    f.name = name;
    f.material = "PLA";
    f.color_hex = hex;
    f.td_mm = td;
    f.td_assumed = true;
    f.nozzle_diameter = 0.4;
    return f;
}

} // namespace

FilamentSet default_cmykw_set()
{
    // Nominal colours of typical PLA spools and transmission distances in the range HueForge users
    // report for such filaments. All of it is an assumption until Tom's filaments are calibrated.
    FilamentSet s;
    s.id = "cmykw-default";
    s.name = "CMYKW Standard (Annahme, nicht kalibriert)";
    s.filaments = {
        make_filament(0, "Cyan", "#0091D0", 3.0),
        make_filament(1, "Magenta", "#D4007A", 2.5),
        make_filament(2, "Yellow", "#F5D400", 4.0),
        make_filament(3, "Black", "#1C1C1C", 0.6),
        make_filament(4, "White", "#F0F0F0", 2.0),
    };
    return s;
}

FilamentSet default_cmykw_rgb_set()
{
    FilamentSet s = default_cmykw_set();
    s.id = "cmykw-rgb-default";
    s.name = "CMYKW + RGB (Annahme, nicht kalibriert)";
    s.filaments.push_back(make_filament(5, "Red", "#C8102E", 2.5));
    s.filaments.push_back(make_filament(6, "Green", "#009A44", 2.5));
    s.filaments.push_back(make_filament(7, "Blue", "#0047AB", 2.0));
    return s;
}

}}} // namespace Slic3r::D5X::Cmyk
