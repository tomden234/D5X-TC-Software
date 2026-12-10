// D5XSlicer (DTC) - 1.3/1.4 nozzle and colour per purpose. License: AGPL-3.0, see LICENSE.txt.
#include "Purpose.hpp"

#include <algorithm>
#include <cctype>
#include <cstdio>
#include <cmath>
#include <map>

namespace Slic3r { namespace D5X { namespace Purpose {

namespace {

std::string upper(std::string s)
{
    for (char &c : s)
        c = char(std::toupper((unsigned char) c));
    return s;
}

// "PLA-CF", "PLA Basic", "PLA+" -> "PLA"; "PA6-CF" -> "PA"; "PETG-HF" -> "PETG"
std::string family(const std::string &material)
{
    const std::string m = upper(material);
    for (const char *f : {"PETG", "PCTG", "PLA", "ABS", "ASA", "TPU", "PVA", "BVOH", "HIPS", "PC", "PA", "PET"})
        if (m.rfind(f, 0) == 0)
            return f;
    return m;
}

bool same_text(const std::string &a, const std::string &b) { return upper(a) == upper(b); }

bool is_detail(Kind k) { return k == Kind::SmallDetail; }

} // namespace

const char *kind_name(Kind k)
{
    switch (k) {
    case Kind::OuterWall: return "outer_wall";
    case Kind::InnerWall: return "inner_wall";
    case Kind::Infill: return "infill";
    case Kind::SmallDetail: return "small_detail";
    case Kind::Support: return "support";
    case Kind::SupportInterface: return "support_interface";
    default: return "?";
    }
}

const char *kind_label_de(Kind k)
{
    switch (k) {
    case Kind::OuterWall: return "Außenwand";
    case Kind::InnerWall: return "Innenwand";
    case Kind::Infill: return "Füllung";
    case Kind::SmallDetail: return "Kleine Details/Text";
    case Kind::Support: return "Support";
    case Kind::SupportInterface: return "Support-Interface";
    default: return "?";
    }
}

const char *option_key(Kind k)
{
    switch (k) {
    case Kind::OuterWall: return "outer_wall_filament_id";
    case Kind::InnerWall: return "inner_wall_filament_id";
    case Kind::Infill: return "sparse_infill_filament_id";
    case Kind::Support: return "support_filament";
    case Kind::SupportInterface: return "support_interface_filament";
    default: return ""; // SmallDetail: tool of the detail part / modifier (Toolheads proposals)
    }
}

std::vector<Head> default_heads()
{
    std::vector<Head> h;
    h.push_back({0, 1.0, "PLA", "#FFFFFF", true});
    for (int t = 1; t <= 6; ++t)
        h.push_back({t, 0.5, "PLA", "#FFFFFF", true});
    h.push_back({7, 0.25, "PLA", "#FFFFFF", true});
    return h;
}

std::vector<Head> default_heads_10()
{
    std::vector<Head> h;
    h.push_back({0, 0.0, "PEN", "#000000", false}); // pen tool, never proposed for filament
    h.push_back({1, 1.0, "PLA", "#FFFFFF", true});
    for (int t = 2; t <= 7; ++t)
        h.push_back({t, 0.5, "PLA", "#FFFFFF", true});
    h.push_back({8, 0.25, "PLA", "#FFFFFF", true});
    h.push_back({9, 0.5, "PLA", "#FFFFFF", true}); // reserve / runout spare
    return h;
}

std::optional<int> nearest_head(const std::vector<Head> &heads, double nozzle, const std::string &material, const std::string &colour,
                                bool prefer_small)
{
    std::optional<int> best;
    double best_d = 1e9, best_n = 0.0;
    for (const Head &h : heads) {
        if (!h.fitted)
            continue;
        if (!material.empty() && family(h.material) != family(material))
            continue;
        if (!colour.empty() && !same_text(h.colour, colour))
            continue;
        const double d = std::abs(h.nozzle - nozzle);
        const bool tie = std::abs(d - best_d) < 1e-9;
        if (d < best_d - 1e-9 || (tie && (prefer_small ? h.nozzle < best_n : h.nozzle > best_n))) {
            best   = h.tool;
            best_d = d;
            best_n = h.nozzle;
        }
    }
    return best;
}

std::vector<Assignment> propose(const std::vector<Head> &heads, const std::vector<Need> &needs, double show_from)
{
    std::vector<Assignment> out;
    for (const Need &n : needs) {
        Assignment a;
        a.kind          = n.kind;
        a.confidence    = n.confidence;
        a.wanted_nozzle = n.nozzle;
        if (!(n.confidence >= show_from)) { // A5: unsure -> neutral, nothing proposed (also NaN from the detection)
            out.push_back(a);
            continue;
        }
        auto t = nearest_head(heads, n.nozzle, n.material, n.colour, is_detail(n.kind));
        if (!t && !n.colour.empty()) // colour not loaded: same material, other colour, with a warning
            t = nearest_head(heads, n.nozzle, n.material, {}, is_detail(n.kind));
        if (!t) {
            a.warning = std::string(kind_label_de(n.kind)) + ": kein bestückter Kopf mit " + (n.material.empty() ? "passendem Material" : n.material) +
                        " gefunden, bitte Kopf bestücken.";
            out.push_back(a);
            continue;
        }
        a.tool  = *t;
        a.state = State::Proposed;
        const Head &h = *std::find_if(heads.begin(), heads.end(), [&](const Head &x) { return x.tool == *t; });
        a.exact = std::abs(h.nozzle - n.nozzle) < 1e-6;
        char buf[200];
        if (!a.exact) { // A6
            std::snprintf(buf, sizeof buf, "%s: %.2f-mm-Düse ist nicht bestückt, nächstpassend T%d mit %.2f mm.", kind_label_de(n.kind), n.nozzle,
                          h.tool, h.nozzle);
            a.warning = buf;
        }
        if (!n.colour.empty() && !same_text(h.colour, n.colour)) {
            std::snprintf(buf, sizeof buf, "%sFarbe %s ist nicht geladen, T%d hat %s.", a.warning.empty() ? "" : " ", n.colour.c_str(), h.tool,
                          h.colour.c_str());
            a.warning += buf;
        }
        out.push_back(a);
    }
    return out;
}

bool apply_click(std::vector<Assignment> &list, Kind kind, const std::vector<Head> &heads, int tool)
{
    for (Assignment &a : list) {
        if (a.kind != kind)
            continue;
        if (tool < 0) {
            if (a.tool < 0)
                return false;
            a.state = State::Confirmed;
            return true;
        }
        auto it = std::find_if(heads.begin(), heads.end(), [&](const Head &h) { return h.tool == tool; });
        if (it == heads.end())
            return false;
        a.tool    = tool;
        a.state   = State::Changed;
        a.exact   = a.wanted_nozzle <= 0.0 || std::abs(it->nozzle - a.wanted_nozzle) < 1e-6;
        a.warning = it->fitted ? std::string() : "T" + std::to_string(tool) + " ist nicht bestückt.";
        if (it->fitted && !a.exact) { // A6 stays visible after a click on a head with another nozzle
            char buf[200];
            std::snprintf(buf, sizeof buf, "%s: T%d hat %.2f mm statt %.2f mm.", kind_label_de(kind), tool, it->nozzle, a.wanted_nozzle);
            a.warning = buf;
        }
        return true;
    }
    return false;
}

std::vector<std::pair<std::string, std::string>> to_options(const std::vector<Assignment> &list)
{
    std::vector<std::pair<std::string, std::string>> o;
    for (const Assignment &a : list)
        if (a.tool >= 0 && a.state != State::Neutral && *option_key(a.kind))
            o.emplace_back(option_key(a.kind), std::to_string(a.tool + 1)); // Orca: 1-based filament id
    return o;
}

bool change_in_layer(double seconds_saved, bool forced, double change_s) { return forced || seconds_saved > change_s; }

std::string default_interface_material(const std::string &model_material)
{
    return family(model_material) == "PETG" ? "PLA" : "PETG"; // B1 (Tom: normally PETG); PETG part: PLA releases best
}

PairRule pair_rule(const std::string &model_material, const std::string &interface_material)
{
    const std::string m = family(model_material), i = family(interface_material);
    if (i == "PVA" || i == "BVOH")
        return {Pair::Warn, "Lösliches Interface ist erst später vorgesehen (B4)."};
    if (i == "TPU" || m == "TPU")
        return {Pair::Bad, "TPU als Support/Interface: zäh, löst sich schlecht, Düse verklebt."};
    static const std::map<std::pair<std::string, std::string>, PairRule> table = {
        {{"PLA", "PETG"}, {Pair::Good, "Gute Paarung: haftet kaum aneinander, glatte Unterseite."}},
        {{"PETG", "PLA"}, {Pair::Good, "Gute Paarung: haftet kaum aneinander, glatte Unterseite."}},
        {{"PLA", "PLA"}, {Pair::Warn, "Gleiches Material verschweißt: nur mit Z-Abstand, schwer zu lösen."}},
        {{"PETG", "PETG"}, {Pair::Bad, "PETG auf PETG verschweißt fest, Support kaum lösbar."}},
        {{"ABS", "ABS"}, {Pair::Warn, "Gleiches Material verschweißt: nur mit Z-Abstand."}},
        {{"ASA", "ASA"}, {Pair::Warn, "Gleiches Material verschweißt: nur mit Z-Abstand."}},
        {{"ABS", "ASA"}, {Pair::Bad, "ABS und ASA verbinden sich fest."}},
        {{"ASA", "ABS"}, {Pair::Bad, "ABS und ASA verbinden sich fest."}},
        {{"ABS", "PLA"}, {Pair::Warn, "PLA wird in der warmen Kammer (über 45 °C) weich."}},
        {{"ASA", "PLA"}, {Pair::Warn, "PLA wird in der warmen Kammer (über 45 °C) weich."}},
        {{"ABS", "PETG"}, {Pair::Warn, "Haftet teilweise, vorher an einem Probeteil prüfen."}},
        {{"ASA", "PETG"}, {Pair::Warn, "Haftet teilweise, vorher an einem Probeteil prüfen."}},
        {{"ABS", "HIPS"}, {Pair::Good, "Bewährte Paarung."}},
        {{"PA", "PLA"}, {Pair::Good, "PLA löst sich gut von PA."}},
        {{"PA", "PA"}, {Pair::Bad, "PA verschweißt mit sich selbst."}},
        {{"PC", "PC"}, {Pair::Bad, "PC verschweißt mit sich selbst."}},
    };
    auto it = table.find({m, i});
    if (it != table.end())
        return it->second;
    if (m == i)
        return {Pair::Warn, "Gleiches Material verschweißt: nur mit Z-Abstand."};
    return {Pair::Unknown, "Paarung nicht in der Tabelle: an einem Probeteil prüfen."};
}

std::vector<int> layer_order(const std::vector<int> &tools, int on_head, int support_tool, int interface_tool)
{
    std::vector<int> rest;
    for (int t : tools)
        if (std::find(rest.begin(), rest.end(), t) == rest.end())
            rest.push_back(t);
    auto has = [&](int t) { return t >= 0 && std::find(rest.begin(), rest.end(), t) != rest.end(); };
    std::vector<int> group, model; // B3: support then interface, always back to back
    if (has(support_tool))
        group.push_back(support_tool);
    if (has(interface_tool) && interface_tool != support_tool)
        group.push_back(interface_tool);
    for (int t : rest)
        if (std::find(group.begin(), group.end(), t) == group.end())
            model.push_back(t);
    std::sort(model.begin(), model.end());
    std::vector<int> out;
    auto first = [&](std::vector<int> &v) { // the tool on the head starts its block: no change at the layer start
        auto it = std::find(v.begin(), v.end(), on_head);
        if (it != v.end())
            std::rotate(v.begin(), it, it + 1);
    };
    const bool head_in_group = std::find(group.begin(), group.end(), on_head) != group.end();
    first(group);
    first(model);
    if (head_in_group) {
        out = group;
        out.insert(out.end(), model.begin(), model.end());
    } else {
        out = model;
        out.insert(out.end(), group.begin(), group.end());
    }
    return out;
}

int changes_in(const std::vector<std::vector<int>> &layers, int on_head)
{
    int n = 0, cur = on_head;
    for (const auto &l : layers)
        for (int t : l) {
            if (t != cur)
                ++n;
            cur = t;
        }
    return n;
}

}}} // namespace Slic3r::D5X::Purpose
