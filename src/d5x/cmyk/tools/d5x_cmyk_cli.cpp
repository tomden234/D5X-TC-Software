// D5XSlicer (D5X-TC) - AP12 command line tool for CMYK-like colour printing.
// Used by the Python tools (test models, images) and for checks without the GUI.
//
//   d5x_cmyk_cli default-set [--rgb] --out set.json
//   d5x_cmyk_cli predict     --set set.json --recipe "T0:1 T1:3"
//   d5x_cmyk_cli solve       --set set.json --targets targets.json [--slider 0.3] [--max-components 3]
//                            [--max-cycle 10] [--max-run 0] [--lambda0 4] [--tools 0,1,2,4] --out result.json
//   d5x_cmyk_cli table       --set set.json [--max-components 3] [--max-cycle 10] --out table.json
//   d5x_cmyk_cli primaries   --set set.json --targets targets.json [--count 5] --out choice.json
//   d5x_cmyk_cli palette     --set set.json [--count 24] [--min-de 3] [--max-run 4] [--tools 0,1,2,3,4] --out result.json
//                            (Full Spectrum palette; result like "solve", input for orca-config/export-ap4)
//   d5x_cmyk_cli plan        --set set.json --input plan.json [--tolerance 1] [--no-shared] [--no-previous]
//                            [--sublayers] --out result.json
//   d5x_cmyk_cli calib-plan  --set set.json --out kalibrierplan.json
//   d5x_cmyk_cli calib-fit   --set set.json --plan kalibrierplan.json --measurements m.json
//                            [--date 2026-12-03] --out fit.json
//   d5x_cmyk_cli orca-config --set set.json --recipes result.json [--sublayers] --out orca.json
//   d5x_cmyk_cli export-ap4  --set set.json --recipes result.json --out mix_recipes.json   (AP4 format)
//   d5x_cmyk_cli cost        --set set.json --changes N
//   d5x_cmyk_cli validate    --data fitting-set.jsonl   (wall models against measured mixes)
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "d5x/cmyk/Calibration.hpp"
#include "d5x/cmyk/CmykJson.hpp"
#include "d5x/cmyk/CostModel.hpp"
#include "d5x/cmyk/FullSpectrum.hpp"
#include "d5x/cmyk/MixModel.hpp"
#include "d5x/cmyk/MixPlanner.hpp"
#include "d5x/cmyk/OrcaMixedSlots.hpp"
#include "d5x/cmyk/RecipeSolver.hpp"

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>

using namespace Slic3r::D5X::Cmyk;

namespace {

struct Args
{
    std::string                        command;
    std::map<std::string, std::string> values;
    std::set<std::string>              flags;

