// D5XSlicer (DTC (5X)) - toolheads tab: state and actions, see ToolheadsBridge.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "ToolheadsBridge.hpp"
#include "DetailSwitch.hpp"
#include "SpoolBooking.hpp"
#include "d5x/ToolDockIds.hpp"

#include "d5x/color/PaintingBridge.hpp"
#include "d5x/toolheads/ToolSwap.hpp"
#include "d5x/printer_hub/HttpTransport.hpp"
#include "d5x/printer_hub/MoonrakerClient.hpp"

#include "libslic3r/AppConfig.hpp"
#include "libslic3r/GCode/GCodeProcessor.hpp"
#include "libslic3r/Model.hpp"
#include "libslic3r/PresetBundle.hpp"
#include "libslic3r/PrintConfig.hpp"
#include "libslic3r/Utils.hpp"
#include "slic3r/GUI/GLCanvas3D.hpp"
#include "slic3r/GUI/GUI_App.hpp"
#include "slic3r/GUI/GUI_ObjectList.hpp"
#include "slic3r/GUI/Gizmos/GLGizmosManager.hpp"
#include "slic3r/GUI/MainFrame.hpp"
#include "slic3r/GUI/PartPlate.hpp"
#include "slic3r/GUI/Plater.hpp"
#include "slic3r/GUI/PresetComboBoxes.hpp"
#include "slic3r/GUI/Tab.hpp"

#include <boost/algorithm/string/join.hpp>
#include <boost/log/trivial.hpp>

#include <wx/utils.h>

#include <algorithm>
#include <cctype>
#include <cmath>
#include <locale>
#include <map>
#include <memory>
#include <set>
#include <sstream>
#include <thread>

