// D5X: demo/benchmark CLI of the colour tools (AP4). License: AGPL-3.0.
// Runs reduction, island merging, tool change estimate and recipe search on the procedural test
// models and writes JSON files that tools/render_color_demo.py turns into the report images.
//
//   d5x_color_demo <out_dir> [--speck 0.03] [--layer 0.2]
#include "d5x/color/ColorJson.hpp"
#include "d5x/color/ColorPlan.hpp"
#include "d5x/color/ColorReduction.hpp"
#include "d5x/color/MixRecipe.hpp"
#include "d5x/color/testmodels/TestModels.hpp"

#include <nlohmann/json.hpp>

#include <chrono>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <set>
#include <string>

using namespace Slic3r::D5X::Color;
using json = nlohmann::ordered_json;

namespace {

double now_ms()
{
    using namespace std::chrono;
    return duration<double, std::milli>(steady_clock::now().time_since_epoch()).count();
}

json mesh_json(const LabeledMesh &m)
{
    json v = json::array(), f = json::array();
    for (const auto &p : m.vertices) v.push_back({ std::round(p[0] * 1000.f) / 1000.f, std::round(p[1] * 1000.f) / 1000.f, std::round(p[2] * 1000.f) / 1000.f });
    for (const auto &t : m.faces) f.push_back({ t[0], t[1], t[2] });
    return { { "vertices", v }, { "faces", f } };
}

json colors_json(const std::vector<Rgb8> &c)
{
    json a = json::array();
    for (const Rgb8 &x : c) a.push_back(to_hex(x));
    return a;
}

json stats_json(const ChangeStats &s)
{
    return { { "total_changes", s.total_changes }, { "time_s", s.time_s }, { "prime_g", s.prime_g },
             { "max_tools_in_layer", s.max_tools_in_layer }, { "layers_with_change", s.layers_with_change },
             { "changes_per_layer", s.changes_per_layer }, { "tools_per_layer", s.tools_per_layer } };
}

bool write(const std::string &path, const json &j)
{
    std::ofstream f(path, std::ios::binary);
    if (!f) return false;
    f << j.dump();
    return bool(f);
}

} // namespace

