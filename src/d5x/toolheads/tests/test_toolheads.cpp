// D5XSlicer (DTC) - tests of the toolheads tab core (detail detection, proposals, spools, swap).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include <catch2/catch_all.hpp>

#include "d5x/toolheads/DetailAnalysis.hpp"
#include "d5x/toolheads/ErrorFix.hpp"
#include "d5x/toolheads/ImportFit.hpp"
#include "d5x/toolheads/NozzleFit.hpp"
#include "d5x/toolheads/Proposals.hpp"
#include "d5x/toolheads/Relief.hpp"
#include "d5x/toolheads/Segmentation.hpp"
#include "d5x/toolheads/SpoolCheck.hpp"
#include "d5x/toolheads/SpoolStore.hpp"
#include "d5x/toolheads/ToolSwap.hpp"

#include "libslic3r/Model.hpp"
#include "libslic3r/PrintConfig.hpp"
#include "libslic3r/TriangleMesh.hpp"
#include "libslic3r/TriangleSelector.hpp"

#include <algorithm>
#include <string>
#include <vector>

using namespace Slic3r;
using namespace Slic3r::D5X::Toolheads;
using Catch::Approx;

namespace {

indexed_triangle_set box(double x, double y, double z, double lift = 0.)
{
    indexed_triangle_set its = its_make_cube(x, y, z);
    for (auto &v : its.vertices)
        v.z() += float(lift);
    return its;
}

std::vector<ToolInfo> three_tools()
{
    return {{1, 0.4, "PLA", "#FFFFFF", false}, {2, 0.2, "PLA", "#FFFFFF", false}, {3, 1.0, "PLA", "#FFFFFF", false}};
}

const Proposal *find(const std::vector<Proposal> &list, ProposalKind kind)
{
    for (const Proposal &p : list)
        if (p.kind == kind)
            return &p;
    return nullptr;
}

PartInfo part_of(const indexed_triangle_set &its, int tool = 1)
{
    PartInfo p;
    p.object_id = 7;
    p.volume_id = 8;
    p.tool      = tool;
    p.stats     = analyse_part(its, 0.);
    return p;
}

std::string value_of(const Proposal &p, const std::string &key)
{
    for (const auto &[k, v] : p.process)
        if (k == key)
            return v;
    return {};
}

} // namespace

TEST_CASE("analysis of a cube", "[toolheads]")
{
    const PartStats s = analyse_part(box(20., 20., 20.), 0.);
    REQUIRE(s.valid());
    CHECK(s.volume_mm3 == Approx(8000.).epsilon(0.001));
    CHECK(s.wall_area_mm2 == Approx(1600.).epsilon(0.001));
    CHECK(s.overhang_area_mm2 == Approx(0.).margin(1e-6)); // the bottom lies on the bed
    CHECK(s.percentile(0.01) == Approx(20.).margin(0.01));
    CHECK(s.percentile(0.99) == Approx(20.).margin(0.01));
    CHECK(s.fraction_below(1.) == Approx(0.));
}

TEST_CASE("analysis of a thin wall and of a floating plate", "[toolheads]")
{
    const PartStats thin = analyse_part(box(0.5, 40., 20.), 0.);
    REQUIRE(thin.valid());
    CHECK(thin.percentile(0.5) == Approx(0.5).margin(0.01));
    CHECK(thin.fraction_below(0.6) > 0.95);

    const PartStats lifted = analyse_part(box(30., 20., 2., 10.), 0.);
    CHECK(lifted.overhang_area_mm2 == Approx(600.).epsilon(0.001));

    CHECK_FALSE(analyse_part(indexed_triangle_set(), 0.).valid());
}

TEST_CASE("thin part goes to the fine nozzle", "[toolheads]")
{
    const auto proposals = recommend(three_tools(), {part_of(box(0.5, 40., 20.))}, ProcessInfo());
    const Proposal *p = find(proposals, ProposalKind::FinePart);
    REQUIRE(p != nullptr);
    CHECK(p->tool == 2);
    CHECK(p->part_key == "extruder");
    CHECK(p->object_id == 7);
    CHECK(value_of(*p, "layer_height") == "0.12"); // 0.2 mm layers are too high for 0.2 mm
    CHECK_FALSE(p->different_filament);
}

