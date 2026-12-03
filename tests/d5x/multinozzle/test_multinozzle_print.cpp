// D5XSlicer (D5X-TC) - AP11 integration tests: slicing with different nozzles in one print.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Test models: a sign with raised lettering (lettering with the 0.2 mm tool T7) and a cube with
// coarse infill (infill with the 1.0 mm tool T6). Everything is sliced by Orca's own pipeline in
// this process (Print::process, GCode export, GCodeProcessor time estimate).
#include <catch2/catch_test_macros.hpp>
#include <catch2/matchers/catch_matchers_floating_point.hpp>

#include <algorithm>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <set>
#include <sstream>

#include <boost/filesystem.hpp>

#include "mn_test_models.hpp"

#include "d5x/multinozzle/GCodeTrace.hpp"
#include "d5x/multinozzle/MultiNozzle.hpp"
#include "d5x/multinozzle/OrcaAdapter.hpp"
#include "d5x/multinozzle/ToolSequence.hpp"
#include "libslic3r/Layer.hpp"
#include "libslic3r/Slicing.hpp"

using namespace Slic3r;
using namespace Slic3r::D5X::MultiNozzle;
using namespace d5xtest;
using Catch::Matchers::WithinAbs;

namespace {

GCodeTrace trace_of(const std::string &gcode)
{
    std::istringstream in(gcode);
    return parse_gcode(in);
}

HeightRuleParams tip_radii(const DynamicPrintConfig &config)
{
    HeightRuleParams p;
    const auto      *nd = config.option<ConfigOptionFloats>("nozzle_diameter");
    for (size_t i = 0; i < nd->values.size(); ++i)
        p.tip_radius_mm[int(i)] = assumed_tip_radius(nd->values[i]);
    return p;
}

Slic3r::D5X::MultiNozzle::LayerTools as_sets(const Slic3r::D5X::MultiNozzle::LayerTools &printed)
{
    Slic3r::D5X::MultiNozzle::LayerTools sets(printed);
    for (auto &s : sets) {
        std::sort(s.begin(), s.end());
        s.erase(std::unique(s.begin(), s.end()), s.end());
    }
    return sets;
}

bool is_sparse(const Extrusion &e) { return e.role == "Sparse infill"; }

// Per extrusion role: printing time in s (normal mode) from the processor result.
std::map<std::string, double> time_per_role(const GCodeProcessorResult &result)
{
    std::map<std::string, double> out;
    for (const auto &m : result.moves)
        if (m.type == EMoveType::Extrude)
            out[ExtrusionEntity::role_to_string(m.extrusion_role)] += m.time[0];
    return out;
}

struct Row
{
    std::string name;
    double      time_s = 0., weight_g = 0., sparse_time_s = 0., change_time_s = 0.;
    std::size_t changes = 0, minimal_changes = 0, layers_with_infill_tool = 0;
    double      purge_g = 0.;
};

Row measure(const std::string &name, Model model, const DynamicPrintConfig &config, unsigned int infill_tool)
{
    Print       print;
    SliceOutput out;
    slice(model, config, print, out);
    const GCodeTrace t = trace_of(out.gcode);
    if (const std::string dir = report_dir(); !dir.empty()) {
        // keep the G-code for the figures and the twin check (docs/d5x/MEHRDUESEN.md)
        boost::filesystem::create_directories(dir);
        std::ofstream(dir + "/" + name + ".gcode", std::ios::binary) << out.gcode;
    }
    Row              r;
    r.name          = name;
    r.time_s        = print_time_s(out.result);
    r.weight_g      = filament_weight_g(out.result, config);
    r.sparse_time_s = time_per_role(out.result)["Sparse infill"];
    r.change_time_s = out.result.print_statistics.total_tool_change_time;
    r.changes       = t.tool_changes;
    r.minimal_changes = minimal_tool_changes(as_sets(t.layer_tools));
    r.purge_g       = estimate_changes(t.tool_changes).purge_g;
    for (const auto &lt : t.layer_tools)
        if (std::find(lt.begin(), lt.end(), infill_tool) != lt.end())
            ++r.layers_with_infill_tool;
    return r;
}

void write_report(const std::string &file, const std::vector<Row> &rows)
{
    std::ostringstream csv;
    csv << "case;time_s;weight_g;sparse_infill_time_s;tool_changes;minimal_tool_changes;tool_change_time_s;"
           "purge_g_assumed;layers_with_infill_tool\n";
    for (const Row &r : rows)
        csv << r.name << ';' << std::fixed << std::setprecision(1) << r.time_s << ';' << std::setprecision(3) << r.weight_g << ';'
            << std::setprecision(1) << r.sparse_time_s << ';' << r.changes << ';' << r.minimal_changes << ';' << r.change_time_s << ';'
            << std::setprecision(3) << r.purge_g << ';' << r.layers_with_infill_tool << '\n';
    std::cout << csv.str();
    const std::string dir = report_dir();
    if (!dir.empty()) {
        boost::filesystem::create_directories(dir);
        std::ofstream(dir + "/" + file) << csv.str();
    }
}

} // namespace

