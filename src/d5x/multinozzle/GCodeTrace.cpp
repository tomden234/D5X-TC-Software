// D5XSlicer (D5X-TC) - AP11 G-code trace of a multi-tool print and the height rule check.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "d5x/multinozzle/GCodeTrace.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <initializer_list>
#include <istream>
#include <limits>
#include <sstream>
#include <stdexcept>

namespace Slic3r {
namespace D5X {
namespace MultiNozzle {

namespace {

std::string trim(const std::string &s)
{
    std::size_t b = 0, e = s.size();
    while (b < e && std::isspace((unsigned char) s[b]))
        ++b;
    while (e > b && std::isspace((unsigned char) s[e - 1]))
        --e;
    return s.substr(b, e - b);
}

bool starts_with(const std::string &s, const char *prefix)
{
    const std::size_t n = std::char_traits<char>::length(prefix);
    return s.size() >= n && s.compare(0, n, prefix) == 0;
}

// Value after one of the given tag prefixes (comment text without the leading ';').
bool tag_value(const std::string &comment, std::initializer_list<const char *> tags, std::string &value)
{
    for (const char *tag : tags)
        if (starts_with(comment, tag)) {
            value = trim(comment.substr(std::char_traits<char>::length(tag)));
            return true;
        }
    return false;
}

double to_double(const std::string &s, double fallback = 0.)
{
    char       *end = nullptr;
    const double v  = std::strtod(s.c_str(), &end);
    return end == s.c_str() ? fallback : v;
}

} // namespace

double parse_orca_time(const std::string &text)
{
    // e.g. "1d 2h 3m 4s", "12m 5s", "45s"
    double             total = 0.;
    bool               any   = false;
    std::istringstream is(text);
    std::string        token;
    while (is >> token) {
        if (token.size() < 2)
            return -1.;
        const char   unit = token.back();
        const double v    = to_double(token.substr(0, token.size() - 1), -1.);
        if (v < 0.)
            return -1.;
        switch (unit) {
        case 'd': total += v * 86400.; break;
        case 'h': total += v * 3600.; break;
        case 'm': total += v * 60.; break;
        case 's': total += v; break;
        default: return -1.;
        }
        any = true;
    }
    return any ? total : -1.;
}

double GCodeTrace::estimated_time_s() const
{
    for (const char *key : {"estimated printing time (normal mode)", "model printing time"}) {
        auto it = stats.find(key);
        if (it != stats.end())
            return parse_orca_time(it->second);
    }
    return -1.;
}

double GCodeTrace::filament_weight_g() const
{
    auto it = stats.find("total filament used [g]");
    return it == stats.end() ? -1. : to_double(it->second, -1.);
}

GCodeTrace parse_gcode(std::istream &in)
{
    GCodeTrace trace;
    bool       abs_xyz = true, abs_e = true;
    double     x = 0., y = 0., z = 0., e = 0.;
    int        tool = -1;
    int        layer = -1;
    bool       have_layer_tags = false;
    double     height = 0., width = 0.;
    std::string role;

    auto start_layer = [&](double layer_z) {
        ++layer;
        trace.layer_tools.emplace_back();
        trace.layer_z.push_back(layer_z);
    };
    auto set_tool = [&](int new_tool, bool count) {
        if (count && tool >= 0 && new_tool != tool)
            ++trace.tool_changes;
        tool = new_tool;
    };

    std::string line;
    while (std::getline(in, line)) {
        if (!line.empty() && line.back() == '\r')
            line.pop_back();
        const std::size_t semi    = line.find(';');
        const std::string code    = trim(line.substr(0, semi));
        const std::string comment = semi == std::string::npos ? std::string() : trim(line.substr(semi + 1));

        if (code.empty()) {
            if (comment.empty())
                continue;
            std::string v;
            if (comment == "CHANGE_LAYER" || comment == "LAYER_CHANGE") {
                have_layer_tags = true;
                start_layer(z);
            } else if (tag_value(comment, {"Z_HEIGHT:", "Z:"}, v)) {
                if (layer >= 0 && have_layer_tags)
                    trace.layer_z[layer] = to_double(v, trace.layer_z[layer]);
            } else if (tag_value(comment, {"FEATURE:", "TYPE:"}, v)) {
                role = v;
            } else if (tag_value(comment, {"LAYER_HEIGHT:", "HEIGHT:"}, v)) {
                height = to_double(v, height);
            } else if (tag_value(comment, {"LINE_WIDTH:", "WIDTH:"}, v)) {
                width = to_double(v, width);
            } else {
                const std::size_t eq = comment.find(" = ");
                if (eq != std::string::npos)
                    trace.stats[trim(comment.substr(0, eq))] = trim(comment.substr(eq + 3));
            }
            continue;
        }

        // command word
        std::istringstream is(code);
        std::string        cmd;
        is >> cmd;
        for (char &c : cmd)
            c = char(std::toupper((unsigned char) c));

        if (cmd.size() >= 2 && cmd[0] == 'T' && std::all_of(cmd.begin() + 1, cmd.end(), [](char c) { return std::isdigit((unsigned char) c); })) {
            set_tool(std::atoi(cmd.c_str() + 1), true);
            continue;
        }
        if (cmd == "PRINT_START") {
            // D5X start macro: the first tool is picked up by the macro (TOOL=<n>), not a change.
            const std::size_t p = code.find("TOOL=");
            if (p != std::string::npos)
                set_tool(std::atoi(code.c_str() + p + 5), false);
            continue;
        }
        if (cmd == "G90") { abs_xyz = true; continue; }
        if (cmd == "G91") { abs_xyz = false; continue; }
        if (cmd == "M82") { abs_e = true; continue; }
        if (cmd == "M83") { abs_e = false; continue; }
        if (cmd == "G92") {
            std::string w;
            while (is >> w) {
                if (w.size() < 1) continue;
                const char   a = char(std::toupper((unsigned char) w[0]));
                const double v = to_double(w.substr(1));
                if (a == 'E') e = v;
                else if (a == 'X') x = v;
                else if (a == 'Y') y = v;
                else if (a == 'Z') z = v;
            }
            continue;
        }
        if (cmd != "G0" && cmd != "G1" && cmd != "G2" && cmd != "G3")
            continue;

        double nx = x, ny = y, nz = z, de = 0.;
        bool   has_e = false;
        std::string w;
        while (is >> w) {
            if (w.empty()) continue;
            const char   a = char(std::toupper((unsigned char) w[0]));
            const double v = to_double(w.substr(1));
            switch (a) {
            case 'X': nx = abs_xyz ? v : x + v; break;
            case 'Y': ny = abs_xyz ? v : y + v; break;
            case 'Z': nz = abs_xyz ? v : z + v; break;
            case 'E':
                has_e = true;
                de    = abs_e ? v - e : v;
                e     = abs_e ? v : e + v;
                break;
            default: break;
            }
        }
        const bool moved_xy = std::abs(nx - x) > 1e-9 || std::abs(ny - y) > 1e-9;
        if (has_e && de > 1e-9 && moved_xy) {
            if (!have_layer_tags && (layer < 0 || nz > trace.layer_z[layer] + 1e-4))
                start_layer(nz);
            Extrusion ex;
            ex.tool   = tool;
            ex.layer  = layer;
            ex.z      = nz;
            ex.x0     = x;
            ex.y0     = y;
            ex.x1     = nx;
            ex.y1     = ny;
            ex.e      = de;
            ex.height = height;
            ex.width  = width;
            ex.role   = role;
            trace.extrusions.push_back(ex);
            trace.filament_mm[tool] += de;
            if (layer >= 0) {
                auto &lt = trace.layer_tools[layer];
                if (tool >= 0 && (lt.empty() || lt.back() != (unsigned int) tool))
                    lt.push_back((unsigned int) tool);
            }
        }
        x = nx;
        y = ny;
        z = nz;
    }
    return trace;
}

GCodeTrace parse_gcode_file(const std::string &path)
{
    std::ifstream in(path, std::ios::binary);
    if (!in)
        throw std::runtime_error("cannot open G-code file: " + path);
    return parse_gcode(in);
}

double assumed_tip_radius(double nozzle_diameter)
{
    return std::max(0.5, 1.25 * nozzle_diameter);
}

std::vector<HeightViolation> check_height_rule(const std::vector<Extrusion> &extrusions, const HeightRuleParams &params)
{
    std::vector<HeightViolation> violations;
    if (extrusions.empty())
        return violations;

    double max_r = params.default_tip_radius_mm;
    for (const auto &[t, r] : params.tip_radius_mm)
        max_r = std::max(max_r, r);
    auto radius_of = [&](int tool) {
        auto it = params.tip_radius_mm.find(tool);
        return it == params.tip_radius_mm.end() ? params.default_tip_radius_mm : it->second;
    };

    // dense height map over the bounding box of all extrusions plus the largest tip radius
    double minx = std::numeric_limits<double>::max(), miny = minx, maxx = -minx, maxy = -minx;
    for (const Extrusion &ex : extrusions) {
        minx = std::min({minx, ex.x0, ex.x1});
        miny = std::min({miny, ex.y0, ex.y1});
        maxx = std::max({maxx, ex.x0, ex.x1});
        maxy = std::max({maxy, ex.y0, ex.y1});
    }
    const double cell = params.cell_mm;
    minx -= max_r + cell;
    miny -= max_r + cell;
    const long nx = long(std::ceil((maxx + max_r + cell - minx) / cell)) + 1;
    const long ny = long(std::ceil((maxy + max_r + cell - miny) / cell)) + 1;
    if (nx <= 0 || ny <= 0 || double(nx) * double(ny) > 4e7)
        throw std::runtime_error("check_height_rule: print area too large for the height map");
    const float        empty = -std::numeric_limits<float>::max();
    std::vector<float> top(std::size_t(nx * ny), empty);
    auto cell_of = [&](double px, double py, long &ix, long &iy) {
        ix = long(std::floor((px - minx) / cell));
        iy = long(std::floor((py - miny) / cell));
    };

    for (std::size_t i = 0; i < extrusions.size(); ++i) {
        const Extrusion &ex  = extrusions[i];
        const double     r   = radius_of(ex.tool);
        const double     len = std::hypot(ex.x1 - ex.x0, ex.y1 - ex.y0);
        const int        n   = std::max(1, int(std::ceil(len / (0.5 * cell))));
        // 1) check the cells under the nozzle tip along the move
        bool reported = false;
        for (int k = 0; k <= n && !reported; ++k) {
            const double px = ex.x0 + (ex.x1 - ex.x0) * k / n;
            const double py = ex.y0 + (ex.y1 - ex.y0) * k / n;
            long         cx0, cy0, cx1, cy1;
            cell_of(px - r, py - r, cx0, cy0);
            cell_of(px + r, py + r, cx1, cy1);
            for (long iy = cy0; iy <= cy1 && !reported; ++iy)
                for (long ix = cx0; ix <= cx1; ++ix) {
                    if (ix < 0 || iy < 0 || ix >= nx || iy >= ny)
                        continue;
                    const double ccx = minx + (ix + 0.5) * cell, ccy = miny + (iy + 0.5) * cell;
                    if (std::hypot(ccx - px, ccy - py) > r + 0.5 * cell)
                        continue;
                    const float t = top[std::size_t(iy * nx + ix)];
                    if (t != empty && double(t) > ex.z + params.tolerance_mm) {
                        violations.push_back({i, ex.tool, ex.z, double(t), px, py});
                        reported = true;
                        break;
                    }
                }
        }
        // 2) deposit the material of this move (top = nozzle height)
        for (int k = 0; k <= n; ++k) {
            const double px = ex.x0 + (ex.x1 - ex.x0) * k / n;
            const double py = ex.y0 + (ex.y1 - ex.y0) * k / n;
            long         ix, iy;
            cell_of(px, py, ix, iy);
            if (ix < 0 || iy < 0 || ix >= nx || iy >= ny)
                continue;
            float &t = top[std::size_t(iy * nx + ix)];
            t        = std::max(t, float(ex.z));
        }
    }
    return violations;
}

} // namespace MultiNozzle
} // namespace D5X
} // namespace Slic3r
