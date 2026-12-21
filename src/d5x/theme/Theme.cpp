// D5XSlicer (DTC) - AP3 theme, see Theme.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "Theme.hpp"

#include <nlohmann/json.hpp>

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <filesystem>
#include <fstream>

namespace Slic3r { namespace D5X { namespace Theme {

namespace {

// Two rows with the same dark colour must have the same light colour, otherwise to_light() is ambiguous.
// Not translated on purpose: #6B6A6A (Orca compares against it to detect the dark mode) and #3B4446
// (dark top bar, stays dark in the light theme, D2-F8).
std::vector<Entry> builtin_table()
{
    return {
        {0x009688, 0x00675B, PETROL, PETROL, "accent2", ""},                    // main accent
        {0x26A69A, 0x008172, 0x00662A, 0x008A36, "", ""},                       // accent, mouse over (green like the accent, Tom 2026-12-20: #007A30)
        {0xFF6F00, 0xD15B00, 0xDE6A14, 0xF08C3A, "accent", "accent"},           // second accent
        {0xEFF1F0, 0x141718, 0xEFF1F0, 0x141718, "bg_app", "bg_app"},           // behind the cards (D5X only)
        {0xFFFFFF, 0x2D2D31, 0xFAFBFA, 0x1D2122, "bg_panel", "bg_panel"},       // window, off-white
        {0xF8F8F8, 0x36363C, 0xF1F3F2, 0x242A2B, "bg_panel_alt", "bg_panel_alt"},
        {0xF1F1F1, 0x36363B, 0xF1F3F2, 0x242A2B, "bg_panel_alt", "bg_panel_alt"},
        {0xF4F4F4, 0x36363D, 0xF4F6F5, 0x22282A, "bg_input", "bg_input"},
        {0xDFDFDF, 0x3E3E45, 0xE9EDEC, 0x2A3233, "bg_hover", "bg_hover"},       // button
        {0xD4D4D4, 0x4D4D54, 0xDCE1E0, 0x2F3637, "border", "border"},           // button, mouse over
        {0xEEEEEE, 0x4C4C55, 0xDCE1E0, 0x2F3637, "border", "border"},           // separator
        {0xDBDBDB, 0x4A4A51, 0xDCE1E0, 0x2F3637, "border", "border"},           // input border
        {0xCECECE, 0x54545B, 0xDCE1E0, 0x2F3637, "border", "border"},
        {0xBFE1DE, 0x223C3C, 0xD6EAEA, 0x173A3B, "bg_selected", "bg_selected"}, // checked list item
        {0xE5F0EE, 0x283232, 0xD9ECEC, 0x193536, "accent2_soft", "accent2_soft"},
        {0x262E30, 0xEFEFF0, 0x1D2223, 0xE2E7E6, "text", "text"},
    };
}

std::vector<Entry> &storage()
{
    static std::vector<Entry> t = builtin_table();
    return t;
}

bool read_token(const nlohmann::json &colors, const char *mode, const char *key, Rgb &out)
{
    if (!*key || !colors.contains(mode) || !colors[mode].is_object())
        return false;
    const auto it = colors[mode].find(key);
    if (it == colors[mode].end() || !it->is_string())
        return false;
    const std::string s = it->get<std::string>();
    if (s.size() != 7 || s[0] != '#' || s.find_first_not_of("0123456789abcdefABCDEF", 1) != std::string::npos)
        return false;
    out = Rgb(std::stoul(s.substr(1), nullptr, 16));
    return true;
}

double luminance(Rgb c)
{
    auto lin = [](double v) { v /= 255.; return v <= 0.04045 ? v / 12.92 : std::pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * lin((c >> 16) & 255) + 0.7152 * lin((c >> 8) & 255) + 0.0722 * lin(c & 255);
}

} // namespace

const std::vector<Entry> &table() { return storage(); }

int load(const std::string &json_path)
{
    std::ifstream f(std::filesystem::u8path(json_path));
    if (!f)
        return -1;
    const nlohmann::json j = nlohmann::json::parse(f, nullptr, false);
    if (j.is_discarded() || !j.is_object() || !j.contains("color") || !j["color"].is_object())
        return -1;
    std::vector<Entry> t = builtin_table();
    int n = 0;
    for (Entry &e : t) {
        n += read_token(j["color"], "light", e.token_light, e.light);
        // The main accent is the same in both modes because Orca puts white text on it.
        if (e.orca_light == 0x009688)
            e.dark = e.light;
        n += read_token(j["color"], "dark", e.token_dark, e.dark);
    }
    storage() = std::move(t);
    return n;
}

Rgb map_color(Rgb color, bool dark)
{
    for (const Entry &e : table())
        if (color == e.orca_light)
            return dark ? e.dark : e.light;
    if (dark)
        for (const Entry &e : table())
            if (color == e.orca_dark || color == e.light)
                return e.dark;
    return color;
}

Rgb to_light(Rgb color)
{
    for (const Entry &e : table())
        if (color == e.dark || color == e.orca_dark)
            return e.light;
    return color;
}

void add_svg_replacements(std::map<std::string, std::string> &replaces, bool dark)
{
    for (Rgb orca : {Rgb(0x009688), Rgb(0x26A69A), Rgb(0xFF6F00)}) {
        const std::string from = to_hex(orca), to = to_hex(map_color(orca, dark));
        replaces["\"" + from + "\""] = "\"" + to + "\"";
        replaces[from]               = to;
    }
}

std::string to_hex(Rgb color)
{
    char buf[8];
    std::snprintf(buf, sizeof(buf), "#%06X", unsigned(color & 0xFFFFFF));
    return buf;
}

double contrast(Rgb a, Rgb b)
{
    const double la = luminance(a), lb = luminance(b);
    return (std::max(la, lb) + 0.05) / (std::min(la, lb) + 0.05);
}

}}} // namespace Slic3r::D5X::Theme