namespace Slic3r { namespace D5X { namespace Toolheads {

using nlohmann::json;
using Slic3r::GUI::Plater;
using Slic3r::GUI::PartPlate;
using Slic3r::GUI::wxGetApp;

namespace {

const std::vector<double> NOZZLES = {0.2, 0.25, 0.4, 0.5, 0.6, 0.8, 1.0};
const std::vector<std::string> NOZZLE_TYPES = {"brass", "hardened_steel", "stainless_steel", "tungsten_carbide", "undefine"};

bool ready()
{
    return wxGetApp().preset_bundle != nullptr && wxGetApp().mainframe != nullptr && wxGetApp().plater() != nullptr &&
           wxGetApp().preset_bundle->printers.get_edited_preset().printer_technology() == ptFFF;
}

PresetBundle             &bundle() { return *wxGetApp().preset_bundle; }
Plater                   &plater() { return *wxGetApp().plater(); }
const DynamicPrintConfig &printer_config() { return bundle().printers.get_edited_preset().config; }
const DynamicPrintConfig &print_config() { return bundle().prints.get_edited_preset().config; }

std::string number(double v)
{
    std::ostringstream s;
    s.imbue(std::locale::classic());
    s << std::round(v * 1000.) / 1000.;
    return s.str();
}

int tool_count()
{
    const auto *d = printer_config().option<ConfigOptionFloats>("nozzle_diameter");
    return d == nullptr ? 0 : int(std::min<size_t>(d->values.size(), 32));
}

double nozzle_of(int tool) // 0-based
{
    const auto *d = printer_config().option<ConfigOptionFloats>("nozzle_diameter");
    return d == nullptr || d->values.empty() ? 0.4 : d->values[size_t(tool) < d->values.size() ? size_t(tool) : 0];
}

std::vector<std::string> vector_entries(const DynamicPrintConfig &config, const std::string &key)
{
    const auto *v = dynamic_cast<const ConfigOptionVectorBase *>(config.option(key));
    return v == nullptr ? std::vector<std::string>() : v->vserialize();
}

std::string string_at(const DynamicPrintConfig &config, const std::string &key, size_t i)
{
    const auto *v = config.option<ConfigOptionStrings>(key);
    return v == nullptr || v->values.empty() ? std::string() : v->values[i < v->values.size() ? i : 0];
}

int int_of(const DynamicPrintConfig &config, const std::string &key)
{
    const ConfigOption *o = config.option(key);
    return o == nullptr ? 0 : o->getInt();
}

double float_of(const DynamicPrintConfig &config, const std::string &key)
{
    const auto *o = config.option<ConfigOptionFloat>(key);
    return o == nullptr ? 0. : o->value;
}

bool bool_of(const DynamicPrintConfig &config, const std::string &key)
{
    const auto *o = config.option<ConfigOptionBool>(key);
    return o != nullptr && o->value;
}

std::string printer_model()
{
    const auto *o = printer_config().option<ConfigOptionString>("printer_model");
    return o == nullptr ? std::string() : o->value;
}

double infill_density()
{
    const auto *o = print_config().option<ConfigOptionPercent>("sparse_infill_density");
    return o == nullptr ? 0.15 : o->value / 100.;
}

// Copy of a per tool vector option with entry `index` replaced, added to `changes`.
void set_entry(DynamicPrintConfig &changes, const std::string &key, size_t index, const std::string &value)
{
    const ConfigOption *source = printer_config().option(key);
    if (source == nullptr)
        return;
    std::unique_ptr<ConfigOption> copy(source->clone());
    auto *vector = dynamic_cast<ConfigOptionVectorBase *>(copy.get());
    if (vector == nullptr)
        return;
    std::vector<std::string> entries = vector->vserialize();
    if (index >= entries.size())
        return;
    entries[index] = value;
    if (copy->deserialize(boost::algorithm::join(entries, ",")))
        changes.set_key_value(key, copy.release());
}

std::string filament_preset_name(int tool)
{
    const auto &names = bundle().filament_presets;
    return size_t(tool) < names.size() ? names[size_t(tool)] : std::string();
}

const Preset *filament_preset(int tool)
{
    const std::string name = filament_preset_name(tool);
    return name.empty() ? nullptr : bundle().filaments.find_preset(name, false);
}

std::string filament_colour(int tool)
{
    const auto *c = bundle().project_config.option<ConfigOptionStrings>("filament_colour");
    return c == nullptr || size_t(tool) >= c->values.size() ? std::string("#808080") : c->values[size_t(tool)];
}

// A tool the page may change: it has a nozzle and a physical (not mixed) filament slot.
bool valid_tool(int tool)
{
    return tool >= 0 && tool < tool_count() && size_t(tool) < bundle().filament_presets.size() &&
           !bundle().is_mixed_filament(size_t(tool));
}

PartPlate *current_plate() { return plater().get_partplate_list().get_curr_plate(); }

int instance_on_plate(PartPlate *plate, size_t object_idx)
{
    const ModelObject *o = wxGetApp().model().objects[object_idx];
    for (size_t i = 0; i < o->instances.size(); ++i)
        if (plate != nullptr && plate->contain_instance(int(object_idx), int(i)))
            return int(i);
    return -1;
}

// A single number of the printer settings, null when the printer has none.
const double *full_float(const char *key)
{
    const auto *o = bundle().printers.get_edited_preset().config.option<ConfigOptionFloat>(key);
    return o == nullptr ? nullptr : &o->value;
}

// Filament use of the sliced current plate in grams, per filament index. Empty when not sliced.
std::map<int, double> planned_grams() { return plate_grams(plater().get_partplate_list().get_curr_plate_index()); }

void invalidate_slices()
{
    for (PartPlate *plate : plater().get_partplate_list().get_plate_list())
        plate->update_slice_result_valid_state(false);
}

void apply_print_settings(const DynamicPrintConfig &changes)
{
    if (changes.empty())
        return;
    if (GUI::Tab *tab = wxGetApp().get_tab(Preset::TYPE_PRINT)) {
        tab->load_config(changes);
        plater().update_project_dirty_from_presets();
        invalidate_slices();
    }
}

void apply_printer_settings(const DynamicPrintConfig &changes)
{
    if (changes.empty())
        return;
    if (GUI::Tab *tab = wxGetApp().get_tab(Preset::TYPE_PRINTER)) {
        tab->load_config(changes);
        plater().update_project_dirty_from_presets();
        invalidate_slices();
    }
}

void refresh_filament_ui()
{
    GUI::Sidebar &sidebar = plater().sidebar();
    for (auto *combo : sidebar.combos_filament())
        combo->update();
    sidebar.update_dynamic_filament_list();
    plater().on_config_change(bundle().full_config());
    plater().update_project_dirty_from_presets();
    bundle().export_selections(*wxGetApp().app_config);
}

// An open painting tool would write its old state back when it closes.
void close_gizmos()
{
    if (GUI::GLCanvas3D *canvas = plater().canvas3D())
        canvas->get_gizmos_manager().reset_all_states();
}

void refresh_objects(const std::vector<size_t> &objects)
{
    GUI::ObjectList *list = wxGetApp().obj_list();
    if (list != nullptr && !objects.empty())
        list->update_objects_list_filament_column(std::max<size_t>(1, bundle().filament_presets.size()));
    for (size_t idx : objects) {
        if (list != nullptr)
            list->update_info_items(idx);
        plater().changed_object(int(idx));
    }
}

int find_object(size_t object_id)
{
    const auto &objects = wxGetApp().model().objects;
    for (size_t i = 0; i < objects.size(); ++i)
        if (objects[i]->id().id == object_id)
            return int(i);
    return -1;
}

ModelVolume *find_volume(ModelObject &object, size_t volume_id)
{
    for (ModelVolume *v : object.volumes)
        if (v->id().id == volume_id)
            return v;
    return nullptr;
}

size_t model_part_count(const ModelObject &object)
{
    return size_t(std::count_if(object.volumes.begin(), object.volumes.end(), [](const ModelVolume *v) { return v->is_model_part(); }));
}

int config_int(const ModelConfig &config, const std::string &key)
{
    const ConfigOption *o = config.option(key);
    return o == nullptr ? 0 : o->getInt();
}

} // namespace

ToolheadsBridge::ToolheadsBridge() : m_spools(shared_spools()), m_booked(booked_plates()) {}

void ToolheadsBridge::save_spools()
{
    if (!save_shared_spools())
        notify("save_failed", "error");
}

void ToolheadsBridge::notify(const std::string &code, const std::string &kind, json args)
{
    m_message = {{"id", ++m_message_id}, {"code", code}, {"kind", kind}, {"args", std::move(args)}};
}

std::string ToolheadsBridge::model_signature() const
{
    std::ostringstream s;
    PartPlate         *plate = current_plate();
    s << plater().get_partplate_list().get_curr_plate_index();
    const Model &model = wxGetApp().model();
    for (size_t i = 0; i < model.objects.size(); ++i) {
        const ModelObject *o    = model.objects[i];
        const int          inst = instance_on_plate(plate, i);
        s << '|' << o->id().id << ':' << inst;
        if (inst >= 0) {
            const auto &m = o->instances[size_t(inst)]->get_matrix().matrix();
            // rotation and scale; moving an object does not change its walls
            for (int r = 0; r < 3; ++r)
                for (int c = 0; c < 3; ++c)
                    s << ',' << std::lround(m(r, c) * 1000.);
        }
        for (const ModelVolume *v : o->volumes)
            if (v->is_model_part())
                s << ';' << v->id().id << ':' << v->extruder_id() << ':' << v->mesh().its.indices.size();
    }
    for (int t = 0; t < tool_count(); ++t)
        s << '/' << number(nozzle_of(t));
    return s.str();
}

std::string ToolheadsBridge::auto_key() const
{
    constexpr size_t MAX_TRIANGLES = 2000000; // the analysis runs in the UI thread
    if (!detail_detection_on() || !ready() || wxGetApp().app_config->get("d5x_auto_detail") == "0")
        return {};
    const auto *model_name = bundle().printers.get_edited_preset().config.option<ConfigOptionString>("printer_model");
    if (model_name == nullptr || !D5X::is_printer_model(model_name->value))
        return {};
    PartPlate         *plate = current_plate();
    const Model       &model = wxGetApp().model();
    std::ostringstream s;
    size_t             triangles = 0;
    for (size_t i = 0; i < model.objects.size(); ++i) {
        const ModelObject *o    = model.objects[i];
        const int          inst = instance_on_plate(plate, i);
        if (inst < 0)
            continue;
        const auto &m = o->instances[size_t(inst)]->get_matrix().matrix();
        for (const ModelVolume *v : o->volumes) {
            if (!v->is_model_part())
                continue;
            triangles += v->mesh().its.indices.size();
            s << '|' << v->id().id << ':' << v->mesh().its.indices.size();
        }
        // size only: turning or moving a model does not ask again
        for (int c = 0; c < 3; ++c)
            s << ',' << std::lround(m.template block<3, 1>(0, c).norm() * 1000.);
    }
    return triangles > MAX_TRIANGLES ? std::string() : s.str();
}

ToolheadsBridge::AutoResult ToolheadsBridge::auto_analyse()
{
    AutoResult out;
    if (!detail_detection_on())
        return out;
    analyse(1);
    if (!m_analysed)
        return out;
    for (const Proposal &p : m_proposals) {
        const bool fine = p.kind == ProposalKind::FinePart || p.kind == ProposalKind::FineWalls || p.kind == ProposalKind::NoFineNozzle;
        if (!p.applicable() && !fine)
            continue;
        ++out.proposals;
        out.fine_details = out.fine_details || fine;
    }
    return out;
}

std::string ToolheadsBridge::current_booking() const
{
    return booking_signature(plater().get_partplate_list().get_curr_plate_index(), planned_grams());
}

json ToolheadsBridge::state()
{
    if (!ready())
        return json::object();

    const int             tools     = tool_count();
    const Preset         &printer   = bundle().printers.get_edited_preset();
    PartPlate            *plate     = current_plate();
    const auto            grams     = planned_grams();
    const std::vector<int> used_ids = plate != nullptr ? plate->get_extruders(true) : std::vector<int>();
    const std::set<int>   used(used_ids.begin(), used_ids.end());

    json s;
    s["dark"]    = GUI::GUI_App::dark_mode();
    s["printer"] = {{"name", printer.name},
                    {"dirty", bundle().printers.current_is_dirty()},
                    {"d5x", printer_model() == "DTC (5X)"},
                    {"toolCount", tools}};
    if (printer_model() == "DTC (5X)")
        poll_pen_slot();
    else
        m_pen_slot = -1;
    s["penSlot"] = m_pen_slot;

    const auto nozzle_types = vector_entries(printer_config(), "nozzle_type");
    const auto min_heights  = vector_entries(printer_config(), "min_layer_height");
    const auto max_heights  = vector_entries(printer_config(), "max_layer_height");
    s["tools"]              = json::array();
    std::set<std::string> selected;
    for (int t = 0; t < tools; ++t) {
        const Preset *p     = filament_preset(t);
        const Spool   spool = m_spools.spool(t);
        json          j     = {{"index", t},
                               {"editable", valid_tool(t)},
                               {"preset", filament_preset_name(t)},
                               {"type", p ? string_at(p->config, "filament_type", 0) : std::string()},
                               {"vendor", p ? string_at(p->config, "filament_vendor", 0) : std::string()},
                               {"colour", filament_colour(t)},
                               {"nozzle", nozzle_of(t)},
                               {"nozzleType", size_t(t) < nozzle_types.size() ? nozzle_types[size_t(t)] : std::string()},
                               {"minLayer", size_t(t) < min_heights.size() ? min_heights[size_t(t)] : std::string()},
                               {"maxLayer", size_t(t) < max_heights.size() ? max_heights[size_t(t)] : std::string()},
                               {"used", used.count(t + 1) > 0},
                               {"plannedG", nullptr},
                               {"remainingG", nullptr},
                               {"capacityG", spool.capacity_g}};
        if (const auto it = grams.find(t); it != grams.end())
            j["plannedG"] = it->second;
        if (spool.known())
            j["remainingG"] = spool.remaining_g;
        selected.insert(filament_preset_name(t));
        s["tools"].push_back(std::move(j));
    }

    s["filaments"] = json::array();
    for (const Preset &p : bundle().filaments.get_presets()) {
        if (selected.count(p.name) == 0 && (p.is_default || !p.is_visible || !p.is_compatible))
            continue;
        const auto *support = p.config.option<ConfigOptionBools>("filament_is_support");
        s["filaments"].push_back({{"name", p.name},
                                  {"label", p.alias.empty() ? p.name : p.alias},
                                  {"type", string_at(p.config, "filament_type", 0)},
                                  {"support", support != nullptr && !support->values.empty() && support->values[0] != 0}});
    }
    s["nozzleChoices"] = NOZZLES;
    s["nozzleTypes"]   = NOZZLE_TYPES;

    s["roles"] = json::object();
    for (const std::string &key : filament_keys())
        s["roles"][key] = int_of(print_config(), key);
    s["process"] = {{"name", bundle().prints.get_edited_preset().name},
                    {"dirty", bundle().prints.current_is_dirty()},
                    {"layerHeight", float_of(print_config(), "layer_height")},
                    {"support", bool_of(print_config(), "enable_support")},
                    {"infillCombination", bool_of(print_config(), "infill_combination")},
                    {"infillDensity", infill_density()},
                    {"supportTopZ", float_of(print_config(), "support_top_z_distance")},
                    {"interfaceSpacing", float_of(print_config(), "support_interface_spacing")}};

    s["plate"] = {{"number", plater().get_partplate_list().get_curr_plate_index() + 1},
                  {"sliced", !grams.empty()},
                  {"booked", !grams.empty() && m_booked.count(current_booking()) > 0}};

    s["objects"]       = json::array();
    const Model &model = wxGetApp().model();
    for (size_t i = 0; i < model.objects.size(); ++i) {
        const ModelObject *o   = model.objects[i];
        const int          own = config_int(o->config, "extruder");
        json               j   = {{"id", o->id().id},
                                  {"name", o->name},
                                  {"tool", own > 0 ? own : 1},
                                  {"walls", config_int(o->config, "outer_wall_filament_id")},
                                  {"onPlate", instance_on_plate(plate, i) >= 0},
                                  {"parts", json::array()}};
        const bool split = o->volumes.size() > 1;
        for (const ModelVolume *v : o->volumes) {
            if (!split || (!v->is_model_part() && !v->is_modifier()))
                continue;
            j["parts"].push_back({{"id", v->id().id},
                                  {"name", v->name},
                                  {"modifier", v->is_modifier()},
                                  {"painted", !v->mmu_segmentation_facets.empty()},
                                  {"tool", config_int(v->config, "extruder")},
                                  {"walls", config_int(v->config, "outer_wall_filament_id")}});
        }
        j["painted"] = std::any_of(o->volumes.begin(), o->volumes.end(),
                                   [](const ModelVolume *v) { return !v->mmu_segmentation_facets.empty(); });
        s["objects"].push_back(std::move(j));
    }

    s["analysis"] = nullptr;
    if (m_analysed) {
        json a = {{"stale", model_signature() != m_analysis_signature}, {"parts", json::array()}, {"proposals", json::array()}};
        for (const AnalysedPart &part : m_parts) {
            const int           t       = std::max(0, part.info.tool - 1);
            const DetailSummary summary = summarize(part.info.stats, nozzle_of(t));
            a["parts"].push_back({{"name", part.name},
                                  {"tool", part.info.tool},
                                  {"valid", part.info.stats.valid()},
                                  {"thinnest", part.info.stats.percentile(0.01)},
                                  {"median", summary.median_mm},
                                  {"lost", summary.lost_fraction},
                                  {"fine", summary.fine_fraction}});
        }
        for (size_t i = 0; i < m_proposals.size(); ++i) {
            const Proposal &p = m_proposals[i];
            std::string     name;
            for (const AnalysedPart &part : m_parts)
                if (p.volume_id != 0 && part.info.volume_id == p.volume_id)
                    name = part.name;
            json numbers = json::object();
            for (const auto &[key, value] : p.numbers)
                numbers[key] = value;
            a["proposals"].push_back({{"index", i},
                                      {"kind", kind_name(p.kind)},
                                      {"part", name},
                                      {"tool", p.tool},
                                      {"numbers", numbers},
                                      {"differentFilament", p.different_filament},
                                      {"applicable", p.applicable()},
                                      {"applied", bool(m_applied[i])}});
        }
        s["analysis"] = std::move(a);
    }

    s["history"] = json::array();
    for (const Booking &b : m_spools.history()) {
        double total = 0.;
        for (const auto &[tool, g] : b.grams)
            total += g;
        s["history"].push_back({{"label", b.label}, {"grams", total}});
    }
    s["autoDetail"] = wxGetApp().app_config->get("d5x_auto_detail") != "0";
    s["detailOn"]   = detail_detection_on();
    s["colour"]   = colour_state();
    s["estimate"] = m_estimate;
    s["message"]  = m_message;
    return s;
}

void ToolheadsBridge::handle(const json &m)
{
    if (!ready() || !m.is_object())
        return;
    try {
        const std::string cmd  = m.value("cmd", std::string());
        const int         tool = m.value("tool", -1);
        if (cmd == "set_filament")
            set_filament(tool, m.at("preset").get<std::string>());
        else if (cmd == "set_colour")
            set_colour(tool, m.at("colour").get<std::string>());
        else if (cmd == "set_nozzle")
            set_nozzle(tool, m.at("diameter").get<double>());
        else if (cmd == "set_nozzle_type")
            set_nozzle_type(tool, m.at("type").get<std::string>());
        else if (cmd == "swap")
            swap_tools(m.at("a").get<int>(), m.at("b").get<int>(), m.value("filament", true), m.value("nozzle", true),
                       m.value("keep", true));
        else if (cmd == "swap_docks")
            swap_printer_docks(m.at("a").get<int>(), m.at("b").get<int>());
        else if (cmd == "goto_tool")
            goto_tool(tool);
        else if (cmd == "remove_pen")
            remove_pen();
        else if (cmd == "set_role")
            set_role(m.at("key").get<std::string>(), tool);
        else if (cmd == "set_option")
            set_option(m.at("key").get<std::string>(), m.at("value").get<std::string>());
        else if (cmd == "set_part")
            set_part(m.at("object").get<size_t>(), m.value("part", size_t(0)), m.at("key").get<std::string>(), tool);
        else if (cmd == "set_spool") {
            if (valid_tool(tool)) {
                const double remaining = m.contains("remaining") && m["remaining"].is_number() ? m["remaining"].get<double>() : -1.;
                m_spools.set(tool, remaining, m.value("capacity", 1000.));
                m_booked.clear();
                save_spools();
            }
        } else if (cmd == "book_plate")
            book_plate(m.value("again", false));
        else if (cmd == "undo_booking") {
            if (m_spools.undo_last()) {
                m_booked.clear();
                save_spools();
                notify("booking_undone");
            }
        } else if (cmd == "colour_estimate")
            colour_estimate();
        else if (cmd == "spool_estimate")
            spool_estimate(m);
        else if (cmd == "analyse") {
            if (detail_detection_on())
                analyse(m.value("sensitivity", 1));
            else
                notify("detail_off");
        }
        else if (cmd == "apply_proposal")
            apply_proposals(m.at("index").get<int>());
        else if (cmd == "apply_all")
            apply_proposals(-1);
        else if (cmd == "save_printer" || cmd == "save_process") {
            if (GUI::Tab *tab = wxGetApp().get_tab(cmd == "save_printer" ? Preset::TYPE_PRINTER : Preset::TYPE_PRINT))
                tab->save_preset();
        } else if (cmd == "open_prepare")
            wxGetApp().mainframe->select_tab(TAB_ID_PREPARE);
    } catch (const std::exception &e) {
        BOOST_LOG_TRIVIAL(error) << "D5X toolheads: " << e.what();
        notify("failed", "error", {{"detail", e.what()}});
    }
}

void ToolheadsBridge::set_filament(int tool, const std::string &name)
{
    if (!valid_tool(tool))
        return;
    const Preset *preset = bundle().filaments.find_preset(name, false);
    if (preset == nullptr || !preset->is_visible || !preset->is_compatible)
        return notify("preset_unavailable", "error");
    const std::string colour = string_at(preset->config, "default_filament_colour", 0);

    // The same steps OrcaSlicer takes when the filament is picked in the sidebar.
    bundle().set_filament_preset(size_t(tool), name);
    GUI::Sidebar &sidebar = plater().sidebar();
    if (!sidebar.is_multifilament())
        if (GUI::Tab *tab = wxGetApp().get_tab(Preset::TYPE_FILAMENT))
            tab->select_preset(name);
    refresh_filament_ui();
    if (!colour.empty() && size_t(tool) < sidebar.combos_filament().size())
        sidebar.combos_filament()[size_t(tool)]->sync_colour_config({colour}, false);
    plater().on_filament_change(size_t(tool));
    if (wxGetApp().app_config->get("auto_calculate_flush") == "all")
        sidebar.auto_calc_flushing_volumes(tool);
    invalidate_slices();
}

void ToolheadsBridge::set_colour(int tool, const std::string &colour)
{
    if (!valid_tool(tool) || colour.size() != 7 || colour[0] != '#' ||
        !std::all_of(colour.begin() + 1, colour.end(), [](unsigned char c) { return std::isxdigit(c) != 0; }))
        return;
    GUI::Sidebar &sidebar = plater().sidebar();
    if (size_t(tool) >= sidebar.combos_filament().size())
        return;
    std::string upper = colour;
    std::transform(upper.begin(), upper.end(), upper.begin(), [](unsigned char c) { return char(std::toupper(c)); });
    sidebar.combos_filament()[size_t(tool)]->sync_colour_config({upper}, false);
    if (wxGetApp().app_config->get("auto_calculate_flush") == "all")
        sidebar.auto_calc_flushing_volumes(tool);
    invalidate_slices();
}

void ToolheadsBridge::set_nozzle(int tool, double diameter)
{
    if (tool < 0 || tool >= tool_count() ||
        std::none_of(NOZZLES.begin(), NOZZLES.end(), [diameter](double d) { return std::abs(d - diameter) < 1e-6; }))
        return;
    DynamicPrintConfig changes;
    set_entry(changes, "nozzle_diameter", size_t(tool), number(diameter));
    // The rule of the D5X profiles: layers between 20 % and 75 % of the nozzle.
    set_entry(changes, "min_layer_height", size_t(tool), number(std::round(diameter * 20.) / 100.));
    set_entry(changes, "max_layer_height", size_t(tool), number(std::floor(diameter * 75. + 1e-6) / 100.));
    apply_printer_settings(changes);
    notify("nozzle_set", "info", {{"tool", tool}, {"diameter", diameter}});
}

void ToolheadsBridge::set_nozzle_type(int tool, const std::string &type)
{
    if (tool < 0 || tool >= tool_count() || std::find(NOZZLE_TYPES.begin(), NOZZLE_TYPES.end(), type) == NOZZLE_TYPES.end())
        return;
    DynamicPrintConfig changes;
    set_entry(changes, "nozzle_type", size_t(tool), type);
    apply_printer_settings(changes);
}

namespace {

struct PrinterAddress
{
    std::string url, key;
};

// Address of the printer from the selected printer profile; url empty when none is entered.
PrinterAddress printer_address()
{
    PrinterAddress p;
    if (GUI::wxGetApp().preset_bundle != nullptr) {
        const DynamicPrintConfig &cfg = GUI::wxGetApp().preset_bundle->printers.get_edited_preset().config;
        if (cfg.has("print_host"))
            p.url = cfg.opt_string("print_host");
        if (cfg.has("printhost_apikey"))
            p.key = cfg.opt_string("printhost_apikey");
    }
    if (!p.url.empty() && p.url.find("://") == std::string::npos)
        p.url = "http://" + p.url;
    return p;
}

struct PrinterAnswer
{
    std::string code, kind;
    json        args;
};

} // namespace

// Runs `work` (network calls only, nothing of the interface) in its own thread and reports its answer from the
// interface thread; the page shows it with its next state, half a second later at most.
template<class Work> void ToolheadsBridge::ask_printer(Work work)
{
    m_printer_busy = true;
    std::thread([work = std::move(work), alive = std::weak_ptr<bool>(m_alive), self = this]() mutable {
        PrinterAnswer answer;
        try {
            answer = work();
        } catch (const std::exception &e) {
            answer = {"printer_failed", "error", {{"detail", e.what()}}};
        }
        GUI::wxGetApp().CallAfter([answer = std::move(answer), alive, self] {
            if (alive.expired())
                return; // the tab is gone
            self->m_printer_busy = false;
            self->notify(answer.code, answer.kind, answer.args);
        });
    }).detach();
}

void ToolheadsBridge::poll_pen_slot()
{
    const PrinterAddress printer = printer_address();
    if (printer.url != m_pen_url) {
        m_pen_url    = printer.url;
        m_pen_slot   = -1;
        m_pen_polled = {};
    }
    const auto now = std::chrono::steady_clock::now();
    if (printer.url.empty() || m_pen_polling || now - m_pen_polled < std::chrono::seconds(5))
        return;
    m_pen_polling = true;
    m_pen_polled  = now;
    // Not ask_printer(): a question in the background must not hold back the person's commands.
    std::thread([printer, alive = std::weak_ptr<bool>(m_alive), self = this] {
        int slot = -1; // unreachable or no saved value: show nothing
        try {
            hub::Timeouts to;
            to.connect = std::chrono::seconds(2);
            to.request = std::chrono::seconds(4);
            hub::MoonrakerClient client(hub::make_default_http(), hub::Endpoint{printer.url, printer.key}, to);
            const auto           q = client.query({"save_variables"});
            if (q.ok)
                slot = q.value.value(json::json_pointer("/status/save_variables/variables/d5x_pen_slot"), -1);
        } catch (const std::exception &e) {
            BOOST_LOG_TRIVIAL(warning) << "D5X toolheads pen dock: " << e.what();
        }
        GUI::wxGetApp().CallAfter([slot, url = printer.url, alive, self] {
            if (alive.expired())
                return; // the tab is gone
            self->m_pen_polling = false;
            if (url == self->m_pen_url)
                self->m_pen_slot = slot;
        });
    }).detach();
}

void ToolheadsBridge::remove_pen()
{
    const PrinterAddress printer = printer_address();
    const int            slot    = m_pen_slot;
    if (printer.url.empty() || slot < 0)
        return;
    if (m_printer_busy)
        return notify("printer_waiting", "warn");
    ask_printer([printer, slot]() -> PrinterAnswer {
        hub::Timeouts to;
        to.connect = std::chrono::seconds(2);
        to.request = std::chrono::seconds(4);
        to.gcode   = std::chrono::seconds(15);
        hub::MoonrakerClient client(hub::make_default_http(), hub::Endpoint{printer.url, printer.key}, to);
        // CONFIRM=1: the page asked the person first; the printer refuses while printing or when the head carries the pen.
        const auto r = client.gcode("DX_PEN_SLOT SLOT=-1 CONFIRM=1");
        if (r.ok)
            return {"pen_removed", "info", {{"tool", slot}}};
        return {"pen_remove_failed", "error", {{"tool", slot}, {"detail", r.message}}};
    });
}

void ToolheadsBridge::swap_printer_docks(int a, int b)
{
    if (a == b || !valid_tool(a) || !valid_tool(b))
        return;
    const PrinterAddress printer = printer_address();
    if (printer.url.empty())
        return notify("dock_no_printer", "warn");
    if (m_printer_busy)
        return notify("printer_waiting", "warn");
    ask_printer([printer, a, b]() -> PrinterAnswer {
        hub::Timeouts to;
        to.connect = std::chrono::seconds(2);
        to.request = std::chrono::seconds(4);
        to.gcode   = std::chrono::seconds(15);
        hub::MoonrakerClient client(hub::make_default_http(), hub::Endpoint{printer.url, printer.key}, to);
        // CONFIRM=1: the page asked the person first; the printer refuses while printing or when the head carries one of the tools.
        const auto r = client.gcode("DX_SWAP_DOCKS A=" + std::to_string(a) + " B=" + std::to_string(b) + " CONFIRM=1");
        if (r.ok)
            return {"dock_swapped", "info", {{"a", a}, {"b", b}}};
        return {"dock_swap_failed", "error", {{"a", a}, {"b", b}, {"detail", r.message}}};
    });
}

// A tool change on request ("T2"), only while the printer is idle.
void ToolheadsBridge::goto_tool(int tool)
{
    if (tool < 0 || tool > 8) // 8 = the pen, it has no T number
        return;
    const PrinterAddress printer = printer_address();
    if (printer.url.empty())
        return notify("goto_no_printer", "warn");
    if (m_printer_busy)
        return notify("printer_waiting", "warn");
    ask_printer([printer, tool]() -> PrinterAnswer {
        hub::Timeouts to;
        to.connect = std::chrono::seconds(2);
        to.request = std::chrono::seconds(4);
        to.gcode   = std::chrono::seconds(60);
        hub::MoonrakerClient client(hub::make_default_http(), hub::Endpoint{printer.url, printer.key}, to);
        const auto           q = client.query({"print_stats"});
        if (!q.ok)
            return {"goto_failed", "error", {{"tool", tool}, {"detail", q.message}}};
        std::string state = "standby";
        if (q.value.contains("status") && q.value["status"].contains("print_stats") && q.value["status"]["print_stats"].contains("state") &&
            q.value["status"]["print_stats"]["state"].is_string())
            state = q.value["status"]["print_stats"]["state"].get<std::string>();
        if (state == "printing" || state == "paused")
            return {"goto_busy", "warn", {{"tool", tool}}};
        const auto r = client.gcode(tool == 8 ? std::string("DX_PEN_HOLEN") : "T" + std::to_string(tool));
        if (r.ok)
            return {"goto_done", "info", {{"tool", tool}}};
        return {"goto_failed", "error", {{"tool", tool}, {"detail", r.message}}};
    });
}

void ToolheadsBridge::swap_tools(int a, int b, bool filament, bool nozzle, bool keep_print)
{
    if (a == b || !valid_tool(a) || !valid_tool(b) || (!filament && !nozzle))
        return;
    close_gizmos();
    const size_t i = size_t(a), j = size_t(b), tools = size_t(tool_count());

    if (nozzle) {
        // Everything the printer profile stores per tool moves with the head.
        DynamicPrintConfig changes;
        for (const std::string &key : print_config_def.extruder_option_keys()) {
            const auto *source = dynamic_cast<const ConfigOptionVectorBase *>(printer_config().option(key));
            if (key == "default_filament_profile" || source == nullptr || source->size() != tools)
                continue;
            std::unique_ptr<ConfigOption> copy(printer_config().option(key)->clone());
            if (swap_entries(copy.get(), i, j) && *copy != *printer_config().option(key))
                changes.set_key_value(key, copy.release());
        }
        apply_printer_settings(changes);

        DynamicPrintConfig &project = bundle().project_config;
        const size_t        n       = bundle().filament_presets.size();
        if (auto *matrix = project.option<ConfigOptionFloats>("flush_volumes_matrix"); matrix && matrix->values.size() == tools * n * n)
            std::swap_ranges(matrix->values.begin() + i * n * n, matrix->values.begin() + (i + 1) * n * n,
                             matrix->values.begin() + j * n * n);
        if (auto *multiplier = project.option<ConfigOptionFloats>("flush_multiplier"); multiplier && multiplier->values.size() == tools)
            std::swap(multiplier->values[i], multiplier->values[j]);
    }

    std::vector<size_t> changed;
    if (filament) {
        std::swap(bundle().filament_presets[i], bundle().filament_presets[j]);
        swap_project_filaments(bundle().project_config, bundle().filament_presets.size(), a + 1, b + 1);
        m_spools.swap_tools(a, b);
        save_spools();

        if (keep_print) {
            changed = swap_model_filaments(wxGetApp().model(), a + 1, b + 1);

            for (PartPlate *plate : plater().get_partplate_list().get_plate_list()) {
                std::vector<int> first = plate->get_first_layer_print_sequence();
                if (!first.empty()) {
                    for (int &id : first)
                        id = swapped(id, a + 1, b + 1);
                    plate->set_first_layer_print_sequence(first);
                }
                auto others = plate->get_other_layers_print_sequence();
                if (!others.empty()) {
                    for (auto &sequence : others)
                        for (int &id : sequence.second)
                            id = swapped(id, a + 1, b + 1);
                    plate->set_other_layers_print_sequence(others);
                }
            }

            DynamicPrintConfig changes;
            for (const std::string &key : filament_keys()) {
                const int id = int_of(print_config(), key);
                if (id > 0 && swapped(id, a + 1, b + 1) != id)
                    changes.set_key_value(key, new ConfigOptionInt(swapped(id, a + 1, b + 1)));
            }
            apply_print_settings(changes);
        }
    }

    refresh_filament_ui();
    refresh_objects(changed);
    if (!changed.empty())
        plater().set_plater_dirty(true);
    invalidate_slices();
    m_analysed = false;
    m_booked.clear();
    notify("swapped", "info", {{"a", a}, {"b", b}});
}

void ToolheadsBridge::set_role(const std::string &key, int tool)
{
    // tool: filament id, 0 = default
    const auto &keys = filament_keys();
    if (std::find(keys.begin(), keys.end(), key) == keys.end() || tool < 0 || tool > tool_count() ||
        (tool > 0 && !valid_tool(tool - 1)))
        return;
    DynamicPrintConfig changes;
    changes.set_key_value(key, new ConfigOptionInt(tool));
    apply_print_settings(changes);
}

void ToolheadsBridge::set_option(const std::string &key, const std::string &value)
{
    if (key == "auto_detail") { // an option of the program, not of the print
        wxGetApp().app_config->set("d5x_auto_detail", value == "0" ? "0" : "1");
        wxGetApp().app_config->save();
        return;
    }
    static const std::set<std::string> allowed = {"enable_support",            "infill_combination",
                                                  "support_top_z_distance",    "support_bottom_z_distance",
                                                  "support_interface_spacing", "layer_height"};
    DynamicPrintConfig changes;
    if (key == "other_material_interface") {
        // Materials that release from each other: print the interface closed and without a gap.
        for (const char *k : {"support_top_z_distance", "support_bottom_z_distance", "support_interface_spacing"})
            changes.set_deserialize_strict(k, "0");
    } else {
        if (allowed.count(key) == 0)
            return;
        changes.set_deserialize_strict(key, value);
        if (key != "enable_support" && key != "infill_combination") {
            const double v = float_of(changes, key);
            if (!(v >= 0.) || v > 10. || (key == "layer_height" && v < 0.01))
                return notify("bad_value", "error");
        }
    }
    apply_print_settings(changes);
}

void ToolheadsBridge::set_part(size_t object_id, size_t volume_id, const std::string &key, int tool)
{
    const int idx = find_object(object_id);
    if (idx < 0 || (key != "extruder" && key != "outer_wall_filament_id") || tool < 0 || tool > tool_count() ||
        (tool > 0 && !valid_tool(tool - 1)))
        return;
    ModelObject &object = *wxGetApp().model().objects[size_t(idx)];
    ModelVolume *volume = volume_id != 0 ? find_volume(object, volume_id) : nullptr;
    if (volume_id != 0 && volume == nullptr)
        return;
    if (volume != nullptr && object.volumes.size() == 1)
        volume = nullptr; // a single part is set on the object, as the object list shows it

    close_gizmos();
    {
        Plater::TakeSnapshot snapshot(&plater(), "DTC (5X) tool assignment");
        ModelConfig &config = volume != nullptr ? static_cast<ModelConfig &>(volume->config) : static_cast<ModelConfig &>(object.config);
        if (tool == 0 && !(volume == nullptr && key == "extruder"))
            config.erase(key);
        else
            config.set(key, std::max(1, tool));
        // A single part must not keep an older entry that hides the object's one.
        if (volume == nullptr && object.volumes.size() == 1)
            object.volumes.front()->config.erase(key);
    }
    refresh_objects({size_t(idx)});
    invalidate_slices();
}

void ToolheadsBridge::analyse(int sensitivity)
{
    if (!detail_detection_on())
        return;
    m_parts.clear();
    m_proposals.clear();
    m_applied.clear();
    m_analysed = false;

    const Model &model = wxGetApp().model();
    PartPlate   *plate = current_plate();
    ProcessInfo  process;
    process.layer_height           = float_of(print_config(), "layer_height");
    process.infill_density         = infill_density();
    process.support                = bool_of(print_config(), "enable_support");
    process.sparse_infill_tool     = int_of(print_config(), "sparse_infill_filament_id");
    process.support_interface_tool = int_of(print_config(), "support_interface_filament");

    std::vector<ToolInfo> tools;
    for (int t = 0; t < tool_count(); ++t) {
        if (!valid_tool(t))
            continue;
        const Preset *p = filament_preset(t);
        ToolInfo      info;
        info.tool   = t + 1;
        info.nozzle = nozzle_of(t);
        info.colour = filament_colour(t);
        if (p != nullptr) {
            info.type           = string_at(p->config, "filament_type", 0);
            const auto *support = p->config.option<ConfigOptionBools>("filament_is_support");
            info.support_material = support != nullptr && !support->values.empty() && support->values[0] != 0;
        }
        tools.push_back(info);
    }

    wxBusyCursor busy;
    std::vector<PartInfo> infos;
    for (size_t i = 0; i < model.objects.size(); ++i) {
        const ModelObject *o    = model.objects[i];
        const int          inst = instance_on_plate(plate, i);
        if (inst < 0)
            continue;
        if (const ConfigOption *support = o->config.option("enable_support"); support != nullptr && support->getBool())
            process.support = true;
        const size_t parts = model_part_count(*o);
        for (const ModelVolume *v : o->volumes) {
            if (!v->is_model_part())
                continue;
            const Transform3d    matrix = o->instances[size_t(inst)]->get_matrix() * v->get_matrix();
            indexed_triangle_set mesh   = v->mesh().its;
            for (auto &vertex : mesh.vertices)
                vertex = (matrix * vertex.cast<double>()).cast<float>();
            if (matrix.linear().determinant() < 0.) // mirrored
                for (auto &triangle : mesh.indices)
                    std::swap(triangle[1], triangle[2]);

            AnalysedPart part;
            part.name           = parts > 1 ? o->name + " / " + v->name : o->name;
            part.info.object_id = o->id().id;
            part.info.volume_id = v->id().id;
            part.info.tool      = std::max(1, v->extruder_id());
            part.info.stats     = analyse_part(mesh, 0.);
            infos.push_back(part.info);
            m_parts.push_back(std::move(part));
        }
    }
    if (m_parts.empty())
        return notify("nothing_to_analyse", "error");

    m_proposals          = recommend(tools, infos, process, sensitivity);
    m_applied            = std::vector<bool>(m_proposals.size(), false);
    m_analysed           = true;
    m_analysis_signature = model_signature();
}

void ToolheadsBridge::apply_proposals(int index)
{
    if (!m_analysed)
        return;
    if (model_signature() != m_analysis_signature)
        return notify("analysis_stale", "error");

    DynamicPrintConfig  process;
    std::vector<size_t> changed;
    int                 count = 0;
    double              layer = 0.;
    close_gizmos();
    {
        Plater::TakeSnapshot snapshot(&plater(), "DTC (5X) detail proposals");
        for (size_t i = 0; i < m_proposals.size(); ++i) {
            const Proposal &p = m_proposals[i];
            if ((index >= 0 && size_t(index) != i) || m_applied[i] || !p.applicable())
                continue;
            for (const auto &[key, value] : p.process) {
                if (key == "layer_height") { // the thinnest wish wins
                    const auto  *known = p.numbers.count(key) ? &p.numbers.at(key) : nullptr;
                    const double h     = known != nullptr ? *known : 0.;
                    if (h <= 0. || (layer > 0. && h >= layer))
                        continue;
                    layer = h;
                }
                process.set_deserialize_strict(key, value);
            }
            if (!p.part_key.empty()) {
                const int idx = find_object(p.object_id);
                if (idx < 0)
                    continue;
                ModelObject &object = *wxGetApp().model().objects[size_t(idx)];
                ModelVolume *volume = find_volume(object, p.volume_id);
                if (volume == nullptr)
                    continue;
                if (model_part_count(object) == 1 && object.volumes.size() == 1) {
                    object.config.set(p.part_key, p.tool);
                    volume->config.erase(p.part_key);
                } else
                    volume->config.set(p.part_key, p.tool);
                changed.push_back(size_t(idx));
            }
            m_applied[i] = true;
            ++count;
        }
    }
    if (count == 0)
        return;
    apply_print_settings(process);
    std::sort(changed.begin(), changed.end());
    changed.erase(std::unique(changed.begin(), changed.end()), changed.end());
    refresh_objects(changed);
    invalidate_slices();
    // Our own change must not mark the remaining proposals as outdated.
    m_analysis_signature = model_signature();
    notify("applied", "info", {{"count", count}});
}

void ToolheadsBridge::book_plate(bool again)
{
    const std::map<int, double> grams = planned_grams();
    if (grams.empty())
        return notify("not_sliced", "error");
    const std::string signature = current_booking();
    if (!again && m_booked.count(signature) > 0)
        return notify("already_booked", "error");
    if (!m_spools.book(grams, booking_label(plater().get_partplate_list().get_curr_plate_index(), false)))
        return notify("no_spool_weight", "error");
    m_booked.insert(signature);
    save_spools();
    notify("booked");
}

// What the plate is made of: exact figures once it is sliced, else the estimate asked for with colour_estimate().
json ToolheadsBridge::colour_state() const
{
    json out = {{"sliced", nullptr}, {"estimate", nullptr}};
    PartPlate *plate = current_plate();
    if (plate != nullptr && plate->is_slice_result_valid() && plate->get_slice_result() != nullptr) {
        const GCodeProcessorResult &result = *plate->get_slice_result();
        const auto                 &stat   = result.print_statistics;
        auto grams = [&result](const std::map<size_t, double> &volumes, size_t id) {
            const auto it = volumes.find(id);
            return it == volumes.end() || id >= result.filament_densities.size() ? 0. : it->second * 0.001 * double(result.filament_densities[id]);
        };
        json tools = json::array();
        for (const auto &[id, volume] : stat.total_volumes_per_extruder)
            tools.push_back({{"tool", int(id)},
                             {"grams", grams(stat.total_volumes_per_extruder, id)},
                             {"tower", grams(stat.wipe_tower_volumes_per_extruder, id)}});
        const auto  *change_time = full_float("machine_tool_change_time");
        const int    changes     = int(stat.total_filament_changes);
        out["sliced"] = {{"tools", tools}, {"changes", changes}, {"seconds", changes * (change_time != nullptr ? *change_time : 0.)}};
    }
    if (!m_colour.is_null()) {
        out["estimate"]          = m_colour;
        out["estimate"]["stale"] = model_signature() != m_colour_signature;
    }
    return out;
}

void ToolheadsBridge::colour_estimate()
{
    m_colour = nullptr;
    const Model &model = wxGetApp().model();
    PartPlate   *plate = current_plate();
    std::vector<const ModelObject *> objects;
    for (size_t i = 0; i < model.objects.size(); ++i)
        if (instance_on_plate(plate, i) >= 0)
            objects.push_back(model.objects[i]);
    if (objects.empty())
        return notify("nothing_to_analyse", "error");

    wxBusyCursor busy;
    const Color::PaintedScene scene = Color::extract_painting(objects);
    if (scene.mesh.face_count() == 0)
        return notify("nothing_to_analyse", "error");
    const Color::MeshTopology topo = Color::build_topology(scene.mesh);

    Color::LayerSpec layers;
    layers.layer_height       = float_of(print_config(), "layer_height");
    layers.first_layer_height = float_of(print_config(), "initial_layer_print_height");
    Color::PresenceOptions presence;
    presence.base_label = scene.base_labels.empty() ? -1 : scene.base_labels.front();
    Color::CostModel cost;
    if (const double *t = full_float("machine_tool_change_time"); t != nullptr && *t > 0.)
        cost.change_time_s = *t;
    const Color::ChangeStats stats = Color::estimate_changes(scene.mesh, topo, scene.mesh.labels, layers, presence, cost);

    std::map<int, double> area;
    double                total = 0.;
    for (size_t f = 0; f < scene.mesh.face_count(); ++f)
        if (scene.mesh.labels[f] > 0) {
            area[scene.mesh.labels[f]] += topo.area[f];
            total += topo.area[f];
        }
    json tools = json::array();
    for (const auto &[label, a] : area)
        tools.push_back({{"tool", label - 1}, {"share", total > 0. ? a / total : 0.}});
    m_colour = {{"tools", tools},
                {"changes", stats.total_changes},
                {"seconds", stats.time_s},
                {"primeG", stats.prime_g},
                {"maxPerLayer", stats.max_tools_in_layer}};
    m_colour_signature = model_signature();
}

void ToolheadsBridge::spool_estimate(const json &m)
{
    const RotationEstimate e = estimate_from_rotation(m.value("feed", 0.), m.value("angle", 0.), m.value("core", 0.),
                                                      m.value("full", 0.), m.value("weight", 0.), m.value("error", 1.));
    m_estimate = {{"valid", e.valid}, {"radius", e.radius_mm}, {"remaining", e.remaining_g}, {"uncertainty", e.uncertainty_g}};
}

}}} // namespace Slic3r::D5X::Toolheads