int main(int argc, char **argv)
{
    if (argc < 2) {
        std::fprintf(stderr, "usage: d5x_color_demo <out_dir> [--speck 0.03] [--layer 0.2]\n");
        return 2;
    }
    // Cross-check helper: "--lab-de <in> <out>": every input line "r1 g1 b1 r2 g2 b2" (sRGB 0..255) gives
    // "L1 a1 b1 L2 a2 b2 dE2000" (see tools/crosscheck_ciede2000.py).
    if (std::string(argv[1]) == "--lab-de" && argc >= 4) {
        std::ifstream in(argv[2]);
        std::ofstream o(argv[3], std::ios::binary);
        int r1, g1, b1, r2, g2, b2;
        while (in >> r1 >> g1 >> b1 >> r2 >> g2 >> b2) {
            const Rgb8 x{ std::uint8_t(r1), std::uint8_t(g1), std::uint8_t(b1) }, y{ std::uint8_t(r2), std::uint8_t(g2), std::uint8_t(b2) };
            const Lab lx = to_lab(x), ly = to_lab(y);
            char buf[256];
            std::snprintf(buf, sizeof(buf), "%.9f %.9f %.9f %.9f %.9f %.9f %.9f\n", lx.L, lx.a, lx.b, ly.L, ly.a, ly.b, ciede2000(lx, ly));
            o << buf;
        }
        return 0;
    }
    const std::string out = argv[1];
    double speck = 0.03, layer = 0.2;
    for (int i = 2; i + 1 < argc; i += 2) {
        const std::string a = argv[i];
        if (a == "--speck") speck = std::stod(argv[i + 1]);
        else if (a == "--layer") layer = std::stod(argv[i + 1]);
    }
    const std::vector<Rgb8>        tools      = TestModels::default_tool_palette();
    const std::vector<std::string> tool_names = TestModels::default_tool_names();

    // ------------------------------------------------------------------ minifigure: reduction + slider
    {
        const double t0 = now_ms();
        const auto m = TestModels::minifigure(speck, 1.f, 7);
        const MeshTopology topo = build_topology(m.mesh);
        const double t_topo = now_ms();

        std::vector<WeightedColor> src;
        const auto apl = area_per_label(topo, m.mesh.labels);
        for (size_t l = 0; l < m.label_colors.size(); ++l) src.push_back({ m.label_colors[l], l < apl.size() ? apl[l] : 0. });
        const ReductionResult red = map_to_palette(src, tools);
        const double t_red = now_ms();

        std::vector<Rgb8> colors = m.label_colors;
        const int base = int(colors.size());
        colors.insert(colors.end(), tools.begin(), tools.end());
        std::vector<int> rmap(m.label_colors.size(), -1);
        for (size_t l = 1; l < m.label_colors.size(); ++l) rmap[l] = base + red.assignment[l];

        PlanSettings ps;
        ps.layers.layer_height = ps.layers.first_layer_height = layer;
        ps.presence.base_label = -1; // OrcaSlicer default (mmu_segmented_region_max_width = 0)

        json j;
        j["model"] = m.name;
        j["mesh"] = mesh_json(m.mesh);
        j["labels"] = m.mesh.labels;
        j["label_colors"] = colors_json(m.label_colors);
        j["label_names"] = m.label_names;
        j["label_area_mm2"] = apl;
        j["tools"] = colors_json(tools);
        j["tool_names"] = tool_names;
        j["reduction"] = { { "assignment", red.assignment }, { "delta_e", red.delta_e },
                           { "weighted_mean_delta_e", red.weighted_mean_delta_e }, { "max_delta_e", red.max_delta_e } };
        j["combined_colors"] = colors_json(colors);
        j["tool_label_base"] = base;

        json variants = json::object();
        for (double f : { 100., 65., 35., 0. }) {
            ps.fidelity_percent = f;
            const double ta = now_ms();
            const PlanResult r = run_plan(m.mesh, topo, m.mesh.labels, colors, rmap, ps);
            const double tb = now_ms();
            json v;
            v["labels"] = r.labels;
            v["original"] = stats_json(r.original);
            v["reduced"] = stats_json(r.reduced);
            v["final"] = stats_json(r.final_stats);
            v["mean_delta_e"] = r.mean_delta_e;
            v["merge"] = { { "steps", r.merge.steps.size() }, { "merged_area", r.merge.merged_area },
                           { "islands_before", r.merge.islands_before }, { "islands_after", r.merge.islands_after },
                           { "rounds", r.merge.rounds }, { "mean_delta_e_changed", r.merge.mean_delta_e_changed } };
            v["runtime_ms"] = tb - ta;
            variants[std::to_string(int(f))] = v;
            std::printf("minifigure f=%3.0f: changes original %d, reduced %d, final %d (time +%.0f min, prime %.1f g), "
                        "islands %d -> %d, mean dE %.2f, %.0f ms\n",
                        f, r.original.total_changes, r.reduced.total_changes, r.final_stats.total_changes,
                        r.final_stats.time_s / 60., r.final_stats.prime_g, r.merge.islands_before, r.merge.islands_after,
                        r.mean_delta_e, tb - ta);
        }
        j["variants"] = variants;
        const double ts = now_ms();
        const auto sw = sweep_fidelity(m.mesh, topo, m.mesh.labels, colors, rmap, ps, 5.);
        const double te = now_ms();
        json sj = json::array();
        for (const SweepPoint &p : sw)
            sj.push_back({ { "fidelity", p.fidelity }, { "changes", p.changes }, { "time_s", p.time_s }, { "prime_g", p.prime_g },
                           { "mean_delta_e", p.mean_delta_e }, { "islands", p.islands }, { "merged_area", p.merged_area } });
        j["sweep"] = sj;
        j["timing_ms"] = { { "faces", m.mesh.face_count() }, { "topology", t_topo - t0 }, { "reduction", t_red - t_topo },
                           { "sweep_21_points", te - ts } };
        std::printf("minifigure: %zu faces, %zu labels, topology %.0f ms, sweep (21 points) %.0f ms\n", m.mesh.face_count(),
                    m.label_colors.size() - 1, t_topo - t0, te - ts);
        if (!write(out + "/minifigure.json", j)) { std::fprintf(stderr, "cannot write %s\n", (out + "/minifigure.json").c_str()); return 1; }
    }

    // ------------------------------------------------------------------ gradient vase: tools only vs tools + mixes
    {
        const auto m = TestModels::gradient_vase(40, 96, 0.5f);
        const MeshTopology topo = build_topology(m.mesh);
        const auto apl = area_per_label(topo, m.mesh.labels);
        std::vector<WeightedColor> src;
        for (size_t l = 0; l < m.label_colors.size(); ++l) src.push_back({ m.label_colors[l], l < apl.size() ? apl[l] : 0. });

        // a) 8 tools of the default palette.
        const ReductionResult red_tools = map_to_palette(src, tools);
        // b) 8 colours suggested from the model (which filaments should be loaded).
        std::vector<int> sug_asg;
        const auto suggested = suggest_palette(src, 8, &sug_asg);
        const ReductionResult red_sug = map_to_palette(src, suggested);
        // c) tools + mixed recipes: one recipe search per gradient colour, keep the distinct best recipes.
        FindOptions fo;
        fo.max_results = 1;
        fo.include_single = true;
        std::vector<MixRecipe> mixes;
        std::vector<Rgb8> cand = tools;
        std::set<std::string> seen;
        for (size_t l = 1; l < m.label_colors.size(); ++l) {
            const auto best = find_mix_recipes(m.label_colors[l], tools, fo);
            if (best.empty() || best[0].components.size() < 2) continue;
            std::string key = orca_components(best[0]) + "/" + orca_ratios(best[0]);
            if (!seen.insert(key).second) continue;
            MixRecipe r = best[0];
            r.id = "M" + std::to_string(mixes.size() + 1);
            mixes.push_back(r);
            cand.push_back(r.predicted);
        }
        const ReductionResult red_mix = map_to_palette(src, cand);

        // Tool changes for c): mixed labels alternate per layer.
        std::vector<Rgb8> colors = m.label_colors;
        const int base = int(colors.size());
        colors.insert(colors.end(), cand.begin(), cand.end());
        std::vector<int> rmap(m.label_colors.size(), -1), rmap_tools(m.label_colors.size(), -1);
        for (size_t l = 1; l < m.label_colors.size(); ++l) {
            rmap[l] = base + red_mix.assignment[l];
            rmap_tools[l] = base + red_tools.assignment[l];
        }
        PlanSettings ps;
        ps.layers.layer_height = ps.layers.first_layer_height = 0.1; // mixing needs thin layers (R1 s. 8)
        ps.presence.base_label = -1;
        for (size_t i = 0; i < mixes.size(); ++i) {
            MixedLabel ml;
            for (const auto &c : mixes[i].components) ml.components.push_back(base + c.tool);
            for (int t : layer_period(mixes[i].components)) ml.pattern.push_back(base + t);
            ps.mixed[base + int(tools.size() + i)] = ml;
        }
        const PlanResult plan_mix   = run_plan(m.mesh, topo, m.mesh.labels, colors, rmap, ps);
        const PlanResult plan_tools = run_plan(m.mesh, topo, m.mesh.labels, colors, rmap_tools, ps);

        json j;
        j["model"] = m.name;
        j["mesh"] = mesh_json(m.mesh);
        j["labels"] = m.mesh.labels;
        j["label_colors"] = colors_json(m.label_colors);
        j["tools"] = colors_json(tools);
        j["suggested"] = colors_json(suggested);
        j["candidates_with_mixes"] = colors_json(cand);
        j["reduction_tools"] = { { "assignment", red_tools.assignment }, { "delta_e", red_tools.delta_e },
                                 { "weighted_mean_delta_e", red_tools.weighted_mean_delta_e }, { "max_delta_e", red_tools.max_delta_e } };
        j["reduction_suggested"] = { { "assignment", red_sug.assignment }, { "delta_e", red_sug.delta_e },
                                     { "weighted_mean_delta_e", red_sug.weighted_mean_delta_e }, { "max_delta_e", red_sug.max_delta_e } };
        j["reduction_mixes"] = { { "assignment", red_mix.assignment }, { "delta_e", red_mix.delta_e },
                                 { "weighted_mean_delta_e", red_mix.weighted_mean_delta_e }, { "max_delta_e", red_mix.max_delta_e } };
        j["changes_tools"] = stats_json(plan_tools.final_stats);
        j["changes_mixes"] = stats_json(plan_mix.final_stats);
        MixRecipeDocument doc;
        doc.recipes = mixes;
        for (int t = 0; t < 8; ++t) doc.tools.push_back({ t, tools[size_t(t)], tool_names[size_t(t)], "PLA" });
        j["recipes"] = json::parse(mix_recipes_to_json(doc));
        std::printf("vase: %zu faces, %zu gradient colours; mean dE tools %.2f (max %.2f), suggested-8 %.2f (max %.2f), "
                    "tools+%zu mixes %.2f (max %.2f); changes @0.1mm tools %d, with mixes %d\n",
                    m.mesh.face_count(), m.label_colors.size() - 1, red_tools.weighted_mean_delta_e, red_tools.max_delta_e,
                    red_sug.weighted_mean_delta_e, red_sug.max_delta_e, mixes.size(), red_mix.weighted_mean_delta_e,
                    red_mix.max_delta_e, plan_tools.final_stats.total_changes, plan_mix.final_stats.total_changes);
        if (!write(out + "/gradient_vase.json", j)) return 1;
    }

    // ------------------------------------------------------------------ recipe examples (D2 mock-up: Hautton, Orange)
    {
        struct Want { const char *name; const char *hex; };
        const Want wants[] = { { "Hautton", "#F3D27E" }, { "Orange", "#E8731E" }, { "Rosa", "#E89AA8" },
                               { "Hellblau", "#7FA6D9" }, { "Olivgruen", "#6B7A2E" }, { "Hellgrau", "#C4C6C8" } };
        MixRecipeDocument doc;
        for (int t = 0; t < 8; ++t) doc.tools.push_back({ t, tools[size_t(t)], tool_names[size_t(t)], "PLA" });
        json alts = json::array();
        int id = 1;
        for (const Want &w : wants) {
            Rgb8 target;
            parse_hex(w.hex, target);
            FindOptions fo;
            fo.max_results = 4;
            fo.include_single = true;
            auto res = find_mix_recipes(target, tools, fo);
            json a = json::array();
            for (const MixRecipe &r : res)
                a.push_back({ { "recipe", describe_recipe(r) }, { "predicted", to_hex(r.predicted) }, { "delta_e", r.delta_e },
                              { "components", r.components.size() } });
            alts.push_back({ { "name", w.name }, { "target", w.hex }, { "candidates", a } });
            for (MixRecipe r : res)
                if (r.components.size() >= 2) {
                    r.id = "M" + std::to_string(id++);
                    r.name = w.name;
                    doc.recipes.push_back(r);
                    std::printf("recipe %-10s target %s -> %s predicted %s dE %.2f\n", w.name, w.hex, describe_recipe(r).c_str(),
                                to_hex(r.predicted).c_str(), r.delta_e);
                    break;
                }
        }
        json j;
        j["alternatives"] = alts;
        j["document"] = json::parse(mix_recipes_to_json(doc));
        if (!write(out + "/recipes.json", j)) return 1;
        std::ofstream(out + "/mix_recipes_example.json", std::ios::binary) << mix_recipes_to_json(doc) << "\n";

        // Tool map (G9) of the D2 mock-up: 8 PLA tools, the minifigure uses all of them, mixes M1/M2.
        ToolMap map;
        map.printer_model  = "D5X-TC";
        map.printer_preset = "D5X-TC 0.4 nozzle";
        for (int t = 0; t < 8; ++t) {
            ToolMapEntry e;
            e.tool               = t;
            e.filament_preset    = "Generic PLA @D5X-TC";
            e.filament_type      = "PLA";
            e.vendor             = "Generic";
            e.color              = tools[size_t(t)];
            e.nozzle_temperature = 220;
            e.used_in_job        = true;
            map.tools.push_back(e);
        }
        for (size_t i = 0; i < doc.recipes.size() && i < 2; ++i) map.mixes.push_back(doc.recipes[i]);
        std::ofstream(out + "/tool_map_example.json", std::ios::binary) << tool_map_to_json(map) << "\n";
        std::ofstream(out + "/tool_map_gcode_comment.txt", std::ios::binary) << tool_map_gcode_comment(map) << "\n";
    }
    std::printf("written to %s\n", out.c_str());
    return 0;
}
