// D5XSlicer (DTC) - see NozzleFitCheck.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "NozzleFitCheck.hpp"

#include "d5x/ToolDockIds.hpp"
#include "d5x/toolheads/NozzleFit.hpp"

#include "libslic3r/AppConfig.hpp"
#include "libslic3r/Model.hpp"
#include "libslic3r/Preset.hpp"
#include "libslic3r/PresetBundle.hpp"
#include "libslic3r/PrintConfig.hpp"
#include "slic3r/GUI/GUI_App.hpp"
#include "slic3r/GUI/GUI_ObjectList.hpp"
#include "slic3r/GUI/I18N.hpp"
#include "slic3r/GUI/MsgDialog.hpp"
#include "slic3r/GUI/ObjectDataViewModel.hpp"
#include "slic3r/GUI/PartPlate.hpp"
#include "slic3r/GUI/Plater.hpp"
#include "slic3r/GUI/Tab.hpp"
#include "slic3r/GUI/Widgets/Label.hpp"
#include "slic3r/GUI/format.hpp"

#include <wx/settings.h>
#include <wx/string.h>

#include <algorithm>
#include <cmath>
#include <set>

namespace Slic3r { namespace D5X { namespace Toolheads {

namespace {

enum : int { ID_MOVE = wxID_HIGHEST + 5301, ID_PROCESS };

const DynamicPrintConfig *dtc_printer_config()
{
    PresetBundle *bundle = GUI::wxGetApp().preset_bundle;
    if (bundle == nullptr)
        return nullptr;
    const DynamicPrintConfig &cfg = bundle->printers.get_edited_preset().config;
    return cfg.has("printer_model") && D5X::is_printer_model(cfg.opt_string("printer_model")) ? &cfg : nullptr;
}

std::vector<double> floats_of(const DynamicPrintConfig &cfg, const char *key)
{
    const auto *opt = cfg.option<ConfigOptionFloats>(key);
    return opt != nullptr ? opt->values : std::vector<double>();
}

std::vector<NozzleLimits> slots_of(const DynamicPrintConfig &printer)
{
    return limits_of(floats_of(printer, "nozzle_diameter"), floats_of(printer, "min_layer_height"), floats_of(printer, "max_layer_height"));
}

// Filaments (1-based) the object is printed with: its own and those of its parts. Painted colours are not looked at.
std::set<int> filaments_of(const ModelObject &object)
{
    std::set<int> out;
    const int     own = object.config.has("extruder") ? object.config.get().opt_int("extruder") : 1;
    out.insert(std::max(own, 1));
    for (const ModelVolume *v : object.volumes)
        if (v != nullptr && v->is_model_part() && v->config.has("extruder") && v->config.get().opt_int("extruder") > 0)
            out.insert(v->config.get().opt_int("extruder"));
    return out;
}

double layer_height_of(const ModelObject &object, double process_height)
{
    return object.config.has("layer_height") ? object.config.get().opt_float("layer_height") : process_height;
}

struct Misfit
{
    ModelObject *object = nullptr;
    int          filament = 1;
    double       layer = 0.;
};

wxString mm(double v) { return wxString::FromDouble(v, 2); }

// The question. MessageDialog puts its text into a scrolled window that is as wide as the longest line; with
// this text a scroll bar came up and cut every long line off on the right (German and English, 2026-12-20).
// Here the text is a label of a fixed width that wraps, without a scrolled window around it.
struct NozzleFitDialog : GUI::MsgDialog
{
    NozzleFitDialog(wxWindow *parent, const wxString &text, const wxString &title)
        : GUI::MsgDialog(parent, title, wxEmptyString, wxICON_WARNING | wxCANCEL)
    {
        const int width = FromDIP(560);
        auto     *label = new Label(this, wxSystemSettings::GetFont(wxSYS_DEFAULT_GUI_FONT), text, LB_AUTO_WRAP, wxSize(width, -1));
        label->SetMinSize(wxSize(width, -1));
        label->SetMaxSize(wxSize(width, -1));
        label->Wrap(width);
        content_sizer->Add(label, 0, wxRIGHT | wxBOTTOM, FromDIP(8));
        finalize();
    }
};

// Objects of the plate (-1: of all plates) whose filament has a nozzle that cannot print their layer height.
std::vector<Misfit> misfits_on(GUI::Plater &plater, int plate_idx, const std::vector<NozzleLimits> &slots, double process_height)
{
    GUI::PartPlateList &plates = plater.get_partplate_list();
    std::vector<Misfit> misfits;
    std::set<ModelObject *> seen;
    for (int i = 0; i < plates.get_plate_count(); ++i) {
        if (plate_idx >= 0 && i != plate_idx)
            continue;
        GUI::PartPlate *plate = plates.get_plate(i);
        if (plate == nullptr)
            continue;
        for (ModelObject *object : plate->get_objects_on_this_plate()) {
            if (object == nullptr || !seen.insert(object).second)
                continue;
            const double layer = layer_height_of(*object, process_height);
            for (int filament : filaments_of(*object))
                if (std::size_t(filament) <= slots.size() && !layer_fits(slots[std::size_t(filament - 1)], layer)) {
                    misfits.push_back({object, filament, layer});
                    break;
                }
        }
    }
    return misfits;
}

} // namespace

std::vector<std::string> processes_for_nozzle_size(double diameter)
{
    std::vector<std::string>  out;
    const DynamicPrintConfig *printer = dtc_printer_config();
    PresetBundle             *bundle  = GUI::wxGetApp().preset_bundle;
    if (printer == nullptr || bundle == nullptr)
        return out;
    std::vector<NozzleLimits> heads; // the heads that carry this nozzle size, with their layer limits
    for (const NozzleLimits &n : slots_of(*printer))
        if (std::abs(n.diameter - diameter) < 1e-6)
            heads.push_back(n);
    for (const Preset &p : bundle->prints.get_presets()) {
        if (!p.is_visible || !p.is_compatible || p.is_default || !p.config.has("layer_height"))
            continue;
        const double layer = p.config.opt_float("layer_height");
        if (std::all_of(heads.begin(), heads.end(), [layer](const NozzleLimits &n) { return layer_fits(n, layer); }))
            out.push_back(p.name);
    }
    return out.empty() ? processes_of_printer() : out; // never an empty choice
}

bool has_nozzle_misfit(GUI::Plater *plater, int plate_idx)
{
    const DynamicPrintConfig *printer = dtc_printer_config();
    PresetBundle             *bundle  = GUI::wxGetApp().preset_bundle;
    if (plater == nullptr || printer == nullptr || bundle == nullptr)
        return false;
    const std::vector<NozzleLimits> slots = slots_of(*printer);
    return !slots.empty() && !misfits_on(*plater, plate_idx, slots, bundle->prints.get_edited_preset().config.opt_float("layer_height")).empty();
}

std::string process_for_nozzle(const AppConfig &config, double diameter)
{
    const std::string stored = config.get(nozzle_key(diameter));
    return stored.empty() ? default_process_for(diameter) : stored;
}

std::vector<double> nozzle_sizes_of_printer()
{
    std::vector<double> out;
    if (const DynamicPrintConfig *printer = dtc_printer_config()) {
        out = floats_of(*printer, "nozzle_diameter");
        std::sort(out.begin(), out.end());
        out.erase(std::unique(out.begin(), out.end()), out.end());
    }
    return out;
}

std::vector<std::string> processes_of_printer()
{
    std::vector<std::string> out;
    if (PresetBundle *bundle = GUI::wxGetApp().preset_bundle)
        for (const Preset &p : bundle->prints.get_presets())
            if (p.is_visible && p.is_compatible && !p.is_default)
                out.push_back(p.name);
    return out;
}

bool confirm_nozzle_fit(GUI::Plater *plater, int plate_idx)
{
    const DynamicPrintConfig *printer = dtc_printer_config();
    PresetBundle             *bundle  = GUI::wxGetApp().preset_bundle;
    if (plater == nullptr || printer == nullptr || bundle == nullptr)
        return true;
    const std::vector<NozzleLimits> slots = slots_of(*printer);
    if (slots.empty())
        return true;
    const double process_height = bundle->prints.get_edited_preset().config.opt_float("layer_height");

    const std::vector<Misfit> misfits = misfits_on(*plater, plate_idx, slots, process_height);
    if (misfits.empty())
        return true;

    const Misfit      &first    = misfits.front();
    const double       nozzle   = slots[std::size_t(first.filament - 1)].diameter;
    const int          target   = first_filament_for(slots, first.layer, D5X::default_filament(printer->opt_string("printer_model")));
    const std::string  process  = process_for_nozzle(*GUI::wxGetApp().app_config, nozzle);
    const Preset      *preset   = bundle->prints.find_preset(process, false);
    const bool         can_move = target > 0;
    const bool         can_switch = preset != nullptr && preset->is_compatible && process != bundle->prints.get_edited_preset().name;

    wxString names;
    for (std::size_t i = 0; i < misfits.size() && i < 5; ++i)
        names += wxString::FromUTF8("\n  \xE2\x80\xA2 ") + wxString::FromUTF8(misfits[i].object->name);
    if (misfits.size() > 5)
        names += wxString::FromUTF8("\n  \xE2\x80\xA6");
    // TRN %1% layer height in mm, %2% nozzle diameter in mm, %3% list of object names, one per line
    wxString text = GUI::format_wxstr(_L("The layer height %1% mm cannot be printed with the %2% mm nozzle of:%3%"), mm(first.layer), mm(nozzle), names);
    text += "\n\n";
    if (can_move)
        // TRN %1% nozzle diameter in mm, %2% filament number
        text += GUI::format_wxstr(_L("Move to head: the objects are printed with the %1% mm nozzle (filament %2%)."),
                                  mm(slots[std::size_t(target - 1)].diameter), target) + "\n";
    if (can_switch)
        // TRN %1% name of a process profile
        text += GUI::format_wxstr(_L("Adjust layer height: the process changes to \"%1%\"."), wxString::FromUTF8(process)) + "\n";
    text += _L("The process per nozzle size is set in the preferences.");

    NozzleFitDialog dialog(plater, text, _L("Nozzle and layer height do not fit"));
    if (can_switch)
        dialog.AddButton(ID_PROCESS, _L("Adjust layer height"), !can_move);
    if (can_move)
        // TRN %1% nozzle diameter in mm
        dialog.AddButton(ID_MOVE, GUI::format_wxstr(_L("Move to %1% mm head"), mm(slots[std::size_t(target - 1)].diameter)), true);
    const int answer = dialog.ShowModal();

    if (answer == ID_MOVE && can_move) {
        GUI::ObjectList *list  = GUI::wxGetApp().obj_list();
        Model           &model = plater->model();
        for (const Misfit &m : misfits) {
            const auto it = std::find(model.objects.begin(), model.objects.end(), m.object);
            if (it == model.objects.end())
                continue;
            for (ModelVolume *v : m.object->volumes) // parts with a filament of their own that does not fit either
                if (v != nullptr && v->config.has("extruder")) {
                    const int f = v->config.get().opt_int("extruder");
                    if (f > 0 && std::size_t(f) <= slots.size() && !layer_fits(slots[std::size_t(f - 1)], m.layer))
                        v->config.set_key_value("extruder", new ConfigOptionInt(target));
                }
            if (list != nullptr) {
                list->select_item(list->GetModel()->GetItemById(int(it - model.objects.begin())));
                list->set_extruder_for_selected_items(target);
            } else
                m.object->config.set_key_value("extruder", new ConfigOptionInt(target));
            plater->changed_object(*m.object);
        }
        return true;
    }
    if (answer == ID_PROCESS && can_switch) {
        if (GUI::Tab *tab = GUI::wxGetApp().get_tab(Preset::TYPE_PRINT))
            return tab->select_preset(process); // asks itself when the current process has unsaved changes
        return false;
    }
    return false;
}

}}} // namespace Slic3r::D5X::Toolheads