    bool        has(const std::string &k) const { return values.count(k) || flags.count(k); }
    std::string get(const std::string &k, const std::string &def = {}) const
    {
        auto it = values.find(k);
        return it == values.end() ? def : it->second;
    }
    std::string need(const std::string &k) const
    {
        auto it = values.find(k);
        if (it == values.end())
            throw std::runtime_error("missing --" + k);
        return it->second;
    }
    double num(const std::string &k, double def) const { return has(k) ? std::stod(need(k)) : def; }
};

Args parse(int argc, char **argv)
{
    static const std::set<std::string> flag_names = {"rgb", "no-shared", "no-previous", "sublayers"};
    Args a;
    if (argc < 2)
        throw std::runtime_error("no command, see the header of d5x_cmyk_cli.cpp");
    a.command = argv[1];
    for (int i = 2; i < argc; ++i) {
        std::string k = argv[i];
        if (k.rfind("--", 0) != 0)
            throw std::runtime_error("unexpected argument " + k);
        k = k.substr(2);
        if (flag_names.count(k)) {
            a.flags.insert(k);
            continue;
        }
        if (i + 1 >= argc)
            throw std::runtime_error("missing value for --" + k);
        a.values[k] = argv[++i];
    }
    return a;
}

FilamentSet load_set(const Args &a) { return filament_set_from_json(load_json_file(a.need("set"))); }

void write_out(const Args &a, const Json &j)
{
    if (a.has("out"))
        save_json_file(a.need("out"), j);
    else
        std::cout << j.dump(2) << std::endl;
}

SolveOptions solve_options(const Args &a)
{
    SolveOptions o;
    o.max_components = int(a.num("max-components", o.max_components));
    o.max_cycle = int(a.num("max-cycle", o.max_cycle));
    o.max_run_layers = int(a.num("max-run", o.max_run_layers));
    o.lambda0 = a.num("lambda0", o.lambda0);
    if (a.has("tools")) {
        // e.g. --tools 0,1,2,4: only these tools may be used (fewer tools per layer in multi-colour models)
        std::string list = a.need("tools");
        for (char &c : list)
            if (c == ',')
                c = ' ';
        std::istringstream ss(list);
        int t;
        while (ss >> t)
            o.tools.push_back(t);
    }
    return o;
}

// Distinct mixed recipes (>= 2 components) of a solve result, in result order. They become the Orca
// mixed slots 9, 10, ... (orca-config) and the recipes M1, M2, ... (export-ap4) in the same order.
std::vector<MixRecipeExport> collect_slots(const Json &solve_result)
{
    std::vector<MixRecipeExport> out;
    for (const Json &r : solve_result.at("results")) {
        const Json &best = r.at("best");
        const Recipe rec = recipe_from_json(best.at("recipe"));
        if (rec.is_pure())
            continue; // a pure colour is the physical filament itself, no mixed slot needed
        bool dup = false;
        for (const MixRecipeExport &s : out)
            dup = dup || s.recipe == rec;
        if (dup)
            continue;
        MixRecipeExport e;
        e.id = "M" + std::to_string(out.size() + 1);
        e.name = r.value("name", std::string());
        e.target_hex = r.value("target", std::string());
        e.predicted_hex = best.at("predicted").get<std::string>();
        e.de00 = best.value("de00", -1.);
        e.recipe = rec;
        e.orca_filament_id = MAX_TOOLS + int(out.size()) + 1;
        e.changes_per_layer = rec.changes_per_layer();
        e.top_de00_mean = r.value("top_de00_mean", -1.);
        out.push_back(e);
    }
    return out;
}

Json cost_json(const CostEstimate &c)
{
    return {{"changes", c.changes},         {"change_time_s", c.change_time_s}, {"prime_time_s", c.prime_time_s},
            {"total_time_s", c.total_time_s}, {"waste_g", c.waste_g},           {"waste_eur", c.waste_eur}};
}

int run(const Args &a)
{
    if (a.command == "default-set") {
        write_out(a, filament_set_to_json(a.has("rgb") ? default_cmykw_rgb_set() : default_cmykw_set()));
        return 0;
    }
    if (a.command == "predict") {
        const FilamentSet set = load_set(a);
        const Recipe r = recipe_from_text(a.need("recipe"));
        const std::string why = check_compatible(set, r);
        const Prediction p = predict(set, r);
        write_out(a, {{"recipe", recipe_to_json(r)},
                      {"compatible", why.empty()},
                      {"reason", why},
                      {"wall", to_hex(p.wall_srgb)},
                      {"lab", {p.wall_lab.L, p.wall_lab.a, p.wall_lab.b}},
                      {"top_mean", to_hex(p.top_srgb_mean)},
                      {"top_de00_mean", p.top_de00_mean},
                      {"top_de00_max", p.top_de00_max},
                      // Sub-layer mode at 0.2 mm layers: thinnest sub-layer vs. minimum layer height.
                      {"min_sublayer_mm_at_0_2", min_sublayer_height(r, 0.2)},
                      {"sublayers_ok_at_0_2", min_sublayer_height(r, 0.2) + 1e-9 >= set.params.min_layer_height_mm}});
        return 0;
    }
    if (a.command == "solve" || a.command == "table") {
        const FilamentSet set = load_set(a);
        const RecipeTable table(set, solve_options(a));
        if (a.command == "table") {
            Json entries = Json::array();
            for (const Candidate &c : table.entries())
                entries.push_back(candidate_to_json(c));
            write_out(a, {{"set_id", set.id}, {"count", table.entries().size()}, {"entries", entries}});
            return 0;
        }
        const double slider = a.num("slider", 0.3);
        const Json targets = load_json_file(a.need("targets"));
        Json results = Json::array();
        for (const Json &t : targets.at("targets")) {
            Rgb c;
            const std::string hex = t.at("color").get<std::string>();
            if (!parse_hex(hex, c))
                throw std::runtime_error("invalid target colour " + hex);
            const SolveResult r = table.solve(c, slider);
            const Prediction p = predict(set, r.best.recipe);
            Json pareto = Json::array();
            for (const Candidate &pc : r.pareto)
                pareto.push_back(candidate_to_json(pc));
            results.push_back({{"name", t.value("name", hex)},
                               {"target", hex},
                               {"best", candidate_to_json(r.best)},
                               {"most_faithful", candidate_to_json(r.most_faithful)},
                               {"fewest_changes", candidate_to_json(r.fewest_changes)},
                               {"top_de00_mean", p.top_de00_mean},
                               {"top_de00_max", p.top_de00_max},
                               {"pareto", pareto}});
        }
        write_out(a, {{"schema", SOLUTION_SCHEMA},
                      {"version", FORMAT_VERSION},
                      {"set_id", set.id},
                      {"slider", slider},
                      {"lambda", change_penalty(slider, solve_options(a).lambda0)},
                      {"candidates", table.entries().size()},
                      {"results", results}});
        return 0;
    }
    if (a.command == "primaries") {
        const FilamentSet set = load_set(a);
        std::vector<Rgb> targets;
        const Json targets_json = load_json_file(a.need("targets")); // keep alive: at() returns a reference
        for (const Json &t : targets_json.at("targets")) {
            Rgb c;
            const std::string hex = t.at("color").get<std::string>();
            if (!parse_hex(hex, c))
                throw std::runtime_error("invalid target colour " + hex);
            targets.push_back(c);
        }
        Json choices = Json::array();
        for (const PrimaryChoice &pc : select_primaries(set, targets, int(a.num("count", 5)), solve_options(a)))
            choices.push_back({{"tools", pc.tools}, {"mean_de00", pc.mean_de00}, {"max_de00", pc.max_de00}, {"recipes", pc.recipes}});
        write_out(a, {{"set_id", set.id}, {"targets", targets.size()}, {"choices", choices}});
        return 0;
    }
    if (a.command == "palette") {
        const FilamentSet set = load_set(a);
        SolveOptions opt = solve_options(a);
        if (!a.has("max-run"))
            opt.max_run_layers = 4; // thin stripes: at most 0.4 mm of one colour at 0.1 mm layers
        const RecipeTable table(set, opt);
        const int count = std::min(int(a.num("count", MAX_MIXED_SLOTS)), MAX_MIXED_SLOTS);
        Json results = Json::array();
        for (const Candidate &c : make_palette(table, count, a.num("min-de", 3.0))) {
            const Prediction p = predict(set, c.recipe);
            Candidate exact = c; // the target is the predicted colour itself
            exact.de00 = 0.;
            results.push_back({{"name", "FS" + std::to_string(results.size() + 1)},
                               {"target", to_hex(c.srgb)},
                               {"best", candidate_to_json(exact)},
                               {"distance_de00", c.de00},
                               {"top_de00_mean", p.top_de00_mean},
                               {"top_de00_max", p.top_de00_max}});
        }
        write_out(a, {{"schema", SOLUTION_SCHEMA}, {"version", FORMAT_VERSION}, {"set_id", set.id}, {"slider", 0.},
                      {"candidates", table.entries().size()}, {"max_mixed_slots", MAX_MIXED_SLOTS}, {"results", results}});
        return 0;
    }
    if (a.command == "plan") {
        const FilamentSet set = load_set(a);
        const PlanInput in = plan_input_from_json(load_json_file(a.need("input")));
        PlanInput input = in;
        if (a.has("sublayers"))
            input.sublayers = true;
        PickPolicy policy;
        policy.tolerance_layers = a.num("tolerance", 0.);
        policy.prefer_shared = !a.has("no-shared");
        policy.prefer_previous = !a.has("no-previous");
        const PlanResult r = simulate_plan(input, policy);
        Json j = plan_result_to_json(r, input);
        j["tolerance_layers"] = policy.tolerance_layers;
        j["cost"] = cost_json(estimate_cost(r.total_changes, set.costs));
        // Realised colour per slot vs. the recipe colour.
        Json colour = Json::array();
        for (size_t s = 0; s < input.slots.size(); ++s) {
            std::vector<std::pair<int, double>> tf;
            for (size_t k = 0; k < input.slots[s].components.size(); ++k)
                tf.emplace_back(input.slots[s].components[k].tool, r.slots[s].realized_fraction[k]);
            const Lab want = linear_to_lab(mix_wall_linear(set, input.slots[s]));
            const Lab got = linear_to_lab(mix_wall_linear(set, tf));
            colour.push_back({{"recipe", to_hex(lab_to_srgb(want))}, {"realized", to_hex(lab_to_srgb(got))},
                              {"de00", delta_e2000(want, got)}});
        }
        j["slot_colours"] = colour;
        write_out(a, j);
        return 0;
    }
    if (a.command == "calib-plan") {
        const FilamentSet set = load_set(a);
        write_out(a, calibration_plan_to_json(make_calibration_plan(set)));
        return 0;
    }
    if (a.command == "calib-fit") {
        const FilamentSet set = load_set(a);
        const CalibrationPlan plan = calibration_plan_from_json(load_json_file(a.need("plan")));
        const std::vector<Measurement> m = measurements_from_json(load_json_file(a.need("measurements")));
        write_out(a, fit_result_to_json(fit_calibration(set, plan, m, a.get("date", ""))));
        return 0;
    }
    if (a.command == "export-ap4") {
        const FilamentSet set = load_set(a);
        const Json res = load_json_file(a.need("recipes"));
        write_out(a, ap4_mix_recipes_to_json(set, collect_slots(res), res.value("slider", 0.)));
        return 0;
    }
    if (a.command == "orca-config") {
        const FilamentSet set = load_set(a);
        const Json res = load_json_file(a.need("recipes"));
        std::vector<Recipe> slots;
        std::vector<std::string> slot_colours;
        for (const MixRecipeExport &e : collect_slots(res)) {
            slots.push_back(e.recipe);
            slot_colours.push_back(e.predicted_hex);
        }
        std::vector<std::string> physical(MAX_TOOLS, "#808080");
        for (const Filament &f : set.filaments)
            physical[size_t(f.tool)] = f.color_hex;
        const OrcaMixedConfig cfg = to_orca_mixed_config(slots, physical, slot_colours, a.has("sublayers"));
        Json opts = Json::object();
        for (const auto &[k, v] : cfg.options)
            opts[k] = v;
        Json slot_list = Json::array();
        for (size_t i = 0; i < slots.size(); ++i)
            slot_list.push_back({{"filament_id", MAX_TOOLS + int(i) + 1}, {"recipe", slots[i].to_string()},
                                 {"colour", slot_colours[i]}});
        write_out(a, {{"physical_count", cfg.physical_count}, {"slots", slot_list}, {"options", opts}});
        return 0;
    }
    if (a.command == "validate") {
        // Compares the wall models with measured mixes (JSON lines of prusa-fdm-mixer/data:
        // {"lab":{L,a,b},"combinations":[{"hex","ratio"},...]}). Pure filaments are skipped.
        std::ifstream in(a.need("data"));
        if (!in)
            throw std::runtime_error("cannot open --data");
        std::map<std::string, std::map<int, std::vector<double>>> errors; // model -> components -> dE00
        std::string line;
        while (std::getline(in, line)) {
            if (line.find('{') == std::string::npos)
                continue;
            const Json j = Json::parse(line);
            FilamentSet s;
            std::vector<std::pair<int, double>> tf;
            for (const Json &c : j.at("combinations")) {
                Filament f;
                f.tool = int(s.filaments.size());
                f.color_hex = c.at("hex").get<std::string>();
                s.filaments.push_back(f);
                tf.emplace_back(f.tool, c.at("ratio").get<double>());
            }
            if (tf.size() < 2)
                continue;
            const Lab want{j["lab"]["L"].get<double>(), j["lab"]["a"].get<double>(), j["lab"]["b"].get<double>()};
            auto add = [&](const char *name, WallModel m, double n) {
                s.params.wall_model = m;
                s.params.n = n;
                errors[name][int(tf.size())].push_back(delta_e2000(linear_to_lab(mix_wall_linear(s, tf)), want));
            };
            add("linear_average", WallModel::YuleNielsen, 1.);
            add("yule_nielsen_n3", WallModel::YuleNielsen, 3.);
            add("prusa_fdm", WallModel::PrusaFdm, 3.);
        }
        Json out = Json::object();
        for (auto &[name, groups] : errors)
            for (auto &[k, v] : groups) {
                std::sort(v.begin(), v.end());
                double sum = 0.;
                for (double e : v)
                    sum += e;
                const size_t h = v.size() / 2;
                out[name][std::to_string(k) + "_components"] = {{"count", v.size()}, {"mean", sum / double(v.size())},
                    {"median", v.size() % 2 ? v[h] : 0.5 * (v[h - 1] + v[h])}, {"max", v.back()}};
            }
        write_out(a, out);
        return 0;
    }
    if (a.command == "cost") {
        const FilamentSet set = load_set(a);
        write_out(a, cost_json(estimate_cost(int(a.num("changes", 0)), set.costs)));
        return 0;
    }
    throw std::runtime_error("unknown command " + a.command);
}

} // namespace

int main(int argc, char **argv)
{
    try {
        return run(parse(argc, argv));
    } catch (const std::exception &e) {
        std::cerr << "d5x_cmyk_cli: " << e.what() << std::endl;
        return 2;
    }
}