TEST_CASE("thin part without a finer nozzle", "[toolheads]")
{
    const std::vector<ToolInfo> tools = {{1, 0.4, "PLA", "#FFFFFF", false}};
    const auto proposals = recommend(tools, {part_of(box(0.25, 40., 20.))}, ProcessInfo());
    const Proposal *p = find(proposals, ProposalKind::NoFineNozzle);
    REQUIRE(p != nullptr);
    CHECK_FALSE(p->applicable());
    CHECK(p->numbers.at("wanted") < 0.4);
}

TEST_CASE("large block gets coarse infill, small cube nothing", "[toolheads]")
{
    CHECK(recommend(three_tools(), {part_of(box(20., 20., 20.))}, ProcessInfo()).empty());

    const auto proposals = recommend(three_tools(), {part_of(box(150., 150., 40.))}, ProcessInfo());
    const Proposal *p = find(proposals, ProposalKind::CoarseInfill);
    REQUIRE(p != nullptr);
    CHECK(p->tool == 3);
    CHECK(value_of(*p, "sparse_infill_filament_id") == "3");
    CHECK(value_of(*p, "infill_combination") == "1");
}

TEST_CASE("overhang asks for support and a release interface", "[toolheads]")
{
    const std::vector<ToolInfo> tools = {{1, 0.4, "PLA", "#FFFFFF", false}, {2, 0.4, "PETG", "#000000", false}};
    const auto proposals = recommend(tools, {part_of(box(30., 20., 2., 10.))}, ProcessInfo());
    REQUIRE(find(proposals, ProposalKind::EnableSupport) != nullptr);
    const Proposal *p = find(proposals, ProposalKind::SupportInterface);
    REQUIRE(p != nullptr);
    CHECK(p->tool == 2);
    CHECK(value_of(*p, "support_interface_filament") == "2");
    CHECK(value_of(*p, "support_top_z_distance") == "0");
    CHECK(value_of(*p, "enable_support") == "1");
}

TEST_CASE("spool bookkeeping", "[toolheads]")
{
    SpoolStore store;
    CHECK_FALSE(store.spool(0).known());
    store.set(0, 500., 1000.);
    store.set(1, 10., 750.);
    CHECK(store.book({{0, 120.}, {1, 30.}, {5, 4.}}, "plate 1"));
    CHECK(store.spool(0).remaining_g == Approx(380.));
    CHECK(store.spool(1).remaining_g == Approx(0.));
    CHECK_FALSE(store.spool(5).known());

    SpoolStore copy;
    REQUIRE(copy.from_json(store.to_json()));
    CHECK(copy.spool(0).remaining_g == Approx(380.));
    CHECK(copy.spool(1).capacity_g == Approx(750.));
    REQUIRE(copy.history().size() == 1);

    copy.swap_tools(0, 4);
    CHECK(copy.spool(4).remaining_g == Approx(380.));
    CHECK_FALSE(copy.spool(0).known());
    REQUIRE(copy.undo_last());
    CHECK(copy.spool(4).remaining_g == Approx(500.));
    CHECK(copy.spool(1).remaining_g == Approx(10.));
    CHECK_FALSE(copy.undo_last());

    CHECK_FALSE(copy.from_json("not json"));
    CHECK_FALSE(copy.from_json("{\"version\":2}"));
    CHECK(copy.spool(4).remaining_g == Approx(500.));
}

