// D5XSlicer (DTC) - 1.5 tool change display: events of a G-code file. License: AGPL-3.0, see LICENSE.txt.
#include "ToolEvents.hpp"

#include <algorithm>
#include <cctype>
#include <cstdio>
#include <cstdlib>
#include <regex>
#include <sstream>

namespace Slic3r { namespace D5X { namespace Purpose {

const char *event_name(EventKind k)
{
    static const char *n[] = {"tool_change", "self_test", "wipe_purge", "calibration", "filament_load", "filament_unload", "nozzle_xy", "pause_park"};
    return k < EventKind::Count ? n[int(k)] : "?";
}
const char *event_label_de(EventKind k)
{
    static const char *n[] = {"Werkzeugwechsel", "Selbsttest", "Wischen/Spülen", "Kalibrierung", "Filament einziehen", "Filament zurückziehen",
                              "Düsen-XY-Prüfung", "Pause/Parken"};
    return k < EventKind::Count ? n[int(k)] : "?";
}
const char *event_colour(EventKind k)
{   // DTC petrol/orange palette plus distinct hues; the same colours are used by the twin
    static const char *n[] = {"#E8772E", "#5B6B73", "#3FA7D6", "#0F6E78", "#59A14F", "#8CD17D", "#B07AA1", "#D62728"};
    return k < EventKind::Count ? n[int(k)] : "#888888";
}

double EventSummary::tool_time_share() const
{
    double s = 0;
    for (double v : seconds)
        s += v;
    return print_s > 0 ? s / print_s : 0.0;
}

namespace {

std::string upper_code(const std::string &raw)
{
    std::string s = raw.substr(0, raw.find(';'));
    const auto a = s.find_first_not_of(" \t\r");
    if (a == std::string::npos)
        return {};
    s = s.substr(a);
    while (!s.empty() && (s.back() == ' ' || s.back() == '\t' || s.back() == '\r'))
        s.pop_back();
    for (char &c : s)
        c = char(std::toupper((unsigned char) c));
    return s;
}

bool starts(const std::string &s, const char *w)
{
    const std::size_t n = std::char_traits<char>::length(w);
    return s.compare(0, n, w) == 0 && (s.size() == n || s[n] == ' ');
}

bool word(const std::string &s, char c, double &v)
{
    for (std::size_t i = 1; i < s.size(); ++i)
        if (s[i] == c && s[i - 1] == ' ') {
            char *end = nullptr;
            v         = std::strtod(s.c_str() + i + 1, &end);
            return end != s.c_str() + i + 1;
        }
    return false;
}

// position after "KEY=" where KEY is a whole word (HEAT=1 is not T=1), npos if missing
std::size_t find_param(const std::string &s, const char *key)
{
    const std::string k = std::string(key) + "=";
    for (auto p = s.find(k); p != std::string::npos; p = s.find(k, p + 1))
        if (p == 0 || s[p - 1] == ' ' || s[p - 1] == '\t')
            return p + k.size();
    return std::string::npos;
}

int param_int(const std::string &s, const char *key, int fallback)
{
    const auto p = find_param(s, key);
    return p == std::string::npos ? fallback : std::atoi(s.c_str() + p);
}

std::vector<int> param_list(const std::string &s, const char *key)
{
    std::vector<int> out;
    auto p = find_param(s, key);
    if (p == std::string::npos)
        return out;
    while (p < s.size() && (std::isdigit((unsigned char) s[p]) || s[p] == ',')) {
        if (std::isdigit((unsigned char) s[p])) {
            out.push_back(std::atoi(s.c_str() + p));
            while (p < s.size() && std::isdigit((unsigned char) s[p]))
                ++p;
        } else
            ++p;
    }
    return out;
}

} // namespace

double print_time_s(const std::string &gcode)
{
    // "; estimated printing time (normal mode) = 1h 2m 3s"
    static const std::regex est(R"(estimated printing time[^=\n]*=\s*(?:(\d+)d\s*)?(?:(\d+)h\s*)?(?:(\d+)m\s*)?(?:(\d+)s)?)");
    std::smatch m;
    if (std::regex_search(gcode, m, est)) {
        double s = 0;
        const double f[] = {86400, 3600, 60, 1};
        for (int i = 0; i < 4; ++i)
            if (m[i + 1].matched)
                s += f[i] * std::atof(m[i + 1].str().c_str());
        if (s > 0)
            return s;
    }
    static const std::regex m73(R"(M73 P0 R(\d+))");
    if (std::regex_search(gcode, m, m73))
        return 60.0 * std::atof(m[1].str().c_str());
    return 0.0;
}

std::vector<ToolEvent> parse_events(const std::string &gcode, const EventDurations &d)
{
    std::vector<ToolEvent> ev;
    const double total = print_time_s(gcode);
    std::istringstream in(gcode);
    std::string raw;
    std::size_t line = 0;
    int layer = 0, tool = -1, changes = 0;
    bool started = false, abs_pos = true;
    double x = 0, y = 0, z = 0, t_now = 0.0;
    auto add = [&](EventKind k, double dur, int from, int to, bool predicted = false) {
        ToolEvent e;
        e.kind = k, e.line = line, e.layer = layer, e.t_s = t_now, e.dur_s = dur, e.from = from, e.to = to, e.x = x, e.y = y, e.z = z;
        e.predicted = predicted;
        ev.push_back(e);
    };
    while (std::getline(in, raw)) {
        ++line;
        if (raw.rfind(";LAYER_CHANGE", 0) == 0 || raw.rfind("; CHANGE_LAYER", 0) == 0) {
            ++layer;
            continue;
        }
        if (raw.rfind(";TYPE:Prime tower", 0) == 0) { // a comment line: must be checked before the empty-code skip below
            if (!ev.empty() && ev.back().kind == EventKind::ToolChange) // the tower wipes the new tool; sparse tower layers are no event
                add(EventKind::WipePurge, d.wipe_purge, -1, tool);
            continue;
        }
        const std::string s = upper_code(raw);
        if (s.empty())
            continue;
        if (starts(s, "M73")) { // M73 P<percent> R<minutes left>
            double r;
            if (total > 0 && word(s, 'R', r))
                t_now = std::max(t_now, total - 60.0 * r);
            continue;
        }
        if (s[0] == 'G' && (starts(s, "G0") || starts(s, "G1") || starts(s, "G2") || starts(s, "G3"))) {
            double v;
            if (word(s, 'X', v)) x = abs_pos ? v : x + v;
            if (word(s, 'Y', v)) y = abs_pos ? v : y + v;
            if (word(s, 'Z', v)) z = abs_pos ? v : z + v;
            continue;
        }
        if (s == "G90") { abs_pos = true; continue; }
        if (s == "G91") { abs_pos = false; continue; }
        if (starts(s, "PRINT_START") || starts(s, "START_PRINT")) {
            started = true;
            const int t0 = param_int(s, "TOOL", 0);
            add(EventKind::SelfTest, d.self_test, -1, -1);
            std::vector<int> used = param_list(s, "TOOLS");
            if (used.empty())
                used.push_back(t0);
            for (int t : used) // filament is fed when the print starts (Übergabe §8)
                add(EventKind::FilamentLoad, d.load, -1, t);
            add(EventKind::Calibration, d.calibration, -1, -1);
            for (int t : used) // F2: check at the start, for the tools of the file
                add(EventKind::NozzleXY, d.nozzle_xy, -1, t, true);
            tool = t0;
            continue;
        }
        if (starts(s, "PRINT_END") || starts(s, "END_PRINT")) {
            add(EventKind::FilamentUnload, d.unload, tool, -1); // pulled back when the print ends
            continue;
        }
        int to = -1;
        if (s.size() >= 2 && s[0] == 'T' && std::all_of(s.begin() + 1, s.end(), [](char c) { return std::isdigit((unsigned char) c); }))
            to = std::atoi(s.c_str() + 1);
        else if (starts(s, "D5X_TOOL"))
            to = param_int(s, "T", -1);
        if (to >= 0) {
            if (!started && tool < 0 && to < kMaxTools) { // first tool before PRINT_START: picked in the start sequence, no change
                tool = to;
                continue;
            }
            if (to != tool && to < kMaxTools) {
                add(EventKind::ToolChange, d.tool_change, tool, to);
                if (started && tool >= 0 && ++changes % d.xy_every == 0) // F2: firmware checks the fetched tool
                    add(EventKind::NozzleXY, d.nozzle_xy, -1, to, true);
                tool = to;
            }
            continue;
        }
        if (starts(s, "D5X_PRIME_STATION") || starts(s, "_D5X_PURGE")) {
            add(EventKind::WipePurge, d.wipe_purge, -1, param_int(s, "TOOL", tool));
            continue;
        }
        if (starts(s, "NOZZLE_XY_CHECK") || starts(s, "D5X_EDDY_CHECK")) {
            add(EventKind::NozzleXY, d.nozzle_xy, -1, tool);
            continue;
        }
        if (starts(s, "PAUSE") || starts(s, "M600") || starts(s, "M601") || starts(s, "D5X_PAUSE_PARK")) {
            add(EventKind::PausePark, d.pause_park, tool, tool);
            continue;
        }
        if (starts(s, "D5X_FILAMENT_LOAD") || starts(s, "D5X_ACE_FEED")) {
            add(EventKind::FilamentLoad, d.load, -1, param_int(s, "TOOL", tool));
            continue;
        }
        if (starts(s, "D5X_FILAMENT_UNLOAD") || starts(s, "D5X_ACE_RETRACT")) {
            add(EventKind::FilamentUnload, d.unload, param_int(s, "TOOL", tool), -1);
            continue;
        }
    }
    // the prime tower comments repeat on every layer with a change: keep one wipe per change
    std::vector<ToolEvent> out;
    for (const ToolEvent &e : ev) {
        if (e.kind == EventKind::WipePurge && !out.empty() && out.back().kind == EventKind::WipePurge && out.back().layer == e.layer)
            continue;
        out.push_back(e);
    }
    return out;
}

EventSummary summarize(const std::vector<ToolEvent> &events, double print_s)
{
    EventSummary s;
    s.print_s = print_s;
    for (const ToolEvent &e : events) {
        s.count[std::size_t(e.kind)]++;
        s.seconds[std::size_t(e.kind)] += e.dur_s;
    }
    return s;
}

std::string to_json(const std::vector<ToolEvent> &events, const EventSummary &s)
{
    std::ostringstream o;
    char buf[256];
    o << "{\"schema\":\"d5x.tool_events\",\"version\":\"1.0.0\",\"summary\":{\"print_s\":" << s.print_s << ",\"share\":";
    std::snprintf(buf, sizeof buf, "%.4f", s.tool_time_share());
    o << buf << ",\"kinds\":[";
    for (int k = 0; k < int(EventKind::Count); ++k) {
        std::snprintf(buf, sizeof buf, "%s{\"kind\":\"%s\",\"label\":\"%s\",\"colour\":\"%s\",\"count\":%d,\"seconds\":%.1f,\"share\":%.4f}",
                      k ? "," : "", event_name(EventKind(k)), event_label_de(EventKind(k)), event_colour(EventKind(k)), s.count[k], s.seconds[k],
                      s.share(EventKind(k)));
        o << buf;
    }
    o << "]},\"events\":[";
    for (std::size_t i = 0; i < events.size(); ++i) {
        const ToolEvent &e = events[i];
        std::snprintf(buf, sizeof buf,
                      "%s{\"kind\":\"%s\",\"line\":%zu,\"layer\":%d,\"t\":%.1f,\"dur\":%.1f,\"from\":%d,\"to\":%d,\"pos\":[%.3f,%.3f,%.3f],\"predicted\":%s}",
                      i ? "," : "", event_name(e.kind), e.line, e.layer, e.t_s, e.dur_s, e.from, e.to, e.x, e.y, e.z, e.predicted ? "true" : "false");
        o << buf;
    }
    o << "]}";
    return o.str();
}

}}} // namespace Slic3r::D5X::Purpose
