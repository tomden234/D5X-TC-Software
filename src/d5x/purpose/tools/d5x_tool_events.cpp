// D5XSlicer (DTC) - CLI: events of a G-code file as JSON (1.5, for the twin and for checks without the GUI).
// Usage: d5x_tool_events <file.gcode> [out.json]     License: AGPL-3.0, see LICENSE.txt.
#include "d5x/purpose/ToolEvents.hpp"

#include <cstdio>
#include <fstream>
#include <iostream>
#include <sstream>

int main(int argc, char **argv)
{
    using namespace Slic3r::D5X::Purpose;
    if (argc < 2) {
        std::fprintf(stderr, "usage: d5x_tool_events <file.gcode> [out.json]\n");
        return 2;
    }
    std::ifstream in(argv[1], std::ios::binary);
    if (!in) {
        std::fprintf(stderr, "cannot read %s\n", argv[1]);
        return 1;
    }
    std::stringstream ss;
    ss << in.rdbuf();
    const std::string g = ss.str();
    const auto ev = parse_events(g);
    const auto s  = summarize(ev, print_time_s(g));
    const std::string j = to_json(ev, s);
    if (argc > 2) {
        std::ofstream(argv[2], std::ios::binary) << j;
    } else
        std::cout << j << "\n";
    std::fprintf(stderr, "%zu events, tool changes %d, share of print time %.1f %%\n", ev.size(), s.count[0], 100.0 * s.tool_time_share());
    return 0;
}