TEST_CASE("is there enough on every spool", "[toolheads]")
{
    SpoolStore store;
    store.set(0, 500., 1000.);
    store.set(1, 52., 1000.);
    store.set(2, 10., 1000.);
    const std::map<int, double> need{{0, 120.}, {1, 50.}, {2, 30.}, {3, 4.}, {4, 0.}};

    SpoolMap spools = spools_from_store(store, need);
    auto     v      = check_spools(need, spools);
    REQUIRE(v.size() == 4); // T4 is not used
    CHECK(v[0].state == SpoolVerdict::State::enough);
    CHECK(v[1].state == SpoolVerdict::State::tight);
    CHECK(v[2].state == SpoolVerdict::State::too_little);
    CHECK(v[3].state == SpoolVerdict::State::unknown);
    CHECK(spools_need_warning(v));
    CHECK_FALSE(spools_need_warning(check_spools({{3, 4.}}, spools)));

    // another filament management writes a file, Spoolman has the last word
    merge_spool_file(spools, R"({"tools": {"2": {"remaining_g": 800}, "3": {"remaining_g": -1}, "x": {"remaining_g": 5}}})");
    merge_spool_file(spools, "not json");
    v = check_spools(need, spools);
    CHECK(v[2].state == SpoolVerdict::State::enough);
    CHECK(v[2].source == "file");
    CHECK(v[3].state == SpoolVerdict::State::unknown);

    const auto ids = parse_tool_spool_ids(
        R"({"result": {"status": {"gcode_macro T0": {"spool_id": 7}, "gcode_macro T1": {"spool_id": null}, "gcode_macro T2": {}, "toolhead": {}}}})");
    REQUIRE(ids.size() == 1);
    CHECK(ids.at(0) == 7);
    CHECK(parse_tool_spool_ids("[]").empty());
    CHECK(parse_spoolman_remaining(R"({"result": {"id": 7, "remaining_weight": 311.5}})") == Approx(311.5));
    CHECK(parse_spoolman_remaining(R"({"result": {"response": {"remaining_weight": 12}, "error": null}})") == Approx(12.));
    CHECK(parse_spoolman_remaining(R"({"result": {"response": null, "error": {"status_code": 404}}})") < 0.);
    CHECK(parse_spoolman_remaining("") < 0.);

    const auto used = parse_used_grams("G1 X0\n; filament used [g] = 12.50, 0.00, 3.25\n; total filament used [g] = 15.75\n");
    REQUIRE(used.size() == 2);
    CHECK(used.at(0) == Approx(12.5));
    CHECK(used.at(2) == Approx(3.25));
    CHECK(parse_used_grams("G1 X0\n").empty());
}

TEST_CASE("remaining filament from the spool rotation", "[toolheads]")
{
    // radius 75 mm on a 100 / 200 mm spool: (75^2 - 50^2) / (100^2 - 50^2) = 5/12
    const double pi = 3.14159265358979323846;
    const auto   e  = estimate_from_rotation(75. * 2. * pi, 360., 100., 200., 1200.);
    REQUIRE(e.valid);
    CHECK(e.radius_mm == Approx(75.));
    CHECK(e.remaining_g == Approx(500.));
    CHECK(e.uncertainty_g > 0.);
    CHECK_FALSE(estimate_from_rotation(100., 0., 100., 200., 1000.).valid);
    CHECK_FALSE(estimate_from_rotation(100., 90., 200., 100., 1000.).valid);
}

TEST_CASE("swapping two tools keeps the model assignments", "[toolheads]")
{
    Model        model;
    ModelObject *object = model.add_object();
    ModelVolume *volume = object->add_volume(TriangleMesh(its_make_cube(10., 10., 10.)));
    object->config.set("extruder", 1);
    object->config.set("outer_wall_filament_id", 3);
    volume->config.set("extruder", 3);
    {
        TriangleSelector selector(volume->mesh());
        selector.set_facet(0, EnforcerBlockerType::Extruder3);
        volume->mmu_segmentation_facets.set(selector);
    }

    const auto changed = swap_model_filaments(model, 1, 3);
    CHECK(changed == std::vector<size_t>{0});
    CHECK(object->config.option("extruder")->getInt() == 3);
    CHECK(object->config.option("outer_wall_filament_id")->getInt() == 1);
    CHECK(volume->config.option("extruder")->getInt() == 1);
    CHECK_FALSE(volume->mmu_segmentation_facets.get_facets(*volume, EnforcerBlockerType::Extruder1).indices.empty());
    CHECK(volume->mmu_segmentation_facets.get_facets(*volume, EnforcerBlockerType::Extruder3).indices.empty());
}

TEST_CASE("swapping project filament data", "[toolheads]")
{
    DynamicPrintConfig project;
    project.set_key_value("filament_colour", new ConfigOptionStrings({"#111111", "#222222", "#333333"}));
    project.set_key_value("flush_volumes_matrix", new ConfigOptionFloats({0, 12, 13, 21, 0, 23, 31, 32, 0}));
    swap_project_filaments(project, 3, 1, 3);
    CHECK(project.option<ConfigOptionStrings>("filament_colour")->values == std::vector<std::string>{"#333333", "#222222", "#111111"});
    CHECK(project.option<ConfigOptionFloats>("flush_volumes_matrix")->values ==
          std::vector<double>{0, 32, 31, 23, 0, 21, 13, 12, 0});
    CHECK(swapped(1, 1, 3) == 3);
    CHECK(swapped(2, 1, 3) == 2);
}

