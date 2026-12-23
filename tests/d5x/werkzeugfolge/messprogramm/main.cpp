// Messprogramm Paket J: 3MF (eine Platte) mit dem Profil der DTC (5X) slicen, G-Code und Werkzeuge je Schicht schreiben.
#include "libslic3r/libslic3r.h"
#include "libslic3r/Model.hpp"
#include "libslic3r/Print.hpp"
#include "libslic3r/PrintConfig.hpp"
#include "libslic3r/GCode/ToolOrdering.hpp"
#include "libslic3r/GCode/GCodeProcessor.hpp"
#include "libslic3r/Format/bbs_3mf.hpp"
#include "d5x/color/ImportColours.hpp"
#include "d5x/color/ColorSpace.hpp"
#include <nlohmann/json.hpp>
#include <chrono>
#include <fstream>
#include <iostream>
#include <set>
using namespace Slic3r;
int main(int argc, char **argv)
{
    // model.3mf config.json plate mode(standard|all|none) out.gcode out.json [no-export]
    const std::string file = argv[1], cfgfile = argv[2], mode = argv[4], outg = argv[5], outj = argv[6];
    const int plate = std::atoi(argv[3]);
    const bool do_export = argc < 8;
    DynamicPrintConfig fcfg; ConfigSubstitutionContext subst(ForwardCompatibilitySubstitutionRule::EnableSilent);
    PlateDataPtrs plates; std::vector<Preset*> presets; bool bbl = false; Semver ver;
    Model model = Model::read_from_file(file, &fcfg, &subst, LoadStrategy::LoadModel | LoadStrategy::LoadConfig | LoadStrategy::AddDefaultInstances, &plates, &presets, &bbl, &ver, nullptr, nullptr, nullptr, 0);
    std::cerr << "Objekte " << model.objects.size() << " Platten " << plates.size() << "\n";
    if (plate > 0) // Platten der Datei liegen nebeneinander: 1 links, 2 rechts daneben, 3 darunter
        for (int i = int(model.objects.size()) - 1; i >= 0; --i) {
            const Vec3d o = model.objects[i]->instances.front()->get_offset();
            if ((o.y() < 0 ? 3 : o.x() > 256 ? 2 : 1) != plate) model.delete_object(size_t(i));
        }
    for (auto *o : model.objects) std::cerr << "  " << o->name << "\n";

    DynamicPrintConfig config = DynamicPrintConfig::full_print_config();
    {
        nlohmann::json j; std::ifstream(cfgfile) >> j;
        ConfigSubstitutionContext s2(ForwardCompatibilitySubstitutionRule::EnableSilent);
        for (auto &[k, v] : j.items()) {
            if (!config.def()->has(k)) { std::cerr << "unbekannt: " << k << "\n"; continue; }
            config.set_deserialize(k, v.get<std::string>(), s2);
        }
        for (auto &x : s2.substitutions) std::cerr << "ersetzt: " << x.opt_def->opt_key << "\n";
    }
    {
        const size_t n = config.option<ConfigOptionFloats>("nozzle_diameter")->values.size();
        config.set_num_extruders((unsigned int)n); config.set_num_filaments((unsigned int)n);
        const auto &defaults = FullPrintConfig::defaults();
        for (const char *key : { "filament_type", "filament_vendor", "filament_start_gcode", "filament_change_length", "filament_change_length_nc",
                                 "filament_ramming_travel_time", "filament_ramming_travel_time_nc", "filament_ramming_volumetric_speed",
                                 "filament_ramming_volumetric_speed_nc", "nozzle_temperature", "nozzle_temperature_initial_layer" })
            static_cast<ConfigOptionVectorBase *>(config.option(key, true))->resize(n, defaults.option(key));
    }
    const std::vector<double> nozzles = config.option<ConfigOptionFloats>("nozzle_diameter")->values;
    if (mode != "none") {
        std::set<int> ids;
        for (auto *o : model.objects) {
            if (o->config.has("extruder")) ids.insert(o->config.extruder());
            for (auto *v : o->volumes) {
                if (v->config.has("extruder")) ids.insert(v->config.extruder());
                for (int e : v->get_extruders()) ids.insert(e);
            }
        }
        std::vector<int> used; for (int i : ids) if (i > 0) used.push_back(i - 1);
        std::vector<D5X::Color::Rgb8> theirs;
        for (auto &t : fcfg.option<ConfigOptionStrings>("filament_colour")->values) { D5X::Color::Rgb8 c; if (D5X::Color::parse_hex(t, c)) theirs.push_back(c); }
        auto plan = D5X::Color::plan_import(used, theirs, mode == "all" ? D5X::Color::all_slots(nozzles) : D5X::Color::standard_slots(nozzles), {}, false);
        for (auto &[a, b] : plan.slot_of) std::cerr << "Farbe " << a + 1 << " -> Kopf-Platz " << b + 1 << "\n";
        remap_model_filament_slots(model, plan.slot_of);
    }
    // auf die Bettmitte (0,0) schieben
    BoundingBoxf3 bb; for (auto *o : model.objects) bb.merge(o->bounding_box_exact());
    for (auto *o : model.objects) for (auto *i : o->instances) { Vec3d t = i->get_offset(); t.x() -= bb.center().x(); t.y() -= bb.center().y(); i->set_offset(t); i->printable = true; i->print_volume_state = ModelInstancePVS_Inside; }
    std::cerr << "Groesse " << bb.size().transpose() << " z0 " << bb.min.z() << "\n";

    Print print; print.is_BBL_printer() = false;
    config.option<ConfigOptionInts>("filament_map", true)->values.assign(nozzles.size(), 1);
    print.set_status_silent();
    print.apply(model, config);
    auto err = print.validate(); if (!err.string.empty()) std::cerr << "validate: " << err.string << "\n";
    auto t0 = std::chrono::steady_clock::now();
    auto lap = [&](const char *n) { auto t = std::chrono::steady_clock::now(); std::cerr << n << " " << std::chrono::duration<double>(t - t0).count() << " s\n"; t0 = t; };
    print.process(); lap("process");
    nlohmann::json out = nlohmann::json::array();
    for (const LayerTools &lt : print.tool_ordering()) out.push_back({{"z", lt.print_z}, {"tools", lt.extruders}});
    if (!out.empty()) std::ofstream(outj) << out.dump();
    if (do_export) {
        GCodeProcessorResult r; print.export_gcode(outg, &r, nullptr); lap("export");
        std::cerr << "total_toolchanges " << print.print_statistics().total_toolchanges << "\n";
    }
    std::cerr << "Schichten im Plan " << out.size() << "\n";
    return 0;
}
