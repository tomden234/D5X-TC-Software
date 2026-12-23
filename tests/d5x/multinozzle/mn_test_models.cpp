// D5XSlicer (DTC) - AP11 test fixtures: DTC like multi-nozzle configs and test models.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "mn_test_models.hpp"

#include <cmath>
#include <cstdlib>
#include <stdexcept>

#include "test_helpers.hpp"
#include "libslic3r/TriangleMesh.hpp"

using namespace Slic3r;

namespace d5xtest {

namespace {

std::string repeat(const std::string &value, unsigned int n, const char *sep = ",")
{
    std::string out;
    for (unsigned int i = 0; i < n; ++i)
        out += (i ? sep : "") + value;
    return out;
}

// Printer and process settings shared by both configs (values as in the DTC profile of AP1).
DynamicPrintConfig base_config(double layer_height, const std::string &nozzles, const std::string &min_lh,
                               const std::string &max_lh)
{
    DynamicPrintConfig config = Test::multifilament_config(kTools);
    const std::string  lh     = std::to_string(layer_height);
    config.set_deserialize_strict({
        {"printer_technology", "FFF"},
        {"gcode_flavor", "klipper"},
        {"use_relative_e_distances", "1"},
        {"nozzle_diameter", nozzles},
        {"min_layer_height", min_lh},
        {"max_layer_height", max_lh},
        {"printer_extruder_id", "1,2,3,4,5,6,7,8"},
        {"printer_extruder_variant", repeat("Direct Drive Standard", kTools)},
        {"extruder_printable_height", repeat("0", kTools)},
        {"extruder_offset", repeat("0x0", kTools)},
        {"printable_area", "0x0,250x0,250x250,0x250"},
        {"printable_height", "250"},
        {"single_extruder_multi_material", "0"},
        {"enable_prime_tower", "0"},
        {"purge_in_prime_tower", "0"},
        {"machine_tool_change_time", "14"},
        {"change_filament_gcode", "; DTC tool change T{previous_extruder} -> T{next_extruder}\nT{next_extruder}\n"},
        {"machine_start_gcode", "PRINT_START TOOL={initial_tool}\n"},
        {"machine_end_gcode", "PRINT_END\n"},
        {"skirt_loops", "0"},
        {"brim_type", "no_brim"},
        {"layer_height", lh},
        {"initial_layer_print_height", "0.2"},
        {"wall_loops", "3"},
        {"top_shell_layers", "4"},
        {"bottom_shell_layers", "3"},
        {"top_shell_thickness", "0"},
        {"bottom_shell_thickness", "0"},
        {"sparse_infill_density", "15%"},
        {"sparse_infill_pattern", "rectilinear"},
        {"line_width", "110%"},
        {"outer_wall_line_width", "100%"},
        {"inner_wall_line_width", "110%"},
        {"sparse_infill_line_width", "110%"},
        {"internal_solid_infill_line_width", "120%"},
        {"top_surface_line_width", "93.75%"},
        {"initial_layer_line_width", "120%"},
        {"support_line_width", "96%"},
        {"enable_support", "0"},
        {"gcode_comments", "1"},
        // Orca's defaults (density 0, 2 mm3/s) would make weight and time meaningless.
        {"filament_density", repeat("1.24", kTools)},
        {"filament_max_volumetric_speed", repeat("12", kTools)},
    });
    Test::size_flush_to_nozzles(config);
    return config;
}

TriangleMesh box(double x, double y, double z) { return make_cube(x, y, z); }

ModelObject *new_object(Model &model, const char *name)
{
    ModelObject *object = model.add_object();
    object->name        = name;
    return object;
}

void place(Model &model)
{
    for (ModelObject *object : model.objects) {
        object->center_around_origin();
        object->add_instance();
        object->instances.back()->set_offset(Vec3d(125., 125., 0.));
        object->ensure_on_bed();
    }
}

} // namespace

DynamicPrintConfig mixed_config(double layer_height)
{
    DynamicPrintConfig config = base_config(layer_height, "0.4,0.4,0.4,0.4,0.4,0.4,1.0,0.2",
                                            "0.08,0.08,0.08,0.08,0.08,0.08,0.2,0.04",
                                            "0.3,0.3,0.3,0.3,0.3,0.3,0.75,0.15");
    config.set_deserialize_strict({
        {"sparse_infill_filament_id", "7"},           // T6, 1.0 mm
        {"infill_combination", "1"},
        {"infill_combination_max_layer_height", "60%"}, // of the infill nozzle -> 0.6 mm
        // The 0.2 mm nozzle may print a first layer of at most 0.15 mm (76 %, Print::validate, A11).
        {"initial_layer_print_height", "0.15"},
    });
    return config;
}

DynamicPrintConfig single_config(double layer_height, bool combine)
{
    DynamicPrintConfig config = base_config(layer_height, repeat("0.4", kTools), repeat("0.08", kTools), repeat("0.3", kTools));
    config.set_deserialize_strict({
        {"infill_combination", combine ? "1" : "0"},
        {"infill_combination_max_layer_height", "100%"},
    });
    return config;
}

Model cube_model(double size)
{
    Model        model;
    ModelObject *object = new_object(model, "cube");
    object->add_volume(box(size, size, size));
    place(model);
    return model;
}

Model sign_model(double w, double d, double h, double letter_height)
{
    Model        model;
    ModelObject *object = new_object(model, "sign");
    object->add_volume(box(w, d, h));

    const double s = 1.2; // stroke width
    auto stroke = [&](double x0, double y0, double x1, double y1) {
        // axis parallel stroke from (x0,y0) to (x1,y1) (corners)
        ModelVolume *v = object->add_volume(box(std::abs(x1 - x0), std::abs(y1 - y0), letter_height));
        v->set_offset(Vec3d(std::min(x0, x1), std::min(y0, y1), h));
        v->config.set("extruder", int(kFineTool + 1));
    };
    auto diagonal = [&](double cx, double cy, double length, double angle_deg) {
        ModelVolume *v = object->add_volume(box(s, length, letter_height));
        // the mesh spans [0,s]x[0,length]; rotate about its centre, then move the centre to (cx,cy)
        v->set_rotation(Vec3d(0., 0., angle_deg * PI / 180.));
        const double a = angle_deg * PI / 180.;
        const double mx = 0.5 * s, my = 0.5 * length;
        const double rx = std::cos(a) * mx - std::sin(a) * my, ry = std::sin(a) * mx + std::cos(a) * my;
        v->set_offset(Vec3d(cx - rx, cy - ry, h));
        v->config.set("extruder", int(kFineTool + 1));
    };
    const double y0 = 7.5, y1 = 22.5;
    // "D"
    stroke(6., y0, 6. + s, y1);
    stroke(6., y1 - s, 14., y1);
    stroke(6., y0, 14., y0 + s);
    stroke(14. - s, y0 + s, 14., y1 - s);
    // "5"
    stroke(24., y1 - s, 33., y1);
    stroke(24., 15., 24. + s, y1);
    stroke(24., 14.4, 33., 15.6);
    stroke(33. - s, y0, 33., 15.);
    stroke(24., y0, 33., y0 + s);
    // "X"
    diagonal(48., 15., 16., 28.);
    diagonal(48., 15., 16., -28.);
    place(model);
    return model;
}

void slice(Model &model, const DynamicPrintConfig &config, Print &print, SliceOutput &out)
{
    print.apply(model, config);
    StringObjectException err = print.validate(&out.warnings);
    if (!err.string.empty())
        throw std::runtime_error("validate: " + err.string);
    out.gcode = Test::gcode(print, &out.result);
}

double print_time_s(const GCodeProcessorResult &result)
{
    return result.print_statistics.modes[static_cast<size_t>(PrintEstimatedStatistics::ETimeMode::Normal)].time;
}

double filament_weight_g(const GCodeProcessorResult &result, const DynamicPrintConfig &config)
{
    const auto *density = config.option<ConfigOptionFloats>("filament_density");
    double      g       = 0.;
    for (const auto &[extruder, volume_mm3] : result.print_statistics.total_volumes_per_extruder)
        g += volume_mm3 * 1e-3 * (density ? density->get_at(extruder) : 1.24);
    return g;
}

std::string report_dir()
{
    const char *dir = std::getenv("D5X_MN_REPORT_DIR");
    return dir ? std::string(dir) : std::string();
}

} // namespace d5xtest
