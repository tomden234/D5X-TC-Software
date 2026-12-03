// D5X: JSON formats of the colour tools (AP4). License: AGPL-3.0.
#include "ColorJson.hpp"

#include <nlohmann/json.hpp>

#include <cmath>
#include <set>

namespace Slic3r { namespace D5X { namespace Color {

using json = nlohmann::ordered_json;

namespace {

json recipe_to_json(const MixRecipe &r, const std::string &ext)
{
    json j;
    j["id"] = r.id;
    if (!r.name.empty()) j["name"] = r.name;
    if (r.has_target) j["target_color"] = to_hex(r.target);
    j["predicted_color"] = to_hex(r.predicted);
    if (r.has_target) j["delta_e2000"] = std::round(r.delta_e * 100.) / 100.;
    json comps = json::array();
    for (const MixComponent &c : r.components) comps.push_back({ { "tool", c.tool }, { "weight", c.weight } });
    j["components"] = comps;
    j["mode"] = mix_mode_name(r.mode);
    j["layer_period"] = layer_period(r.components);
    if (r.orca_filament_id > 0) j["orca_filament_id"] = r.orca_filament_id;
    if (!ext.empty()) j["extensions"] = json::parse(ext);
    return j;
}

bool color_from(const json &j, const char *key, Rgb8 &out, std::string &error, bool required)
{
    if (!j.contains(key)) {
        if (required) error = std::string("missing ") + key;
        return !required;
    }
    if (!j[key].is_string() || !parse_hex(j[key].get<std::string>(), out)) {
        error = std::string("invalid colour in ") + key;
        return false;
    }
    return true;
}

bool recipe_from_json(const json &j, MixRecipe &r, std::string &ext, std::string &error)
{
    if (!j.is_object()) { error = "recipe is not an object"; return false; }
    if (!j.contains("id") || !j["id"].is_string() || j["id"].get<std::string>().empty()) { error = "recipe without id"; return false; }
    r = MixRecipe();
    r.id = j["id"].get<std::string>();
    if (j.contains("name")) {
        if (!j["name"].is_string()) { error = "name must be a string"; return false; }
        r.name = j["name"].get<std::string>();
    }
    if (j.contains("target_color")) {
        if (!color_from(j, "target_color", r.target, error, true)) return false;
        r.has_target = true;
    }
    if (!color_from(j, "predicted_color", r.predicted, error, true)) return false;
    if (j.contains("delta_e2000")) {
        if (!j["delta_e2000"].is_number()) { error = "delta_e2000 must be a number"; return false; }
        r.delta_e = j["delta_e2000"].get<double>();
    }
    if (!j.contains("components") || !j["components"].is_array()) { error = "components missing"; return false; }
    for (const json &c : j["components"]) {
        if (!c.is_object() || !c.contains("tool") || !c["tool"].is_number_integer() || !c.contains("weight") ||
            !c["weight"].is_number_integer()) {
            error = "component needs integer tool and weight";
            return false;
        }
        r.components.push_back({ c["tool"].get<int>(), c["weight"].get<int>() });
    }
    if (j.contains("mode")) {
        if (!j["mode"].is_string() || !parse_mix_mode(j["mode"].get<std::string>(), r.mode)) { error = "unknown mode"; return false; }
    }
    if (j.contains("orca_filament_id")) {
        if (!j["orca_filament_id"].is_number_integer() || j["orca_filament_id"].get<int>() < 0) { error = "invalid orca_filament_id"; return false; }
        r.orca_filament_id = j["orca_filament_id"].get<int>();
    }
    if (j.contains("extensions")) {
        if (!j["extensions"].is_object()) { error = "extensions must be an object"; return false; }
        ext = j["extensions"].dump();
    }
    const std::string v = validate_recipe(r);
    if (!v.empty()) { error = "recipe " + r.id + ": " + v; return false; }
    return true;
}

bool check_header(const json &j, const char *format, std::string &error)
{
    if (!j.is_object()) { error = "top level is not an object"; return false; }
    if (!j.contains("format") || j["format"] != format) { error = std::string("format is not ") + format; return false; }
    if (!j.contains("version") || !j["version"].is_string()) { error = "version missing"; return false; }
    // Same major version 0 and minor 1 understood; newer minor versions are read best effort.
    const std::string v = j["version"].get<std::string>();
    if (v.rfind("0.", 0) != 0) { error = "unsupported version " + v; return false; }
    return true;
}

} // namespace

std::string mix_recipes_to_json(const MixRecipeDocument &doc, int indent)
{
    json j;
    j["format"]  = kMixRecipesFormat;
    j["version"] = kFormatVersion;
    j["tool_count"] = kMaxTools;
    j["prediction"] = { { "model", doc.model.name() }, { "n", doc.model.yule_nielsen_n }, { "calibrated", doc.calibrated } };
    if (!doc.tools.empty()) {
        json tools = json::array();
        for (const ToolSnapshot &t : doc.tools) {
            json e{ { "tool", t.tool }, { "color", to_hex(t.color) } };
            if (!t.filament.empty()) e["filament"] = t.filament;
            if (!t.type.empty()) e["type"] = t.type;
            tools.push_back(e);
        }
        j["tools"] = tools;
    }
    json recipes = json::array();
    for (size_t i = 0; i < doc.recipes.size(); ++i)
        recipes.push_back(recipe_to_json(doc.recipes[i], i < doc.recipe_extensions_json.size() ? doc.recipe_extensions_json[i] : std::string()));
    j["recipes"] = recipes;
    if (!doc.extensions_json.empty()) j["extensions"] = json::parse(doc.extensions_json);
    return j.dump(indent);
}

bool mix_recipes_from_json(const std::string &text, MixRecipeDocument &doc, std::string &error)
{
    doc = MixRecipeDocument();
    json j;
    try {
        j = json::parse(text);
    } catch (const std::exception &e) {
        error = std::string("JSON syntax: ") + e.what();
        return false;
    }
    if (!check_header(j, kMixRecipesFormat, error)) return false;
    if (j.contains("prediction")) {
        const json &p = j["prediction"];
        if (!p.is_object()) { error = "prediction must be an object"; return false; }
        if (p.contains("n")) {
            if (!p["n"].is_number() || !(p["n"].get<double>() > 0.)) { error = "prediction.n must be > 0"; return false; }
            doc.model.yule_nielsen_n = p["n"].get<double>();
        }
        if (p.contains("calibrated") && p["calibrated"].is_boolean()) doc.calibrated = p["calibrated"].get<bool>();
    }
    if (j.contains("tools")) {
        if (!j["tools"].is_array()) { error = "tools must be an array"; return false; }
        for (const json &t : j["tools"]) {
            ToolSnapshot s;
            if (!t.is_object() || !t.contains("tool") || !t["tool"].is_number_integer()) { error = "tools[] needs tool"; return false; }
            s.tool = t["tool"].get<int>();
            if (s.tool < 0 || s.tool >= kMaxTools) { error = "tools[].tool out of range"; return false; }
            if (!color_from(t, "color", s.color, error, true)) return false;
            if (t.contains("filament") && t["filament"].is_string()) s.filament = t["filament"].get<std::string>();
            if (t.contains("type") && t["type"].is_string()) s.type = t["type"].get<std::string>();
            doc.tools.push_back(s);
        }
    }
    if (!j.contains("recipes") || !j["recipes"].is_array()) { error = "recipes missing"; return false; }
    std::set<std::string> ids;
    for (const json &r : j["recipes"]) {
        MixRecipe   rec;
        std::string ext;
        if (!recipe_from_json(r, rec, ext, error)) return false;
        if (!ids.insert(rec.id).second) { error = "duplicate recipe id " + rec.id; return false; }
        doc.recipes.push_back(rec);
        doc.recipe_extensions_json.push_back(ext);
    }
    if (j.contains("extensions")) {
        if (!j["extensions"].is_object()) { error = "extensions must be an object"; return false; }
        doc.extensions_json = j["extensions"].dump();
    }
    return true;
}

namespace {

json tool_map_json(const ToolMap &map)
{
    json j;
    j["format"]  = kToolMapFormat;
    j["version"] = kFormatVersion;
    if (!map.printer_model.empty()) j["printer_model"] = map.printer_model;
    if (!map.printer_preset.empty()) j["printer_preset"] = map.printer_preset;
    j["source"] = map.source;
    json tools = json::array();
    for (const ToolMapEntry &t : map.tools) {
        json e;
        e["tool"]   = t.tool;
        e["loaded"] = t.loaded;
        if (t.loaded) {
            e["filament_preset"] = t.filament_preset;
            e["filament_type"]   = t.filament_type;
            if (!t.vendor.empty()) e["vendor"] = t.vendor;
            e["color"] = to_hex(t.color);
            e["nozzle_diameter"] = t.nozzle_diameter;
            if (t.nozzle_temperature > 0) e["nozzle_temperature"] = t.nozzle_temperature;
        }
        e["used_in_job"] = t.used_in_job;
        tools.push_back(e);
    }
    j["tools"] = tools;
    if (!map.mixes.empty()) {
        json mixes = json::array();
        for (const MixRecipe &r : map.mixes) mixes.push_back(recipe_to_json(r, {}));
        j["mixes"] = mixes;
    }
    return j;
}

} // namespace

std::string tool_map_to_json(const ToolMap &map, int indent) { return tool_map_json(map).dump(indent); }

std::string tool_map_gcode_comment(const ToolMap &map) { return "; d5x_tool_map = " + tool_map_json(map).dump(); }

bool tool_map_from_json(const std::string &text, ToolMap &map, std::string &error)
{
    map = ToolMap();
    json j;
    try {
        j = json::parse(text);
    } catch (const std::exception &e) {
        error = std::string("JSON syntax: ") + e.what();
        return false;
    }
    if (!check_header(j, kToolMapFormat, error)) return false;
    if (j.contains("printer_model") && j["printer_model"].is_string()) map.printer_model = j["printer_model"].get<std::string>();
    if (j.contains("printer_preset") && j["printer_preset"].is_string()) map.printer_preset = j["printer_preset"].get<std::string>();
    if (j.contains("source") && j["source"].is_string()) map.source = j["source"].get<std::string>();
    if (!j.contains("tools") || !j["tools"].is_array()) { error = "tools missing"; return false; }
    std::set<int> seen;
    for (const json &t : j["tools"]) {
        ToolMapEntry e;
        if (!t.is_object() || !t.contains("tool") || !t["tool"].is_number_integer()) { error = "tools[] needs tool"; return false; }
        e.tool = t["tool"].get<int>();
        if (e.tool < 0 || e.tool >= kMaxTools) { error = "tool out of range"; return false; }
        if (!seen.insert(e.tool).second) { error = "duplicate tool " + std::to_string(e.tool); return false; }
        e.loaded = !t.contains("loaded") || (t["loaded"].is_boolean() && t["loaded"].get<bool>());
        if (e.loaded) {
            if (!color_from(t, "color", e.color, error, true)) return false;
            if (t.contains("filament_preset") && t["filament_preset"].is_string()) e.filament_preset = t["filament_preset"].get<std::string>();
            if (t.contains("filament_type") && t["filament_type"].is_string()) e.filament_type = t["filament_type"].get<std::string>();
            if (t.contains("vendor") && t["vendor"].is_string()) e.vendor = t["vendor"].get<std::string>();
            if (t.contains("nozzle_diameter") && t["nozzle_diameter"].is_number()) e.nozzle_diameter = t["nozzle_diameter"].get<double>();
            if (t.contains("nozzle_temperature") && t["nozzle_temperature"].is_number_integer()) e.nozzle_temperature = t["nozzle_temperature"].get<int>();
        }
        if (t.contains("used_in_job") && t["used_in_job"].is_boolean()) e.used_in_job = t["used_in_job"].get<bool>();
        map.tools.push_back(e);
    }
    if (j.contains("mixes")) {
        if (!j["mixes"].is_array()) { error = "mixes must be an array"; return false; }
        for (const json &r : j["mixes"]) {
            MixRecipe   rec;
            std::string ext;
            if (!recipe_from_json(r, rec, ext, error)) return false;
            map.mixes.push_back(rec);
        }
    }
    return true;
}

}}} // namespace Slic3r::D5X::Color