TEST_CASE("relief detection finds embossed text and a logo on a plinth", "[d5x][toolheads][relief]")
{
    indexed_triangle_set plate = box(60., 40., 5.);
    auto add = [&](double x, double y, double w, double d, double h) {
        indexed_triangle_set b = box(w, d, h, 5.);
        for (auto &v : b.vertices) { v.x() += float(x); v.y() += float(y); }
        its_merge(plate, b);
    };
    for (int i = 0; i < 4; ++i)   // four letters, 2 mm strokes
        add(5. + 5. * i, 8., 2., 6., 1.);
    add(36., 12., 15., 15., 1.);   // a logo
    const auto found = find_reliefs(plate);
    REQUIRE(found.size() == 2);
    int text = 0, logo = 0;
    for (const auto &f : found) {
        CHECK(!f.engraved);
        CHECK(f.height == Approx(1.).margin(0.05));
        (f.kind == ReliefKind::Text ? text : logo)++;
        if (f.kind == ReliefKind::Text) { CHECK(f.patches == 4); CHECK(f.detail_mm == Approx(2.).margin(0.05)); }
    }
    CHECK(text == 1);
    CHECK(logo == 1);
    CHECK(find_reliefs(box(30., 30., 5.)).empty());
}

TEST_CASE("purpose detection: faces of a cube, a pin and a bore", "[d5x][toolheads][segmentation]")
{
    // cube: only flat faces
    const Segmentation cube = segment(box(20., 20., 20.));
    REQUIRE(cube.purpose.size() == 12);
    for (Purpose p : cube.purpose)
        CHECK(p == Purpose::Flat);
    CHECK(cube.holes.empty());

    // pin, r = 8 mm, 64 sides: the mantle is a curved surface of revolution, the caps are flat
    const indexed_triangle_set pin  = its_make_cylinder(8., 15., 2. * PI / 64.);
    const Segmentation         spin = segment(pin);
    CHECK(spin.area[int(Purpose::Curved)] == Approx(2. * PI * 8. * 15.).epsilon(0.02));
    CHECK(spin.area[int(Purpose::Flat)] == Approx(2. * PI * 64.).epsilon(0.02));
    CHECK(spin.holes.empty());

    // the same turned inside out is the wall of a bore of 16 mm (its two caps are the bottoms)
    indexed_triangle_set bore = pin;
    for (auto &t : bore.indices)
        std::swap(t[1], t[2]);
    const Segmentation sbore = segment(bore);
    REQUIRE(sbore.holes.size() == 1);
    CHECK(sbore.holes.front().diameter == Approx(16.).epsilon(0.01));
    CHECK(sbore.area[int(Purpose::Hole)] == Approx(2. * PI * 8. * 15. + 2. * PI * 64.).epsilon(0.02)); // wall and both bottoms
    CHECK(std::string(purpose_name(Purpose::Hole)) == "Loch");
}

