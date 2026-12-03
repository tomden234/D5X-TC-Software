// D5XSlicer (D5X-TC) - AP12 JSON input/output (see CmykJson.hpp).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "CmykJson.hpp"

#include <algorithm>
#include <cmath>
#include <fstream>
#include <sstream>
#include <stdexcept>

namespace Slic3r { namespace D5X { namespace Cmyk {

namespace {

template<class T> T get_or(const Json &j, const char *key, T def)
{
    auto it = j.find(key);
    if (it == j.end() || it->is_null())
        return def;
    return it->get<T>();
}

Json rgb_hex(const Rgb &srgb) { return to_hex(srgb); }

Rgb hex_rgb(const Json &j, const char *what)
{
    Rgb c;
    if (!j.is_string() || !parse_hex(j.get<std::string>(), c))
        throw std::runtime_error(std::string("invalid colour for ") + what);
    return c;
}

const char *kind_name(PatchKind k) { return k == PatchKind::Wall ? "wall" : "top"; }

} // namespace

Json filament_set_to_json(const FilamentSet &set)
{
    Json j;
    j["schema"] = FILAMENT_SET_SCHEMA;
    j["version"] = FORMAT_VERSION;
    j["id"] = set.id;
    j["name"] = set.name;
    j["model"] = {{"type", set.params.wall_model == WallModel::PrusaFdm ? "prusa_fdm" : "yule_nielsen_rgb"},
                  {"n", set.params.n},
                  {"n_assumed", set.params.n_assumed},
                  {"layer_height_mm", set.params.layer_height_mm},
                  {"min_layer_height_mm", set.params.min_layer_height_mm},
                  {"top_layers", set.params.top_layers}};
    j["costs"] = {{"tool_change_s", set.costs.tool_change_s},
                  {"prime_wipe_s", set.costs.prime_wipe_s},
                  {"purge_mg_per_change", set.costs.purge_mg_per_change},
                  {"filament_eur_per_kg", set.costs.filament_eur_per_kg}};
    Json fl = Json::array();
    for (const Filament &f : set.filaments) {
        Json e = {{"tool", f.tool},
                  {"name", f.name},
                  {"material", f.material},
                  {"color", f.color_hex},
                  {"measured_color", f.has_measured ? Json(to_hex(f.measured_srgb)) : Json(nullptr)},
                  {"td_mm", f.td_mm},
                  {"td_assumed", f.td_assumed},
                  {"nozzle_diameter", f.nozzle_diameter}};
        fl.push_back(e);
    }
    j["filaments"] = fl;
    j["calibration"] = {{"date", set.calibration.date.empty() ? Json(nullptr) : Json(set.calibration.date)},
                        {"patches", set.calibration.patches},
                        {"mean_de00", set.calibration.mean_de00 < 0 ? Json(nullptr) : Json(set.calibration.mean_de00)},
                        {"max_de00", set.calibration.max_de00 < 0 ? Json(nullptr) : Json(set.calibration.max_de00)}};
    return j;
}

FilamentSet filament_set_from_json(const Json &j)
{
    if (get_or<std::string>(j, "schema", "") != FILAMENT_SET_SCHEMA)
        throw std::runtime_error("not a D5X filament set (schema must be d5x.cmyk.filamentsatz)");
    if (get_or<int>(j, "version", 0) != FORMAT_VERSION)
        throw std::runtime_error("unsupported filament set version");
    FilamentSet s;
    s.id = get_or<std::string>(j, "id", "");
    s.name = get_or<std::string>(j, "name", "");
    if (j.contains("model")) {
        const Json &m = j["model"];
        const std::string type = get_or<std::string>(m, "type", "yule_nielsen_rgb");
        if (type != "prusa_fdm" && type != "yule_nielsen_rgb")
            throw std::runtime_error("unknown colour model in the filament set: " + type);
        s.params.wall_model = type == "prusa_fdm" ? WallModel::PrusaFdm : WallModel::YuleNielsen;
        s.params.n = get_or<double>(m, "n", s.params.n);
        s.params.n_assumed = get_or<bool>(m, "n_assumed", s.params.n_assumed);
        s.params.layer_height_mm = get_or<double>(m, "layer_height_mm", s.params.layer_height_mm);
        s.params.min_layer_height_mm = get_or<double>(m, "min_layer_height_mm", s.params.min_layer_height_mm);
        s.params.top_layers = get_or<int>(m, "top_layers", s.params.top_layers);
    }
    if (j.contains("costs")) {
        const Json &c = j["costs"];
        s.costs.tool_change_s = get_or<double>(c, "tool_change_s", s.costs.tool_change_s);
        s.costs.prime_wipe_s = get_or<double>(c, "prime_wipe_s", s.costs.prime_wipe_s);
        s.costs.purge_mg_per_change = get_or<double>(c, "purge_mg_per_change", s.costs.purge_mg_per_change);
        s.costs.filament_eur_per_kg = get_or<double>(c, "filament_eur_per_kg", s.costs.filament_eur_per_kg);
    }
    if (!j.contains("filaments") || !j["filaments"].is_array())
        throw std::runtime_error("filament set without filaments");
    for (const Json &e : j["filaments"]) {
        Filament f;
        f.tool = e.at("tool").get<int>();
        if (f.tool < 0 || f.tool >= MAX_TOOLS)
            throw std::runtime_error("tool index out of range 0..7");
        if (s.by_tool(f.tool))
            throw std::runtime_error("tool used twice in the filament set");
        f.name = get_or<std::string>(e, "name", "");
        f.material = get_or<std::string>(e, "material", "PLA");
        f.color_hex = e.at("color").get<std::string>();
        Rgb tmp;
        if (!parse_hex(f.color_hex, tmp))
            throw std::runtime_error("invalid colour " + f.color_hex);
        if (e.contains("measured_color") && !e["measured_color"].is_null()) {
            f.measured_srgb = hex_rgb(e["measured_color"], "measured_color");
            f.has_measured = true;
        }
        f.td_mm = get_or<double>(e, "td_mm", f.td_mm);
        if (!(f.td_mm > 0.))
            throw std::runtime_error("td_mm must be > 0");
        f.td_assumed = get_or<bool>(e, "td_assumed", f.td_assumed);
        f.nozzle_diameter = get_or<double>(e, "nozzle_diameter", f.nozzle_diameter);
        s.filaments.push_back(f);
    }
    if (j.contains("calibration") && j["calibration"].is_object()) {
        const Json &c = j["calibration"];
        s.calibration.date = get_or<std::string>(c, "date", "");
        s.calibration.patches = get_or<int>(c, "patches", 0);
        s.calibration.mean_de00 = get_or<double>(c, "mean_de00", -1.);
        s.calibration.max_de00 = get_or<double>(c, "max_de00", -1.);
    }
    return s;
}

Json recipe_to_json(const Recipe &r)
{
    Json comps = Json::array();
    Json ratios = Json::array();
    for (size_t i = 0; i < r.components.size(); ++i) {
        comps.push_back({{"tool", r.components[i].tool}, {"weight", r.components[i].weight}});
        ratios.push_back(std::round(r.fraction(i) * 1e4) / 1e4);
    }
    return {{"components", comps},
            {"cycle", r.cycle()},
            {"ratios", ratios},
            {"text", r.to_string()},
            {"sequence", r.sequence()},
            {"changes_per_layer", r.changes_per_layer()}};
}

Recipe recipe_from_text(const std::string &text_in)
{
    std::string text = text_in;
    std::replace(text.begin(), text.end(), ',', ' ');
    std::istringstream ss(text);
    std::string tok;
    std::vector<RecipeComponent> parts;
    while (ss >> tok) {
        if (!tok.empty() && (tok[0] == 'T' || tok[0] == 't'))
            tok = tok.substr(1);
        const size_t colon = tok.find(':');
        RecipeComponent c;
        try {
            c.tool = std::stoi(tok.substr(0, colon));
            c.weight = colon == std::string::npos ? 1 : std::stoi(tok.substr(colon + 1));
        } catch (const std::exception &) {
            throw std::runtime_error("invalid recipe text: " + text_in);
        }
        parts.push_back(c);
    }
    Recipe r = make_recipe(parts);
    if (!r.valid())
        throw std::runtime_error("invalid recipe: " + text_in);
    return r;
}

Recipe recipe_from_json(const Json &j)
{
    if (j.is_string())
        return recipe_from_text(j.get<std::string>());
    std::vector<RecipeComponent> parts;
    for (const Json &c : j.at("components"))
        parts.push_back({c.at("tool").get<int>(), c.at("weight").get<int>()});
    Recipe r = make_recipe(parts);
    if (!r.valid())
        throw std::runtime_error("invalid recipe");
    return r;
}

Json candidate_to_json(const Candidate &c)
{
    return {{"recipe", recipe_to_json(c.recipe)},
            {"predicted", to_hex(c.srgb)},
            {"lab", {c.lab.L, c.lab.a, c.lab.b}},
            {"de00", c.de00},
            {"changes_per_layer", c.changes_per_layer},
            {"cost", c.cost}};
}

Json calibration_plan_to_json(const CalibrationPlan &plan)
{
    Json patches = Json::array();
    for (const CalibrationPatch &p : plan.patches) {
        Json e = {{"id", p.id},     {"kind", kind_name(p.kind)}, {"recipe", recipe_to_json(p.recipe)},
                  {"label", p.label}, {"row", p.row},             {"col", p.col},
                  {"x_mm", p.x_mm}, {"y_mm", p.y_mm}};
        if (p.kind == PatchKind::Top) {
            e["base_tool"] = p.base_tool;
            e["cap_layers"] = p.cap_layers;
        }
        patches.push_back(e);
    }
    const CalibrationOptions &o = plan.options;
    return {{"schema", "d5x.cmyk.kalibrierplan"},
            {"version", FORMAT_VERSION},
            {"set_id", plan.set_id},
            {"layer_height_mm", plan.layer_height_mm},
            {"geometry",
             {{"pitch_mm", o.pitch_mm},
              {"wall_width_mm", o.wall_width_mm},
              {"wall_depth_mm", o.wall_depth_mm},
              {"wall_height_mm", o.wall_height_mm},
              {"top_size_mm", o.top_size_mm},
              {"top_base_height_mm", o.top_base_height_mm},
              {"columns", o.columns}}},
            {"patches", patches}};
}

CalibrationPlan calibration_plan_from_json(const Json &j)
{
    CalibrationPlan plan;
    plan.set_id = get_or<std::string>(j, "set_id", "");
    plan.layer_height_mm = get_or<double>(j, "layer_height_mm", 0.1);
    if (j.contains("geometry")) {
        const Json &g = j["geometry"];
        plan.options.pitch_mm = get_or<double>(g, "pitch_mm", plan.options.pitch_mm);
        plan.options.wall_width_mm = get_or<double>(g, "wall_width_mm", plan.options.wall_width_mm);
        plan.options.wall_depth_mm = get_or<double>(g, "wall_depth_mm", plan.options.wall_depth_mm);
        plan.options.wall_height_mm = get_or<double>(g, "wall_height_mm", plan.options.wall_height_mm);
        plan.options.top_size_mm = get_or<double>(g, "top_size_mm", plan.options.top_size_mm);
        plan.options.top_base_height_mm = get_or<double>(g, "top_base_height_mm", plan.options.top_base_height_mm);
        plan.options.columns = get_or<int>(g, "columns", plan.options.columns);
    }
    for (const Json &e : j.at("patches")) {
        CalibrationPatch p;
        p.id = e.at("id").get<std::string>();
        p.kind = e.at("kind").get<std::string>() == "top" ? PatchKind::Top : PatchKind::Wall;
        p.recipe = recipe_from_json(e.at("recipe"));
        p.label = get_or<std::string>(e, "label", "");
        p.row = get_or<int>(e, "row", 0);
        p.col = get_or<int>(e, "col", 0);
        p.x_mm = get_or<double>(e, "x_mm", 0.);
        p.y_mm = get_or<double>(e, "y_mm", 0.);
        p.base_tool = get_or<int>(e, "base_tool", -1);
        p.cap_layers = get_or<int>(e, "cap_layers", 0);
        plan.patches.push_back(p);
    }
    return plan;
}

std::vector<Measurement> measurements_from_json(const Json &j)
{
    std::vector<Measurement> out;
    for (const Json &e : j.at("measurements")) {
        Measurement m;
        m.patch_id = e.at("id").get<std::string>();
        m.srgb = hex_rgb(e.at("color"), m.patch_id.c_str());
        out.push_back(m);
    }
    return out;
}

Json fit_result_to_json(const FitResult &r)
{
    Json patches = Json::array();
    for (const PatchError &e : r.patches)
        patches.push_back({{"id", e.id}, {"de00_before", e.de00_before}, {"de00_after", e.de00_after}});
    return {{"n", r.n},
            {"mean_de00_before", r.mean_de00_before},
            {"max_de00_before", r.max_de00_before},
            {"mean_de00_after", r.mean_de00_after},
            {"max_de00_after", r.max_de00_after},
            {"used_patches", r.used_patches},
            {"patches", patches},
            {"warnings", r.warnings},
            {"fitted_set", filament_set_to_json(r.fitted)}};
}

PlanInput plan_input_from_json(const Json &j)
{
    PlanInput in;
    in.layer_height_mm = get_or<double>(j, "layer_height_mm", 0.1);
    in.first_layer_height_mm = get_or<double>(j, "first_layer_height_mm", 0.);
    in.sublayers = get_or<bool>(j, "sublayers", false);
    for (const Json &s : j.at("slots"))
        in.slots.push_back(recipe_from_json(s.is_object() && s.contains("recipe") ? s["recipe"] : s));
    if (j.contains("layers")) {
        for (const Json &l : j["layers"]) {
            in.layer_slots.push_back(get_or<std::vector<int>>(l, "slots", {}));
            in.layer_tools.push_back(get_or<std::vector<int>>(l, "tools", {}));
        }
    } else if (j.contains("regions")) {
        // Compact form: z ranges per slot (or plain tool), expanded to layers of layer_height_mm.
        const double height = j.at("height_mm").get<double>();
        const double lh = in.layer_height_mm;
        const double flh = in.first_layer_height_mm > 0. ? in.first_layer_height_mm : lh;
        const int nlayers = 1 + std::max(0, int(std::ceil((height - flh) / lh - 1e-9)));
        in.layer_slots.assign(size_t(nlayers), {});
        in.layer_tools.assign(size_t(nlayers), {});
        for (const Json &r : j["regions"]) {
            const double z0 = get_or<double>(r, "z_from", 0.), z1 = get_or<double>(r, "z_to", height);
            const int slot = get_or<int>(r, "slot", -1), tool = get_or<int>(r, "tool", -1);
            for (int li = 0; li < nlayers; ++li) {
                const double ztop = flh + li * lh;
                if (ztop > z0 + 1e-9 && ztop <= z1 + 1e-9) {
                    if (slot >= 0)
                        in.layer_slots[size_t(li)].push_back(slot);
                    if (tool >= 0)
                        in.layer_tools[size_t(li)].push_back(tool);
                }
            }
        }
        for (auto &v : in.layer_slots) {
            std::sort(v.begin(), v.end());
            v.erase(std::unique(v.begin(), v.end()), v.end());
        }
    } else {
        throw std::runtime_error("plan input needs \"layers\" or \"regions\"");
    }
    return in;
}

Json plan_result_to_json(const PlanResult &r, const PlanInput &in)
{
    Json layers = Json::array();
    for (size_t i = 0; i < r.layers.size(); ++i)
        layers.push_back({{"tools", r.layers[i].tools}, {"changes", r.layers[i].changes}, {"picks", r.layers[i].picks},
                          {"slots", i < in.layer_slots.size() ? in.layer_slots[i] : std::vector<int>{}}});
    Json slots = Json::array();
    for (size_t s = 0; s < r.slots.size(); ++s) {
        const SlotStats &st = r.slots[s];
        slots.push_back({{"recipe", in.slots[s].to_string()},
                         {"target_fraction", st.target_fraction},
                         {"realized_fraction", st.realized_fraction},
                         {"max_fraction_error", st.max_fraction_error},
                         {"max_credit_layers", st.max_credit_layers},
                         {"longest_run", st.longest_run},
                         {"layers", st.layers}});
    }
    return {{"total_changes", r.total_changes},
            {"orca_order_changes", r.orca_order_changes},
            {"mean_tools_per_layer", r.mean_tools_per_layer},
            {"layer_count", r.layers.size()},
            {"slots", slots},
            {"layers", layers}};
}

Json ap4_mix_recipes_to_json(const FilamentSet &set, const std::vector<MixRecipeExport> &recipes, double slider)
{
    Json tools = Json::array();
    for (const Filament &f : set.filaments) {
        // The colour the predictions refer to: measured if calibrated, nominal otherwise.
        const std::string hex = to_hex(linear_to_srgb(f.effective_linear()));
        tools.push_back({{"tool", f.tool}, {"color", hex}, {"type", f.material}});
    }
    Json list = Json::array();
    for (const MixRecipeExport &r : recipes) {
        Json comps = Json::array();
        for (const RecipeComponent &c : r.recipe.components)
            comps.push_back({{"tool", c.tool}, {"weight", c.weight}});
        Json e = {{"id", r.id},
                  {"predicted_color", r.predicted_hex},
                  {"components", comps},
                  {"mode", "alternate_layers"},
                  {"layer_period", r.recipe.sequence()}};
        if (!r.name.empty())
            e["name"] = r.name;
        if (!r.target_hex.empty()) {
            e["target_color"] = r.target_hex;
            e["delta_e2000"] = std::round(std::max(r.de00, 0.) * 100.) / 100.;
        }
        if (r.orca_filament_id > 0)
            e["orca_filament_id"] = r.orca_filament_id;
        Json ext = {{"cycle", r.recipe.cycle()}, {"changes_per_layer", r.changes_per_layer}};
        if (r.top_de00_mean >= 0.)
            ext["top_de00_mean"] = std::round(r.top_de00_mean * 100.) / 100.;
        e["extensions"] = {{"ap12", ext}};
        list.push_back(e);
    }
    return {{"format", "d5x.mix_recipes"},
            {"version", "0.1"},
            {"tool_count", MAX_TOOLS},
            {"prediction", {{"model", "yule_nielsen"}, {"n", set.params.n}, {"calibrated", !set.params.n_assumed}}},
            {"tools", tools},
            {"recipes", list},
            {"extensions",
             {{"ap12",
               {{"filament_set", set.id},
                {"slider", slider},
                // The exchange format only knows "yule_nielsen"; this is the model the colours come from.
                {"wall_model", set.params.wall_model == WallModel::PrusaFdm ? "prusa_fdm" : "yule_nielsen_rgb"},
                {"layer_height_mm", set.params.layer_height_mm},
                {"calibration_date", set.calibration.date.empty() ? Json(nullptr) : Json(set.calibration.date)}}}}}};
}

Json load_json_file(const std::string &path)
{
    std::ifstream f(path, std::ios::binary);
    if (!f)
        throw std::runtime_error("cannot open " + path);
    try {
        Json j;
        f >> j;
        return j;
    } catch (const std::exception &e) {
        throw std::runtime_error("invalid JSON in " + path + ": " + e.what());
    }
}

void save_json_file(const std::string &path, const Json &j)
{
    std::ofstream f(path, std::ios::binary);
    if (!f)
        throw std::runtime_error("cannot write " + path);
    f << j.dump(2) << "\n";
}

}}} // namespace Slic3r::D5X::Cmyk