TEST_CASE("Mixed nozzles: line width of every feature comes from the nozzle of its tool", "[d5x][multinozzle][print]")
{
    Model       model = sign_model();
    Print       print;
    SliceOutput out;
    DynamicPrintConfig config = mixed_config(0.12);
    // Arachne varies the wall width next to the lettering (0.32..0.43 mm), the classic walls do not.
    config.set_deserialize_strict({{"wall_generator", "classic"}});
    slice(model, config, print, out);
    const GCodeTrace t = trace_of(out.gcode);

    std::map<int, std::set<std::string>> roles_per_tool;
    std::size_t                          sparse = 0;
    for (const Extrusion &e : t.extrusions) {
        roles_per_tool[e.tool].insert(e.role);
        if (e.layer == 0)
            continue; // first layer: initial_layer_line_width (120 %) for every feature
        if (is_sparse(e)) {
            ++sparse;
            CHECK(e.tool == int(kInfillTool));
            CHECK_THAT(e.width, WithinAbs(1.1, 0.06)); // 110 % of the 1.0 mm nozzle
        }
        if (e.role == "Outer wall") {
            if (e.tool == 0)
                CHECK_THAT(e.width, WithinAbs(0.4, 0.03)); // 100 % of 0.4 mm
            else {
                CHECK(e.tool == int(kFineTool));
                CHECK_THAT(e.width, WithinAbs(0.2, 0.03)); // 100 % of 0.2 mm (lettering)
            }
        }
        if (e.role == "Inner wall" && e.tool == int(kFineTool))
            CHECK_THAT(e.width, WithinAbs(0.22, 0.03)); // 110 % of 0.2 mm
    }
    CHECK(sparse > 0);
    CHECK(roles_per_tool.count(0) == 1);
    CHECK(roles_per_tool.count(int(kFineTool)) == 1);   // lettering printed with T7
    CHECK(roles_per_tool.count(int(kInfillTool)) == 1); // infill printed with T6
    CHECK(roles_per_tool[int(kInfillTool)] == std::set<std::string>{"Sparse infill"});
    // the 0.12 mm layers fit every nozzle: no D5X warning
    for (const auto &w : out.warnings)
        CHECK(w.string.find("nozzle)") == std::string::npos);
}

TEST_CASE("Mixed nozzles: coarse infill is combined over 0.6 mm and printed in the top layer of its group", "[d5x][multinozzle][print]")
{
    for (double lh : {0.2, 0.12}) {
        CAPTURE(lh);
        Model                    model  = cube_model(30.);
        const DynamicPrintConfig config = mixed_config(lh);
        Print                    print;
        SliceOutput              out;
        slice(model, config, print, out);
        const GCodeTrace t = trace_of(out.gcode);

        // the region's combination limit: D5X 0.6 mm (60 % of T6); Orca's rule would give 60 % of 0.4 = 0.24 mm
        const PrintRegion &region = print.objects().front()->all_regions().front();
        const auto         use    = region_use_from_config(region.config(), kTools, false);
        const auto         noz    = nozzles_from_config(print.config());
        const auto         set    = combination_setting_from_config(region.config());
        CHECK_THAT(region_combination_limit(use, noz, set), WithinAbs(0.6, 1e-9));
        CHECK_THAT(orca_combination_limit(use, noz, set), WithinAbs(0.24, 1e-9));

        const std::size_t group = std::size_t(std::floor(0.6 / lh + 1e-6)); // 3 resp. 5 layers
        std::set<int>     sparse_layers_t6, combined_layers;
        for (const Extrusion &e : t.extrusions) {
            if (!is_sparse(e))
                continue;
            REQUIRE(e.tool == int(kInfillTool));
            sparse_layers_t6.insert(e.layer);
            CHECK(e.height <= 0.6 + 1e-3);
            if (e.height > lh + 1e-3) {
                combined_layers.insert(e.layer);
                CHECK_THAT(e.height, WithinAbs(lh * group, 1e-3));
                // printed at the top of its group = at the layer's own height
                CHECK_THAT(e.z, WithinAbs(t.layer_z[e.layer], 1e-3));
            }
        }
        REQUIRE_FALSE(combined_layers.empty());
        // infill layers of the object: everything between the bottom and top shells
        const std::size_t object_layers = print.objects().front()->layers().size();
        const std::size_t infill_layers = object_layers - 3 - 4;
        INFO("layers " << object_layers << ", with T6 " << sparse_layers_t6.size() << ", combined " << combined_layers.size());
        // up to group - 1 layers next to each shell do not fill a whole group
        CHECK(sparse_layers_t6.size() <= infill_layers / group + 2 * (group - 1));
        CHECK(combined_layers.size() >= infill_layers / group - 2);
        // height rule on the real G-code
        CHECK(check_height_rule(t.extrusions, tip_radii(config)).empty());
    }
}

