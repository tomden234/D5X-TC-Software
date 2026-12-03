// D5X: self-check of the AP4 painting bridge against real OrcaSlicer objects (TriangleSelector, 3MF).
// License: AGPL-3.0. Standalone (no Catch2): `ctest -R "^d5x_color_bridge$"`, exit code 0 = passed.
#include "d5x/color/ColorPlan.hpp"
#include "d5x/color/ColorReduction.hpp"
#include "d5x/color/PaintingBridge.hpp"
#include "d5x/color/testmodels/TestModels.hpp"

#include "libslic3r/Format/bbs_3mf.hpp"
#include "libslic3r/GCode/GCodeProcessor.hpp"
#include "libslic3r/Model.hpp"
#include "libslic3r/Print.hpp"
#include "libslic3r/PrintConfig.hpp"
#include "libslic3r/TriangleMesh.hpp"
#include "libslic3r/TriangleSelector.hpp"
#include "libslic3r/Utils.hpp"

#include <boost/filesystem.hpp>

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <iterator>
#include <set>
#include <sstream>

using namespace Slic3r;
using namespace Slic3r::D5X::Color;

namespace {

int g_failed = 0, g_checks = 0;
#define CHECK(cond)                                                                                                    \
    do {                                                                                                               \
        ++g_checks;                                                                                                    \
        if (!(cond)) {                                                                                                 \
            ++g_failed;                                                                                                \
            std::printf("  FAIL %s:%d %s\n", __FILE__, __LINE__, #cond);                                               \
        }                                                                                                              \
    } while (0)

TriangleMesh to_mesh(const LabeledMesh &m)
{
    indexed_triangle_set its;
    for (const auto &v : m.vertices) its.vertices.emplace_back(v[0], v[1], v[2]);
    for (const auto &f : m.faces) its.indices.emplace_back(f[0], f[1], f[2]);
    return TriangleMesh(std::move(its));
}

// One object, one volume with the test model's labels painted per triangle (label == base -> unpainted).
ModelObject *add_painted(Model &model, const TestModels::ColoredModel &cm, int base_filament)
{
    ModelObject *obj = model.add_object();
    obj->name = cm.name;
    ModelVolume *vol = obj->add_volume(to_mesh(cm.mesh));
    vol->config.set("extruder", base_filament);
    obj->config.set("extruder", base_filament); // Orca drops the part value of single-part objects when loading a 3MF
    obj->add_instance();
    TriangleSelector sel(vol->mesh());
    for (size_t f = 0; f < cm.mesh.labels.size(); ++f)
        if (cm.mesh.labels[f] != base_filament) sel.set_facet(int(f), EnforcerBlockerType(cm.mesh.labels[f]));
    vol->mmu_segmentation_facets.set(sel);
    return obj;
}

std::vector<double> label_areas(const PaintedScene &s)
{
    return area_per_label(build_topology(s.mesh), s.mesh.labels);
}

void test_extract_and_merge()
{
    std::printf("[ RUN  ] extract_and_merge\n");
    Model model;
    const auto cm = TestModels::cube_with_patch(20.f, 2.f, 1.f, 10.f);
    ModelObject *obj = add_painted(model, cm, 1);
    const PaintedScene s = extract_painting({ obj });
    CHECK(s.mesh.face_count() == cm.mesh.face_count());
    const auto areas = label_areas(s);
    CHECK(areas.size() >= 3);
    CHECK(std::abs(areas[2] - 4.) < 1e-3);
    CHECK(std::abs(areas[1] - 2396.) < 1e-2);
    const MeshTopology t = build_topology(s.mesh);
    CHECK(std::abs(t.zmin) < 1e-4 && std::abs(t.zmax - 20.f) < 1e-4); // world coordinates, on the bed
    CHECK((used_filaments({ obj }) == std::vector<int>{ 1, 2 }));

    // Island merge at fidelity 0 and back into the painting.
    std::vector<Lab> lab;
    for (const Rgb8 &c : cm.label_colors) lab.push_back(to_lab(c));
    MergeOptions mo;
    mo.fidelity_percent = 0.;
    const MergeResult r = merge_islands(s.mesh, t, s.mesh.labels, lab, mo);
    CHECK(r.steps.size() == 1);
    CHECK(apply_merge_steps({ obj }, s, r.steps) == 1);
    TriangleSelector sel(obj->volumes[0]->mesh());
    sel.deserialize(obj->volumes[0]->mmu_segmentation_facets.get_data(), false);
    CHECK(!sel.has_facets(EnforcerBlockerType(2)));
    CHECK((used_filaments({ obj }) == std::vector<int>{ 1 }));
}

void test_split_painting_is_conforming()
{
    std::printf("[ RUN  ] split_painting_is_conforming\n");
    Model model;
    auto cm = TestModels::cube_with_patch(20.f, 0.f, 4.f, 10.f); // coarse cube, no patch
    ModelObject *obj = add_painted(model, cm, 1);
    ModelVolume *vol = obj->volumes[0];
    // Paint a sphere-brush dot (r = 1.5 mm) on the front face: TriangleSelector subdivides triangles.
    const Vec3f center_world(0.f, -10.f, 10.f);
    const Transform3d trafo = obj->instances[0]->get_transformation().get_matrix() * vol->get_matrix();
    const Vec3f center_local = (trafo.inverse() * center_world.cast<double>()).cast<float>();
    int facet = -1;
    float best = 1e9f;
    const auto &its = vol->mesh().its;
    for (size_t f = 0; f < its.indices.size(); ++f) {
        const Vec3f c = (its.vertices[size_t(its.indices[f][0])] + its.vertices[size_t(its.indices[f][1])] + its.vertices[size_t(its.indices[f][2])]) / 3.f;
        if ((c - center_local).norm() < best) { best = (c - center_local).norm(); facet = int(f); }
    }
    TriangleSelector sel(vol->mesh());
    auto cursor = TriangleSelector::SinglePointCursor::cursor_factory(center_local, center_local + Vec3f(0.f, -50.f, 0.f), 1.5f,
                                                                      TriangleSelector::SPHERE, Transform3d::Identity(),
                                                                      TriangleSelector::ClippingPlane());
    sel.select_patch(facet, std::move(cursor), EnforcerBlockerType(5), Transform3d::Identity(), true);
    vol->mmu_segmentation_facets.set(sel);

    const PaintedScene s = extract_painting({ obj });
    CHECK(s.mesh.face_count() > cm.mesh.face_count()); // subdivided
    const MeshTopology t = build_topology(s.mesh);
    // Closed mesh without T-joints: every face has exactly 3 edge neighbours.
    size_t bad = 0;
    for (const auto &n : t.neighbors) bad += n.size() == 3 ? 0 : 1;
    CHECK(bad == 0);
    const auto areas = label_areas(s);
    CHECK(areas.size() > 5 && areas[5] > 3. && areas[5] < 9.); // ~ pi * 1.5^2 = 7.07, polygonal
    const auto isl = find_islands(s.mesh, t, s.mesh.labels);
    CHECK(isl.size() == 2);

    // Merge the dot away (fidelity 0) and apply with a bucket fill on the split triangles.
    std::vector<Lab> lab(6, to_lab(Rgb8(200, 30, 30)));
    lab[5] = to_lab(Rgb8(20, 20, 200));
    MergeOptions mo;
    mo.fidelity_percent = 0.;
    const MergeResult r = merge_islands(s.mesh, t, s.mesh.labels, lab, mo);
    CHECK(r.steps.size() == 1);
    CHECK(apply_merge_steps({ obj }, s, r.steps) == 1);
    TriangleSelector after(vol->mesh());
    after.deserialize(vol->mmu_segmentation_facets.get_data(), false);
    CHECK(!after.has_facets(EnforcerBlockerType(5)));
}

void test_filament_map()
{
    std::printf("[ RUN  ] filament_map\n");
    Model model;
    auto cm = TestModels::cube_with_patch(20.f, 2.f, 1.f, 10.f);
    for (int &l : cm.mesh.labels) l = l == 2 ? 12 : 1; // patch painted with filament 12
    ModelObject *obj = add_painted(model, cm, 9);         // volume filament 9 (all other faces painted 1)
    std::vector<int> map(13, 0);
    map[12] = 3;
    map[9]  = 4;
    CHECK(apply_filament_map({ obj }, map) == 1);
    CHECK(obj->volumes[0]->extruder_id() == 4);
    const PaintedScene s = extract_painting({ obj });
    const auto areas = label_areas(s);
    CHECK(areas.size() >= 4 && std::abs(areas[3] - 4.) < 1e-3);
    CHECK(areas.size() < 13 || areas[12] == 0.);
    CHECK((used_filaments({ obj }) == std::vector<int>{ 1, 3 }));
}

void test_recipes_3mf_roundtrip()
{
    std::printf("[ RUN  ] recipes_3mf_roundtrip\n");
    const boost::filesystem::path dir = boost::filesystem::temp_directory_path() / boost::filesystem::unique_path("d5x-color-%%%%-%%%%");
    boost::filesystem::create_directories(dir);
    const std::string previous_tmp = Slic3r::temporary_dir();
    Slic3r::set_temporary_dir(dir.string());
    {
        Model model;
        const auto cm = TestModels::cube_with_patch(20.f, 2.f, 1.f, 10.f);
        add_painted(model, cm, 1);
        model.set_backup_path((dir / "backup").string());
        MixRecipeDocument doc;
        MixRecipe r;
        r.id = "M1";
        r.name = "Hautton <&> \"\xC3\xA4\"";
        r.has_target = true;
        parse_hex("#F3D27E", r.target);
        r.components = { { 3, 2 }, { 0, 1 } };
        r.predicted = predict_mix(r, TestModels::default_tool_palette());
        r.delta_e = ciede2000(r.target, r.predicted);
        r.orca_filament_id = 9;
        doc.recipes.push_back(r);
        doc.recipe_extensions_json.push_back(R"({"ap12":{"x":1}})");
        store_mix_recipes(model, doc);

        DynamicPrintConfig cfg;
        cfg.set_key_value("filament_is_mixed", new ConfigOptionBools({ false, false, true }));
        cfg.set_key_value("filament_mixed_components", new ConfigOptionStrings({ "", "", "1,2" }));
        cfg.set_key_value("filament_mixed_sublayer_ratios", new ConfigOptionStrings({ "", "", "0.6667,0.3333" }));

        const std::string path = (dir / "recipes.3mf").string();
        PlateData plate;
        plate.plate_index = 0;
        StoreParams sp;
        sp.path   = path.c_str();
        sp.model  = &model;
        sp.config = &cfg;
        sp.plate_data_list.push_back(&plate);
        sp.strategy = SaveStrategy::Zip64 | SaveStrategy::Silence;
        CHECK(store_bbs_3mf(sp));

        Model back;
        DynamicPrintConfig back_cfg;
        ConfigSubstitutionContext subst{ ForwardCompatibilitySubstitutionRule::Disable };
        PlateDataPtrs plates;
        std::vector<Preset *> presets;
        bool is_bbl = false, is_orca = false;
        Semver ver;
        const bool loaded = load_bbs_3mf(path.c_str(), &back_cfg, &subst, &back, &plates, &presets, &is_bbl, &is_orca, &ver, nullptr,
                                         LoadStrategy::LoadModel | LoadStrategy::LoadConfig);
        release_PlateData_list(plates);
        CHECK(loaded);
        MixRecipeDocument doc2;
        std::string err;
        CHECK(load_mix_recipes(back, doc2, err));
        if (!err.empty()) std::printf("  load error: %s\n", err.c_str());
        CHECK(doc2.recipes.size() == 1);
        if (!doc2.recipes.empty()) {
            CHECK(doc2.recipes[0].name == r.name);
            CHECK(doc2.recipes[0].predicted == r.predicted);
            CHECK(doc2.recipes[0].orca_filament_id == 9);
            CHECK(doc2.recipe_extensions_json[0] == R"({"ap12":{"x":1}})");
        }
        // Painting survives (Orca's own paint_color).
        CHECK(back.objects.size() == 1);
        if (!back.objects.empty()) {
            const PaintedScene s = extract_painting({ back.objects[0] });
            const auto areas = label_areas(s);
            CHECK(areas.size() >= 3 && std::abs(areas[2] - 4.) < 1e-3);
        }
        // Mixed slot from the project config -> recipe.
        const std::vector<Rgb8> cols = { Rgb8(255, 255, 255), Rgb8(0, 0, 0), Rgb8(128, 128, 128) };
        const auto rec = recipes_from_config(back_cfg, cols);
        CHECK(rec.size() == 1);
        if (!rec.empty()) {
            CHECK(rec[0].orca_filament_id == 3);
            CHECK(rec[0].components.size() == 2 && rec[0].components[0].tool == 0 && rec[0].components[0].weight == 2 &&
                  rec[0].components[1].tool == 1 && rec[0].components[1].weight == 1);
            const MixedMap mm = mixed_map_from_recipes(rec, false);
            CHECK(mm.count(3) == 1 && (mm.at(3).pattern == std::vector<int>{ 1, 2, 1 }));
        }
        // Empty document removes the item.
        store_mix_recipes(back, MixRecipeDocument());
        CHECK(!load_mix_recipes(back, doc2, err));
    }
    Slic3r::set_temporary_dir(previous_tmp);
    boost::system::error_code ec;
    boost::filesystem::remove_all(dir, ec); // own temporary files only
}

void test_ratios_to_weights()
{
    std::printf("[ RUN  ] ratios_to_weights\n");
    CHECK((ratios_to_weights({ 0.6667, 0.3333 }) == std::vector<int>{ 2, 1 }));
    CHECK((ratios_to_weights({ 0.5, 0.5 }) == std::vector<int>{ 1, 1 }));
    CHECK((ratios_to_weights({ 0.25, 0.25, 0.5 }) == std::vector<int>{ 1, 1, 2 }));
    CHECK((ratios_to_weights({ 0.6, 0.4 }) == std::vector<int>{ 3, 2 }));
}

// Same set-up as OrcaSlicer's own multi-filament tests (tests/fff_print/test_helpers.cpp,
// multifilament_config): one nozzle, n filaments, distinct colours, no prime tower.
DynamicPrintConfig multifilament_config(unsigned int filaments)
{
    static const char *palette[] = { "#FF0000", "#00FF00", "#0000FF", "#FFFF00", "#FF00FF", "#00FFFF", "#FF8000", "#8000FF" };
    std::string diameters, colours, flush;
    for (unsigned int i = 0; i < filaments; ++i) {
        diameters += (i ? "," : "") + std::string("1.75");
        colours += (i ? ";" : "") + std::string(palette[i % 8]);
        for (unsigned int j = 0; j < filaments; ++j) flush += ((i || j) ? "," : "") + std::string(i == j ? "0" : "280");
    }
    DynamicPrintConfig config = DynamicPrintConfig::full_print_config();
    config.set_deserialize_strict({ { "nozzle_diameter", "0.4" }, { "filament_diameter", diameters } });
    config.set_num_filaments(filaments);
    const auto &defaults = FullPrintConfig::defaults();
    for (const char *key : { "filament_type", "filament_vendor", "filament_start_gcode", "filament_change_length", "filament_change_length_nc",
                             "filament_ramming_travel_time", "filament_ramming_travel_time_nc", "filament_ramming_volumetric_speed",
                             "filament_ramming_volumetric_speed_nc", "nozzle_temperature", "nozzle_temperature_initial_layer" })
        static_cast<ConfigOptionVectorBase *>(config.option(key, true))->resize(filaments, defaults.option(key));
    config.set_deserialize_strict({ { "filament_colour", colours }, { "flush_volumes_matrix", flush } });
    config.set_deserialize_strict({ { "enable_prime_tower", "0" }, { "layer_height", "0.2" }, { "initial_layer_print_height", "0.2" },
                                    { "gcode_comments", "1" } });
    return config;
}

// Tool changes in the G-code: T<n> lines that switch to another tool (the first pick-up not counted).
int count_tool_changes(const std::string &gcode)
{
    std::istringstream in(gcode);
    std::string line;
    int current = -1, changes = 0;
    while (std::getline(in, line)) {
        if (line.size() < 2 || line[0] != 'T' || !std::isdigit(static_cast<unsigned char>(line[1]))) continue;
        const int t = std::atoi(line.c_str() + 1);
        if (current >= 0 && t != current) ++changes;
        current = t;
    }
    return changes;
}

void test_estimate_against_orca_slicing()
{
    std::printf("[ RUN  ] estimate_against_orca_slicing\n");
    // Minifigure reduced to the 8 tools (fidelity 100): labels = tool + 1 = filament id.
    auto cm = TestModels::minifigure(0.03, 1.f, 7);
    const MeshTopology t0 = build_topology(cm.mesh);
    std::vector<WeightedColor> src;
    const auto apl = area_per_label(t0, cm.mesh.labels);
    for (size_t l = 0; l < cm.label_colors.size(); ++l) src.push_back({ cm.label_colors[l], l < apl.size() ? apl[l] : 0. });
    const ReductionResult red = map_to_palette(src, TestModels::default_tool_palette());
    for (int &l : cm.mesh.labels) l = red.assignment[size_t(l)] + 1;

    Model model;
    ModelObject *obj = add_painted(model, cm, 1);
    obj->ensure_on_bed();
    const DynamicPrintConfig config = multifilament_config(8);
    Print print;
    const auto start = std::chrono::steady_clock::now();
    const boost::filesystem::path tmp = boost::filesystem::temp_directory_path() / boost::filesystem::unique_path("d5x-color-%%%%-%%%%.gcode");
    try {
        print.apply(model, config);
        print.validate();
        print.set_status_silent();
        print.process();
        GCodeProcessorResult result;
        print.export_gcode(tmp.string(), &result, nullptr);
    } catch (const std::exception &e) {
        std::printf("  slicing failed: %s\n", e.what());
        CHECK(false);
        return;
    }
    const double secs = std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
    std::string gcode;
    {
        std::ifstream f(tmp.string(), std::ios::binary);
        gcode.assign(std::istreambuf_iterator<char>(f), std::istreambuf_iterator<char>());
    }
    boost::system::error_code ec;
    boost::filesystem::remove(tmp, ec); // own temporary file
    const int orca = count_tool_changes(gcode);

    // Our estimate on the same object (OrcaSlicer default: painted regions fill the cross-section).
    const PaintedScene s = extract_painting({ obj });
    const MeshTopology t = build_topology(s.mesh);
    LayerSpec spec;
    PresenceOptions po;
    const ChangeStats est = estimate_changes(s.mesh, t, s.mesh.labels, spec, po);
    const double rel = orca > 0 ? double(est.total_changes - orca) / double(orca) : 0.;
    std::printf("  OrcaSlicer G-code: %d tool changes (slicing + export %.1f s); D5X estimate: %d (%+.1f %%)\n", orca, secs,
                est.total_changes, 100. * rel);
    CHECK(orca > 0);
    CHECK(std::abs(rel) < 0.25);
}

// Writes the minifigure test model (17 colours, painted as filaments 1..17) as a 3MF project for
// manual tests and screenshots of the colour tools dialog: d5x_color_bridge_test --write-demo-3mf <path>
int write_demo_3mf(const std::string &path)
{
    Model model;
    const auto cm = TestModels::minifigure(0.03, 1.f, 7);
    ModelObject *obj = add_painted(model, cm, 3);
    obj->name = "Minifigur (AP4 Testmodell)";
    obj->ensure_on_bed();
    const size_t n = cm.label_colors.size() - 1;
    std::vector<std::string> colours, presets;
    for (size_t l = 1; l <= n; ++l) {
        colours.push_back(to_hex(cm.label_colors[l]));
        presets.push_back("Generic PLA @D5X-TC");
    }
    DynamicPrintConfig cfg = DynamicPrintConfig::full_print_config();
    cfg.set_num_filaments(unsigned(n));
    cfg.option<ConfigOptionStrings>("filament_colour", true)->values = colours;
    cfg.option<ConfigOptionStrings>("filament_settings_id", true)->values = presets;
    cfg.set_key_value("printer_settings_id", new ConfigOptionString("D5X-TC 0.4 nozzle"));
    cfg.set_key_value("print_settings_id", new ConfigOptionString("0.20mm Standard @D5X-TC"));
    PlateData plate;
    plate.plate_index = 0;
    StoreParams sp;
    sp.path   = path.c_str();
    sp.model  = &model;
    sp.config = &cfg;
    sp.plate_data_list.push_back(&plate);
    sp.strategy = SaveStrategy::Zip64 | SaveStrategy::Silence;
    const bool ok = store_bbs_3mf(sp);
    std::printf("%s %s\n", ok ? "written" : "FAILED", path.c_str());
    return ok ? 0 : 1;
}

} // namespace

int main(int argc, char **argv)
{
    if (argc >= 3 && std::string(argv[1]) == "--write-demo-3mf") return write_demo_3mf(argv[2]);
    test_extract_and_merge();
    test_split_painting_is_conforming();
    test_filament_map();
    test_recipes_3mf_roundtrip();
    test_ratios_to_weights();
    test_estimate_against_orca_slicing();
    std::printf("\n%d checks, %d failed\n", g_checks, g_failed);
    return g_failed == 0 ? 0 : 1;
}
