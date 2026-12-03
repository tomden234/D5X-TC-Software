// D5XSlicer (D5X-TC) - AP11 report tool: multi-nozzle analysis of a G-code file.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Usage: d5x_multinozzle_report <file.gcode> [--nozzles 0.4,0.4,0.4,0.4,0.4,0.4,1.0,0.2]
//            [--change-time 14] [--purge-mm3 28] [--density 1.24] [--layers out.csv]
// Prints a JSON report to stdout: tool changes (as printed and the minimum for the same layer
// tool sets), change time and prime station waste (estimate), Orca's time and weight, the
// combined infill layers per tool and the result of the height rule check. Exit code 0 = height
// rule kept, 2 = violations, 1 = error. Reads only the file, writes nothing else.
#include <algorithm>
#include <cstdlib>
#include <exception>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <vector>

#include "d5x/multinozzle/GCodeTrace.hpp"
#include "d5x/multinozzle/ToolSequence.hpp"

using namespace Slic3r::D5X::MultiNozzle;

namespace {

std::vector<double> parse_list(const std::string &s)
{
    std::vector<double> out;
    std::stringstream   ss(s);
    std::string         item;
    while (std::getline(ss, item, ','))
        out.push_back(std::atof(item.c_str()));
    return out;
}

std::string json_escape(const std::string &s)
{
    std::string o;
    for (char c : s) {
        if (c == '"' || c == '\\')
            o += '\\';
        o += c;
    }
    return o;
}

int usage()
{
    std::cerr << "usage: d5x_multinozzle_report <file.gcode> [--nozzles d0,d1,...] [--change-time s] [--purge-mm3 v] "
                 "[--density g/cm3] [--layers out.csv]\n";
    return 1;
}

} // namespace

int main(int argc, char **argv)
{
    if (argc < 2)
        return usage();
    std::string         path = argv[1], layers_csv;
    std::vector<double> nozzles;
    ChangeCost          cost;
    for (int i = 2; i < argc; ++i) {
        const std::string a = argv[i];
        if (i + 1 >= argc)
            return usage();
        const std::string v = argv[++i];
        if (a == "--nozzles")
            nozzles = parse_list(v);
        else if (a == "--change-time")
            cost.seconds_per_change = std::atof(v.c_str());
        else if (a == "--purge-mm3")
            cost.purge_mm3_per_change = std::atof(v.c_str());
        else if (a == "--density")
            cost.filament_density_g_cm3 = std::atof(v.c_str());
        else if (a == "--layers")
            layers_csv = v;
        else
            return usage();
    }
    try {
        const GCodeTrace t = parse_gcode_file(path);
        if (nozzles.empty()) {
            // Orca writes the configuration at the end of the file: "; nozzle_diameter = 0.4,0.4,..."
            auto it = t.stats.find("nozzle_diameter");
            if (it != t.stats.end())
                nozzles = parse_list(it->second);
        }
        HeightRuleParams p;
        for (std::size_t i = 0; i < nozzles.size(); ++i)
            p.tip_radius_mm[int(i)] = assumed_tip_radius(nozzles[i]);
        const auto violations = check_height_rule(t.extrusions, p);

        LayerTools sets(t.layer_tools);
        for (auto &s : sets) {
            std::set<unsigned int> u(s.begin(), s.end());
            s.assign(u.begin(), u.end());
        }
        const std::size_t    minimal = minimal_tool_changes(sets);
        const ChangeEstimate est     = estimate_changes(t.tool_changes, cost);

        // combined infill: extrusions whose height is above the layer's own thickness
        std::map<int, std::set<int>> layers_per_tool, combined_layers_per_tool;
        std::map<int, double>        max_height_per_tool;
        std::vector<double>          layer_thickness(t.layer_z.size(), 0.);
        for (std::size_t i = 0; i < t.layer_z.size(); ++i)
            layer_thickness[i] = i == 0 ? t.layer_z[0] : t.layer_z[i] - t.layer_z[i - 1];
        for (const Extrusion &e : t.extrusions) {
            if (e.layer < 0)
                continue;
            layers_per_tool[e.tool].insert(e.layer);
            max_height_per_tool[e.tool] = std::max(max_height_per_tool[e.tool], e.height);
            if (e.height > layer_thickness[std::size_t(e.layer)] + 1e-3)
                combined_layers_per_tool[e.tool].insert(e.layer);
        }

        std::ostringstream o;
        o << std::fixed << std::setprecision(3);
        o << "{\n  \"file\": \"" << json_escape(path) << "\",\n";
        o << "  \"layers\": " << t.layer_tools.size() << ",\n";
        o << "  \"tool_changes\": " << t.tool_changes << ",\n";
        o << "  \"minimal_tool_changes\": " << minimal << ",\n";
        o << "  \"change_estimate\": {\"seconds_per_change\": " << cost.seconds_per_change << ", \"time_s\": " << est.time_s
          << ", \"purge_mm3_per_change_assumed\": " << cost.purge_mm3_per_change << ", \"purge_mm3\": " << est.purge_mm3
          << ", \"purge_g\": " << est.purge_g << "},\n";
        o << "  \"orca_estimated_time_s\": " << t.estimated_time_s() << ",\n";
        o << "  \"orca_filament_weight_g\": " << t.filament_weight_g() << ",\n";
        o << "  \"tools\": [";
        bool first = true;
        for (const auto &[tool, ls] : layers_per_tool) {
            o << (first ? "\n" : ",\n") << "    {\"tool\": " << tool << ", \"layers\": " << ls.size()
              << ", \"combined_layers\": " << combined_layers_per_tool[tool].size()
              << ", \"max_extrusion_height_mm\": " << max_height_per_tool[tool]
              << ", \"filament_mm\": " << (t.filament_mm.count(tool) ? t.filament_mm.at(tool) : 0.) << "}";
            first = false;
        }
        o << "\n  ],\n";
        o << "  \"height_rule\": {\"ok\": " << (violations.empty() ? "true" : "false") << ", \"violations\": " << violations.size();
        if (!violations.empty()) {
            const HeightViolation &v = violations.front();
            o << ", \"first\": {\"tool\": " << v.tool << ", \"z\": " << v.z << ", \"obstacle_top\": " << v.obstacle_top << ", \"x\": " << v.x
              << ", \"y\": " << v.y << "}";
        }
        o << ", \"tip_radius_assumed\": true}\n}\n";
        std::cout << o.str();

        if (!layers_csv.empty()) {
            std::ofstream csv(layers_csv);
            csv << "layer;z;tools_in_print_order\n";
            for (std::size_t i = 0; i < t.layer_tools.size(); ++i) {
                csv << i << ';' << std::setprecision(3) << std::fixed << t.layer_z[i] << ';';
                for (std::size_t k = 0; k < t.layer_tools[i].size(); ++k)
                    csv << (k ? " " : "") << 'T' << t.layer_tools[i][k];
                csv << '\n';
            }
        }
        return violations.empty() ? 0 : 2;
    } catch (const std::exception &ex) {
        std::cerr << "error: " << ex.what() << "\n";
        return 1;
    }
}
