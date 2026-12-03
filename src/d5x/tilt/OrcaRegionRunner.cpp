// D5XSlicer (D5X-TC) - runs the normal Orca pipeline on one region mesh and parses the result (AP8).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "d5x/tilt/OrcaRegionRunner.hpp"

#include <cctype>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <map>
#include <sstream>

#include <boost/filesystem.hpp>

#include "libslic3r/Model.hpp"
#include "libslic3r/Print.hpp"

namespace Slic3r {
namespace D5X {

// ------------------------------------------------------------------------ parser
namespace {

struct Words
{
    std::map<char, double> v;
    bool has(char c) const { return v.count(c) > 0; }
    double get(char c) const { return v.at(c); }
};

std::string trim(const std::string &s)
{
    size_t a = 0, b = s.size();
    while (a < b && std::isspace((unsigned char) s[a]))
        ++a;
    while (b > a && std::isspace((unsigned char) s[b - 1]))
        --b;
    return s.substr(a, b - a);
}

// "G1 X1.5 Y-2 E.03 F1200" -> words (letters upper case). Returns the command word ("G1").
std::string split_words(const std::string &code, Words &w)
{
    std::istringstream is(code);
    std::string        tok, cmd;
    while (is >> tok) {
        if (cmd.empty()) {
            cmd = tok;
            for (char &c : cmd)
                c = char(std::toupper((unsigned char) c));
            continue;
        }
        const char c = char(std::toupper((unsigned char) tok[0]));
        if (std::isalpha((unsigned char) c) && tok.size() >= 1) {
            const std::string num = tok.substr(1);
            char             *end = nullptr;
            const double      val = std::strtod(num.c_str(), &end);
            if (!num.empty() && end != num.c_str())
                w.v[c] = val;
        }
    }
    return cmd;
}

} // namespace

RegionProgram parse_region_gcode(const std::string &gcode)
{
    RegionProgram prog;
    Vec3          pos(0, 0, 0);
    double        feed     = 3000.0;
    bool          absolute = true, relative_e = true;
    double        e_abs_last = 0.0;
    int           layer      = 0;
    std::string   role;
    std::istringstream in(gcode);
    std::string        raw;
    int                line_no = 0;
    while (std::getline(in, raw)) {
        ++line_no;
        if (!raw.empty() && raw.back() == '\r')
            raw.pop_back();
        const size_t      sc      = raw.find(';');
        const std::string code    = trim(sc == std::string::npos ? raw : raw.substr(0, sc));
        const std::string comment = sc == std::string::npos ? std::string() : trim(raw.substr(sc + 1));
        if (code.empty()) {
            if (comment.rfind("TYPE:", 0) == 0) {
                role = comment.substr(5);
                RegionItem it;
                it.kind = RegionItem::Comment;
                it.text = ";" + comment;
                prog.items.push_back(it);
            } else if (comment.rfind("D5X_LAYER", 0) == 0) {
                ++layer;
                prog.layers = std::max(prog.layers, layer);
                RegionItem it;
                it.kind = RegionItem::Comment;
                it.text = ";" + comment;
                prog.items.push_back(it);
            } else if (comment.rfind("LAYER_CHANGE", 0) == 0 || comment.rfind("WIDTH:", 0) == 0 ||
                       comment.rfind("HEIGHT:", 0) == 0) {
                RegionItem it;
                it.kind = RegionItem::Comment;
                it.text = ";" + comment;
                prog.items.push_back(it);
            }
            continue;
        }
        Words             w;
        const std::string cmd = split_words(code, w);
        if (cmd == "G90") { absolute = true; continue; }
        if (cmd == "G91") { absolute = false; prog.error = "relative XYZ (G91) not supported"; continue; }
        if (cmd == "M83") { relative_e = true; continue; }
        if (cmd == "M82") { relative_e = false; continue; }
        if (cmd == "G92") {
            if (w.has('E'))
                e_abs_last = w.get('E');
            if (w.has('X') || w.has('Y') || w.has('Z'))
                prog.error = "G92 with axes not supported: " + code;
            continue;
        }
        if (cmd == "G0" || cmd == "G1" || cmd == "G00" || cmd == "G01") {
            if (w.has('F'))
                feed = w.get('F');
            Vec3 to = pos;
            if (w.has('X')) to.x() = w.get('X');
            if (w.has('Y')) to.y() = w.get('Y');
            if (w.has('Z')) to.z() = w.get('Z');
            double e = 0.0;
            if (w.has('E')) {
                e = relative_e ? w.get('E') : w.get('E') - e_abs_last;
                if (!relative_e)
                    e_abs_last = w.get('E');
            }
            (void) absolute;
            if ((to - pos).norm() > 1e-9) {
                RegionItem it;
                it.kind        = RegionItem::Move;
                it.move.from   = pos;
                it.move.to     = to;
                it.move.e      = e;
                it.move.f      = feed;
                it.move.rapid  = (cmd == "G0" || cmd == "G00");
                it.move.layer  = layer;
                it.move.role   = role;
                it.text        = raw;
                prog.items.push_back(it);
                if (e > 0)
                    prog.extruded += e;
                pos = to;
            } else if (w.has('E')) {
                RegionItem it;
                it.kind = RegionItem::ExtrudeOnly;
                it.e    = e;
                it.f    = feed;
                it.text = raw;
                prog.items.push_back(it);
                if (e > 0)
                    prog.extruded += e;
            }
            continue;
        }
        if (cmd == "G2" || cmd == "G3" || cmd == "G02" || cmd == "G03" || cmd == "G28" || cmd == "G29" || cmd == "G17") {
            prog.error = "motion command cannot be mapped to a tilted frame: " + code;
            continue;
        }
        if (cmd.size() >= 2 && cmd[0] == 'T' && std::isdigit((unsigned char) cmd[1])) {
            RegionItem it;
            it.kind = RegionItem::ToolChange;
            it.tool = std::atoi(cmd.c_str() + 1);
            it.text = code;
            prog.items.push_back(it);
            continue;
        }
        // other commands: pass on the ones that do not move the machine, drop the rest
        static const char *pass[] = {"M104", "M106", "M107", "M204", "M220", "M221", "M400", "G4", "G10", "G11",
                                     "SET_VELOCITY_LIMIT", "SET_PRESSURE_ADVANCE", "SET_PRINT_STATS_INFO", "M73",
                                     "SET_FAN_SPEED", "M109", "M140", "M190", "M141", "M191", "PRINT_START", "PRINT_END",
                                     "PAUSE", "M117", "SET_HEATER_TEMPERATURE", "TEMPERATURE_WAIT"};
        bool ok = false;
        for (const char *p : pass)
            if (cmd == p)
                ok = true;
        if (ok) {
            RegionItem it;
            it.kind = RegionItem::Command;
            it.text = code;
            prog.items.push_back(it);
        } else {
            prog.dropped.push_back(code);
        }
    }
    return prog;
}

// ------------------------------------------------------------------------ Orca run
std::string run_orca(const indexed_triangle_set &mesh, const DynamicPrintConfig &config_in, std::string &error,
                     const std::string &object_name)
{
    namespace fs = boost::filesystem;
    error.clear();
    try {
        DynamicPrintConfig config = DynamicPrintConfig::full_print_config();
        config.apply(config_in, true);
        Model        model;
        ModelObject *obj = model.add_object();
        obj->name        = object_name;
        obj->add_volume(TriangleMesh(mesh));
        obj->add_instance();
        Print print;
        print.auto_assign_extruders(obj);
        print.apply(model, config);
        const StringObjectException err = print.validate();
        if (!err.string.empty() && !err.is_warning) {
            error = "Orca validate: " + err.string;
            return std::string();
        }
        print.set_status_silent();
        print.process();
        const fs::path tmp = fs::temp_directory_path() / fs::unique_path("d5x_region_%%%%-%%%%-%%%%.gcode");
        print.export_gcode(tmp.string(), nullptr, nullptr);
        std::ifstream      f(tmp.string(), std::ios::binary);
        std::ostringstream ss;
        ss << f.rdbuf();
        f.close();
        boost::system::error_code ec;
        fs::remove(tmp, ec);
        return ss.str();
    } catch (const std::exception &e) {
        error = std::string("Orca pipeline failed: ") + e.what();
    }
    return std::string();
}

bool load_print_config(const std::string &settings_json, const std::vector<std::pair<std::string, std::string>> &overrides,
                       DynamicPrintConfig &config, std::string &error)
{
    config = DynamicPrintConfig::full_print_config();
    if (!settings_json.empty()) {
        DynamicPrintConfig                 loaded;
        std::map<std::string, std::string> key_values;
        std::string                        reason;
        ConfigSubstitutionContext          ctx(ForwardCompatibilitySubstitutionRule::EnableSilent);
        try {
            if (loaded.load_from_json(settings_json, ctx, true, key_values, reason) != 0) {
                error = "cannot load " + settings_json + ": " + reason;
                return false;
            }
        } catch (const std::exception &e) {
            error = "cannot load " + settings_json + ": " + e.what();
            return false;
        }
        config.apply(loaded, true);
    }
    try {
        for (const auto &kv : overrides)
            config.set_deserialize_strict(kv.first, kv.second);
    } catch (const std::exception &e) {
        error = std::string("invalid override: ") + e.what();
        return false;
    }
    return true;
}

} // namespace D5X
} // namespace Slic3r
