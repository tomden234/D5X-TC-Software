// D5XSlicer (D5X-TC) - AP3: tests of the theme table, the token file and its contrast (WCAG AA).
// Usage: d5x_theme_test <resources/d5x/themes/d5x_theme.json>   License: AGPL-3.0.
#include "d5x/theme/Theme.hpp"

#include <cstdio>
#include <fstream>
#include <string>

using namespace Slic3r::D5X::Theme;

static int g_checks = 0, g_failed = 0;
#define CHECK(x) do { ++g_checks; if (!(x)) { ++g_failed; std::printf("FAILED line %d: %s\n", __LINE__, #x); } } while (0)

static void check_table()
{
    for (const Entry &a : table()) {
        CHECK(map_color(a.orca_light, false) == a.light);
        CHECK(map_color(a.orca_light, true) == a.dark);
        CHECK(map_color(a.orca_dark, true) == a.dark);
        CHECK(map_color(a.light, false) == a.light); // painting twice must not change the colour
        CHECK(map_color(a.dark, true) == a.dark);
        CHECK(map_color(a.light, true) == a.dark);   // switch light -> dark
        CHECK(to_light(a.dark) == a.light);          // switch dark -> light
    }
    auto dark_of  = [](Rgb c) { return map_color(c, true); };
    auto light_of = [](Rgb c) { return map_color(c, false); };
    // Text 4.5:1, accent areas with Orca's white text 4.5:1, accent graphics on panels 3:1.
    for (Rgb bg : {Rgb(0xFFFFFF), Rgb(0xF8F8F8), Rgb(0xF4F4F4), Rgb(0xDFDFDF), Rgb(0xBFE1DE)}) {
        CHECK(contrast(light_of(0x262E30), light_of(bg)) >= 4.5);
        CHECK(contrast(dark_of(0x262E30), dark_of(bg)) >= 4.5);
    }
    CHECK(contrast(0xFEFEFE, light_of(0x009688)) >= 4.5);
    CHECK(contrast(0xFEFEFE, dark_of(0x009688)) >= 4.5);
    CHECK(contrast(light_of(0x009688), light_of(0xFFFFFF)) >= 3.0);
    CHECK(contrast(dark_of(0x009688), dark_of(0xFFFFFF)) >= 3.0);
}

int main(int argc, char **argv)
{
    check_table(); // built-in values
    const Rgb builtin_accent = map_color(0x009688, false);
    CHECK(load("does_not_exist.json") == -1);
    {
        std::ofstream("d5x_theme_broken.json") << "{\"color\": {\"light\": {\"accent2\": \"red\", \"text\": 5}}}";
        CHECK(load("d5x_theme_broken.json") == 0);
        CHECK(map_color(0x009688, false) == builtin_accent);
        std::ofstream("d5x_theme_broken.json") << "{ not json";
        CHECK(load("d5x_theme_broken.json") == -1);
        std::remove("d5x_theme_broken.json");
    }
    if (argc > 1) {
        const int n = load(argv[1]);
        std::printf("%d tokens from %s\n", n, argv[1]);
        CHECK(n == 29); // 15 light + 14 dark
        check_table();
    }
    CHECK(map_color(0x123456, false) == 0x123456 && map_color(0x123456, true) == 0x123456);
    std::map<std::string, std::string> r;
    add_svg_replacements(r, false);
    CHECK(r["\"#009688\""] == "\"" + to_hex(map_color(0x009688, false)) + "\"");
    CHECK(r["#FF6F00"] == to_hex(map_color(0xFF6F00, false)));
    std::printf("%d checks, %d failed\n", g_checks, g_failed);
    return g_failed ? 1 : 0;
}