TEST_CASE("layer height and nozzle: the DTC (5X) Mixed nozzles limits", "[d5x][toolheads][nozzlefit]")
{
    // nozzle_diameter, min_layer_height, max_layer_height of "DTC (5X) Mixed nozzles"
    const auto slots = limits_of({0.25, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 1.0}, {0.05, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.2},
                                 {0.19, 0.375, 0.375, 0.375, 0.375, 0.375, 0.375, 0.75});
    REQUIRE(slots.size() == 8);
    CHECK_FALSE(layer_fits(slots[0], 0.25)); // the reported case: 0.25 mm layers on the 0.25 mm head
    CHECK(layer_fits(slots[0], 0.12));
    CHECK(layer_fits(slots[1], 0.25));
    CHECK_FALSE(layer_fits(slots[1], 0.08));
    CHECK(layer_fits(slots[7], 0.5));
    CHECK_FALSE(layer_fits(slots[7], 0.12));
    CHECK(first_filament_for(slots, 0.25, 2) == 2);
    CHECK(first_filament_for(slots, 0.12, 2) == 2);
    CHECK(first_filament_for(slots, 0.08, 2) == 1);
    CHECK(first_filament_for(slots, 0.5, 2) == 8);
    CHECK(first_filament_for(slots, 0.9, 2) == 0);
    CHECK(layer_fits(NozzleLimits{0.4, 0., 0.}, 0.3)); // no limits given: 75 % of the diameter
    CHECK_FALSE(layer_fits(NozzleLimits{0.4, 0., 0.}, 0.32));
    CHECK(nozzle_key(0.25) == "d5x_process_nozzle_0.25");
    CHECK(nozzle_key(0.5) == "d5x_process_nozzle_0.5");
    CHECK(nozzle_key(1.0) == "d5x_process_nozzle_1");
    CHECK(default_process_for(0.25) == "0.12mm Standard 0.25 nozzle @DTC (5X)");
    CHECK(default_process_for(0.5) == "0.25mm Standard 0.5 nozzle @DTC (5X)");
    CHECK(default_process_for(1.0) == "0.50mm Standard 1.0 nozzle @DTC (5X)");
}

// ---- fix button of slicing errors (ErrorFix.hpp, Tom issue 17)

TEST_CASE("fix values pass the checks of Print::validate", "[toolheads][errors]")
{
    for (double nozzle : {0.25, 0.4, 0.5, 0.6, 0.8, 1.0})
        for (double layer = 0.04; layer <= nozzle + 1e-9; layer += 0.02) {
            const double w = fixed_line_width(nozzle, layer);
            CAPTURE(nozzle, layer, w);
            CHECK(w > layer);                                       // "Line width too small"
            CHECK(w <= LINE_WIDTH_MAX_FACTOR * nozzle + 1e-9);      // "Line width too large"
            CHECK(w >= nozzle - 1e-9);                              // never thinner than the nozzle
        }
    CHECK(fixed_line_width(0.5, 0.25) == Approx(0.5));   // Tom's case: 0.5 mm part at 0.25 mm layers
    CHECK(fixed_line_width(0.25, 0.25) == Approx(0.32)); // 0.25 mm nozzle at its full height
    for (double nozzle : {0.25, 0.5, 1.0}) {
        CHECK(fixed_layer_height(nozzle) <= nozzle);
        CHECK(fixed_first_layer_height(nozzle) <= nozzle);
    }
    CHECK(fixed_layer_height(0.25) == Approx(0.12));
    CHECK(fixed_first_layer_height(0.25) == Approx(0.19)); // A11: at most 0.19 mm on the 0.25 nozzle
    CHECK(fixed_first_layer_height(0.5) == Approx(0.38));
}

// ---- import of a project made for another printer (ImportFit.hpp, Tom issue 43, 2026-12-21)
TEST_CASE("import fit: what fits the round plate is left to arrange, what cannot fit gets a scale", "[toolheads]")
{
    const double R = 220., H = 300.;                                   // DTC (5X): plate 440 mm, assumption for the test
    auto square = [](double a) { return std::vector<std::array<double, 2>>{{0., 0.}, {a, 0.}, {a, a}, {0., a}}; };
    // a 256 mm Bambu plate full of parts: one 250 x 250 part has a diagonal of 353.6 mm, fits on 436 mm
    ImportFit f = import_fit(square(250.), 50., R, H);
    CHECK(f.fits);
    CHECK(f.width == Approx(353.553).margin(0.01));
    CHECK(f.scale == 1.);
    // 320 x 320: diagonal 452.5 mm > 436 mm: no turn helps, scale 0.96
    f = import_fit(square(320.), 50., R, H);
    CHECK_FALSE(f.fits);
    CHECK(f.too_wide);
    CHECK_FALSE(f.too_high);
    CHECK(f.scale == Approx(0.96));
    // long and thin, 430 mm: still fits (along a diameter)
    f = import_fit({{0., 0.}, {430., 0.}, {430., 5.}, {0., 5.}}, 10., R, H);
    CHECK(f.fits);
    // too high only
    f = import_fit(square(50.), 450., R, H);
    CHECK_FALSE(f.fits);
    CHECK(f.too_high);
    CHECK(f.scale == Approx(0.66));
}