TEST_CASE("Mixed nozzles: the coarse infill tool does not limit the per layer height", "[d5x][multinozzle][print]")
{
    // T6: min layer height 0.2 mm. Orca would raise the object's minimum layer height to
    // min(0.2, layer height) = 0.12 mm; D5X keeps the 0.08 mm of the wall tool (T0) and the
    // 0.15 mm maximum of the lettering tool (T7).
    Model                    model  = sign_model();
    const DynamicPrintConfig config = mixed_config(0.12);
    Print                    print;
    print.apply(model, config);
    const SlicingParameters &sp = print.objects().front()->slicing_parameters();
    CHECK_THAT(sp.min_layer_height, WithinAbs(0.08, 1e-9));
    CHECK_THAT(sp.max_layer_height, WithinAbs(0.15, 1e-9));
    const std::vector<unsigned int> tools = layer_height_tools_of_object(*print.objects().front());
    CHECK(std::find(tools.begin(), tools.end(), kInfillTool) == tools.end());
    CHECK(std::find(tools.begin(), tools.end(), kFineTool) != tools.end());

    // the static variant used by the layer height editor gives the same limits
    DynamicPrintConfig full = DynamicPrintConfig::full_print_config();
    full.apply(config);
    const SlicingParameters sp2 = PrintObject::slicing_parameters(full, *model.objects.front(), 0.f, Vec3d(1., 1., 1.), {});
    CHECK_THAT(sp2.min_layer_height, WithinAbs(0.08, 1e-9));
}

TEST_CASE("Mixed nozzles: Print::validate warns when the 0.2 mm nozzle prints 0.2 mm layers", "[d5x][multinozzle][print]")
{
    Model                                model = sign_model();
    Print                                print;
    std::vector<StringObjectException>   warnings;
    print.apply(model, mixed_config(0.2));
    const StringObjectException err = print.validate(&warnings);
    bool found = false;
    for (const auto &w : warnings)
        found |= w.string.find("T7 (0.20 mm nozzle)") != std::string::npos && w.string.find("maximum layer height") != std::string::npos;
    CHECK(found);
    // Orca itself rejects the 0.19 mm top surface lines of the 0.2 mm nozzle at 0.2 mm layers
    CHECK_FALSE(err.string.empty());
}

TEST_CASE("Mixed nozzles: height rule and tool changes on the sliced sign", "[d5x][multinozzle][print]")
{
    Model                    model  = sign_model();
    const DynamicPrintConfig config = mixed_config(0.12);
    Print                    print;
    SliceOutput              out;
    slice(model, config, print, out);
    const GCodeTrace t = trace_of(out.gcode);
    CHECK(check_height_rule(t.extrusions, tip_radii(config)).empty());
    const std::size_t minimal = minimal_tool_changes(as_sets(t.layer_tools));
    INFO("tool changes " << t.tool_changes << ", minimum " << minimal);
    CHECK(t.tool_changes == minimal);
    CHECK_THAT(double(out.result.print_statistics.total_tool_change_time), WithinAbs(14. * double(t.tool_changes), 0.5));
}

TEST_CASE("Mixed nozzles: comparison with a single 0.4 mm nozzle (time, material, tool changes)", "[d5x][multinozzle][compare]")
{
    std::vector<Row> rows;
    rows.push_back(measure("cube40_single_0.4_0.20mm", cube_model(40.), single_config(0.2, false), kInfillTool));
    rows.push_back(measure("cube40_single_0.4_0.20mm_orca_combination", cube_model(40.), single_config(0.2, true), kInfillTool));
    rows.push_back(measure("cube40_mixed_T6_1.0_0.20mm", cube_model(40.), mixed_config(0.2), kInfillTool));
    rows.push_back(measure("cube40_mixed_T6_1.0_0.12mm", cube_model(40.), mixed_config(0.12), kInfillTool));
    rows.push_back(measure("cube40_single_0.4_0.12mm", cube_model(40.), single_config(0.12, false), kInfillTool));
    rows.push_back(measure("sign_single_0.4_0.12mm", sign_model(), single_config(0.12, false), kInfillTool));
    rows.push_back(measure("sign_mixed_T6_T7_0.12mm", sign_model(), mixed_config(0.12), kInfillTool));
    write_report("compare_single_vs_mixed.csv", rows);

    // same parts: the material differs only through the infill geometry (wider lines)
    CHECK(std::abs(rows[2].weight_g - rows[0].weight_g) < 0.15 * rows[0].weight_g);
    // the single nozzle needs no tool change, the mixed print two per group of combined layers
    CHECK(rows[0].changes == 0);
    CHECK(rows[2].changes > 0);
    CHECK(rows[2].changes == rows[2].minimal_changes);
    // 200 layers of 0.2 mm, about 193 with infill: T6 only on every third one (plus a few residual layers)
    CHECK(rows[2].layers_with_infill_tool <= 193 / 3 + 4);
    // Orca's estimate charges the profile's 14 s per tool change
    CHECK_THAT(rows[2].change_time_s, WithinAbs(14. * double(rows[2].changes), 0.5));
}
